import datetime

import pandas as pd


def to_utc(ts):
    if ts is None:
        return None
    ts = pd.to_datetime(ts, utc=True, errors='coerce')
    if pd.isna(ts):
        raise ValueError("Невозможно распарсить дату/время.")
    return ts

def to_start_end(ts: pd.Timestamp):
    day_start = ts.to_pydatetime().replace(minute=0, hour=0)
    day_end = day_start + datetime.timedelta(days=1)
    return day_start, day_end

def cut_dataframe(df, start, end):
    ts_start = to_utc(start)
    ts_end = to_utc(end)

    if ts_start is not None:
        df = df[df.index >= ts_start]
    if ts_end is not None:
        df = df[df.index <= ts_end]

    if df.empty:
        raise ValueError("Нет данных M1 в указанном диапазоне.")
    return df