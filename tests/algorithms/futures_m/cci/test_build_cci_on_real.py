import numpy as np
import pandas as pd
import talib as ta

from src.logger import log
from test_consts import h1_target


def test_cci_on_real(real_df_h1, resample_df_h1):
    cci_h1 = pd.Series(ta.CCI(real_df_h1['high'], real_df_h1['low'], real_df_h1['close'], timeperiod=20), index=real_df_h1.index)
    target_cci = cci_h1.loc[h1_target]
    assert np.isclose(target_cci, 262.29 , atol=0.5)


    resample_cci_h1 = pd.Series(ta.CCI(resample_df_h1['high'], resample_df_h1['low'], resample_df_h1['close'], timeperiod=20),
                       index=resample_df_h1.index)
    target_resample_cci = resample_cci_h1.loc[h1_target]
    log.info(resample_cci_h1)
    assert np.isclose(target_resample_cci, 262.29, atol=0.5)