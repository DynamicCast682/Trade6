import datetime

from numpy import isclose

from plot.plot_utils import to_utc
from src.logger import log

min_target = to_utc("2025-10-16 11:52")
tp1_target = to_utc("2025-10-16 12:47")
day_start = min_target.to_pydatetime().replace(hour=0, minute=0)

day_end = day_start + datetime.timedelta(days=1)


def test_stop_lose(futures_m_rendered):
    tp1_target_close = futures_m_rendered.df_m1.loc[tp1_target]['close']
    assert isclose(tp1_target_close, 11.331)

def test_plot(futures_m_plot):
    futures_m_plot.plot()