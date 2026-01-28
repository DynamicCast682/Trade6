import datetime

from plot.plot_utils import to_utc, to_start_end

min_target1 = to_utc("2025-11-20 11:24")

day_start, day_end = to_start_end(min_target1)

def test_plot(futures_m_plot):
    futures_m_plot.plot(day_start, day_end)