import backtrader as bt

from fixtures.real_frames import _get_frame
from src.feeds.mtf import BacktestMtfDataFeed
from test_consts import svh2026_file_path_1min


class AdxStageLongEntries(bt.Strategy):
    params = dict(
        adx_period=14,
        # порядок проверки: TF1 -> TF2 (как у тебя)
        stages_timeframes1=('H1', 'H1', 'M45', 'M30', 'M15', 'M10', 'M7', 'M5'),
        stages_timeframes2=('H1', 'M45', 'M30', 'M15', 'M10', 'M7', 'M5', 'M3'),
        stake=1.0,  # размер позиции (можешь заменить на sizer)
    )

    def __init__(self):
        # Ожидаем, что ты добавишь/ресемплишь данные так, чтобы data._name был: H1, M45, M30, ...
        self.dmap = {d._name: d for d in self.datas}

        self.adx = {}
        self.pdi = {}
        self.mdi = {}
        self.cross_down_adx_pdi = {}

        # Индикаторы на каждом TF-датасете
        for name, d in self.dmap.items():
            dmi = bt.indicators.DirectionalMovementIndex(d, period=self.p.adx_period)
            self.adx[name] = dmi.adx
            self.pdi[name] = dmi.plusDI
            self.mdi[name] = dmi.minusDI

            # ADX пересекает +DI сверху вниз на этом TF
            self.cross_down_adx_pdi[name] = bt.indicators.CrossDown(self.adx[name], self.pdi[name])

    def _is_ready(self, tfname: str) -> bool:
        # защита от "пустых" значений в начале истории
        return len(self.dmap[tfname]) > self.p.adx_period + 2

    def next(self):
        # Только входы. Если уже в позиции — ничего не делаем.
        if self.position:
            return

        # Проверяем сверху вниз по стадиям, первый найденный сигнал -> вход
        for tf1, tf2 in zip(self.p.stages_timeframes1, self.p.stages_timeframes2):
            if tf1 not in self.dmap or tf2 not in self.dmap:
                continue
            if not (self._is_ready(tf1) and self._is_ready(tf2)):
                continue

            # Условие тренда на TF1: +DI > -DI
            trend_ok = self.pdi[tf1][0] > self.mdi[tf1][0]

            # Сигнал на TF2: ADX пересёк +DI сверху вниз
            cross_ok = self.cross_down_adx_pdi[tf2][0] == 1

            # ADX "посередине": -DI < ADX < +DI на TF2
            mid_ok = (self.adx[tf2][0] > self.mdi[tf2][0]) and (self.adx[tf2][0] < self.pdi[tf2][0])

            if trend_ok and cross_ok and mid_ok:
                # Входим "на TF2" (если хочешь всегда входить на основном data0 — убери data=...)
                self.buy(data=self.dmap[tf2], size=self.p.stake)
                break
        # if self.position:
        #   self.close(data)

def test_():
  df = _get_frame(svh2026_file_path_1min)
  cerebro = bt.Cerebro(stdstats=False, runonce=True)
  cerebro.broker.setcommission(
    commission=0.0004  # 0.04%
  )

  cerebro.addstrategy(AdxStageLongEntries)

  data1m = BacktestMtfDataFeed(dataname=df)

  cerebro.adddata(data1m, name='1m')
  cerebro.resampledata(data1m, timeframe=bt.TimeFrame.Minutes, compression=60, name='1h')
  cerebro.resampledata(data1m, timeframe=bt.TimeFrame.Minutes, compression=45, name='45m')
  cerebro.resampledata(data1m, timeframe=bt.TimeFrame.Minutes, compression=30, name='30m')
  cerebro.resampledata(data1m, timeframe=bt.TimeFrame.Minutes, compression=15, name='15m')
  cerebro.resampledata(data1m, timeframe=bt.TimeFrame.Minutes, compression=10, name='10m')
  cerebro.resampledata(data1m, timeframe=bt.TimeFrame.Minutes, compression=7, name='7m')
  cerebro.resampledata(data1m, timeframe=bt.TimeFrame.Minutes, compression=5, name='5m')
  cerebro.resampledata(data1m, timeframe=bt.TimeFrame.Minutes, compression=3, name='3m')

  cerebro.addobserver(bt.observers.BuySell)  # стрелки buy/sell
  # cerebro.addobserver(bt.observers.Trades)  # информация о сделках
  # cerebro.addobserver(bt.observers.Broker)  # equity

  # cerebro.addanalyzer(bt.analyzers.TradeAnalyzer, _name='trades')
  # cerebro.addanalyzer(bt.analyzers.DrawDown, _name='dd')
  # cerebro.addanalyzer(bt.analyzers.SharpeRatio, _name='sharpe', timeframe=bt.TimeFrame.Days)
  # cerebro.addanalyzer(bt.analyzers.Returns, _name='returns')
  # cerebro.addanalyzer(MtfStageAnalyzer, _name='stage')

  results = cerebro.run(maxcpus=8)
