import asyncio
import datetime

from tinkoff.invest.utils import now


class LimitPolicy:
    def __init__(self, base_val: int, concurrency: int = 3):
        self.base_val = base_val
        self.iter = base_val
        self.current_min = now().minute
        self.lock = asyncio.Lock()
        self.semaphore = asyncio.Semaphore(concurrency)

    async def enter(self):
        while True:
            async with self.lock:
                minute = now().minute

                # если минута сменилась — обновить лимит
                if minute != self.current_min:
                    self.current_min = minute
                    self.iter = self.base_val

                if self.iter > 0:
                    self.iter -= 1
                    return  # можно входить

            # лимит исчерпан: ждём до начала следующей минуты
            now_dt = now()
            sleep_time = 60 - now_dt.second - now_dt.microsecond / 1_000_000
            await asyncio.sleep(sleep_time + 0.01)

    async def __aenter__(self):
        await self.semaphore.acquire()
        await self.enter()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        self.semaphore.release()