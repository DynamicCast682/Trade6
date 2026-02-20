import datetime

import pandas as pd

from src.logger import log
from test_consts import svh2026_figi, crh2026_figi
from tests.conftest import cny_figi


async def test_figi_info(sandbox_broker):
    figi_info = await sandbox_broker.figi_info(cny_figi)
    timestamp: pd.Timestamp = figi_info['first_1min_candle_date']
    first_1min_candle_date: datetime.datetime = timestamp.to_pydatetime()
    assert type(first_1min_candle_date) is datetime.datetime
    assert first_1min_candle_date.tzinfo



async def test_get_futures_margin(sandbox_broker):
    fm = await sandbox_broker.get_futures_margin(crh2026_figi)
    log.info(fm)