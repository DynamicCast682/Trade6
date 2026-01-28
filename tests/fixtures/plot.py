import pytest

from tests.plot.futures_m.FuturesMPlot import FuturesMPlot


@pytest.fixture(scope="session")
def futures_m_plot(futures_m_rendered):
    return FuturesMPlot(futures_m_rendered)