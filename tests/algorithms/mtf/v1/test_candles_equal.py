from math import isclose

import numpy as np

from src.logger import log


def test_h1_target1_equal(mtf_rendered, mtf_ttt1):
    close = float(mtf_rendered.df_m1['close'][mtf_ttt1.h1_target])
    log.info(close)
    assert 11.300 < close < 11.500, close

def test_mtf_fct1_equal(mtf_rendered, mtf_fct1):
    df_h1 = mtf_rendered.frames['h1']
    assert isclose(mtf_rendered.df_m1['close'][mtf_fct1.target], 11.159)
    assert isclose(df_h1['close'][mtf_fct1.h1_target], 11.164)


    plus, minus, adx = mtf_rendered._dmi(mtf_rendered.frames["h1"], mtf_rendered.params.dmi_n)
    adx1 = adx.to_numpy()
    adx2 = mtf_rendered.native['h1']['ADX'].to_numpy()
    assert np.all(np.isclose(adx1, adx2, equal_nan=True))

    # return
    assert isclose(mtf_rendered.native['h1']['ADX'][mtf_fct1.h1_target], 27.0198, abs_tol=0.1) # 35.347836099659794
    assert isclose(mtf_rendered.native['h1']['+DI'][mtf_fct1.h1_target], 12.9102, abs_tol=0.1) # 51.825011492704235
    assert isclose(mtf_rendered.native['h1']['-DI'][mtf_fct1.h1_target], 22.6063, abs_tol=0.1) # 10.602746064062169
