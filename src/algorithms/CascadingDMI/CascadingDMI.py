from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Literal, Optional, Tuple, List

import numpy as np
import pandas as pd


Timeframe = Literal["h1", "m45", "m30", "m15", "m10", "m7", "m5", "m3"]


@dataclass
class _TradeState:
    side: int                    # +1 long, -1 short
    entry_tf: Timeframe
    entry_price: float
    entry_time: pd.Timestamp
    remaining: float             # units, entry = 1.0
    step_tf: Timeframe

    # ladder/exit state
    last_valid_between_tf: Optional[Timeframe]
    ladder_frozen_tf: Optional[Timeframe]   # if set -> close remainder on CROSS_DIR_AGAINST at this tf

    # partials
    partial_done: bool           # Variant 2: only one partial per trade
    be_armed: bool
    stop_price: Optional[float]

    # trailing bookkeeping
    highest_high_since_stop_update: float
    lowest_low_since_stop_update: float


class CascadingDMIvbt:
    """
    This version includes:
      Variant 1: ONE trade per H1 regime.
      Variant 2: ONLY ONE partial per trade.

    Plus improvements:
      A) If ladder is frozen and BETWEEN(frozen_tf) becomes False -> close remainder immediately (no waiting DI-cross).
      B) Partial is allowed only if price confirms direction:
           LONG: close > entry_price
           SHORT: close < entry_price
         (no indicator thresholds).

    Backtest uses vectorbt Portfolio.from_orders.
    """

    period: int = 14
    base_tf: Timeframe = "m3"
    higher_tf: Timeframe = "h1"
    confirm_tfs: Tuple[Timeframe, Timeframe] = ("m45", "m30")
    entry_tfs: Tuple[Timeframe, ...] = ("m15", "m10", "m7", "m5", "m3")
    ladder_all: Tuple[Timeframe, ...] = ("m3", "m5", "m7", "m10", "m15", "m30", "m45", "h1")

    # Variant 2: single partial fraction of initial position
    partial_fraction: float = 0.5

    _resample_rule: Dict[Timeframe, str] = {
        "h1": "1H",
        "m45": "45min",
        "m30": "30min",
        "m15": "15min",
        "m10": "10min",
        "m7": "7min",
        "m5": "5min",
        "m3": "3min",
    }

    def __init__(self):
        pass

    # =========================
    # DMI(14) / ADX(14)
    # =========================
    @staticmethod
    def _true_range(high: pd.Series, low: pd.Series, close: pd.Series) -> pd.Series:
        prev_close = close.shift(1)
        return pd.concat(
            [(high - low).abs(), (high - prev_close).abs(), (low - prev_close).abs()],
            axis=1,
        ).max(axis=1)

    @staticmethod
    def _wilder_smooth(x: pd.Series, period: int) -> pd.Series:
        x = x.astype(float)
        out = pd.Series(index=x.index, dtype=float)
        if len(x) < period:
            return out
        out.iloc[period - 1] = x.iloc[:period].sum()
        for i in range(period, len(x)):
            prev = out.iloc[i - 1]
            out.iloc[i] = prev - (prev / period) + x.iloc[i]
        return out

    def _dmi_adx(self, ohlc: pd.DataFrame) -> pd.DataFrame:
        high, low, close = ohlc["high"], ohlc["low"], ohlc["close"]
        up_move = high.diff()
        down_move = -low.diff()

        plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0.0)
        minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0.0)

        plus_dm = pd.Series(plus_dm, index=ohlc.index)
        minus_dm = pd.Series(minus_dm, index=ohlc.index)

        tr = self._true_range(high, low, close)
        tr_s = self._wilder_smooth(tr, self.period)
        plus_s = self._wilder_smooth(plus_dm, self.period)
        minus_s = self._wilder_smooth(minus_dm, self.period)

        denom = tr_s.replace(0.0, np.nan)
        pdi = 100.0 * (plus_s / denom)
        ndi = 100.0 * (minus_s / denom)

        dx = 100.0 * ((pdi - ndi).abs() / (pdi + ndi).replace(0.0, np.nan))
        adx = self._wilder_smooth(dx, self.period) / self.period

        out = pd.DataFrame({"pdi": pdi, "ndi": ndi, "adx": adx})
        out["spd"] = (out["pdi"] - out["ndi"]).abs()
        out["imp"] = out["spd"].diff()
        return out

    # =========================
    # No-threshold helpers (expanding median)
    # =========================
    @staticmethod
    def _above_own_median(x: pd.Series) -> pd.Series:
        return x > x.expanding(min_periods=1).median()

    @staticmethod
    def _dir(pdi: pd.Series, ndi: pd.Series) -> pd.Series:
        return pd.Series(np.where(pdi > ndi, 1, np.where(ndi > pdi, -1, 0)), index=pdi.index)

    # =========================
    # Resampling + alignment
    # =========================
    def resample_ohlc(self, base_ohlc: pd.DataFrame) -> Dict[Timeframe, pd.DataFrame]:
        out: Dict[Timeframe, pd.DataFrame] = {}
        for tf, rule in self._resample_rule.items():
            if tf == self.base_tf:
                out[tf] = base_ohlc.copy()
                continue
            r = base_ohlc.resample(rule, label="right", closed="right").agg(
                {"open": "first", "high": "max", "low": "min", "close": "last"}
            ).dropna()
            out[tf] = r
        return out

    def _compute_features_aligned(self, ohlc_by_tf: Dict[Timeframe, pd.DataFrame]) -> Dict[Timeframe, pd.DataFrame]:
        base_index = ohlc_by_tf[self.base_tf].index
        feat: Dict[Timeframe, pd.DataFrame] = {}

        for tf, ohlc in ohlc_by_tf.items():
            f = self._dmi_adx(ohlc)

            f["dir"] = self._dir(f["pdi"], f["ndi"])
            f["adx_strong"] = self._above_own_median(f["adx"])
            f["spd_strong"] = self._above_own_median(f["spd"])
            f["imp_strong"] = self._above_own_median(f["imp"])

            di_diff = f["pdi"] - f["ndi"]
            f["cross_dir_against_long"] = (di_diff < 0) & (di_diff.shift(1) >= 0)
            f["cross_dir_against_short"] = (di_diff > 0) & (di_diff.shift(1) <= 0)

            f["cross_adx_above_pdi"] = (f["adx"] > f["pdi"]) & (f["adx"].shift(1) <= f["pdi"].shift(1))
            f["cross_adx_above_ndi"] = (f["adx"] > f["ndi"]) & (f["adx"].shift(1) <= f["ndi"].shift(1))

            f["between_long"] = (f["pdi"] > f["ndi"]) & (f["adx"] > f["ndi"]) & (f["adx"] < f["pdi"])
            f["between_short"] = (f["ndi"] > f["pdi"]) & (f["adx"] > f["pdi"]) & (f["adx"] < f["ndi"])

            feat[tf] = f.reindex(base_index, method="ffill")
        return feat

    # =========================
    # Entry logic
    # =========================
    def _regime_dir_h1(self, feat_h1: pd.DataFrame) -> pd.Series:
        ok = feat_h1["adx_strong"].fillna(False) & feat_h1["spd_strong"].fillna(False) & (feat_h1["dir"] != 0)
        return feat_h1["dir"].where(ok, 0)

    def _confirm_ok(self, feat: Dict[Timeframe, pd.DataFrame], dir_h1: pd.Series) -> pd.Series:
        oks = []
        for tf in self.confirm_tfs:
            f = feat[tf]
            agree = (f["dir"] == dir_h1) & (dir_h1 != 0)
            ok = agree & (f["adx_strong"].fillna(False) | f["spd_strong"].fillna(False))
            oks.append(ok)
        return oks[0] | oks[1]

    def _entry_cond_on_tf(self, f_tf: pd.DataFrame, dir_h1: pd.Series) -> pd.Series:
        return (
            (f_tf["dir"] == dir_h1)
            & (dir_h1 != 0)
            & f_tf["adx_strong"].fillna(False)
            & f_tf["spd_strong"].fillna(False)
            & f_tf["imp_strong"].fillna(False)
        )

    def _not_ready_on_tf(self, f_tf: pd.DataFrame) -> pd.Series:
        return (~f_tf["adx_strong"].fillna(False)) | (~f_tf["imp_strong"].fillna(False))

    def _ladder_next(self, tf: Timeframe) -> Optional[Timeframe]:
        ladder = list(self.ladder_all)
        i = ladder.index(tf)
        return ladder[i + 1] if i + 1 < len(ladder) else None

    def _lower_or_equal_tfs(self, tf: Timeframe) -> List[Timeframe]:
        ladder = list(self.ladder_all)
        i = ladder.index(tf)
        return ladder[: i + 1]

    def _compute_regime_id_series(self, dir_h1: pd.Series) -> pd.Series:
        s = dir_h1.fillna(0).astype(int)
        change = s.ne(s.shift(1).fillna(0))
        return change.cumsum().astype(int)

    # =========================
    # Orders generation (Variant 1 + 2 + A + B)
    # =========================
    def generate_orders(self, base_ohlc: pd.DataFrame) -> Dict[str, pd.Series]:
        if not {"open", "high", "low", "close"}.issubset(base_ohlc.columns):
            raise ValueError("base_ohlc must contain columns: open, high, low, close")

        ohlc_by_tf = self.resample_ohlc(base_ohlc)
        feat = self._compute_features_aligned(ohlc_by_tf)

        idx = base_ohlc.index
        close = base_ohlc["close"]
        high = base_ohlc["high"]
        low = base_ohlc["low"]

        dir_h1 = self._regime_dir_h1(feat[self.higher_tf]).reindex(idx).fillna(0).astype(int)
        confirm_ok = self._confirm_ok(feat, dir_h1).reindex(idx).fillna(False)
        regime_id = self._compute_regime_id_series(dir_h1)

        entry_cond = {tf: self._entry_cond_on_tf(feat[tf], dir_h1).reindex(idx).fillna(False) for tf in self.entry_tfs}
        not_ready = {tf: self._not_ready_on_tf(feat[tf]).reindex(idx).fillna(False) for tf in self.entry_tfs}

        traded_regime: Optional[int] = None

        size = pd.Series(0.0, index=idx)
        price = pd.Series(np.nan, index=idx)

        state: Optional[_TradeState] = None

        def place_order(i: int, qty: float, px: Optional[float] = None) -> None:
            size.iat[i] += float(qty)
            if px is not None:
                price.iat[i] = float(px)

        for i, t in enumerate(idx):
            cur_dir = int(dir_h1.iat[i])
            cur_regime = int(regime_id.iat[i])

            # ---------------- ENTRY ----------------
            if state is None:
                if cur_dir != 0 and bool(confirm_ok.iat[i]) and (traded_regime != cur_regime):
                    chosen_tf: Optional[Timeframe] = None
                    for tf in self.entry_tfs:
                        if bool(entry_cond[tf].iat[i]):
                            chosen_tf = tf
                            break
                        if bool(not_ready[tf].iat[i]):
                            continue
                        break

                    if chosen_tf is not None:
                        side = 1 if cur_dir > 0 else -1
                        entry_px = float(close.iat[i])

                        # entry = 1.0 (use size_type="percent" in backtest for 100%)
                        place_order(i, qty=side * 1.0, px=entry_px)

                        traded_regime = cur_regime  # Variant 1: one trade per regime

                        state = _TradeState(
                            side=side,
                            entry_tf=chosen_tf,
                            entry_price=entry_px,
                            entry_time=t,
                            remaining=1.0,
                            step_tf=chosen_tf,
                            last_valid_between_tf=chosen_tf,
                            ladder_frozen_tf=None,
                            partial_done=False,
                            be_armed=False,
                            stop_price=None,
                            highest_high_since_stop_update=float(high.iat[i]),
                            lowest_low_since_stop_update=float(low.iat[i]),
                        )

                        # if not BETWEEN at entry, find first higher BETWEEN
                        f_entry = feat[chosen_tf]
                        between_now = bool((f_entry["between_long"] if side > 0 else f_entry["between_short"]).fillna(False).iat[i])
                        if not between_now:
                            state.last_valid_between_tf = None
                            tf_scan = chosen_tf
                            while True:
                                tf_scan = self._ladder_next(tf_scan)
                                if tf_scan is None:
                                    break
                                f_scan = feat[tf_scan]
                                ok = bool((f_scan["between_long"] if side > 0 else f_scan["between_short"]).fillna(False).iat[i])
                                if ok:
                                    state.step_tf = tf_scan
                                    state.last_valid_between_tf = tf_scan
                                    break
                continue

            # ---------------- IN POSITION ----------------
            assert state is not None

            # Conservative regime invalidation
            if cur_dir == 0:
                place_order(i, qty=-state.side * state.remaining, px=float(close.iat[i]))
                state = None
                continue
            if np.sign(cur_dir) != np.sign(state.side):
                place_order(i, qty=-state.side * state.remaining, px=float(close.iat[i]))
                state = None
                continue

            # 1) Stop execution (BE / trailing)
            if state.stop_price is not None and state.remaining > 0:
                if state.side > 0:
                    if float(low.iat[i]) <= float(state.stop_price):
                        place_order(i, qty=-state.remaining, px=float(state.stop_price))
                        state = None
                        continue
                else:
                    if float(high.iat[i]) >= float(state.stop_price):
                        place_order(i, qty=+state.remaining, px=float(state.stop_price))
                        state = None
                        continue

            # 2) Trailing stop update (only on new extreme) using TFs <= entry_tf
            lower_tfs = self._lower_or_equal_tfs(state.entry_tf)
            t_rev: Optional[pd.Timestamp] = None
            if i > 0:
                for tf in lower_tfs:
                    f = feat[tf]
                    cross_series = (f["cross_dir_against_long"] if state.side > 0 else f["cross_dir_against_short"]).fillna(False)
                    sub = cross_series.iloc[: i + 1]
                    if sub.any():
                        last_pos = sub[sub].index[-1]
                        if (t_rev is None) or (last_pos > t_rev):
                            t_rev = last_pos

            if t_rev is not None and state.remaining > 0:
                if state.side > 0:
                    if float(high.iat[i]) > float(state.highest_high_since_stop_update):
                        seg = base_ohlc.loc[t_rev:t]
                        if not seg.empty:
                            anchor = float(seg["low"].min())
                            state.stop_price = anchor if state.stop_price is None else max(float(state.stop_price), anchor)
                            state.highest_high_since_stop_update = float(high.iat[i])
                else:
                    if float(low.iat[i]) < float(state.lowest_low_since_stop_update):
                        seg = base_ohlc.loc[t_rev:t]
                        if not seg.empty:
                            anchor = float(seg["high"].max())
                            state.stop_price = anchor if state.stop_price is None else min(float(state.stop_price), anchor)
                            state.lowest_low_since_stop_update = float(low.iat[i])

            # 3) Frozen ladder management (Idea A included)
            if state.ladder_frozen_tf is not None and state.remaining > 0:
                fz = feat[state.ladder_frozen_tf]

                # Idea A: if BETWEEN on frozen TF becomes False -> close remainder immediately
                frozen_between = bool((fz["between_long"] if state.side > 0 else fz["between_short"]).fillna(False).iat[i])
                if not frozen_between:
                    place_order(i, qty=-state.side * state.remaining, px=float(close.iat[i]))
                    state = None
                    continue

                # Otherwise: close on DI-cross against at frozen TF
                cross = bool((fz["cross_dir_against_long"] if state.side > 0 else fz["cross_dir_against_short"]).fillna(False).iat[i])
                if cross:
                    place_order(i, qty=-state.side * state.remaining, px=float(close.iat[i]))
                    state = None
                    continue

            # 4) Ladder active: BETWEEN + phase cross
            if state.ladder_frozen_tf is None and state.remaining > 0:
                f_step = feat[state.step_tf]
                between = bool((f_step["between_long"] if state.side > 0 else f_step["between_short"]).fillna(False).iat[i])

                if between:
                    state.last_valid_between_tf = state.step_tf
                    cross_phase = bool((f_step["cross_adx_above_pdi"] if state.side > 0 else f_step["cross_adx_above_ndi"]).fillna(False).iat[i])

                    # Idea B: allow partial only if price confirms direction
                    price_ok = (float(close.iat[i]) > state.entry_price) if state.side > 0 else (float(close.iat[i]) < state.entry_price)

                    if cross_phase and price_ok and (not state.partial_done) and state.remaining > 0:
                        part = min(self.partial_fraction, state.remaining)
                        if part > 0:
                            place_order(i, qty=-state.side * part, px=float(close.iat[i]))
                            state.remaining -= part
                            state.partial_done = True

                            # Arm BE on remainder at entry price
                            if not state.be_armed:
                                state.be_armed = True
                                if state.stop_price is None:
                                    state.stop_price = state.entry_price
                                else:
                                    if state.side > 0:
                                        state.stop_price = max(float(state.stop_price), state.entry_price)
                                    else:
                                        state.stop_price = min(float(state.stop_price), state.entry_price)

                    # attempt step upward
                    nxt = self._ladder_next(state.step_tf)
                    if nxt is not None:
                        f_nxt = feat[nxt]
                        nxt_between = bool((f_nxt["between_long"] if state.side > 0 else f_nxt["between_short"]).fillna(False).iat[i])
                        if nxt_between:
                            state.step_tf = nxt
                            state.last_valid_between_tf = nxt
                        else:
                            if state.last_valid_between_tf is not None:
                                state.ladder_frozen_tf = state.last_valid_between_tf
                            else:
                                place_order(i, qty=-state.side * state.remaining, px=float(close.iat[i]))
                                state = None
                                continue

                    if state.remaining <= 0:
                        state = None
                        continue

                else:
                    # BETWEEN lost -> freeze
                    if state.last_valid_between_tf is not None:
                        state.ladder_frozen_tf = state.last_valid_between_tf
                    else:
                        place_order(i, qty=-state.side * state.remaining, px=float(close.iat[i]))
                        state = None
                        continue

        return {
            "size": size,
            "price": price,
            "dir_h1": dir_h1,
            "regime_id": regime_id,
        }

    # =========================
    # vectorbt backtest
    # =========================
    def backtest_vectorbt(
        self,
        base_ohlc: pd.DataFrame,
        fees: float = 0.0,
        slippage: float = 0.0,
        init_cash: float = 10000.0,
        freq: Optional[str] = None,
        size_type: str = "percent",
    ):
        try:
            import vectorbt as vbt
        except ImportError as e:
            raise ImportError("vectorbt is not installed. Install with: pip install vectorbt") from e

        orders = self.generate_orders(base_ohlc)
        close = base_ohlc["close"]

        pf = vbt.Portfolio.from_orders(
            close=close,
            size=orders["size"],
            price=orders["price"],
            size_type=size_type,
            direction="both",
            fees=fees,
            slippage=slippage,
            init_cash=init_cash,
            freq=freq,
        )
        return pf
