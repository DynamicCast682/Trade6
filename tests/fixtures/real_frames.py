import asyncio
import os

import pandas as pd
import pytest

from test_consts import cny_data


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

