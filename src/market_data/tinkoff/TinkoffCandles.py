import asyncio
import datetime
from decimal import Decimal

import pandas as pd
from tinkoff.invest import CandleInterval, HistoricCandle
from tinkoff.invest.utils import get_intervals, now
from tqdm import tqdm
from typing_extensions import AsyncGenerator

from src.brokers.tinkoff.TinkoffBroker import TinkoffBroker
from src.logger import log
from src.market_data.tinkoff.TInkoffLimitPolicy import LimitPolicy


class TinkoffCandles:
    candles_limit_policy = LimitPolicy(290, 3)

    def __init__(self,
                 broker: TinkoffBroker,
                 figi: str,
                 interval: CandleInterval = CandleInterval.CANDLE_INTERVAL_1_MIN):
        self.broker = broker
        self.figi = figi
        self.interval = interval

    # async def base_generator(self):

    async def candle_request(self, local_from, local_to):
        async with self.candles_limit_policy:
            candles_response = await self.broker.client.market_data.get_candles(
                figi=self.figi,
                interval=self.interval,
                from_=local_from,
                to=local_to,
            )
        return candles_response.candles

    def get_intervals(self, from_, to):
        return get_intervals(self.interval, from_, to)

    async def candles_generator(self,
                                from_: datetime.datetime = None,
                                to: datetime.datetime = None
                                ) -> AsyncGenerator[HistoricCandle]:
        if from_ is None:
            from_ = datetime.datetime(1970, 1, 1, tzinfo=datetime.timezone.utc)
        if to is None:
            to = now()
        time_pairs = self.get_intervals(from_, to)
        tasks = [asyncio.create_task(self.candle_request(local_from, local_to)) for local_from, local_to in time_pairs]
        for candles in await asyncio.gather(*tasks):
            for candle in candles:
                yield candle

    async def to_csv(self, path: str):
        figi_info = await self.broker.figi_info(self.figi)
        first_ts = figi_info['first_1min_candle_date'].to_pydatetime()
        end_ts = now()

        # 1. Оценка кол-ва свечей
        total_estimated = self.estimate_total_candles(first_ts, end_ts, self.interval)

        cnt = 0
        pbar = tqdm(desc="Свечи", unit="candle", total=total_estimated)

        async for candle in self.candles_generator(first_ts, end_ts):
            frame = pd.DataFrame([self.candle_to_dict(candle)])
            frame.to_csv(
                path,
                mode="a",
                header=(cnt == 0),
                index=False,
                encoding="utf-8"
            )
            cnt += 1
            pbar.update(1)

        pbar.close()

    @staticmethod
    def estimate_total_candles(start: datetime.datetime, end: datetime.datetime, interval: CandleInterval) -> int:
        delta = end - start
        seconds = delta.total_seconds()

        if interval == CandleInterval.CANDLE_INTERVAL_1_MIN:
            step = 60
        elif interval == CandleInterval.CANDLE_INTERVAL_3_MIN:
            step = 3 * 60
        elif interval == CandleInterval.CANDLE_INTERVAL_5_MIN:
            step = 5 * 60
        elif interval == CandleInterval.CANDLE_INTERVAL_15_MIN:
            step = 15 * 60
        elif interval == CandleInterval.CANDLE_INTERVAL_HOUR:
            step = 60 * 60
        else:
            step = 60  # fallback

        return int(seconds // step)

    # async def upload(self,
    #                  start_time: datetime.datetime,
    #                  **kwargs):
    #     while True:
    #         cand_gen = self._candles(start_time, now() + 3 * datetime.timedelta(minutes=1))
    #         empty = True
    #         mass = []
    #         async for candle in cand_gen:
    #             list_candle = await self.candle_to_list(candle)
    #             start_time = list_candle[5]
    #
    #             self.pumping_quotes_p @ f'{list_candle=}' @ e
    #             mass.append(list_candle)
    #             yield list_candle
    #             empty = False
    #
    #         now_dt: datetime.datetime = now()
    #         rp_now_dt = minuteselect(now_dt)
    #         ready_to_check = (start_time + datetime.timedelta(minutes=1))
    #         self.pumping_quotes_p @ f"empty time {ready_to_check=} {rp_now_dt}" @ e
    #         if empty and ready_to_check != rp_now_dt:
    #             await asyncio.sleep(1)
    #             self.pumping_quotes_p @ f"empty {start_time}" @ e
    #             continue
    #         start_time = start_time + datetime.timedelta(minutes=1)
    #
    #         if isTestmode(kwargs):
    #             view_df = pd.DataFrame(mass, columns=StockDataBase.columns)
    #             check = view_df.loc[:, ['time', 'open']].groupby('time').count()
    #             check_b = np.any(check['open'] != 1)
    #             assert not check_b, f"{check[check['open'] != 1]=}"
    #         mass.clear()
    #
    #         now_dt: datetime.datetime = now()
    #         rp_now_dt = minuteselect(now_dt)
    #
    #         self.pumping_quotes_p @ f'{start_time=} {now_dt=}' @ e
    #         if start_time == rp_now_dt:
    #             now_dt: datetime.datetime = now()
    #             rp_now_dt = minuteselect(now_dt)
    #
    #             sleep_time: float = min(60.5, max(0.0, (
    #                     rp_now_dt + datetime.timedelta(minutes=1) - now_dt).total_seconds())) + 2
    #
    #             self.pumping_quotes_p @ f'{sleep_time=}' @ e
    #
    #             await asyncio.sleep(sleep_time)

    # @staticmethod
    # def candle_to_dict(candle: HistoricCandle):
    #     return {
    #         "open": candle.open.units + float('0.' + str(candle.open.nano)),
    #         "high": candle.high.units + float('0.' + str(candle.high.nano)),
    #         "low": candle.low.units + float('0.' + str(candle.low.nano)),
    #         "close": candle.close.units + float('0.' + str(candle.close.nano)),
    #         "volume": candle.volume,
    #         "time": candle.time
    #     }

    @staticmethod
    def candle_to_dict(candle: HistoricCandle):
        return {
            "open": Decimal(candle.open.units) + Decimal(candle.open.nano) / Decimal(1_000_000_000),
            "high": Decimal(candle.high.units) + Decimal(candle.high.nano) / Decimal(1_000_000_000),
            "low": Decimal(candle.low.units) + Decimal(candle.low.nano) / Decimal(1_000_000_000),
            "close": Decimal(candle.close.units) + Decimal(candle.close.nano) / Decimal(1_000_000_000),
            "volume": candle.volume,
            "time": candle.time
        }
