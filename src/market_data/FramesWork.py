# src/algorithms/FramesWork.py
from __future__ import annotations

from typing import Dict, Iterable, Optional
import pandas as pd
import talib as ta


class FramesWork:
  _RESAMPLE_RULES = dict(
    m3='3T',
    m5='5T',
    m15='15T',
    h1='1H',
  )

  @staticmethod
  def cross_up(a: pd.Series, b: pd.Series) -> pd.Series:
    return (a.shift(1) <= b.shift(1)) & (a > b)

  @staticmethod
  def cross_down(a: pd.Series, b: pd.Series) -> pd.Series:
    return (a.shift(1) >= b.shift(1)) & (a < b)

  @staticmethod
  def adx(df: pd.DataFrame, n=14) -> pd.Series:
    return pd.Series(ta.ADX(df['high'], df['low'], df['close'], timeperiod=n), index=df.index, name='ADX')

  @classmethod
  def dmi(cls, df: pd.DataFrame, n=14):
    plus = pd.Series(ta.PLUS_DI(df['high'], df['low'], df['close'], timeperiod=n), index=df.index, name='+DI')
    minus = pd.Series(ta.MINUS_DI(df['high'], df['low'], df['close'], timeperiod=n), index=df.index, name='-DI')
    adx = cls.adx(df, n)
    return pd.DataFrame({
      "+DI": plus,
      "-DI": minus,
      "ADX": adx,
    }, index=df.index)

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
    self.df_m1 = df_m1

  @classmethod
  def resolve_rule(cls, rule):
    rule = rule.lower()
    digits = ''
    tfs = ''
    for r in rule:
      if r.isdigit():
        digits += r
      else:
        tfs += r
    tfr = {
      'm': 'T',
      'h': 'H'
    }
    return digits + tfr[tfs]

  def m1_to(self, rule):
    return self._m1_to(self.df_m1, rule)

  @classmethod
  def resample(cls, df, rule):
    return cls._m1_to(df, rule)

  @classmethod
  def resample_left_right(cls, df, rule):
    return df.resample(cls.resolve_rule(rule), closed='left', label='right').agg({
      'open': 'first',
      'high': 'max',
      'low': 'min',
      'close': 'last',
      'volume': 'sum',
    }).dropna(subset=['open', 'high', 'low', 'close'])

  @classmethod
  def _m1_to(cls, df_m1: pd.DataFrame, rule: str) -> pd.DataFrame:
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
      df.resample(cls.resolve_rule(rule), label='left', closed='left')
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
