import pandas as pd
from tinkoff.invest import GetAccountsResponse, SecurityTradingStatus, TradingSchedulesResponse, FuturesResponse
from tinkoff.invest.async_services import AsyncServices
from tinkoff.invest.utils import quotation_to_decimal, money_to_decimal

from src.logger import log


class TinkoffBroker:

  def __init__(self, client):
    self.client: AsyncServices = client

  async def first_account(self) -> str:
    if self.is_sandbox:
      await self.open_sandbox_account_if_not_exists()
    response: GetAccountsResponse = await self.client.users.get_accounts()
    return response.accounts[0].id

  # async def get_exchange_market_names(self):
  #     frame: pd.DataFrame = pd.DataFrame(Client.info)
  #     return frame["exchange"].drop_duplicates()

  # async def get_schedules(self) -> TradingSchedulesResponse:
  #     response = await self.client.instruments.trading_schedules()
  #     schedules = {}
  #     for exchange in response.exchanges:
  #         schedules[exchange.exchange.lower()] = exchange.days
  #     return schedules
  async def get_futures_margin(self, figi: str):
    futures_margin = await self.client.instruments.get_futures_margin(figi=figi)
    return {
      "initial_margin_on_buy": money_to_decimal(futures_margin.initial_margin_on_buy),
      "initial_margin_on_sell": money_to_decimal(futures_margin.initial_margin_on_sell),
      "min_price_increment": money_to_decimal(futures_margin.min_price_increment),
      "min_price_increment_amount": money_to_decimal(futures_margin.min_price_increment_amount),
    }

  async def figi_info(self, figi: str):
    futures = await self.get_futures()
    row = futures[futures['figi'] == figi].iloc[0]
    return row.to_dict()

  async def get_futures(self) -> pd.DataFrame:
    futures: FuturesResponse = await self.client.instruments.futures()
    # schedules = await self.get_schedules()
    method = "futures"
    tickers: list = []
    for item in futures.instruments:
      # exchange_days = schedules[item.exchange.lower()][0]
      data = {
        "name": item.name,
        "ticker": item.ticker,
        "class_code": item.class_code,
        "first_1min_candle_date": item.first_1min_candle_date,
        "first_1day_candle_date": item.first_1day_candle_date,
        "first_trade_date": item.first_trade_date,
        "figi": item.figi,
        # "isin": item.isin,
        "uid": item.uid,
        "type": method,
        "min_price_increment": quotation_to_decimal(
          item.min_price_increment
        ),

        "scale": 9 - len(str(item.min_price_increment.nano)) + 1,
        "lot": item.lot,
        "trading_status": str(
          SecurityTradingStatus(item.trading_status).name
        ),
        "api_trade_available_flag": item.api_trade_available_flag,
        "currency": item.currency,
        "exchange": item.exchange,
        "buy_available_flag": item.buy_available_flag,
        "sell_available_flag": item.sell_available_flag,
        "short_enabled_flag": item.short_enabled_flag,
        "klong": quotation_to_decimal(item.klong),
        "kshort": quotation_to_decimal(item.kshort),
      }
      # "date": exchange_days.date,
      # "trading_start_time": exchange_days.start_time,
      # "trading_end_time": exchange_days.end_time,
      # "is_trading_day": exchange_days.is_trading_day,
      tickers.append(data)
    return pd.DataFrame(tickers)
