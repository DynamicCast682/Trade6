import datetime

import numpy as np

from plot.plot_utils import cut_dataframe
from test_consts import m3_target

from src.logger import log

def test_tp_sl_1016(futures_m_rendered):
    day_start = m3_target.to_pydatetime().replace(hour=0, minute=0)
    day_end = day_start + datetime.timedelta(days=1)

    signals = cut_dataframe(futures_m_rendered.signals, day_start, day_end)
    w_long = np.where(signals['entry_long'])[0]
    long_times = signals.index[w_long]
    assert len(w_long) == 5
    tp = signals['tp_long_1']

    w_tp = np.where(tp & (signals.index > m3_target))
    w_tp_indexes = signals.index[w_tp]
    # assert np.any(tp_after_m3_target)
    log.info(w_tp_indexes)

