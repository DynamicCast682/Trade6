# -*- coding: utf-8 -*-
# Jesse -> vectorbt: KAMA_TrendFollowing (pandas_ta guaranteed)
# Минутный DataFrame df_minute: open, high, low, close, volume (+ time опционально)
# Index: pd.DatetimeIndex (tz-aware допускается, например UTC)

import numpy as np
import pandas as pd
import vectorbt as vbt
import pandas_ta as pta


# ============================================================
# OHLCV resample
# ============================================================
def resample_ohlcv(df: pd.DataFrame, rule: str) -> pd.DataFrame:
    agg = {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}
    return df.resample(rule).agg(agg).dropna()


# ============================================================
# Indicators via pandas_ta
# ============================================================
def ind_kama(close: pd.Series, length: int = 10, fast: int = 2, slow: int = 30) -> pd.Series:
    return pta.kama(close, length=length, fast=fast, slow=slow)


def ind_atr(high: pd.Series, low: pd.Series, close: pd.Series, length: int = 14) -> pd.Series:
    return pta.atr(high, low, close, length=length)


def ind_adx(high: pd.Series, low: pd.Series, close: pd.Series, length: int = 14) -> pd.Series:
    df = pta.adx(high, low, close, length=length)
    col = f"ADX_{length}"
    if col in df.columns:
        return df[col]
    # fallback: first ADX-like column
    adx_cols = [c for c in df.columns if str(c).startswith("ADX")]
    if not adx_cols:
        raise ValueError("pandas_ta.adx вернул неожиданные колонки")
    return df[adx_cols[0]]


def ind_chop(high: pd.Series, low: pd.Series, close: pd.Series, length: int = 14) -> pd.Series:
    return pta.chop(high, low, close, length=length)


def ind_bbwidth_ratio(close: pd.Series, length: int = 20, std: float = 2.0) -> pd.Series:
    """
    Возвращает ratio (upper-lower)/mid.
    В Jesse: bb_width*100 < 7.
    pandas_ta.bbands обычно отдаёт BBB_* как bandwidth в процентах => делим на 100.
    """
    bb = pta.bbands(close, length=length, std=std)

    bbb_cols = [c for c in bb.columns if str(c).startswith("BBB")]
    if bbb_cols:
        return bb[bbb_cols[0]] / 100.0  # percent -> ratio

    bbu_cols = [c for c in bb.columns if str(c).startswith("BBU")]
    bbl_cols = [c for c in bb.columns if str(c).startswith("BBL")]
    bbm_cols = [c for c in bb.columns if str(c).startswith("BBM")]
    if bbu_cols and bbl_cols and bbm_cols:
        return (bb[bbu_cols[0]] - bb[bbl_cols[0]]) / bb[bbm_cols[0]]

    raise ValueError("pandas_ta.bbands вернул неожиданные колонки")


# ============================================================
# Cooldown after EXIT (как в Jesse: обновление после закрытия позиции)
# ============================================================
def exits_from_trades(pf: vbt.Portfolio, index: pd.DatetimeIndex) -> pd.Series:
    """
    Булев ряд exits по барам (True на баре закрытия позиции), используя pf.trades.records_readable.
    Поддерживает как числовые exit-index, так и datetime exit-time (включая tz-aware).
    """
    exits = pd.Series(False, index=index)

    trr = pf.trades.records_readable
    if trr is None or len(trr) == 0:
        return exits

    exit_col = None
    for c in ["Exit Index", "exit_idx", "exit_index", "Exit Timestamp", "exit_time", "exit_dt", "exit_ts"]:
        if c in trr.columns:
            exit_col = c
            break
    if exit_col is None:
        return exits

    s = trr[exit_col]

    if pd.api.types.is_numeric_dtype(s):
        exit_idx = s.to_numpy(dtype=np.int64, copy=False)
        exit_idx = exit_idx[(exit_idx >= 0) & (exit_idx < len(index))]
        exits.iloc[exit_idx] = True
        return exits

    exit_times = pd.to_datetime(s, utc=True, errors="coerce")
    if index.tz is None:
        exit_times = exit_times.dt.tz_convert(None)
    else:
        exit_times = exit_times.dt.tz_convert(index.tz)

    pos = index.get_indexer(exit_times, method="pad")
    pos = pos[pos != -1]
    exits.iloc[pos] = True
    return exits


def cooldown_after_exit(
    long_entries: pd.Series,
    short_entries: pd.Series,
    exits: pd.Series,
    cooldown_bars: int = 10,
):
    block = pd.Series(False, index=long_entries.index)
    exit_idx = np.flatnonzero(exits.values.astype(bool))
    for i in exit_idx:
        j0 = i + 1
        j1 = min(len(block), i + 1 + cooldown_bars)
        block.iloc[j0:j1] = True
    return (long_entries & ~block), (short_entries & ~block)


