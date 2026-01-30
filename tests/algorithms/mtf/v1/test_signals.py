from datetime import timedelta

import numpy as np

from algorithms.mtf.timecodes import h1_target1
from plot.plot_utils import cut_dataframe
from src.logger import log


def test_signals(mtf_rendered):
    log.info(mtf_rendered.signals.columns)
    ar = np.any(mtf_rendered.signals, axis=0).to_numpy()
    assert np.sum(ar) > (len(ar) / 2)
    # log.info(mtf_rendered.signals)

def test_near_entry(mtf_rendered):
    start = h1_target1 - timedelta(hours=3)
    end = h1_target1 + timedelta(hours=3)


    entry_count = cut_dataframe(mtf_rendered.signals['entry_long'], start, end)
    log.info(entry_count.sum())
    assert entry_count.sum() != 0

def test_entry(mtf_rendered):
    assert len(mtf_rendered.df_m1) == len(mtf_rendered.signals)
