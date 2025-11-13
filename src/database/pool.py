import asyncio
from contextlib import asynccontextmanager
from os import environ
from typing import AsyncGenerator

import asyncpg
from asyncpg import Pool, Connection

_pool: Pool = None
pool_event = asyncio.Event()
pool_lock = asyncio.Lock()


async def _init():
  global _pool
  _pool = await asyncpg.create_pool(configuration.db.dsn)
  pool_event.set()



async def get_pool() -> Pool:
  async with pool_lock:
    if _pool is None:
      asyncio.create_task(_init())
      await pool_event.wait()
    return _pool

@asynccontextmanager
async def new_conn() -> AsyncGenerator[Connection, Connection]:
  try:
    async with (await get_pool()).acquire() as conn:
      yield conn
  finally:
    ...