# ============================================================
# Backtest
# ============================================================
def backtest_kama_trend_following(
    df_minute: pd.DataFrame,
    base_tf: str = "15T",
    long_tf: str = "4H",
    # KAMA params (Jesse ta.kama default length=10, fast=2, slow=30)
    kama_length: int = 10,
    kama_fast: int = 2,
    kama_slow: int = 30,
    # other indicators
    atr_length: int = 14,
    adx_length: int = 14,
    chop_length: int = 14,
    bb_length: int = 20,
    bb_std: float = 2.0,
    # thresholds
    adx_thr: float = 50.0,
    chop_thr: float = 50.0,
    bb_width_thr_pct: float = 7.0,  # Jesse: bb_width*100 < 7
    # exits & sizing
    atr_mult: float = 2.5,
    cooldown_bars: int = 10,
    init_cash: float = 10_000.0,
    fee_rate: float = 0.0004,
    risk_pct: float = 0.03,
    leverage: float = 3.0,
    upon_opposite_entry: str = "reverse",  # "reverse" или "close"
):
    df = df_minute.copy()

    # index -> datetime
    if not isinstance(df.index, pd.DatetimeIndex):
        if "time" in df.columns:
            df["time"] = pd.to_datetime(df["time"], utc=True, errors="coerce")
            df = df.set_index("time")
        else:
            raise ValueError("Нужен pd.DatetimeIndex или колонка 'time'.")

    df = df.sort_index()

    base = resample_ohlcv(df, base_tf)
    big = resample_ohlcv(df, long_tf)

    c = base["close"]
    h = base["high"]
    l = base["low"]

    # indicators (base)
    kama_base = ind_kama(c, length=kama_length, fast=kama_fast, slow=kama_slow)
    atr_base = ind_atr(h, l, c, length=atr_length)
    adx_base = ind_adx(h, l, c, length=adx_length)
    chop_base = ind_chop(h, l, c, length=chop_length)
    bbw_ratio = ind_bbwidth_ratio(c, length=bb_length, std=bb_std)

    # long tf kama aligned to base
    kama_big = ind_kama(big["close"], length=kama_length, fast=kama_fast, slow=kama_slow)
    kama_big_aligned = kama_big.reindex(base.index, method="ffill")

    # entry conditions (как в Jesse)
    long_entries = (
        (c > kama_base)
        & (adx_base > adx_thr)
        & (c > kama_big_aligned)
        & (chop_base < chop_thr)
        & ((bbw_ratio * 100) < bb_width_thr_pct)
    )
    short_entries = (
        (c < kama_base)
        & (adx_base > adx_thr)
        & (c < kama_big_aligned)
        & (chop_base < chop_thr)
        & ((bbw_ratio * 100) < bb_width_thr_pct)
    )

    # SL/TP distance: ATR*mult -> convert to pct of price for vectorbt sl_stop/tp_stop
    dist = atr_base * atr_mult
    dist_pct = (dist / c).replace([np.inf, -np.inf], np.nan)

    # size: риск от init_cash (упрощённо, как приближение utils.risk_to_qty)
    # qty = (cash * risk%) / dist ; затем * leverage
    qty = (init_cash * risk_pct / dist).replace([np.inf, -np.inf], np.nan)
    qty = (qty * leverage).fillna(0.0)

    # 1) portfolio for exit detection
    pf0 = vbt.Portfolio.from_signals(
        close=c,
        entries=long_entries,
        exits=False,
        short_entries=short_entries,
        short_exits=False,
        size=qty,
        size_type="amount",
        fees=fee_rate,
        sl_stop=dist_pct,
        tp_stop=dist_pct,
        init_cash=init_cash,
        freq=base_tf,
        accumulate=False,
        upon_opposite_entry=upon_opposite_entry,
    )

    exits = exits_from_trades(pf0, base.index)
    long_entries2, short_entries2 = cooldown_after_exit(long_entries, short_entries, exits, cooldown_bars=cooldown_bars)

    # 2) final portfolio
    pf = vbt.Portfolio.from_signals(
        close=c,
        entries=long_entries2,
        exits=False,
        short_entries=short_entries2,
        short_exits=False,
        size=qty,
        size_type="amount",
        fees=fee_rate,
        sl_stop=dist_pct,
        tp_stop=dist_pct,
        init_cash=init_cash,
        freq=base_tf,
        accumulate=False,
        upon_opposite_entry=upon_opposite_entry,
    )

    return pf, base


if __name__ == "__main__":
    # df_minute = ...
    # df_minute.index = pd.to_datetime(df_minute.index, utc=True)
    # pf, base = backtest_kama_trend_following(df_minute, base_tf="15T", long_tf="4H")
    # print(pf.stats())
    # pf.plot().show()
    pass
