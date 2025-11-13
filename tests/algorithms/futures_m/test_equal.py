from multiprocessing.context import assert_spawning

import numpy as np
import pandas as pd

from src.logger import log


def test_real_h1_and_resample(real_df_h1, resample_df_h1, futures_m_rendered):
    # pd.merge()
    # count = np.sum(np.isclose(real_df_h1, resample_df_h1))
    common_indexes = real_df_h1.index.intersection(resample_df_h1.index)

    log.info(len(real_df_h1))
    log.info(len(resample_df_h1))
    log.info(len(common_indexes))



    assert np.all(np.isclose(real_df_h1.loc[common_indexes], real_df_h1.loc[common_indexes]))

    real_diff_part = real_df_h1.index.difference(resample_df_h1.index)
    log.info(real_diff_part)

    log.info('----------')

    resample_diff_part = resample_df_h1.index.difference(real_df_h1.index)
    log.info(resample_diff_part)

    log.info(len(real_diff_part))
    log.info(len(resample_diff_part))

    assert len(resample_df_h1.index.symmetric_difference(real_df_h1.index)) == len(real_diff_part) + len(resample_diff_part)
