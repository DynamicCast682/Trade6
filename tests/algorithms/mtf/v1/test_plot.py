import datetime
import sys
from datetime import timedelta

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import pytest
from plotly.subplots import make_subplots


def _clip_series(s: pd.Series, start: pd.Timestamp, end: pd.Timestamp) -> pd.Series:
    m = (s.index >= start) & (s.index <= end)
    return s.loc[m]


def _clip_df(df: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    m = (df.index >= start) & (df.index <= end)
    return df.loc[m]

def _normalize_ts(ts, tz=None) -> pd.Timestamp:
    t = pd.Timestamp(ts)
    if tz is not None:
        if t.tzinfo is None:
            t = t.tz_localize(tz)
        else:
            t = t.tz_convert(tz)
    return t

@pytest.mark.skipif(not sys.platform.startswith("win"), reason="")
@pytest.mark.parametrize("tf", ["h1"])
def test_plot_dmi(mtf_rendered, last_day, tf):
    """
    Рисует только DMI-график (+DI, -DI, ADX) для выбранного TF в пределах [start, end].

    - tf выбирается через parametrize
    - start/end берутся из last_day.day_start_end()
    - все используемые Series копируются (чтобы можно было подменять источник на другие DMI/индикаторы)
    """

    start, end = last_day.day_start_end()
    start = start - timedelta(days=1)

    # приводим start/end к tz индекса, если надо
    idx_tz = mtf_rendered.df_m1.index.tz if hasattr(mtf_rendered, "df_m1") else None
    start = _normalize_ts(start, tz=idx_tz)
    end = _normalize_ts(end, tz=idx_tz)

    assert start <= end

    # --- source selection (native TF is preferred) ---
    if not hasattr(mtf_rendered, "native") or tf not in mtf_rendered.native:
        raise KeyError(f"mtf_rendered.native has no timeframe '{tf}'")

    src = mtf_rendered.native[tf]
    for k in ("ADX", "+DI", "-DI"):
        if k not in src:
            raise KeyError(f"mtf_rendered.native['{tf}'] missing key '{k}'")

    # --- COPY used series (важно для будущих подстановок) ---
    adx_src = src["ADX"].copy()
    pdi_src = src["+DI"].copy()
    mdi_src = src["-DI"].copy()

    # --- strict clip to [start, end] ---
    adx = _clip_series(adx_src, start, end).copy()
    pdi = _clip_series(pdi_src, start, end).copy()
    mdi = _clip_series(mdi_src, start, end).copy()

    assert len(adx) > 0, f"Нет данных ADX для {tf} в пределах окна [{start}, {end}]"
    assert adx.index.min() >= start and adx.index.max() <= end

    # --- plot ---
    fig = go.Figure()

    fig.add_trace(
        go.Scatter(
            x=adx.index,
            y=adx.values,
            mode="lines+markers",
            name="ADX",
            line=dict(color="gray", width=2),
        )
    )

    fig.add_trace(
        go.Scatter(
            x=pdi.index,
            y=pdi.values,
            mode="lines+markers",
            name="+DI",
            line=dict(color="green", width=1.5),
        )
    )

    fig.add_trace(
        go.Scatter(
            x=mdi.index,
            y=mdi.values,
            mode="lines+markers",
            name="-DI",
            line=dict(color="red", width=1.5),
        )
    )

    fig.update_layout(
        title=f"DMI ({tf.upper()}) | {start} → {end}",
        xaxis_title="time",
        yaxis_title="value",
        margin=dict(l=40, r=20, t=60, b=40),
        xaxis_rangeslider_visible=False,
    )

    fig.show(renderer="browser")

@pytest.mark.skipif(not sys.platform.startswith("win"), reason="")
@pytest.mark.parametrize("price_tf", ["h1"])
def test_plot(mtf_rendered, mtf_ttt1, last_day, tmp_path, price_tf):
    """
    price_tf: какой таймфрейм котировок показывать (m1/m5/m15/h1/...).
    Сигналы входа показываются всегда (по шкале M1) и проецируются на выбранный price_tf.
    """
    start, end = last_day.day_start_end()
    start = start - datetime.timedelta(days=1)
    start = pd.Timestamp(start)
    end = pd.Timestamp(end)

    # ---------- choose price dataframe ----------
    if price_tf == "m1":
        df_price = mtf_rendered.df_m1
    else:
        # ожидаем, что в mtf_rendered.frames уже есть нужный TF
        # (m5, m15, h1, etc)
        if not hasattr(mtf_rendered, "frames") or price_tf not in mtf_rendered.frames:
            raise KeyError(f"mtf_rendered.frames has no timeframe '{price_tf}'")
        df_price = mtf_rendered.frames[price_tf]

    # ---------- signals are on m1 index ----------
    sig_m1 = mtf_rendered.signals
    df_m1 = mtf_rendered.df_m1

    # ---------- HARD clip by time window ----------
    df_price = _clip_df(df_price, start, end)
    df_m1 = _clip_df(df_m1, start, end)
    sig_m1 = _clip_df(sig_m1, start, end)

    assert len(df_price) > 0, f"После обрезки данных {price_tf} не осталось"
    assert len(df_m1) > 0, "После обрезки M1 данных не осталось"

    # ---------- limit bars (visual only) ----------
    max_bars = 2500
    if len(df_price) > max_bars:
        df_price = df_price.iloc[-max_bars:]
        start2, end2 = df_price.index.min(), df_price.index.max()

        # M1 и сигналы тоже ужимаем до окна price_tf
        df_m1 = _clip_df(df_m1, start2, end2)
        sig_m1 = _clip_df(sig_m1, start2, end2)
    else:
        start2, end2 = start, end

    # ---------- project M1 entry signals to price_tf bars ----------
    entry_long_m1 = sig_m1.get("entry_long", pd.Series(False, index=sig_m1.index)).fillna(False).astype(bool)
    entry_short_m1 = sig_m1.get("entry_short", pd.Series(False, index=sig_m1.index)).fillna(False).astype(bool)

    # моменты входов (M1 timestamps)
    long_times = entry_long_m1[entry_long_m1].index
    short_times = entry_short_m1[entry_short_m1].index

    # сопоставляем времена входа ближайшему бару price_tf "влево" (последний <= time)
    # это важно: сигнал возникает на закрытии какого-то TF; на price_tf нужен бар, который уже сформирован
    price_idx = df_price.index
    long_pos = price_idx.get_indexer(long_times, method="pad")
    short_pos = price_idx.get_indexer(short_times, method="pad")

    # отфильтруем те, что не смэппились (=-1)
    long_pos = long_pos[long_pos != -1]
    short_pos = short_pos[short_pos != -1]

    long_x = price_idx[np.unique(long_pos)]
    short_x = price_idx[np.unique(short_pos)]

    # ---------- panels: 1 price row + one DMI/ADX row per TF ----------
    tfs = ["m5", "m7", "m15", "m30", "m45", "h1", "h2", "h4"]
    rows = 1 + len(tfs)

    fig = make_subplots(
        rows=rows,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.02,
        row_heights=[0.45] + [0.55 / len(tfs)] * len(tfs),
        subplot_titles=[f"{price_tf.upper()} Price"] + [f"{tf.upper()} ADX / +DI / -DI" for tf in tfs],
    )

    # ---------- PRICE (chosen TF) ----------
    fig.add_trace(
        go.Candlestick(
            x=df_price.index,
            open=df_price["open"],
            high=df_price["high"],
            low=df_price["low"],
            close=df_price["close"],
            name=price_tf.upper(),
        ),
        row=1,
        col=1,
    )

    # entry markers on chosen price TF
    if len(long_x) > 0:
        fig.add_trace(
            go.Scatter(
                x=long_x,
                y=df_price.loc[long_x, "close"],
                mode="markers",
                name="ENTRY LONG",
                marker=dict(symbol="triangle-up", size=10),
            ),
            row=1,
            col=1,
        )

    if len(short_x) > 0:
        fig.add_trace(
            go.Scatter(
                x=short_x,
                y=df_price.loc[short_x, "close"],
                mode="markers",
                name="ENTRY SHORT",
                marker=dict(symbol="triangle-down", size=10),
            ),
            row=1,
            col=1,
        )

    # ---------- DMI / ADX panels (native TF series, clipped to same window) ----------
    for r, tf in enumerate(tfs, start=2):
        d = mtf_rendered.native.get(tf)
        if d is None:
            continue
        if not all(k in d for k in ("ADX", "+DI", "-DI")):
            continue

        adx = _clip_series(d["ADX"], start2, end2)
        pdi = _clip_series(d["+DI"], start2, end2)
        mdi = _clip_series(d["-DI"], start2, end2)
        if len(adx) == 0:
            continue

        fig.add_trace(go.Scatter(x=adx.index, y=adx, mode="lines", name=f"ADX {tf.upper()}"), row=r, col=1)
        fig.add_trace(go.Scatter(x=pdi.index, y=pdi, mode="lines", name=f"+DI {tf.upper()}"), row=r, col=1)
        fig.add_trace(go.Scatter(x=mdi.index, y=mdi, mode="lines", name=f"-DI {tf.upper()}"), row=r, col=1)

    fig.update_layout(
        height=300 + 160 * len(tfs),
        xaxis_rangeslider_visible=False,
        margin=dict(l=40, r=20, t=80, b=40),
        title=f"MTF Debug Plot (price_tf={price_tf})",
    )

    fig.show(renderer="browser")
