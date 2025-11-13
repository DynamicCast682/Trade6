import asyncio
import os

import pandas as pd
import pytest

from src.algorithms.FuturesM.FuturesM import FuturesM
from tests.conftest import cny_data

cny_file_path_1min = cny_data / 'cny12.25.1min.csv'
cny_file_path_3min = cny_data / 'cny12.25.3min.csv'
cny_file_path_5min = cny_data / 'cny12.25.5min.csv'
cny_file_path_15min = cny_data / 'cny12.25.15min.csv'
cny_file_path_1h = cny_data / 'cny12.25.1h.csv'

h1_target = pd.to_datetime("2025-10-16 12:00", utc=True)
m15_target = pd.to_datetime("2025-10-16 12:15", utc=True)
m3_target = pd.to_datetime("2025-10-16 12:18", utc=True)


def _get_frame(fileway):
    assert os.path.exists(fileway)
    frame = pd.read_csv(
        fileway, nrows=None, dtype={
            "time": "string",
            "open": "float64",
            "high": "float64",
            "low": "float64",
            "close": "float64",
            "volume": "float64",
        }
    )
    frame['time'] = pd.to_datetime(frame['time'], utc=True, errors='coerce')
    frame = frame.sort_values('time').set_index('time')
    return frame

async def get_frame(fileway):
    return await asyncio.to_thread(_get_frame, fileway)



@pytest.fixture(scope="session")
async def real_df_h1():
    return await get_frame(cny_data / 'cny12.25.1h.csv')

@pytest.fixture(scope="session")
async def real_df_m1():
    return await get_frame(cny_data / 'cny12.25.1min.csv')

@pytest.fixture(scope="session")
async def real_df_m3():
    return await get_frame(cny_data / 'cny12.25.3min.csv')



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
