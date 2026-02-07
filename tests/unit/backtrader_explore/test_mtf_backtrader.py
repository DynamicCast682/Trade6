import backtrader as bt
import numpy as np

from fixtures.real_frames import _get_frame
from src.feeds.mtf import BacktestMtfDataFeed
from src.logger import log
from test_consts import svh2026_file_path_1min


class Strategy(bt.Strategy):
  def __init__(self):
    self.sma1m = bt.indicators.SmoothedMovingAverage(self.data0, period=14)
    self.sma30m = bt.indicators.SmoothedMovingAverage(self.data1, period=14)

    self.pere = self.sma1m > self.sma30m
    self.cross = bt.ind.CrossDown(self.sma1m, self.sma30m)

    self.dmi1m = bt.indicators.DirectionalMovementIndex(self.data0, period=14)
    self.dmi30m = bt.indicators.DirectionalMovementIndex(self.data1, period=14)
    self.dmi1h = bt.indicators.DirectionalMovementIndex(self.data2, period=14)

    self.dmi_pere = self.dmi30m() < self.dmi1m()
    self.dmi_pere1 = self.dmi1m > self.dmi30m

    self.dmi_t1 = self.dmi30m.adx() < self.dmi1h.adx
    self.dmi_t2 = self.dmi30m.adx() < self.dmi1h.adx()
    self.dmi_t3 = self.dmi30m.adx < self.dmi1h.adx
    self.dmi_t4 = self.dmi_t3()




def test_():
  cerebro = bt.Cerebro()
  df = _get_frame(svh2026_file_path_1min).head(500)
  data1m = BacktestMtfDataFeed(dataname=df)
  cerebro.addstrategy(Strategy)
  cerebro.adddata(data1m)
  cerebro.resampledata(data1m, timeframe=bt.TimeFrame.Minutes, compression=30)
  cerebro.resampledata(data1m, timeframe=bt.TimeFrame.Minutes, compression=60)
  cerebro.addanalyzer(bt.analyzers.PyFolio)
  results = cerebro.run()
  strat = results[0]
  print(len(strat.sma1m), len(strat.sma30m))
  print(len(strat.pere))
  print(len(strat.cross))

  print()

  print(len(strat.dmi1m), len(strat.dmi30m))
  print(len(strat.dmi_pere))
  print(len(strat.dmi_pere.array))
  print(len(strat.dmi_pere1.array))

  assert np.sum(strat.dmi_pere.array)
  print(strat.dmi_pere.array)
  print(strat.dmi_pere1.array)
  assert np.all(np.array_equal(strat.dmi_pere.array, strat.dmi_pere1.array, equal_nan=True)), f'{np.where(strat.dmi_pere.array != strat.dmi_pere1.array)}'
  assert np.all(np.array_equal(strat.dmi_t1.array, strat.dmi_t2.array, equal_nan=True))
  assert len(strat.dmi_t1.array) == len(strat.dmi_t4.array)
  print(strat.dmi_t1.array)
  print(strat.dmi_t4.array)

  assert np.all(np.array_equal(strat.dmi_t1.array, strat.dmi_t4.array, equal_nan=True))