from fixtures.real_frames import get_frame
from src.algorithms.CascadingDMI.CascadingDMI import CascadingDMIvbt
from test_consts import svh2026_file_path_1min


async def test_vectorbt():
  strat = CascadingDMIvbt()
  base_ohlc = await get_frame(svh2026_file_path_1min)
  pf = strat.backtest_vectorbt(base_ohlc, fees=0.0005, slippage=0.0001, init_cash=10000, freq="3min")
  print(pf.stats())
  pf.plot().show()