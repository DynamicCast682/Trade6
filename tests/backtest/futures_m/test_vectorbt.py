import pytest


import pandas as pd
import numpy as np
import vectorbt as vbt

from src.logger import log


@pytest.mark.parametrize("trade_side", ["long"])
def test_backtest(futures_m_rendered, size_s, build_orders, trade_side):
    futures_m_rendered.trade_side = trade_side

    orders = build_orders
    log.info("Orders head:\n%s", orders.head())
    assert orders is not None
    assert not orders.empty, "Ордеров нет — возможно, нет сигналов за период"


    cum_pos = size_s.cumsum()
    log.info("Final position: %s", cum_pos.iloc[-1])

    # при желании можно принудительно закрыть позу в конце:
    # if abs(cum_pos.iloc[-1]) > 1e-8:
    #     size_s.iloc[-1] -= cum_pos.iloc[-1]

    pf = vbt.Portfolio.from_orders(
        close=futures_m_rendered.price,
        size=size_s,
        price=futures_m_rendered.price,   # <-- ключевая правка
        size_type="amount",
        direction="both",
        init_cash=100_000,
        freq="1min",
        fees=0.0,
    )

    stats = pf.stats()
    log.info("Backtest stats (%s):\n%s", trade_side, stats)

    assert not stats.isna().all(), "Статистика полностью NaN"
    assert np.isfinite(pf.total_return()).all(), "total_return не должен быть NaN/inf"
