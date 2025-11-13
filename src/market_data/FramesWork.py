# src/algorithms/FramesWork.py
from __future__ import annotations

from typing import Dict, Iterable, Optional
import pandas as pd


class FramesWork:

    _RESAMPLE_RULES = dict(
        m3='3T',
        m5='5T',
        m15='15T',
        h1='1H',
    )
    @staticmethod
    def check_frame_step(df: pd.DataFrame, expected_freq: str):
        """
        Проверяет, что DataFrame имеет шаг expected_freq.
        Если неправильных интервалов больше, чем правильных — raise.
        Иначе возвращает True/False.
        """
        if df.empty:
            raise ValueError("DataFrame пустой.")

        if not isinstance(df.index, pd.DatetimeIndex):
            raise TypeError("Индекс должен быть DatetimeIndex.")

        diffs = df.index.to_series().diff().dropna()

        if diffs.empty:
            return True  # 1 строка — нормально

        expected = pd.to_timedelta(expected_freq)

        # булев массив: какие интервалы правильные
        correct_mask = diffs == expected

        num_correct = correct_mask.sum()
        num_wrong = (~correct_mask).sum()

        # если неправильных интервалов больше — явно битый фрейм → исключение
        if num_wrong > num_correct:
            raise ValueError(
                f"Слишком много неверных интервалов: {num_wrong} неверных против {num_correct} верных. "
                f"Ожидался шаг {expected_freq}."
            )

        # иначе просто возвращаем, ок или не ок (но без фатальной ошибки)
        return num_wrong == 0

    def __init__(
        self,
        df_m1: pd.DataFrame
    ):
        # 1) Нормализация всех входных фреймов
        self.df_m1 = df_m1
        self.df_m3 = self.m1_to('3T')
        self.df_m5 = self.m1_to('5T')
        self.df_m15 = self.m1_to('15T')
        self.df_h1 = self.m1_to('1H')

        self.frames: Dict[str, pd.DataFrame] = dict(
            m1=self.df_m1,
            m3=self.df_m3,
            m5=self.df_m5,
            m15=self.df_m15,
            h1=self.df_h1,
        )
    def m1_to(self, rule):
        return self._m1_to(self.df_m1, rule)

    @staticmethod
    def _m1_to(df_m1: pd.DataFrame, rule: str) -> pd.DataFrame:
        """
        Конвертирует минутные свечи (M1) в трёхминутные (M3).

        Требования к df_m1:
          - индекс: DatetimeIndex (желательно с tz='UTC')
          - колонки: open, high, low, close
          - volume опциональна (если нет — будет заполнена нулями)

        Возвращает:
          DataFrame с теми же колонками, агрегированный по 3 минутам:
            open  -> first
            high  -> max
            low   -> min
            close -> last
            volume -> sum
          label='right', closed='right':
            свеча с меткой 10:03 включает интервал (10:00..10:03]
        """
        if df_m1 is None or df_m1.empty:
            return pd.DataFrame(columns=['open', 'high', 'low', 'close', 'volume'])

        df = df_m1.copy()

        # гарантируем DatetimeIndex
        if not isinstance(df.index, pd.DatetimeIndex):
            if 'time' in df.columns:
                idx = pd.to_datetime(df['time'], utc=True, errors='coerce')
                df = df.loc[~idx.isna()].copy()
                df.index = idx[~idx.isna()]
                df.drop(columns=['time'], inplace=True)
            else:
                raise ValueError("df_m1: нужен DatetimeIndex или колонка 'time'")

        # к UTC на всякий случай
        if df.index.tz is None:
            df.index = df.index.tz_localize('UTC')
        else:
            df.index = df.index.tz_convert('UTC')

        # обязательные колонки
        for c in ('open', 'high', 'low', 'close'):
            if c not in df.columns:
                raise ValueError(f"df_m1: нет колонки '{c}'")
            df[c] = df[c].astype(float)

        if 'volume' not in df.columns:
            df['volume'] = 0.0
        else:
            df['volume'] = df['volume'].astype(float)

        df = df.sort_index()
        df = df[~df.index.duplicated(keep='last')]

        # сам ресемпл в M3
        df_new = (
            df.resample(rule, label='left', closed='left')
            .agg({
                'open': 'first',
                'high': 'max',
                'low': 'min',
                'close': 'last',
                'volume': 'sum',
            })
            .dropna(subset=['open', 'high', 'low', 'close'])
        )

        return df_new