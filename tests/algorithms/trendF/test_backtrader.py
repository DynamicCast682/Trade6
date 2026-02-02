import pandas as pd

from fixtures.real_frames import get_frame
from src.algorithms.TrendFollowing.TrendFollowing import backtest_kama_trend_following
from src.logger import log
from test_consts import svh2026_file_path_1min, cny_file_path_1min, crh2026_file_path_1min


async def test_run():
    ohlc = await get_frame(crh2026_file_path_1min)
    df_minute = ohlc
    # df_minute.index = pd.to_datetime(df_minute.index)  # обязательно
    pf, base = backtest_kama_trend_following(df_minute, base_tf="15T", long_tf="4H")
    print(pf.stats())
    pf.plot().show()