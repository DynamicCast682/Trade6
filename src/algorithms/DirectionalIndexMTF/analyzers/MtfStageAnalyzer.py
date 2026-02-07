import backtrader as bt
import pandas as pd
from backtrader import Order

from src.algorithms.DirectionalIndexMTF.DirectionalIndexMTF import MtfStrategy


class LineProxy(bt.Indicator):
  lines = ("line",)
  plotinfo = dict(subplot=False, plot=True)

  def __init__(self, line):
    self.lines.line = line


class MtfStageAnalyzer(bt.analyzers.Analyzer):
  def start(self):
    self.strategy: MtfStrategy
    self.stage_stages = {}
    dmi3m = self.strategy.dmis.get("3m")
    if dmi3m is None:
      return

    data0 = self.strategy.data0

    # Draw 3m DMI lines on the 1m master chart.
    self.dmi3m_on_1m = LineProxy(dmi3m.adx)
    self.dmi3m_on_1m.plotinfo.plotmaster = data0
    self.dmi3m_on_1m.plotinfo.plotlinevalues = False

    # If you want all 3 DMI lines on data0:
    self.dmi3m_plus_on_1m = LineProxy(dmi3m.plusDI)
    self.dmi3m_plus_on_1m.plotinfo.plotmaster = data0
    self.dmi3m_plus_on_1m.plotinfo.plotlinevalues = False

    self.dmi3m_minus_on_1m = LineProxy(dmi3m.minusDI)
    self.dmi3m_minus_on_1m.plotinfo.plotmaster = data0
    self.dmi3m_minus_on_1m.plotinfo.plotlinevalues = False


    # def notify_order(self, order: Order):
  #   if order.status == order.Completed:
  #     key = bt.num2date(order.executed.dt)
  #     self.stage_stages[key] = {}
  #     for timeframe in self.strategy.using_timeframes:
  #       self.stage_stages[key].update({
  #         timeframe: {
  #           "stage_signal": self.strategy.stage[timeframe][0]
  #         }
  #       })

