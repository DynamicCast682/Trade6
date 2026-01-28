# tests/test_build_signals_equivalence.py
import datetime

import numpy as np
import pandas as pd

from plot.plot_utils import to_start_end
from src.logger import log
from test_consts import *


def test_futures_m_ohlc_bug(futures_m):
    frame = futures_m.df_m1
    #12.99,12.1,12.99,12.99
    mask = np.isclose(frame['open'], 12.99)
    assert np.any(mask)
    mask &= np.isclose(frame['high'], 12.1)
    assert np.any(mask)
    mask &= np.isclose(frame['low'], 12.99)
    assert np.any(mask)
    mask &= np.isclose(frame['close'], 12.99)
    assert np.any(mask)
    w = np.where(mask)
    log.info(w)
    frame = frame.reset_index(drop=True)
    first_bug_index = int(w[0][0])
    log.info(frame.iloc[first_bug_index])

near_first_h1_target = pd.to_datetime("2024-10-07 12:00", utc=True)
h1_target = pd.to_datetime("2025-10-16 12:00", utc=True)
m15_target = pd.to_datetime("2025-10-16 12:15", utc=True)
m3_target = pd.to_datetime("2025-10-16 12:18", utc=True)


def test_utc(futures_m_rendered):
    utc_m3_target = m3_target - datetime.timedelta(hours=3)
    target_m3_close = futures_m_rendered.df_m1.loc[utc_m3_target]['close']
    assert np.isclose(target_m3_close, 11.318)
    assert futures_m_rendered.entry_long.loc[utc_m3_target]
    assert not futures_m_rendered.entry_short.loc[utc_m3_target]

def test_real_entry_utc3(futures_m_rendered):
    fm = futures_m_rendered
    assert len(fm.df_m1) != len(fm.cci_h1)
    assert len(fm.df_m1) == len(fm.m1_ind['CCI_H1'])

    target_near_first_h1_close = fm.df_h1.loc[near_first_h1_target]['close']

    assert np.isclose(target_near_first_h1_close, 14.100, atol=0.1)


    first_candle_time = fm.df_h1.index[0]
    second_candle_time = fm.df_h1.index[1]
    log.info(first_candle_time)
    log.info(second_candle_time)

    first_not_nan_cci = fm.df_h1.index[np.where(~np.isnan(fm.cci_h1))[0][0]]
    log.info(first_not_nan_cci)

    target_near_first_h1_cci = fm.cci_h1.loc[near_first_h1_target]

    # assert np.isclose(target_near_first_h1_cci, 196.13, atol=0.15)

    target_h1_cci = fm.cci_h1.loc[h1_target]
    target_h1_cci_ma = fm.cci_ma_h1.loc[h1_target]

    log.info(target_h1_cci)
    log.info(target_h1_cci_ma)

    found_indexes = np.where(np.isclose(fm.cci_h1, 262.29, atol=0.20))[0]
    found_time = fm.cci_h1.index[found_indexes]

    log.info(found_indexes)
    log.info(h1_target)
    log.info(found_time)

    log.info('------------')

    found_indexes = np.where(np.isclose(fm.cci_ma_h1, 14.54, atol=0.20))[0]
    found_time = fm.cci_ma_h1.index[found_indexes]


    log.info(found_indexes)
    log.info(h1_target)
    log.info(found_time)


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

    # assert np.any(fm.dmi_ok_m15)
    # assert dmi_ok_m15_target_m15 == True
    # assert dmi_ok_m15_target_m3 == True

    # dmi_ok_m3

    # dmi_ok_m3_target_m3 = fm.dmi_ok_m3[m3_target_index]
    # adx_m3_between_minus_m3_plus_m3 = fm.adx_m3_between_minus_m3_plus_m3[m3_target_index]
    # adx_m3_more_minus_m3 = fm.adx_m3_more_minus_m3[m3_target_index]
    #
    # assert adx_m3_between_minus_m3_plus_m3 or adx_m3_more_minus_m3
    # assert np.any(fm.dmi_ok_m3)
    # # assert dmi_ok_m3_target_m3 == True
    #
    # assert np.any(fm.dmi_ok)
    # assert fm.dmi_ok[m3_target_index] == True
    #
    # entry_short_target_m3 = fm.entry_short[m3_target_index]
    entry_long_target_m3 = fm.entry_long[m3_target_index]
    #
    assert not entry_long_target_m3
    #
    # m3_target_index2 = m3_target_index + 14
    #
    # entry_short_target2_m3 = fm.entry_short[m3_target_index2]
    # entry_long_target2_m3 = fm.entry_long[m3_target_index2]
    #
    # # assert entry_short_target2_m3 or entry_long_target2_m3


def test_plot(futures_m_plot):
    futures_m_plot.plot(*to_start_end(m3_target))
