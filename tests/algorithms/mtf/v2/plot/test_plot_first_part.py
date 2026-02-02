import sys

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import pytest
from plotly.subplots import make_subplots

from src.logger import log


def _clip_df(df: pd.DataFrame, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    m = (df.index >= start) & (df.index <= end)
    return df.loc[m]


def _clip_series(s: pd.Series, start: pd.Timestamp, end: pd.Timestamp) -> pd.Series:
    m = (s.index >= start) & (s.index <= end)
    return s.loc[m]


@pytest.mark.skipif(not sys.platform.startswith("win"), reason="")
@pytest.mark.parametrize("ttt_name", ["mtfv2_ttt1", "mtfv2_ttt4", "svh2026_last_day"])
def test_plot_first_part(request, fp, plot_path, ttt_name):
    """
    Визуализация:
      - свечи M1 из fp.dm_f1
      - входы LONG по fp.first_part_long_cond (bool на M1 шкале) зелёными треугольниками
      - строгая обрезка по start/end
    """
    # start, end = svh2026_last_day.day_start_end()
    # start, end = mtfv2_ttt1.day_start_end()
    ttt = request.getfixturevalue(ttt_name)
    start, end = ttt.day_start_end()
    start = pd.Timestamp(start)
    end = pd.Timestamp(end)

    # --- candles (M1) ---
    dm = fp.algo.df_m1

    # Предположения по структуре:
    # 1) индекс - datetime (M1)
    # 2) колонки: open/high/low/close (в любом регистре)
    cols = {c.lower(): c for c in dm.columns}
    o = cols.get("open", cols.get("o"))
    h = cols.get("high", cols.get("h"))
    l = cols.get("low", cols.get("l"))
    c = cols.get("close", cols.get("c"))
    if not all([o, h, l, c]):
        raise AssertionError(f"Не найдены OHLC колонки в dm_f1: {list(dm.columns)}")

    # строгая обрезка по start/end (включительно)
    dm_cut = dm.loc[(dm.index >= start) & (dm.index <= end), [o, h, l, c]].copy()
    if dm_cut.empty:
        raise AssertionError("После обрезки по start/end dm_f1 пустой")

    # --- long condition (bool on M1) ---
    cond = fp.long_cond
    if isinstance(cond, pd.Series):
        cond_s = cond
    else:
        # если это массив/список/np.ndarray
        cond_s = pd.Series(cond, index=dm.index)

    # выравнивание по M1 шкале и строгая обрезка
    cond_cut = cond_s.reindex(dm_cut.index).fillna(False).astype(bool)

    # точки входов: время + цена (по close, можно заменить на open)
    entry_idx = dm_cut.index[cond_cut.values]
    entry_y = dm_cut.loc[entry_idx, c]

    # --- plotly figure ---
    fig = go.Figure()

    fig.add_trace(
        go.Candlestick(
            x=dm_cut.index,
            open=dm_cut[o],
            high=dm_cut[h],
            low=dm_cut[l],
            close=dm_cut[c],
            name="M1",
        )
    )

    if len(entry_idx) > 0:
        fig.add_trace(
            go.Scatter(
                x=entry_idx,
                y=entry_y,
                mode="markers",
                name="LONG entries",
                marker=dict(symbol="triangle-up", size=10, color="green"),
            )
        )
    labels = fp.sign_string

    if isinstance(labels, pd.Series):
        labels_s = labels
    else:
        labels_s = pd.Series(labels, index=dm.index)
    labels_cut = labels_s.loc[start:end]
    entry_labels = labels_cut.reindex(entry_idx)
    log.info(f'{entry_labels}')

    assert len(entry_idx) == len(entry_labels)
    fig.add_trace(
        go.Scatter(
            x=entry_idx,
            y=entry_y,
            mode="markers",
            marker=dict(symbol="triangle-up", size=10, color="green"),
            customdata=entry_labels,
            hovertemplate=(
                "%{customdata}<br>"
                "Time: %{x}<br>"
                "Close: %{y}"
                "<extra></extra>"
            ),
            name="LONG entries",
        )
    )
    # di = {
    #     "plus": fp.m1_ind["h1"]["+DI"],  # pd.Series или array-like на M1 шкале
    #     "minus": fp.m1_ind["h1"]["-DI"],
    #     "adx": fp.m1_ind["h1"]["ADX"],
    # }
    # di_cut = {}
    # for k, v in di.items():
    #     if isinstance(v, pd.Series):
    #         s = v
    #     else:
    #         s = pd.Series(v, index=dm.index)
    #
    #     di_cut[k] = (
    #         s.reindex(dm_cut.index)
    #         .astype(float)
    #     )
    # fig.add_trace(
    #     go.Scatter(
    #         x=dm_cut.index,
    #         y=di_cut["plus"],
    #         mode="lines",
    #         name="+DI",
    #         line=dict(width=1, color="green"),
    #     )
    # )
    #
    # fig.add_trace(
    #     go.Scatter(
    #         x=dm_cut.index,
    #         y=di_cut["minus"],
    #         mode="lines",
    #         name="-DI",
    #         line=dict(width=1, color="red"),
    #     )
    # )
    #
    # fig.add_trace(
    #     go.Scatter(
    #         x=dm_cut.index,
    #         y=di_cut["adx"],
    #         mode="lines",
    #         name="ADX",
    #         line=dict(width=1, color="blue"),
    #     )
    # )

    fig.update_layout(
        title="First part: M1 candles + LONG entries",
        xaxis_title="Time",
        yaxis_title="Price",
        xaxis_rangeslider_visible=False,
        template="plotly_white",
        margin=dict(l=40, r=20, t=60, b=40),
    )

    # строгие границы отображения (без выхода за start/end)
    fig.update_xaxes(range=[start, end])

    fig.show(renderer="browser")
    fig.write_html(str(plot_path), include_plotlyjs="cdn")
    assert plot_path.exists()