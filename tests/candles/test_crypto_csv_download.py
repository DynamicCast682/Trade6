from src.logger import log


def test_download_btcusdt():
  from binance.client import Client

  client = Client()  # ключи не передаём

  klines = client.get_historical_klines(
    "BTCUSDT",
    Client.KLINE_INTERVAL_1DAY,
    "1 Jan, 2026"
  )

  log.info(klines[:2])
