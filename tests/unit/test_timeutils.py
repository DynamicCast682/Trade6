import numpy as np
import pandas as pd

from fixtures.mtf import h1_target1
from src.logger import log
from utils.timeutils import TimeTargetTransform


def test_time_transform():
    random_target = h1_target1.to_pydatetime().replace(hour=6, minute=1)
    ttt = TimeTargetTransform(random_target, 'H1')
    assert ttt.h1_target == random_target.replace(minute=0), ttt.h1_target

def test_timezone(mtf_ttt1):
    ts = mtf_ttt1.h4_target
    idx = mtf_ttt1.df_m1.index
    print("h4_target:", ts)
    print("exists:", ts in idx)

    pos = idx.searchsorted(ts, side="left")
    print("next:", idx[pos] if pos < len(idx) else None)

    pos2 = idx.searchsorted(ts, side="right") - 1
    print("prev:", idx[pos2] if pos2 >= 0 else None)
    # w = int(mtf_ttt1.df_m1.index.get_loc(mtf_ttt1.h4_target))
    # assert mtf_ttt1.h4_target in mtf_ttt1.df_m1.index
    # tzinfo = mtf_ttt1.h4_target.tzinfo
    # tzinfo2 = mtf_ttt1.df_m1.index.dtype
    # log.info(tzinfo)
    # log.info(tzinfo2)

def test_target_index(mtf):
    target = h1_target1
    assert target in mtf.df_m1.index
    assert mtf.df_m1['close'][target]
    log.info(mtf.df_m1.index.dtype)
    log.info(target.tzinfo)
    w = np.where(mtf.df_m1.index == target)[0]

    log.info(mtf.df_m1.index)
    log.info(target)
    log.info(w)
    assert len(w) != 0
    ttt = TimeTargetTransform(h1_target1, 'H1', mtf.df_m1)

def test_last_day(mtf):
    t = mtf.df_m1.index[-1].to_pydatetime()
    TimeTargetTransform(t, df_m1=mtf.df_m1)
    log.info(t)