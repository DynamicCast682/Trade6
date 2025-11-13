# tests/test_build_signals_equivalence.py
import numpy as np
import pandas as pd

from back.futures_m.conftest import h1_target, m15_target, m3_target
from src.logger import log


def test_real_entry(futures_m_rendered):
    fm = futures_m_rendered

    target_h1_cci = fm.cci_h1.loc[h1_target]
    target_h1_cci_ma = fm.cci_ma_h1.loc[h1_target]

    log.info(target_h1_cci)
    log.info(target_h1_cci_ma)

    assert np.isclose(target_h1_cci, 262.29, atol=0.15)
    assert np.isclose(target_h1_cci_ma, 14.54, atol=0.15)

    target_h1_adx = fm.adx_h1.loc[h1_target]
    target_h1_plus = fm.plus_h1.loc[h1_target]
    target_h1_dmi_minus = fm.minus_h1.loc[h1_target]

    assert np.isclose(target_h1_adx, 45.0072, atol=0.05)
    assert np.isclose(target_h1_plus, 34.9289, atol=0.05)
    assert np.isclose(target_h1_dmi_minus, 14.2736, atol=0.05)

    h1_target_index = np.where(fm.df_m1.index == h1_target)[0][0]
    m15_target_index = np.where(fm.df_m1.index == m15_target)[0][0]
    m3_target_index = np.where(fm.df_m1.index == m3_target)[0][0]

    down_trend_target_h1 = fm.down_trend_h1[h1_target_index]
    up_trend_h1_target_h1 = fm.up_trend_h1[h1_target_index]

    assert down_trend_target_h1 == False
    assert up_trend_h1_target_h1 == True

    m15_down_target_m15 = fm.m15_down[m15_target_index]
    m15_up_target_m15 = fm.m15_up[m15_target_index]

    assert m15_down_target_m15 == False
    assert m15_up_target_m15 == True

    # entry_short = self.down_trend_h1 & self.m15_down & dmi_ok & (
    #         cross0_dn_m3 | ((cci_ma_m3 < 0) & cci_x_ma_dn_m3)
    # )
    dmi_ok_m15_target_m15 = fm.dmi_ok_m15[m15_target_index]
    dmi_ok_m15_target_m3 = fm.dmi_ok_m15[m3_target_index]

    adx_m3m1 = fm.m1_ind['ADX_M3']
    adx_m3 = fm.adx_m3
    assert np.any(~np.isnan(adx_m3))

    assert isinstance(adx_m3, pd.Series), "❌ adx_m3 должен быть pandas.Series"
    assert not adx_m3.empty, "❌ adx_m3 пуст — вероятно, df_m3 пуст или не рассчитан"
    assert not adx_m3.isna().all(), "❌ adx_m3 состоит только из NaN — TA-Lib не вернул значения (мало данных?)"

    assert isinstance(fm.df_m1, pd.DataFrame), "❌ fm.df_m1 должен быть pandas.DataFrame"
    assert not fm.df_m1.empty, "❌ fm.df_m1 пуст — нет минутных данных"

    assert fm.df_m1.index.is_monotonic_increasing, "❌ Индекс df_m1 не отсортирован — вызови sort_index()"
    assert adx_m3.index.is_monotonic_increasing, "❌ Индекс adx_m3 не отсортирован — вызови sort_index()"

    assert hasattr(fm.df_m1.index, "tz") and hasattr(adx_m3.index, "tz"), "❌ Индексы должны быть DatetimeIndex"
    assert fm.df_m1.index.tz == adx_m3.index.tz, "❌ Несовпадение таймзон между df_m1 и adx_m3 (должны быть обе UTC)"

    assert adx_m3.index[0] <= fm.df_m1.index[-1], (
        f"❌ Первая точка adx_m3 ({adx_m3.index[0]}) позже конца df_m1 ({fm.df_m1.index[-1]})"
    )
    assert adx_m3.index[-1] >= fm.df_m1.index[0], (
        f"❌ Последняя точка adx_m3 ({adx_m3.index[-1]}) раньше начала df_m1 ({fm.df_m1.index[0]})"
    )


    assert not adx_m3.isna().all()
    adx_m3m1_virtual = adx_m3.reindex(fm.df_m1.index, method='ffill')
    assert np.any(~np.isnan(adx_m3m1_virtual))

    assert len(adx_m3m1) >= m3_target_index
    assert np.any(~np.isnan(adx_m3m1))

    adx_m3m1_target_m3 = adx_m3m1[m3_target_index]
    # plus_m3_target_m3 = fm.plus_m3[m3_target_index]
    # assert len(fm.plus_m3) == len(fm.minus_m3)
    # minus_m3_target_m3 = fm.minus_m3[m3_target_index]
    #
    #
    log.info(adx_m3m1)
    log.info(adx_m3m1_target_m3)
    # log.info(plus_m3_target_m3)
    # log.info(minus_m3_target_m3)

    assert np.any(fm.dmi_ok_m15)
    assert dmi_ok_m15_target_m15 == True
    assert dmi_ok_m15_target_m3 == True

    # dmi_ok_m3

    dmi_ok_m3_target_m3 = fm.dmi_ok_m3[m3_target_index]
    adx_m3_between_minus_m3_plus_m3 = fm.adx_m3_between_minus_m3_plus_m3[m3_target_index]
    assert adx_m3_between_minus_m3_plus_m3 == True
    assert np.any(fm.dmi_ok_m3)
    assert dmi_ok_m3_target_m3 == True

    assert np.any(fm.dmi_ok)
    assert fm.dmi_ok[m3_target_index] == True





def test_build_signals(futures_m_rendered):
    fm = futures_m_rendered
    signals = fm.signals



    # assert np.any(signals['entry_short'])
    # assert np.any(signals['entry_long'])
    #
    #
    #
    # # log.info(signals)
    # is_long1 = signals.loc[m1_target]['entry_long']
    # assert is_long1 == True

def test_plot_entries(futures_m_rendered):

    # orders = futures_m.build_orders()
    # stats = futures_m.back_test(orders)
    # fig = futures_m_rendered.plot_entries("2025-10-09", "2025-10-10 23:59")
    fig = futures_m_rendered.plot_entries("2025-10-16 9:00", "2025-10-16 13:00")
    fig.show()