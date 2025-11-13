import numpy as np

from src.logger import log


def test_get_orders(futures_m):
    orders = futures_m.get_orders()
    log.info(orders)

def futures_m_ohlc_bug(futures_m):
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

# async def test_futures_m_ohlc_bug_sdk():
#     candles =

