from src.logger import log


def test_prepare_to_plot(base_cny_candles_plot):
    df_m1 = base_cny_candles_plot.frames_work.df_m1.tail(100)
    log.info(df_m1['close'])


def test_plot_m1(base_cny_candles_plot):
    base_cny_candles_plot.frames_work.frames['m1'] = base_cny_candles_plot.frames_work.frames['m1'].tail(100)
    base_cny_candles_plot.plot_m1()
