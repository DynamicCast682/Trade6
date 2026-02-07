from datetime import datetime
from typing import Dict

import backtrader as bt

from src.logger import log


def add_indicators(df):
  return df


class TimeFrame:
  def __init__(self):
    self.name = ''

class MtfStrategy(bt.Strategy):
  v = '12'
  using_timeframes = [
    '1h',
    '45m',
    '30m',
    '15m',
    '10m',
    '7m',
    '5m',
    '3m',
  ]

  def __init__(self):
    self.cnt = 0
    self.frames = {}
    self.dmis: Dict[str, bt.indicators.DirectionalMovementIndex] = {}
    for timeframe in self.using_timeframes:
      self.frames[timeframe] = self.getdatabyname(timeframe)
      self.frames[timeframe].plotinfo.plot = (timeframe == "3m")
      self.dmis[timeframe] = bt.indicators.DirectionalMovementIndex(self.frames[timeframe], period=14, plot=True)

    # self.dmis["3m"].plotinfo.plot = True
    # self.dmis["3m"].plotinfo.plotforce = True

    # self.dmis["3m"].plotinfo.plotmaster = self.data0
    # self.dmis["3m"].plusDI.subplot = True
    self.stage_timeframes = [ self.using_timeframes[0] ] + self.using_timeframes
    self.stage = {}
    for i in range(len(self.stage_timeframes) - 1):
      this_timeframe = self.stage_timeframes[i]
      next_timeframe = self.stage_timeframes[i + 1]

      first_timeframe = this_timeframe
      second_timeframe = next_timeframe

      self.stage.update({
        second_timeframe:
          bt.indicators.And(
            self.dmis[first_timeframe].plusDI > self.dmis[first_timeframe].minusDI,
            bt.indicators.CrossDown(self.dmis[second_timeframe].adx, self.dmis[second_timeframe].plusDI, plot=False),
            data=self.frames[second_timeframe],
            plot=False
          )
      }

      )
    self.entrance = {timeframe: datetime.min for timeframe in self.using_timeframes}
    self.position_payload = {}


  def start(self):
    log.info("STRAT start")

  def update_stage_last_entrance_time(self):
    for timeframe in self.using_timeframes:
      current_time = self.frames[timeframe].datetime.datetime(0)
      if self.stage[timeframe][0]:
        self.entrance[timeframe] = current_time

  def next(self):
    self.update_stage_last_entrance_time()
    current_m1_time = self.data0.datetime.datetime(0)
    for timeframe in self.using_timeframes:
      last_signal_time = self.entrance[timeframe]
      if current_m1_time == last_signal_time:
        if not self.position:
          self.buy(data=self.getdatabyname("1m"), size=1)
          self.position_payload[current_m1_time] = {
            "timeframe": timeframe
          }
        break
    self.cnt += 1
    if self.position:
      self.close(data=self.getdatabyname("1m"))
  def stop(self):
    log.info("STRAT stop")



