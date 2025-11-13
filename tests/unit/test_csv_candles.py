import asyncio
import os

import pandas as pd
import pytest
from tinkoff.invest import CandleInterval

from conftest import cny_data
from fixtures.real_frames import get_frame, get_all_frames
from src.logger import log
from src.market_data.FramesWork import FramesWork
from src.market_data.tinkoff.TinkoffCandles import TinkoffCandles
from test_consts import cny_figi

cny_file_path_1min = cny_data / 'cny12.25.1min.csv'
cny_file_path_3min = cny_data / 'cny12.25.3min.csv'
cny_file_path_5min = cny_data / 'cny12.25.5min.csv'
cny_file_path_15min = cny_data / 'cny12.25.15min.csv'
cny_file_path_1h = cny_data / 'cny12.25.1h.csv'



path_interval = [
        (cny_file_path_1min, CandleInterval.CANDLE_INTERVAL_1_MIN, '1T'),
        (cny_file_path_3min , CandleInterval.CANDLE_INTERVAL_3_MIN, '3T'),
        (cny_file_path_5min , CandleInterval.CANDLE_INTERVAL_5_MIN, '5T'),
        (cny_file_path_15min , CandleInterval.CANDLE_INTERVAL_15_MIN, '15T'),
        (cny_file_path_1h , CandleInterval.CANDLE_INTERVAL_HOUR, '1H')
    ]
async def test_download_cny_csv(sandbox_broker):
    tasks = []

    for path, interval, _ in path_interval:
        sandbox_cny_candles = TinkoffCandles(sandbox_broker, cny_figi, interval)
        if not os.path.exists(path):
            tasks.append(sandbox_cny_candles.to_csv(path))
    log.info(tasks)
    await asyncio.gather(*tasks)
    log.info('ready')

async def test_intervals():
    ts = [t for _, _, t in path_interval]
    for t, frame in zip(ts, await get_all_frames([path for path, _, _ in path_interval])):
        FramesWork.check_frame_step(frame, t)


async def test_check_frame_step():
    with pytest.raises(Exception):
        FramesWork.check_frame_step(await get_frame(cny_data / 'fake_15min_1min.csv'), '15T')

def test_read_cny_csv():
    frame = pd.read_csv(cny_file_path_1min)
    log.info(frame)