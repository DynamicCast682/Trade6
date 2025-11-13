import asyncio
import os
from os.path import abspath, dirname
from pathlib import Path

import pytest_asyncio
from tinkoff.invest import CandleInterval
from typing_extensions import AsyncGenerator

import pytest
from tinkoff.invest.async_services import AsyncServices

from src.brokers.tinkoff import TinkoffBroker
from src.configuration import configuration
from src.logger import log

import pandas as pd

from src.market_data.tinkoff.TinkoffCandles import TinkoffCandles

pd.set_option('display.max_columns', None)

sandbox_token = "t.uL7bQIC2J9LXce2HVK_QvKFU0wDb0jEgP34EJvnwVNb497JtGuXjUghQgNCO-u7Qfy2P5m792F4ClCRv7VV6uw"

cny_data = Path(abspath(os.path.join(dirname(__file__), 'unit', 'cny_data')))

cny_figi = "FUTCNY122500"


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()

@pytest_asyncio.fixture(scope="session")
async def sandbox_client(event_loop) -> AsyncGenerator[AsyncServices]:
    log.info(f"fixture loop: {id(asyncio.get_running_loop())}")
    async with configuration.tinkoff.get_tinkoff_client() as client:
        yield client


@pytest_asyncio.fixture(scope="session")
async def sandbox_broker(sandbox_client) -> AsyncGenerator[TinkoffBroker]:
    yield TinkoffBroker(sandbox_client)



@pytest_asyncio.fixture(scope="session")
async def sandbox_cny_candles(sandbox_broker) -> TinkoffCandles:
    return TinkoffCandles(sandbox_broker, cny_figi, CandleInterval.CANDLE_INTERVAL_1_MIN)


