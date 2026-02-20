
import os
from os.path import abspath, dirname
from pathlib import Path

import pandas as pd

sandbox_token = "t.uL7bQIC2J9LXce2HVK_QvKFU0wDb0jEgP34EJvnwVNb497JtGuXjUghQgNCO-u7Qfy2P5m792F4ClCRv7VV6uw"

cny_figi = "FUTCNY122500"



candles_data = Path(abspath(os.path.join(dirname(__file__), 'data')))

plot_data = candles_data / 'plot'
crh2026_data = candles_data / 'crh2026_data'
svh2026_data = candles_data / 'svh2026_data'
cny_data = candles_data / 'cny_data'

crh2026_file_path_1min = crh2026_data / 'crh2026.1min.csv'
crh2026_figi = "FUTCNY032600"

svh2026_file_path_1min = svh2026_data / 'svh2026.1min.csv'
svh2026_figi = "FUTSILV03260"

gdh2026_file_path_1min = candles_data / 'gdh2026_data' / 'gdh2026.1min.csv'
gdh2026_figi = "FUTGOLD03260"


cny_file_path_1min = cny_data / 'cny12.25.1min.csv'
cny_file_path_3min = cny_data / 'cny12.25.3min.csv'
cny_file_path_5min = cny_data / 'cny12.25.5min.csv'
cny_file_path_15min = cny_data / 'cny12.25.15min.csv'
cny_file_path_1h = cny_data / 'cny12.25.1h.csv'

