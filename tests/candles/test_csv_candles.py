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
from test_consts import cny_figi, crh2026_data, crh2026_file_path_1min, crh2026_figi, svh2026_file_path_1min, \
    svh2026_figi, gdh2026_file_path_1min, gdh2026_figi

cny_file_path_1min = cny_data / 'cny12.25.1min.csv'
cny_file_path_3min = cny_data / 'cny12.25.3min.csv'
cny_file_path_5min = cny_data / 'cny12.25.5min.csv'
cny_file_path_15min = cny_data / 'cny12.25.15min.csv'
cny_file_path_1h = cny_data / 'cny12.25.1h.csv'




async def download(sandbox_broker, figi, path_intervals):
    tasks = []

    for path, interval, _ in path_intervals:
        sandbox_cny_candles = TinkoffCandles(sandbox_broker, figi, interval)
        if not os.path.exists(path):
            tasks.append(sandbox_cny_candles.to_csv(path))
    log.info(tasks)
    await asyncio.gather(*tasks)
    log.info('ready')

async def intervals_test(path_intervals):
    ts = [t for _, _, t in path_intervals]
    for t, frame in zip(ts, await get_all_frames([path for path, _, _ in path_intervals])):
        FramesWork.check_frame_step(frame, t)

async def test_download_cny_csv(sandbox_broker):
    path_intervals = [
        (cny_file_path_1min, CandleInterval.CANDLE_INTERVAL_1_MIN, '1T'),
        (cny_file_path_3min, CandleInterval.CANDLE_INTERVAL_3_MIN, '3T'),
        (cny_file_path_5min, CandleInterval.CANDLE_INTERVAL_5_MIN, '5T'),
        (cny_file_path_15min, CandleInterval.CANDLE_INTERVAL_15_MIN, '15T'),
        (cny_file_path_1h, CandleInterval.CANDLE_INTERVAL_HOUR, '1H')
    ]
    await download(sandbox_broker, cny_figi, path_intervals)

async def test_download_crh2026_csv(sandbox_broker):
    path_intervals = [
        (crh2026_file_path_1min, CandleInterval.CANDLE_INTERVAL_1_MIN, '1T'),
    ]
    await download(sandbox_broker, crh2026_figi, path_intervals)

async def test_download_svh2026_csv(sandbox_broker):
    path_intervals = [
        (svh2026_file_path_1min, CandleInterval.CANDLE_INTERVAL_1_MIN, '1T'),
    ]
    await download(sandbox_broker, svh2026_figi, path_intervals)

async def test_download_gdh2026(sandbox_broker):
    path_intervals = [
        (gdh2026_file_path_1min, CandleInterval.CANDLE_INTERVAL_1_MIN, '1T'),
    ]
    await download(sandbox_broker, gdh2026_figi, path_intervals)





async def test_check_frame_step():
    with pytest.raises(Exception):
        FramesWork.check_frame_step(await get_frame(cny_data / 'fake_15min_1min.csv'), '15T')

def test_read_cny_csv():
    frame = pd.read_csv(cny_file_path_1min)
    log.info(frame)