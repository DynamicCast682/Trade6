from src.logger import log
from src.market_data.FramesWork import FramesWork


def test_cci_with_right_resample_hands(real_df_h1, real_df_m1):

    resample_df = (
        real_df_m1.resample('1H', label='left', closed='right')
        .agg({
            'open': 'first',
            'high': 'max',
            'low': 'min',
            'close': 'last',
            'volume': 'sum',
        })
        .dropna(subset=['open', 'high', 'low', 'close'])
    )
    log.info(resample_df.iloc[0])
    # log.info()