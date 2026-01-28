from typing import Optional, Dict

import pandas as pd
import talib as ta

from src.market_data.FramesWork import FramesWork


class FuturesM:
    def __init__(self, df_m1, **kwargs):
        self.frames_work = FramesWork(df_m1)

        self.df_m1 = df_m1

        self.df_m3 = self.frames_work.m1_to('3T')
        self.df_m5 = self.frames_work.m1_to('5T')
        self.df_m15 = self.frames_work.m1_to('15T')
        self.df_h1 = self.frames_work.m1_to('1H')

        self.frames: Dict[str, pd.DataFrame] = dict(
            m1=self.df_m1,
            m3=self.df_m3,
            m5=self.df_m5,
            m15=self.df_m15,
            h1=self.df_h1,
        )

        self.trade_side = kwargs.get('trade_side', 'short')
        self.tick_buffer = float(kwargs.get('tick_buffer', 0.0))


        self.price = self.df_m1['close']

        self.m1_ind = None    # индикаторы в M1 (ffill), DataFrame
        self.native = {}      # индикаторы на нативных ТФ (без ffill) для стопов/фин. выходов
        self.signals: Optional[pd.DataFrame] = None
        self._computed = False
        self._signals_built = False

        self.cci_h1 = None
        self.cci_ma_h1 = None
        self.cci_m15 = None
        self.cci_ma_m15 = None
        self.cci_m3 = None
        self.cci_ma_m3 = None

        self.plus_m15, self.minus_m15, self.adx_m15 = None, None, None
        self.plus_m3, self.minus_m3, self.adx_m3 = None, None, None

        self.plus_h1, self.minus_h1, self.adx_h1 = None, None, None
        self.plus_m1, self.minus_m1, self.adx_m1 = None, None, None

        # Для стопов (серии open на событиях пересечений)
        self.m3_up_cross_above0_open = None
        self.m1_up_cross_above0_open = None
        self.m3_down_cross_below0_open = None
        self.m1_down_cross_below0_open = None

    # ---------- ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ----------
    @staticmethod
    def _resample_ohlcv(df: pd.DataFrame, rule: str) -> pd.DataFrame:
        return df.resample(rule, label='right', closed='right').agg({
            'open': 'first', 'high': 'max', 'low': 'min', 'close': 'last', 'volume': 'sum'
        }).dropna()

    @staticmethod
    def _cci(df: pd.DataFrame, n=20) -> pd.Series:
        # TA-Lib CCI использует typical price (hlc3) внутри — соответствует Pinescript
        return pd.Series(ta.CCI(df['high'], df['low'], df['close'], timeperiod=n), index=df.index, name='CCI')

    @staticmethod
    def _ma(s: pd.Series, n=14, name='MA') -> pd.Series:
        return s.rolling(n).mean().rename(name)

    @staticmethod
    def _adx(df: pd.DataFrame, n=14) -> pd.Series:
        return pd.Series(ta.ADX(df['high'], df['low'], df['close'], timeperiod=n), index=df.index, name='ADX')

    @staticmethod
    def _dmi(df: pd.DataFrame, n=14):
        plus = pd.Series(ta.PLUS_DI(df['high'], df['low'], df['close'], timeperiod=n), index=df.index, name='+DI')
        minus = pd.Series(ta.MINUS_DI(df['high'], df['low'], df['close'], timeperiod=n), index=df.index, name='-DI')
        adx = FuturesM._adx(df, n)
        return plus, minus, adx

    def _to_m1(self, s: pd.Series) -> pd.Series:
        return s.reindex(self.df_m1.index, method='ffill')

    @staticmethod
    def _cross_up(a: pd.Series, b: pd.Series) -> pd.Series:
        return (a.shift(1) <= b.shift(1)) & (a > b)

    @staticmethod
    def _cross_down(a: pd.Series, b: pd.Series) -> pd.Series:
        return (a.shift(1) >= b.shift(1)) & (a < b)

    # ---------- ЕДИНОКРАТНЫЙ РАСЧЁТ ИНДИКАТОРОВ ----------
    def compute_all(self, cci_n: int = 20, cci_ma_n: int = 14, dmi_n: int = 14):
        self.frames = dict(m1=self.df_m1, m3=self.df_m3, m15=self.df_m15, h1=self.df_h1)

        # Индикаторы на H1/M15/M3
        self.cci_h1 = self._cci(self.df_h1, cci_n)
        self.cci_ma_h1 = self._ma(self.cci_h1, cci_ma_n, 'CCI_MA_H1')

        self.cci_m15 = self._cci(self.df_m15, cci_n)
        self.cci_ma_m15 = self._ma(self.cci_m15, cci_ma_n, 'CCI_MA_M15')

        self.cci_m3 = self._cci(self.df_m3, cci_n)
        self.cci_ma_m3 = self._ma(self.cci_m3, cci_ma_n, 'CCI_MA_M3')

        self.plus_m15, self.minus_m15, self.adx_m15 = self._dmi(self.df_m15, dmi_n)
        self.plus_m3,  self.minus_m3,  self.adx_m3  = self._dmi(self.df_m3,  dmi_n)

        self.plus_h1, self.minus_h1, self.adx_h1 = self._dmi(self.df_h1, dmi_n)
        self.plus_m1, self.minus_m1, self.adx_m1 = self._dmi(self.df_m1, dmi_n)

        # Индикаторы на M1 (ffill)
        cci_m1_native = self._cci(self.df_m1, cci_n)
        cci_ma_m1_native = self._ma(cci_m1_native, cci_ma_n, 'CCI_MA_M1')

        self.m1_ind = pd.DataFrame({
            # H1
            'CCI_H1': self._to_m1(self.cci_h1),
            'CCI_MA_H1': self._to_m1(self.cci_ma_h1),
            '+DI_H1': self._to_m1(self.plus_h1),
            '-DI_H1': self._to_m1(self.minus_h1),
            'ADX_H1': self._to_m1(self.adx_h1),
            # M15
            'CCI_M15': self._to_m1(self.cci_m15),
            'CCI_MA_M15': self._to_m1(self.cci_ma_m15),
            '+DI_M15': self._to_m1(self.plus_m15),
            '-DI_M15': self._to_m1(self.minus_m15),
            'ADX_M15': self._to_m1(self.adx_m15),
            # M3
            'CCI_M3': self._to_m1(self.cci_m3),
            'CCI_MA_M3': self._to_m1(self.cci_ma_m3),
            '+DI_M3': self._to_m1(self.plus_m3),
            '-DI_M3': self._to_m1(self.minus_m3),
            'ADX_M3': self._to_m1(self.adx_m3),
            # M1 (нативные — без ffill)
            'CCI_M1': cci_m1_native,
            'CCI_MA_M1': cci_ma_m1_native,
            '+DI_M1': self.plus_m1,
            '-DI_M1': self.minus_m1,
            'ADX_M1': self.adx_m1,
        }, index=self.df_m1.index)

        # Нативные индикаторы (без ffill) — для стопов и финального выхода
        # --- Нативные индикаторы для панелей/стопов ---
        self.native = {
            'h1': {'CCI': self.cci_h1, 'CCI_MA': self.cci_ma_h1, '+DI': self.plus_h1, '-DI': self.minus_h1, 'ADX': self.adx_h1},
            'm15': {'CCI': self.cci_m15, 'CCI_MA': self.cci_ma_m15, '+DI': self.plus_m15, '-DI': self.minus_m15, 'ADX': self.adx_m15},
            'm3': {'CCI': self.cci_m3, 'CCI_MA': self.cci_ma_m3, '+DI': self.plus_m3, '-DI': self.minus_m3, 'ADX': self.adx_m3},
            'm1': {'CCI': cci_m1_native, 'CCI_MA': cci_ma_m1_native, '+DI': self.plus_m1, '-DI': self.minus_m1, 'ADX': self.adx_m1},
        }

        self._computed = True
        self._signals_built = False

    # ---------- ПОСТРОЕНИЕ СИГНАЛОВ ПО НОВОМУ ТЗ ----------
    def build_signals(self):
        if not self._computed:
            raise RuntimeError("Сначала вызовите compute_all().")

        df_m1 = self.frames['m1']
        df_m3 = self.frames['m3']
        ind = self.m1_ind

        # H1 тренд (как в ТЗ: CCI ниже MA или ниже 0 / выше MA или выше 0)
        self.down_trend_h1 = (ind['CCI_H1'] < ind['CCI_MA_H1']) | (ind['CCI_H1'] < 0)
        self.up_trend_h1   = (ind['CCI_H1'] > ind['CCI_MA_H1']) | (ind['CCI_H1'] > 0)

        # M15 фильтр (обновлён!)
        self.m15_down = (ind['CCI_M15'] < 0) & (ind['CCI_M15'] < ind['CCI_MA_M15'])
        self.m15_up   = (ind['CCI_M15'] > 0) & (ind['CCI_M15'] > ind['CCI_MA_M15'])

        self.adx_m15_between_minus_m15_plus_m15 = ind['ADX_M15'].between(ind['-DI_M15'], ind['+DI_M15'])
        self.adx_m3_between_minus_m3_plus_m3 = ind['ADX_M3'].between(ind['-DI_M3'],  ind['+DI_M3'])

        self.dmi_ok = self.adx_m15_between_minus_m15_plus_m15 & self.adx_m3_between_minus_m3_plus_m3


        self.adx_more_minus_m3 = ind['ADX_M3'] > ind['-DI_M3']
        self.adx_more_minus_m15 = ind['ADX_M15'] > ind['-DI_M15']
        self.adx_more_minus = self.adx_more_minus_m3 & self.adx_more_minus_m15

        self.adx_more_plus_m3 = ind['ADX_M3'] > ind['+DI_M3']
        self.adx_more_plus_m15 = ind['ADX_M15'] > ind['+DI_M15']
        self.adx_more_plus = self.adx_more_plus_m3 & self.adx_more_plus_m15


        self.between_or_more_short = self.dmi_ok | self.adx_more_minus
        self.between_or_more_long = self.dmi_ok | self.adx_more_plus

        # M3 триггеры (на M1 ffill)
        cci_m3    = ind['CCI_M3']
        cci_ma_m3 = ind['CCI_MA_M3']

        cross0_dn_m3 = (cci_ma_m3.shift(1) > 0) & (cci_ma_m3 <= 0)   # MA ↓ через 0
        cross0_up_m3 = (cci_ma_m3.shift(1) < 0) & (cci_ma_m3 >= 0)   # MA ↑ через 0
        cci_x_ma_dn_m3 = (cci_m3.shift(1) > cci_ma_m3.shift(1)) & (cci_m3 <= cci_ma_m3)  # CCI ↓ через MA
        cci_x_ma_up_m3 = (cci_m3.shift(1) < cci_ma_m3.shift(1)) & (cci_m3 >= cci_ma_m3)  # CCI ↑ через MA

        # Входы по ТЗ
        self.entry_short = self.down_trend_h1 & self.m15_down & self.between_or_more_short & (
            cross0_dn_m3 | ((cci_ma_m3 < 0) & cci_x_ma_dn_m3)
        )
        self.entry_long  = self.up_trend_h1   & self.m15_up   & self.between_or_more_long & (
            cross0_up_m3 | ((cci_ma_m3 > 0) & cci_x_ma_up_m3)
        )

        # вход только на закрытиях M3
        is_m3_close = df_m1.index.isin(df_m3.index)
        self.entry_short &= is_m3_close
        self.entry_long  &= is_m3_close

        # Частичные выходы (M1) — направление по ТЗ
        cci_ma_m1: pd.Series = ind['CCI_MA_M1']
        # SHORT: закрываем частями, когда CCI_MA_M1 пересекает 0 снизу-вверх
        tp_short_1 = (cci_ma_m1.shift(1) < 0) & (cci_ma_m1 >= 0)
        # LONG: закрываем частями, когда CCI_MA_M1 пересекает 0 сверху-вниз
        tp_long_1  = (cci_ma_m1.shift(1) > 0) & (cci_ma_m1 <= 0)

        # Финальные выходы (M3)
        # SHORT: окончательное закрытие, когда CCI_MA_M3 пересекает 0 снизу-вверх
        final_short = cross0_up_m3
        # LONG : окончательное закрытие, когда CCI_MA_M3 пересекает 0 сверху-вниз
        final_long  = cross0_dn_m3

        self.signals = pd.DataFrame({
            'entry_short': self.entry_short.astype(bool),
            'entry_long':  self.entry_long.astype(bool),
            'tp_short_1':  tp_short_1.astype(bool),
            'tp_long_1':   tp_long_1.astype(bool),
            'final_short': final_short.astype(bool),
            'final_long':  final_long.astype(bool),
            'is_m3_close': is_m3_close
        }, index=df_m1.index)

        # --- Серии для стопов на нативных ТФ ---
        m3 = self.native['m3']
        m1 = self.native['m1']

        # Для шорта: первое ВОСХ. пересечение CCI vs CCI_MA И (CCI_MA > 0) — база для SL (на M3)
        m3_up_x = self._cross_up(m3['CCI'], m3['CCI_MA']) & (m3['CCI_MA'] > 0)
        self.m3_up_cross_above0_open = self.frames['m3']['open'][m3_up_x]

        # На M1 — для трейлинга SL после частичных выходов (предыдущее пересечение при CCI_MA > 0)
        m1_up_x = self._cross_up(m1['CCI'], m1['CCI_MA']) & (m1['CCI_MA'] > 0)
        self.m1_up_cross_above0_open = self.frames['m1']['open'][m1_up_x]

        # Для лонга: НИСХ. пересечение CCI vs CCI_MA И (CCI_MA < 0)
        m3_dn_x = self._cross_down(m3['CCI'], m3['CCI_MA']) & (m3['CCI_MA'] < 0)
        self.m3_down_cross_below0_open = self.frames['m3']['open'][m3_dn_x]

        m1_dn_x = self._cross_down(m1['CCI'], m1['CCI_MA']) & (m1['CCI_MA'] < 0)
        self.m1_down_cross_below0_open = self.frames['m1']['open'][m1_dn_x]

        self._signals_built = True