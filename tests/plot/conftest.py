import pytest

from src.plot.CandlesPlot import CandlesPlot


@pytest.fixture(scope="session")
def base_cny_candles_plot(futures_m):
    return CandlesPlot(futures_m.frames_work)