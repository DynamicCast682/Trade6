from src.logger import log
from src.market_data.tinkoff.TinkoffCandles import TinkoffCandles
from test_consts import crh2026_figi


async def test_mtf_miss_candle(sandbox_broker, mtf_ttt1):
    sandbox_cny_candles = TinkoffCandles(sandbox_broker, crh2026_figi)
    start, end = mtf_ttt1.closest(mtf_ttt1.h4_target)
    async for candle in sandbox_cny_candles.candles_generator(start, end):
        log.info(candle)