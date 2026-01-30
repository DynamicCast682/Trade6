from datetime import timedelta

import numpy as np

from src.logger import log


def test_signals_columns(mtfv2_rendered):
    log.info(mtfv2_rendered.signals.columns)

def test_entry_ttt1(mtfv2_rendered, mtfv2_ttt1):
    near_entry_long = mtfv2_ttt1.near(mtfv2_rendered.signals['entry_long'], timedelta(hours=3))
    assert np.any(near_entry_long)
    log.info(near_entry_long.index[near_entry_long])
    assert mtfv2_ttt1.target in near_entry_long.index[near_entry_long]


def test_entry_ttt4(mtfv2_rendered, mtfv2_ttt4):
    near_entry_long = mtfv2_ttt4.near(mtfv2_rendered.signals['entry_long'], timedelta(hours=1))
    assert np.any(near_entry_long)
    # log.info(near_entry_long.index[near_entry_long])

    assert mtfv2_ttt4.target in near_entry_long.index[near_entry_long]