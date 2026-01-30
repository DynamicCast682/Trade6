import asyncio

import pytest

from fixtures.real_frames import get_frame
from src.algorithms.FuturesM.FuturesM import FuturesM
from test_consts import cny_file_path_1min


@pytest.fixture(scope="session")
async def futures_m():

    # start = datetime.datetime.strptime("2025-09-01 00:00:00", '%Y-%m-%d %H:%M:%S').replace(
    #     tzinfo=datetime.timezone.utc)
    # end = datetime.datetime.strptime("2025-10-01 00:00:00", '%Y-%m-%d %H:%M:%S').replace(tzinfo=datetime.timezone.utc)
    frames = await asyncio.gather(
        get_frame(cny_file_path_1min),
        # get_frame(cny_file_path_3min),
        # get_frame(cny_file_path_5min),
        # get_frame(cny_file_path_15min),
        # get_frame(cny_file_path_1h),
    )
    return FuturesM(*frames)

@pytest.fixture(scope="session")
def futures_m_rendered(futures_m):
    futures_m.compute_all()  # посчитать всё один раз
    futures_m.build_signals()  # построить сигналы из уже посчитанных индикаторов
    return futures_m

def test_render(futures_m_rendered):
    ...
