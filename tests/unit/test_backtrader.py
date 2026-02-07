import backtrader as bt
import pandas as pd
import numpy as np

# В pytest обычно нет GUI. Чтобы plot() не пытался открыть окно:
import matplotlib
matplotlib.use("Agg")


class HTFLineOnLTF(bt.Indicator):
    """
    Прокси-индикатор: живёт на LTF (по длине = LTF),
    но значения берёт из любой другой линии (например HTF SMA).
    """
    lines = ("v",)
    params = (("srcline", None),)

    def __init__(self):
        if self.p.srcline is None:
            raise ValueError("srcline is required")

    def next(self):
        # На каждом LTF баре берём последнее доступное значение HTF линии
        self.lines.v[0] = self.p.srcline[0]


class PlotMasterMTF(bt.Strategy):
    params = dict(sma_period=20)

    def __init__(self):
        self.data_ltf = self.datas[0]  # 5m
        self.data_htf = self.datas[1]  # 1h (resample)

        # Считаем SMA на HTF
        self.sma_htf = bt.ind.SMA(self.data_htf.close, period=self.p.sma_period)

        # Делаем "растянутую" линию SMA на LTF (теперь длина совпадает с LTF)
        self.sma_htf_on_ltf = HTFLineOnLTF(self.data_ltf, srcline=self.sma_htf)

        # Рисуем на оси цены LTF (это уже будет корректно)
        self.sma_htf_on_ltf.plotinfo.subplot = False
        self.sma_htf_on_ltf.plotinfo.plotmaster = self.data_ltf
        self.sma_htf_on_ltf.plotinfo.plotname = f"SMA{self.p.sma_period} (HTF→LTF)"


def make_test_dataframe():
    idx = pd.date_range("2024-01-01 00:00:00", periods=300, freq="5min")
    n = len(idx)
    base = np.arange(n)

    return pd.DataFrame(
        {
            "open": 100 + base,
            "high": 101 + base,
            "low":  99 + base,
            "close": 100 + base,
            "volume": np.full(n, 1000),
        },
        index=idx,
    )


def test_plotmaster_with_mtf():
    cerebro = bt.Cerebro(runonce=False, stdstats=False)

    df = make_test_dataframe()

    # LTF 5m
    data_ltf = bt.feeds.PandasData(
        dataname=df,
        timeframe=bt.TimeFrame.Minutes,
        compression=5,
    )
    cerebro.adddata(data_ltf, name="5m")

    # HTF 1h из LTF
    cerebro.resampledata(
        data_ltf,
        timeframe=bt.TimeFrame.Minutes,
        compression=60,
        name="1h",
    )

    cerebro.addstrategy(PlotMasterMTF)

    results = cerebro.run()
    strat = results[0]

    # Проверяем, что plotmaster настроен
    assert strat.sma_htf_on_ltf.plotinfo.plotmaster is strat.data_ltf
    assert strat.sma_htf_on_ltf.plotinfo.subplot is False

    # И главное: plot() не падает
    cerebro.plot()
