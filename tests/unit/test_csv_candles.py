import asyncio
import os

import pandas as pd
from tinkoff.invest import CandleInterval

from conftest import cny_data
from src.logger import log

cny_file_path_1min = cny_data / 'cny12.25.1min.csv'
cny_file_path_3min = cny_data / 'cny12.25.3min.csv'
cny_file_path_5min = cny_data / 'cny12.25.5min.csv'
cny_file_path_15min = cny_data / 'cny12.25.15min.csv'
cny_file_path_1h = cny_data / 'cny12.25.1h.csv'




async def test_download_cny_csv(sandbox_cny_candles):
    tasks = []
    for path, interval in [
        (cny_file_path_1min, CandleInterval.CANDLE_INTERVAL_1_MIN),
        (cny_file_path_3min , CandleInterval.CANDLE_INTERVAL_3_MIN),
        (cny_file_path_5min , CandleInterval.CANDLE_INTERVAL_5_MIN),
        (cny_file_path_15min , CandleInterval.CANDLE_INTERVAL_15_MIN),
        (cny_file_path_1h , CandleInterval.CANDLE_INTERVAL_HOUR)
    ]:
        if not os.path.exists(path):
            tasks.append(sandbox_cny_candles.to_csv(path))
    log.info(tasks)
    await asyncio.gather(*tasks)

def test_read_cny_csv():
    frame = pd.read_csv(cny_file_path_1min)
    log.info(frame)