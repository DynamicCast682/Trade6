
import os
from os.path import abspath, dirname
from pathlib import Path

import pandas as pd

sandbox_token = "t.uL7bQIC2J9LXce2HVK_QvKFU0wDb0jEgP34EJvnwVNb497JtGuXjUghQgNCO-u7Qfy2P5m792F4ClCRv7VV6uw"

cny_data = Path(abspath(os.path.join(dirname(__file__), 'cny_data')))

cny_figi = "FUTCNY122500"

cny_file_path_1min = cny_data / 'cny12.25.1min.csv'
cny_file_path_3min = cny_data / 'cny12.25.3min.csv'
cny_file_path_5min = cny_data / 'cny12.25.5min.csv'
cny_file_path_15min = cny_data / 'cny12.25.15min.csv'
cny_file_path_1h = cny_data / 'cny12.25.1h.csv'

near_first_h1_target = pd.to_datetime("2024-10-07 12:00", utc=True)
h1_target = pd.to_datetime("2025-10-16 12:00", utc=True)
m15_target = pd.to_datetime("2025-10-16 12:15", utc=True)
m3_target = pd.to_datetime("2025-10-16 12:18", utc=True)
