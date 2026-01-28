from algorithms.mtf.timecodes import h1_target1
from src.logger import log


def test_h1_target1_equal(mtf_rendered):
    close = float(mtf_rendered.df_m1['close'][h1_target1])
    log.info(close)
    assert 11.300 < close < 11.500, close