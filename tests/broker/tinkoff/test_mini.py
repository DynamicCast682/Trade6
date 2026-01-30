import pytest

from src.configuration import configuration
from src.logger import log


@pytest.mark.asyncio
async def test_get_tinkoff_client():
    async with configuration.broker.tinkoff.get_tinkoff_client() as client:
        log.info(client)