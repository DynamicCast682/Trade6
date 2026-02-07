import backtrader as bt

class BacktestMtfDataFeed(bt.feeds.PandasData):
  # lines = ('some',)
  params = (
    ('datetime', None),
    ('open', 'open'),
    ('high', 'high'),
    ('low', 'low'),
    ('close', 'close'),
    ('volume', 'volume'),
    ('openinterest', None),
  )