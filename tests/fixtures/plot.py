import uuid

import pytest

from test_consts import cny_data, plot_data
from tests.plot.futures_m.FuturesMPlot import FuturesMPlot


@pytest.fixture(scope="session")
def futures_m_plot(futures_m_rendered):
    return FuturesMPlot(futures_m_rendered)

@pytest.fixture(scope="function")
def plot_path(futures_m_rendered):
    return plot_data / f'{uuid.uuid4().hex}.html'