import datetime

import numpy as np
import pandas as pd

from src.logger import log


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
    adx = mtf_rendered.m1_ind["ADX_H4"]
    pdi = mtf_rendered.m1_ind["+DI_H4"]
    mdi = mtf_rendered.m1_ind["-DI_H4"]
    first, second = mtf_ttt1.closest(mtf_ttt1.h4_target)
    log.info(f'{first} {second}')
    assert pdi[first]
    assert pdi[first] != pdi[second]
    assert mtf_rendered.native["h4"]["+DI"][mtf_ttt1.h4_target] == pdi[second]
    assert mtf_rendered.native["h4"]["ADX"][mtf_ttt1.h4_target] == adx[second]
    assert mtf_rendered.native["h4"]["-DI"][mtf_ttt1.h4_target] == mdi[second]
    assert pdi[second] > mdi[second]
    assert pdi[second] > 17

    assert float(pdi[second]) > float(adx[second])
    assert float(adx[second]) > float(mdi[second])
    return
    assert pdi[mtf_ttt1.h4_target] > mdi[mtf_ttt1.h4_target]

    can_search_lower_long_near = mtf_ttt1.near(mtf_rendered.can_search_lower_long, datetime.timedelta(hours=1))
    assert not np.sum(can_search_lower_long_near)
    return
    entry_tf_long_raw_near = mtf_ttt1.near(mtf_rendered.entry_tf_long_raw, datetime.timedelta(hours=1))
    any_long = np.sum(~pd.isna(entry_tf_long_raw_near))
    log.info(entry_tf_long_raw_near)
    assert any_long

def test_h1_target1_equal(mtf_rendered, mtf_ttt1):
    adx, minus, plus = (mtf_rendered.m1_ind['ADX_H1'].iloc[mtf_ttt1.target_index],
                        mtf_rendered.m1_ind['-DI_H1'].iloc[mtf_ttt1.target_index],
                        mtf_rendered.m1_ind['+DI_H1'].iloc[mtf_ttt1.target_index])
    log.info(f'{adx, minus, plus}')
    assert plus > adx
    assert adx > minus

    assert mtf_rendered.can_search_lower_long.__len__() == mtf_rendered.l
    can_search_lower_long = mtf_rendered.can_search_lower_long.iloc[mtf_ttt1.target_index]
