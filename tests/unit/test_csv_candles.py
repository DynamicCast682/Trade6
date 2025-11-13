import asyncio
import os
from os.path import dirname, abspath

import pandas as pd
from tinkoff.invest import CandleInterval

from src.logger import log

cny_file_path_1min = abspath(os.path.join(dirname(__file__), 'cny_data', 'cny12.25.1min.csv'))
cny_file_path_5min = abspath(os.path.join(dirname(__file__), 'cny_data', 'cny12.25.5min.csv'))
cny_file_path_15min = abspath(os.path.join(dirname(__file__), 'cny_data', 'cny12.25.15min.csv'))




async def test_download_cny_csv(sandbox_cny_candles):
    tasks = []
    for path, interval in [
        (abspath(os.path.join(dirname(__file__), 'cny_data', 'cny12.25.1min.csv')),
         CandleInterval.CANDLE_INTERVAL_1_MIN),
        (abspath(os.path.join(dirname(__file__), 'cny_data', 'cny12.25.3min.csv')),
         CandleInterval.CANDLE_INTERVAL_3_MIN),
        (abspath(os.path.join(dirname(__file__), 'cny_data', 'cny12.25.5min.csv')),
         CandleInterval.CANDLE_INTERVAL_5_MIN),
        (abspath(os.path.join(dirname(__file__), 'cny_data', 'cny12.25.15min.csv')),
         CandleInterval.CANDLE_INTERVAL_15_MIN),
        (abspath(os.path.join(dirname(__file__), 'cny_data', 'cny12.25.1h.csv')),
         CandleInterval.CANDLE_INTERVAL_HOUR)
    ]:
        if not os.path.exists(path):
            tasks.append(sandbox_cny_candles.to_csv(path))
    log.info(tasks)
    await asyncio.gather(*tasks)

def test_read_cny_csv():
    frame = pd.read_csv(cny_file_path_1min)
    log.info(frame)