import asyncio

from src.logger import log


async def test_log():
    while True:
        log.info('1')
        await asyncio.sleep(1)