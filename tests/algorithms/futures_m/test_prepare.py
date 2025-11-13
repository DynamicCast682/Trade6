import datetime

import numpy as np
import pandas as pd

from src.logger import log
from src.market_data.FramesWork import FramesWork
from test_consts import h1_target


def test_head_disable_difference():
    ...


def test_hands_h1_to_m1_build(futures_m_rendered, real_df_h1):
    fm = futures_m_rendered
    target_h1_close = fm.df_h1.iloc[-2]['close']
    real_h1_target_close = real_df_h1.iloc[-2]['close']

    assert np.isclose(target_h1_close, real_h1_target_close)


def test_candles_equal(futures_m_rendered, real_df_h1):
    fm = futures_m_rendered

    target_h1_close = fm.df_h1.loc[h1_target]['close']
    real_h1_target_close = real_df_h1.loc[h1_target]['close']

    assert np.isclose(real_h1_target_close, 11.499), real_h1_target_close
    assert np.isclose(target_h1_close, 11.499), target_h1_close


def test_resample_ohlcv(real_df_m1, real_df_m3):
    df_m1 = real_df_m1
    df_m3 = real_df_m3

    resample_df_m3 = FramesWork._m1_to(df_m1, '3T')

    assert len(df_m1) != len(resample_df_m3)
    assert not resample_df_m3.empty

    first_real_m3_time = df_m3.index[0]
    first_resample_df_m3_time = resample_df_m3.index[0]

    last_real_m3_time = df_m3.index[-1]
    last_resample_df_m3_time = resample_df_m3.index[-1]

    log.info(first_real_m3_time)
    log.info(first_resample_df_m3_time)

    union_time = max(first_real_m3_time, first_resample_df_m3_time)

    log.info(f"{union_time=}")
    assert type(union_time) is pd.Timestamp
    assert last_real_m3_time >= union_time
    assert last_resample_df_m3_time >= union_time

    near_union_start = union_time - datetime.timedelta(minutes=30)
    near_union_end = union_time + datetime.timedelta(minutes=30)

    assert type(near_union_start) is pd.Timestamp

    assert isinstance(df_m3.index, pd.DatetimeIndex)
    assert isinstance(resample_df_m3.index, pd.DatetimeIndex)

    assert union_time in df_m3.index
    assert union_time in resample_df_m3.index, \
        f'AS {resample_df_m3[(near_union_start <= resample_df_m3.index) & (resample_df_m3.index <= near_union_end)]}'

    real_row = df_m3.loc[union_time].to_numpy()
    resample_row = resample_df_m3.loc[union_time].to_numpy()

    log.info(real_row)
    log.info(resample_row)

    assert np.all(np.isclose(real_row, resample_row))
