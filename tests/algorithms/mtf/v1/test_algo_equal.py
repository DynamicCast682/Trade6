import datetime
from math import isclose

import numpy as np
import pandas as pd

from src.logger import log
from utils.timeutils import TimeTargetTransform


def test_check_m1_ind(mtf_rendered):
    log.info(mtf_rendered.m1_ind)

def test_algo(mtf_rendered):
    log.info(mtf_rendered.is_tf_close_map['h4'].sum())
    # log.info(ar[~np.isnan(ar)])
    en = mtf_rendered.entry_tf_long[~pd.isna(mtf_rendered.entry_tf_long)]
    log.info(en)
    log.info(len(en))

def test_raw_build(mtf_rendered):
    ...
def test_raw_long_ttt1(mtf_rendered, mtf_ttt1):
    ...

def test_h1_target1_equal(mtf_rendered, mtf_ttt1):
    adx, minus, plus = (mtf_rendered.m1_ind['ADX_H1'].iloc[mtf_ttt1.target_index],
                        mtf_rendered.m1_ind['-DI_H1'].iloc[mtf_ttt1.target_index],
                        mtf_rendered.m1_ind['+DI_H1'].iloc[mtf_ttt1.target_index])
    log.info(f'{adx, minus, plus}')
    assert plus > adx
    assert adx > minus

    assert mtf_rendered.can_search_lower_long.__len__() == mtf_rendered.l
    adx_h4, minus_h4, plus_h4 = (mtf_rendered.m1_ind['ADX_H4'][mtf_ttt1.h4_target],
                                 mtf_rendered.m1_ind['-DI_H4'][mtf_ttt1.h4_target],
                                 mtf_rendered.m1_ind['+DI_H4'][mtf_ttt1.h4_target])
    log.info(mtf_ttt1.h4_target)
    assert mtf_ttt1.h4_target == TimeTargetTransform.to_msk(pd.to_datetime("2025-12-29 16:00", utc=False))
    assert
    assert 20 < float(plus_h4) < 22
