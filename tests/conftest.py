import asyncio
import os

import pandas as pd
import pytest
import pytest_asyncio
from tinkoff.invest import CandleInterval
from tinkoff.invest.async_services import AsyncServices
from typing_extensions import AsyncGenerator

from src.brokers.tinkoff import TinkoffBroker
from src.configuration import configuration
from src.logger import log
from src.market_data.tinkoff.TinkoffCandles import TinkoffCandles
from test_consts import cny_figi

from fixtures.algo.futures_m import *
from fixtures.real_frames import *
from fixtures.plot import *
from fixtures.algo.mtf import *
from fixtures.broker.alor import *
from fixtures.algo.mtfv2 import *

pd.set_option('display.max_columns', None)




@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()

@pytest_asyncio.fixture(scope="session")
async def sandbox_client(event_loop) -> AsyncGenerator[AsyncServices]:
    log.info(f"fixture loop: {id(asyncio.get_running_loop())}")
    async with configuration.broker.tinkoff.get_tinkoff_client() as client:
        yield client


@pytest_asyncio.fixture(scope="session")
async def sandbox_broker(sandbox_client) -> AsyncGenerator[TinkoffBroker]:
    yield TinkoffBroker(sandbox_client)



@pytest_asyncio.fixture(scope="session")
async def sandbox_cny_candles(sandbox_broker) -> TinkoffCandles:
    return TinkoffCandles(sandbox_broker, cny_figi, CandleInterval.CANDLE_INTERVAL_1_MIN)


