from __future__ import annotations

import datetime
from dataclasses import dataclass
from typing import Optional, Union, Dict

import numpy as np
import pandas as pd
import pytz

TimestampLike = Union[pd.Timestamp, str]

msk = pytz.FixedOffset(180)

class TimeTargetTransform:
    TF_RULES: Dict[str, str] = {
        "h4": "4H",
        "h2": "2H",
        "h1": "1H",
        "m45": "45T",
        "m30": "30T",
        "m15": "15T",
        "m7": "7T",
        "m5": "5T",
        "m1": "1T",
    }

    def __init__(self, target: TimestampLike, *, timeframe: str = 'H1', df_m1: Optional[pd.DataFrame] = None):
        self.target = pd.Timestamp(target)
        self.timeframe = timeframe.lower()
        self.df_m1 = df_m1

        if self.timeframe not in self.TF_RULES:
            raise ValueError(f"Unknown timeframe '{timeframe}'. Allowed: {list(self.TF_RULES.keys())}")

        # Алиасы на все TF
        self.h4_target = self.time_transform("h4")
        self.h2_target = self.time_transform("h2")
        self.h1_target = self.time_transform("h1")
        self.m45_target = self.time_transform("m45")
        self.m30_target = self.time_transform("m30")
        self.m15_target = self.time_transform("m15")
        self.m7_target = self.time_transform("m7")
        self.m5_target = self.time_transform("m5")

        self.target_index: Optional[int] = None
        if self.df_m1 is not None:
            if self.target > self.df_m1.index[-1]:
                raise Exception("недостаточно котировок")
            # индекс target в df_m1 (если exact match). Если нет exact, попробуем nearest назад.
            if self.target in self.df_m1.index:
                self.target_index = int(np.where(self.df_m1.index == self.target)[0][0])
                # self.h4_target_index = int(np.where(self.df_m1.index == self.h4_target)[0][0])
            else:
                raise ValueError()

    def closest(self, target):
        pos = self.df_m1.index.searchsorted(target, side="left")
        pos2 = self.df_m1.index.searchsorted(target, side="right") - 1
        return (self.df_m1.index[pos2] if pos2 >= 0 else None,
                self.df_m1.index[pos] if pos < len(self.df_m1.index) else None)

    def near(self, df, delta):
        start, end = self.to_start_end(delta)
        return self.cut_dataframe(df, start, end)

    @staticmethod
    def to_utc(ts):
        if ts is None:
            return None
        ts = pd.to_datetime(ts, utc=True, errors='coerce')
        if pd.isna(ts):
            raise ValueError("Невозможно распарсить дату/время.")
        return ts
    @classmethod
    def cut_dataframe(cls, df, start, end):
        ts_start = cls.to_utc(start)
        ts_end = cls.to_utc(end)

        if ts_start is not None:
            df = df[df.index >= ts_start]
        if ts_end is not None:
            df = df[df.index <= ts_end]

        if df.empty:
            raise ValueError("Нет данных M1 в указанном диапазоне.")
        return df

    def to_start_end(self, delta):
        return self.target - delta, self.target + delta

    @classmethod
    def last_day_start_end(cls, df):
        return cls(df.index[-1]).day_start_end()

    def day_start_end(self):
        day_start = self.target.to_pydatetime().replace(minute=0, hour=0)
        day_end = day_start + datetime.timedelta(days=1)
        return day_start, day_end

    def time_transform(self, to_: str) -> pd.Timestamp:
        to_ = to_.lower()
        if to_ not in self.TF_RULES:
            raise ValueError(f"Unknown timeframe '{to_}'. Allowed: {list(self.TF_RULES.keys())}")

        rule = self.TF_RULES[to_]

        out = self.target.floor(rule)
        return out
