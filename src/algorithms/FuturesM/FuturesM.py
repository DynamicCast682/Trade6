from typing import Optional

import pandas as pd
import numpy as np
import vectorbt as vbt
import talib as ta

from src.algorithms.FramesWork import FramesWork


class FuturesM(FramesWork):
    """
    Обновлённая стратегия по новому ТЗ (CRZ5):
    - Все индикаторы считаются один раз в compute_all()
    - Сигналы строятся в build_signals() (шорт/лонг логика)
    - Ордера (входы, частичные выходы, финальный выход, SL) формируются в build_orders()
    - back_test() и plot_entries() используют уже посчитанные данные

    Основные изменения:
      * M5 → M3 (триггеры входа, нативные стоп-события и финальные выходы)
      * Фильтр M15 стал жёстче:
          - SHORT: CCI_M15 < 0 и CCI_M15 < CCI_MA_M15
          - LONG : CCI_M15 > 0 и CCI_M15 > CCI_MA_M15
      * Вход на M3:
          - SHORT: CCI_MA_M3 пересекает 0 сверху-вниз
                   или если CCI_MA_M3 уже < 0 → CCI_M3 пересекает CCI_MA_M3 сверху-вниз
          - LONG : CCI_MA_M3 пересекает 0 снизу-вверх
                   или если CCI_MA_M3 уже > 0 → CCI_M3 пересекает CCI_MA_M3 снизу-вверх
      * DMI-условие: одновременно на M15 И на M3
            (ADX между -DI и +DI) или (ADX > -DI)
      * Стоп-лоссы:
          - SHORT: выше open первого пересечения CCI vs CCI_MA при CCI_MA > 0 на M3
          - LONG : ниже open первого пересечения CCI vs CCI_MA при CCI_MA < 0 на M3
      * Частичные выходы на M1 при пересечениях CCI_MA_M1 с нулём (направления по ТЗ)
      * Трейлинг SL после каждого частичного закрытия переносится на предыдущее
        соответствующее пересечение CCI vs CCI_MA на M1 (как в ТЗ)
    """


    def __init__(self, df_m1, **kwargs):
        super().__init__(df_m1)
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

        # DMI условие: на М15 И на М3: (ADX между -DI и +DI) ИЛИ (ADX > -DI)
        self.dmi_ok_m15 = ind['ADX_M15'].between(ind['-DI_M15'], ind['+DI_M15']) | (ind['ADX_M15'] > ind['-DI_M15'])

        self.adx_m3_between_minus_m3_plus_m3 = ind['ADX_M3'].between(ind['-DI_M3'],  ind['+DI_M3'])
        self.dmi_ok_m3  = self.adx_m3_between_minus_m3_plus_m3  | (ind['ADX_M3']  > ind['-DI_M3'])

        self.dmi_ok = self.dmi_ok_m15 & self.dmi_ok_m3

        # M3 триггеры (на M1 ffill)
        cci_m3    = ind['CCI_M3']
        cci_ma_m3 = ind['CCI_MA_M3']

        cross0_dn_m3 = (cci_ma_m3.shift(1) > 0) & (cci_ma_m3 <= 0)   # MA ↓ через 0
        cross0_up_m3 = (cci_ma_m3.shift(1) < 0) & (cci_ma_m3 >= 0)   # MA ↑ через 0
        cci_x_ma_dn_m3 = (cci_m3.shift(1) > cci_ma_m3.shift(1)) & (cci_m3 <= cci_ma_m3)  # CCI ↓ через MA
        cci_x_ma_up_m3 = (cci_m3.shift(1) < cci_ma_m3.shift(1)) & (cci_m3 >= cci_ma_m3)  # CCI ↑ через MA

        # Входы по ТЗ
        entry_short = self.down_trend_h1 & self.m15_down & self.dmi_ok & (
            cross0_dn_m3 | ((cci_ma_m3 < 0) & cci_x_ma_dn_m3)
        )
        entry_long  = self.up_trend_h1   & self.m15_up   & self.dmi_ok & (
            cross0_up_m3 | ((cci_ma_m3 > 0) & cci_x_ma_up_m3)
        )

        # вход только на закрытиях M3
        is_m3_close = df_m1.index.isin(df_m3.index)
        entry_short &= is_m3_close
        entry_long  &= is_m3_close

        # Частичные выходы (M1) — направление по ТЗ
        cci_ma_m1 = ind['CCI_MA_M1']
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
            'entry_short': entry_short.astype(bool),
            'entry_long':  entry_long.astype(bool),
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

    # ---------- ФОРМИРОВАНИЕ ОРДЕРОВ ----------
    def build_orders(self) -> pd.DataFrame:
        if not self._computed:
            raise RuntimeError("Сначала вызовите compute_all().")
        if not self._signals_built:
            self.build_signals()

        side = self.trade_side
        sig = self.signals
        px_close = self.frames['m1']['close']
        orders = []

        def last_before(series_open_by_ts: pd.Series, t: pd.Timestamp):
            s = series_open_by_ts.loc[:t]
            return s.iloc[-1] if len(s) else np.nan

        def first_after(series_open_by_ts: pd.Series, t: pd.Timestamp):
            s = series_open_by_ts.loc[t:]
            return s.iloc[0] if len(s) else np.nan

        def first_touch_between(series: pd.Series, start_ts: pd.Timestamp, end_ts: pd.Timestamp,
                                level: float, direction: str):
            """
            Найти первое касание уровня между (start_ts, end_ts], по закрытиям.
            direction: 'above' для Short SL (price > level), 'below' для Long SL (price < level)
            """
            if np.isnan(level):
                return None
            window = series.loc[start_ts:end_ts]
            if len(window) == 0:
                return None
            # исключаем сам start_ts (считаем касания после события)
            if start_ts in window.index:
                window = window.iloc[1:]
            if direction == 'above':
                touched = window[window > level]
            else:
                touched = window[window < level]
            if len(touched):
                return touched.index[0]
            return None

        # ----- ШОРТ -----
        if side in ('short', 'both'):
            entry_ts_list = sig.index[sig['entry_short']]
            for t_entry in entry_ts_list:
                # Вход -1
                orders.append(dict(ts=t_entry, size=-1.0, price=np.nan))

                # Начальный SL: выше open первого M3 up-cross > 0 до входа, иначе ближайшего после
                stop_open = last_before(self.m3_up_cross_above0_open, t_entry)
                if np.isnan(stop_open):
                    stop_open = first_after(self.m3_up_cross_above0_open, t_entry)
                trail_sl = float(stop_open) + self.tick_buffer if not np.isnan(stop_open) else np.nan

                # Список частичных выходов (M1 up-cross 0)
                tp_idx_all = sig.index[sig['tp_short_1']]
                tp_after = tp_idx_all[tp_idx_all >= t_entry]

                # Размерности: 20% + 8 * 10%
                tp_sizes = [0.2] + [0.1] * 8

                last_event_ts = t_entry
                closed_by_sl = False

                # Последовательно обрабатываем TPs с переносом SL после каждого срабатывания
                for sz in tp_sizes:
                    # ищем следующий TP после last_event_ts
                    tp_next = tp_after[tp_after > last_event_ts]
                    if not len(tp_next):
                        break
                    tp_ts = tp_next[0]

                    # Проверяем касание SL между last_event_ts и tp_ts
                    sl_hit = first_touch_between(px_close, last_event_ts, tp_ts, trail_sl, direction='above')
                    if sl_hit is not None:
                        orders.append(dict(ts=sl_hit, size=+1.0, price=np.nan))
                        closed_by_sl = True
                        break

                    # Иначе исполняем частичный выход
                    orders.append(dict(ts=tp_ts, size=+sz, price=np.nan))
                    last_event_ts = tp_ts

                    # Перенос SL за предыдущее пересечение M1 up-cross при CCI_MA > 0
                    m1_stop_open = last_before(self.m1_up_cross_above0_open, tp_ts)
                    if not np.isnan(m1_stop_open):
                        trail_sl = float(m1_stop_open) + self.tick_buffer
                    # если нет сигнала — оставляем текущий trail_sl

                if closed_by_sl:
                    continue

                # Финальный выход (первое событие final_short после входа)
                fin_idx = sig.index[sig['final_short']]
                fin_after = fin_idx[fin_idx >= last_event_ts]
                if len(fin_after):
                    fin_ts = fin_after[0]
                    # перед финальным выходом проверяем SL
                    sl_hit = first_touch_between(px_close, last_event_ts, fin_ts, trail_sl, direction='above')
                    if sl_hit is not None:
                        orders.append(dict(ts=sl_hit, size=+1.0, price=np.nan))
                    else:
                        orders.append(dict(ts=fin_ts, size=+1.0, price=np.nan))

        # ----- ЛОНГ -----
        if side in ('long', 'both'):
            entry_ts_list = sig.index[sig['entry_long']]
            for t_entry in entry_ts_list:
                # Вход +1
                orders.append(dict(ts=t_entry, size=+1.0, price=np.nan))

                # Начальный SL: ниже open первого M3 down-cross < 0 до входа, иначе ближайшего после
                stop_open = last_before(self.m3_down_cross_below0_open, t_entry)
                if np.isnan(stop_open):
                    stop_open = first_after(self.m3_down_cross_below0_open, t_entry)
                trail_sl = float(stop_open) - self.tick_buffer if not np.isnan(stop_open) else np.nan

                # Частичные выхода (M1 down-cross 0)
                tp_idx_all = sig.index[sig['tp_long_1']]
                tp_after = tp_idx_all[tp_idx_all >= t_entry]

                # 20% + 8 * 10%
                tp_sizes = [0.2] + [0.1] * 8

                last_event_ts = t_entry
                closed_by_sl = False

                for sz in tp_sizes:
                    tp_next = tp_after[tp_after > last_event_ts]
                    if not len(tp_next):
                        break
                    tp_ts = tp_next[0]

                    # SL между last_event_ts и tp_ts
                    sl_hit = first_touch_between(px_close, last_event_ts, tp_ts, trail_sl, direction='below')
                    if sl_hit is not None:
                        orders.append(dict(ts=sl_hit, size=-1.0, price=np.nan))
                        closed_by_sl = True
                        break

                    # частичный выход
                    orders.append(dict(ts=tp_ts, size=-sz, price=np.nan))
                    last_event_ts = tp_ts

                    # Перенос SL за предыдущее пересечение M1 down-cross при CCI_MA < 0
                    m1_stop_open = last_before(self.m1_down_cross_below0_open, tp_ts)
                    if not np.isnan(m1_stop_open):
                        trail_sl = float(m1_stop_open) - self.tick_buffer

                if closed_by_sl:
                    continue

                # Финальный выход (первое событие final_long после last_event_ts)
                fin_idx = sig.index[sig['final_long']]
                fin_after = fin_idx[fin_idx >= last_event_ts]
                if len(fin_after):
                    fin_ts = fin_after[0]
                    sl_hit = first_touch_between(px_close, last_event_ts, fin_ts, trail_sl, direction='below')
                    if sl_hit is not None:
                        orders.append(dict(ts=sl_hit, size=-1.0, price=np.nan))
                    else:
                        orders.append(dict(ts=fin_ts, size=-1.0, price=np.nan))

        orders = pd.DataFrame(orders)
        if not orders.empty:
            orders = orders.sort_values('ts').reset_index(drop=True)
        return orders

    # ---------- БЭКТЕСТ ----------
    def back_test(self, orders: pd.DataFrame):
        if orders is None or orders.empty:
            raise ValueError("Передайте непустой DataFrame с ордерами (см. build_orders()).")
        pf = vbt.Portfolio.from_orders(
            close=self.price,
            size=orders['size'].values,
            price=np.full(len(orders), np.nan),  # по рынку
            freq='1min',
            init_cash=100_000,
        )
        return pf.stats()

    # ---------- ВИЗУАЛИЗАЦИЯ ----------
    def plot_entries(self, start=None, end=None):
        """
        Отрисовывает:
          Row 1:  M1 свечи + маркеры входов
          Rows 2-5:  CCI (+MA) для H1, M15, M3, M1
          Rows 6-9:  DMI (ADX, +DI, -DI) для H1, M15, M3, M1
        """
        if not self._computed:
            raise RuntimeError("Сначала вызовите compute_all().")
        if not self._signals_built:
            self.build_signals()

        import plotly.graph_objects as go
        from plotly.subplots import make_subplots
        import pandas as pd

        # --- подготовка диапазона ---
        def to_utc(ts):
            if ts is None:
                return None
            ts = pd.to_datetime(ts, utc=True, errors='coerce')
            if pd.isna(ts):
                raise ValueError("Невозможно распарсить дату/время для start/end")
            return ts

        ts_start = to_utc(start)
        ts_end = to_utc(end)

        def cut(df):
            if ts_start is not None and ts_end is not None:
                return df.loc[(df.index >= ts_start) & (df.index <= ts_end)]
            elif ts_start is not None:
                return df.loc[df.index >= ts_start]
            elif ts_end is not None:
                return df.loc[df.index <= ts_end]
            return df

        # --- данные (ничего не пересчитываем) ---
        df_m1 = cut(self.frames['m1'])
        df_m3 = cut(self.frames['m3'])
        df_m15 = cut(self.frames['m15'])
        df_h1 = cut(self.frames['h1'])

        if df_m1.empty or df_m3.empty or df_m15.empty or df_h1.empty:
            raise ValueError("В выбранном диапазоне нет данных для одного из ТФ (M1/M3/M15/H1).")

        # Нативные CCI/MA
        n = self.native
        cci_h1, ma_h1 = cut(n['h1']['CCI']), cut(n['h1']['CCI_MA'])
        cci_m15, ma_m15 = cut(n['m15']['CCI']), cut(n['m15']['CCI_MA'])
        cci_m3, ma_m3 = cut(n['m3']['CCI']), cut(n['m3']['CCI_MA'])
        cci_m1, ma_m1 = cut(n['m1']['CCI']), cut(n['m1']['CCI_MA'])

        # Нативные DMI
        dmi_h1 = dict(ADX=cut(n['h1']['ADX']), plus=cut(n['h1']['+DI']), minus=cut(n['h1']['-DI']))
        dmi_m15 = dict(ADX=cut(n['m15']['ADX']), plus=cut(n['m15']['+DI']), minus=cut(n['m15']['-DI']))
        dmi_m3 = dict(ADX=cut(n['m3']['ADX']), plus=cut(n['m3']['+DI']), minus=cut(n['m3']['-DI']))
        dmi_m1 = dict(ADX=cut(n['m1']['ADX']), plus=cut(n['m1']['+DI']), minus=cut(n['m1']['-DI']))

        # точки входов (по выбранному диапазону)
        sig_slice = cut(self.signals)
        long_ts = sig_slice.index[sig_slice['entry_long']]
        short_ts = sig_slice.index[sig_slice['entry_short']]

        # --- фигура ---
        titles = [
            "M1: Price & Entries",
            "H1: CCI & CCI-MA", "M15: CCI & CCI-MA", "M3: CCI & CCI-MA", "M1: CCI & CCI-MA",
            "H1: DMI (ADX, +DI, -DI)", "M15: DMI", "M3: DMI", "M1: DMI"
        ]
        fig = make_subplots(
            rows=9, cols=1, shared_xaxes=True, vertical_spacing=0.02,
            row_heights=[0.50, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10],
            subplot_titles=titles
        )

        # --- Row 1: свечи M1 + входы ---
        fig.add_trace(go.Candlestick(
            x=df_m1.index, open=df_m1['open'], high=df_m1['high'],
            low=df_m1['low'], close=df_m1['close'], name="M1"
        ), row=1, col=1)

        if len(long_ts):
            fig.add_trace(go.Scatter(
                x=long_ts, y=df_m1.reindex(long_ts)['close'],
                mode='markers', name='Long entry',
                marker_symbol='triangle-up', marker_size=9
            ), row=1, col=1)
        if len(short_ts):
            fig.add_trace(go.Scatter(
                x=short_ts, y=df_m1.reindex(short_ts)['close'],
                mode='markers', name='Short entry',
                marker_symbol='triangle-down', marker_size=9
            ), row=1, col=1)

        # helper: CCI panel
        def add_cci(row, x1, y_cci, y_ma, label):
            fig.add_trace(go.Scatter(x=x1, y=y_cci, name=f'{label} CCI', line=dict(width=1)), row=row, col=1)
            fig.add_trace(go.Scatter(x=x1, y=y_ma, name=f'{label} CCI-MA', line=dict(width=2)), row=row, col=1)
            fig.add_hline(y=0, line_width=1, line_dash='dot', row=row, col=1)

        # helper: DMI panel
        def add_dmi(row, dmi_dict, label):
            fig.add_trace(
                go.Scatter(x=dmi_dict['ADX'].index, y=dmi_dict['ADX'], name=f'{label} ADX', line=dict(width=2)),
                row=row, col=1)
            fig.add_trace(
                go.Scatter(x=dmi_dict['plus'].index, y=dmi_dict['plus'], name=f'{label} +DI', line=dict(width=1)),
                row=row, col=1)
            fig.add_trace(
                go.Scatter(x=dmi_dict['minus'].index, y=dmi_dict['minus'], name=f'{label} -DI', line=dict(width=1)),
                row=row, col=1)

        # Rows 2-5: CCI(+MA)
        add_cci(2, cci_h1.index, cci_h1, ma_h1, "H1")
        add_cci(3, cci_m15.index, cci_m15, ma_m15, "M15")
        add_cci(4, cci_m3.index, cci_m3, ma_m3, "M3")
        add_cci(5, cci_m1.index, cci_m1, ma_m1, "M1")

        # Rows 6-9: DMI
        add_dmi(6, dmi_h1, "H1")
        add_dmi(7, dmi_m15, "M15")
        add_dmi(8, dmi_m3, "M3")
        add_dmi(9, dmi_m1, "M1")

        fig.update_layout(
            template='plotly_white',
            xaxis_rangeslider_visible=False,
            legend_orientation='h',
            legend_y=-0.08,
            margin=dict(l=40, r=20, t=60, b=50),
            height=1200
        )

        return fig

