import asyncio

import pytest
from tinkoff.invest import CandleInterval
from tinkoff.invest.utils import now

from src.logger import log
from unit.test_csv_candles import cny_figi


async def test_get_futures(sandbox_broker):
    log.info(f"test loop: {id(asyncio.get_running_loop())}")
    futures = await sandbox_broker.get_futures()
    log.info(futures)

async def test_find_crz(sandbox_broker):
    # CNY-12.25, CRZ5
    futures = await sandbox_broker.get_futures()
    # log.info(futures['name'])
    crz_find = futures[futures['name'].str.lower().str.contains('cny-12.25')]
    log.info(crz_find)

async def test_base_tinkoff_generator(sandbox_broker):
    candles_response = await sandbox_broker.client.market_data.get_candles(
        figi=cny_figi,
        interval=CandleInterval.CANDLE_INTERVAL_1_MIN,
        to=now(),
        limit=50
    )
    candles = candles_response.candles
    log.info(len(candles))
    assert candles[0].time < candles[-1].time

async def test_first_m3_candle(sandbox_broker):
    candles_response = await sandbox_broker.client.market_data.get_candles(
        figi=cny_figi,
        interval=CandleInterval.CANDLE_INTERVAL_3_MIN,
        to=now(),
        limit=50
    )
    candles = candles_response.candles
    log.info(len(candles))
    log.info(f"{(candles[0].time, candles[-1].time)}")
