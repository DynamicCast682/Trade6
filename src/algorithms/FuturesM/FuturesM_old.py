from typing import Optional

import pandas as pd
import numpy as np
import vectorbt as vbt
import talib as ta


class FuturesM:
    """
    Стратегия по ТЗ:
    - Все индикаторы считаются один раз в compute_all()
    - Сигналы строятся в build_signals() (шорт/лонг логика)
    - Ордера (входы, частичные выходы, финальный выход, SL) формируются в build_orders()
    - back_test() и plot_entries() используют уже посчитанные данные
    Параметры:
      trade_side: 'short' | 'long' | 'both' (по умолчанию 'short')
      tick_buffer: буфер к цене стопа (например, минимальный тик контракта)
    """
    def __init__(self, df_m1: pd.DataFrame, trade_side: str = 'short', tick_buffer: float = 0.0):
        self.df_m1 = df_m1.copy()

        # Индекс времени
        self.df_m1['time'] = pd.to_datetime(self.df_m1['time'], utc=True, errors='coerce')
        self.df_m1 = self.df_m1.dropna(subset=['time']).sort_values('time').set_index('time')

        # Типы колонок
        for c in ('open', 'high', 'low', 'close'):
            self.df_m1[c] = self.df_m1[c].astype(float)
        if 'volume' in self.df_m1.columns:
            self.df_m1['volume'] = self.df_m1['volume'].astype(float)
        else:
            self.df_m1['volume'] = 0.0

        self.price = self.df_m1['close']

        # Параметры
        self.trade_side = trade_side
        self.tick_buffer = float(tick_buffer)

        # Кэши расчётов
        self.frames = {}      # {'m1':..., 'm5':..., 'm15':..., 'h1':...}
        self.m1_ind = None    # индикаторы в M1 (ffill), DataFrame
        self.native = {}      # индикаторы на нативных ТФ (без ffill) для стопов
        self.signals: Optional[pd.DataFrame] = None   # таблица сигналов
        self._computed = False
        self._signals_built = False

        # Для стопов (серии open на событиях пересечений)
        self.m5_up_cross_above0_open = None
        self.m1_up_cross_above0_open = None
        self.m5_down_cross_below0_open = None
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
        # Ресемплы
        df_m5 = self._resample_ohlcv(self.df_m1, '5T')
        df_m15 = self._resample_ohlcv(self.df_m1, '15T')
        df_h1 = self._resample_ohlcv(self.df_m1, '1H')
        self.frames = dict(m1=self.df_m1, m5=df_m5, m15=df_m15, h1=df_h1)

        # Индикаторы на H1/M15/M5
        cci_h1 = self._cci(df_h1, cci_n);      cci_ma_h1 = self._ma(cci_h1, cci_ma_n, 'CCI_MA_H1')
        cci_m15 = self._cci(df_m15, cci_n);    cci_ma_m15 = self._ma(cci_m15, cci_ma_n, 'CCI_MA_M15')
        cci_m5 = self._cci(df_m5, cci_n);      cci_ma_m5 = self._ma(cci_m5, cci_ma_n, 'CCI_MA_M5')

        plus_m15, minus_m15, adx_m15 = self._dmi(df_m15, dmi_n)
        plus_m5,  minus_m5,  adx_m5  = self._dmi(df_m5,  dmi_n)

        # Индикаторы на M1 (ffill)
        self.m1_ind = pd.DataFrame({
            'CCI_H1':     self._to_m1(cci_h1),
            'CCI_MA_H1':  self._to_m1(cci_ma_h1),
            'CCI_M15':    self._to_m1(cci_m15),
            'CCI_MA_M15': self._to_m1(cci_ma_m15),
            'CCI_M5':     self._to_m1(cci_m5),
            'CCI_MA_M5':  self._to_m1(cci_ma_m5),
            '+DI_M15':    self._to_m1(plus_m15),
            '-DI_M15':    self._to_m1(minus_m15),
            'ADX_M15':    self._to_m1(adx_m15),
            '+DI_M5':     self._to_m1(plus_m5),
            '-DI_M5':     self._to_m1(minus_m5),
            'ADX_M5':     self._to_m1(adx_m5),
            'CCI_M1':     self._cci(self.df_m1, cci_n),
            'CCI_MA_M1':  self._ma(self._cci(self.df_m1, cci_n), cci_ma_n, 'CCI_MA_M1'),
        }, index=self.df_m1.index)

        # Нативные индикаторы (без ffill) — для стопов и финального выхода
        self.native = dict(
            m5=dict(
                CCI=cci_m5,
                CCI_MA=cci_ma_m5
            ),
            m15=dict(
                CCI=cci_m15,
                CCI_MA=cci_ma_m15
            ),
            m1=dict(
                CCI=self._cci(self.df_m1, cci_n),
                CCI_MA=self._ma(self._cci(self.df_m1, cci_n), cci_ma_n, 'CCI_MA_M1')
            )
        )

        self._computed = True
        self._signals_built = False

    # ---------- ПОСТРОЕНИЕ СИГНАЛОВ ПО ТЗ ----------
    def build_signals(self):
        if not self._computed:
            raise RuntimeError("Сначала вызовите compute_all().")

        df_m1 = self.frames['m1']
        df_m5 = self.frames['m5']
        ind = self.m1_ind

        # H1 тренд
        down_trend_h1 = (ind['CCI_H1'] < ind['CCI_MA_H1']) | (ind['CCI_H1'] < 0)
        up_trend_h1   = (ind['CCI_H1'] > ind['CCI_MA_H1']) | (ind['CCI_H1'] > 0)

        # M15 фильтр
        m15_down = ind['CCI_MA_M15'] < 0
        m15_up   = ind['CCI_MA_M15'] > 0

        # DMI условие: (на М15 ИЛИ на М5) ADX между -DI и +DI ИЛИ ADX > -DI
        dmi_ok = (
            (ind['ADX_M15'].between(ind['-DI_M15'], ind['+DI_M15'])) | (ind['ADX_M15'] > ind['-DI_M15'])
        ) | (
            (ind['ADX_M5'].between(ind['-DI_M5'], ind['+DI_M5'])) | (ind['ADX_M5'] > ind['-DI_M5'])
        )

        # M5 триггеры (на M1 ffill)
        cci_m5    = ind['CCI_M5']
        cci_ma_m5 = ind['CCI_MA_M5']
        cross0_dn_m5 = (cci_ma_m5.shift(1) > 0) & (cci_ma_m5 <= 0)
        cross0_up_m5 = (cci_ma_m5.shift(1) < 0) & (cci_ma_m5 >= 0)
        cci_x_ma_dn_m5 = (cci_m5.shift(1) > cci_ma_m5.shift(1)) & (cci_m5 <= cci_ma_m5)
        cci_x_ma_up_m5 = (cci_m5.shift(1) < cci_ma_m5.shift(1)) & (cci_m5 >= cci_ma_m5)

        entry_short = down_trend_h1 & m15_down & dmi_ok & (
            cross0_dn_m5 | ((cci_ma_m5 < 0) & cci_x_ma_dn_m5)
        )
        entry_long  = up_trend_h1   & m15_up   & dmi_ok & (
            cross0_up_m5 | ((cci_ma_m5 > 0) & cci_x_ma_up_m5)
        )

        # вход только на закрытиях M5
        is_m5_close = df_m1.index.isin(df_m5.index)
        entry_short &= is_m5_close
        entry_long  &= is_m5_close

        # Частичные выходы (M1) против позиции
        cci_ma_m1 = ind['CCI_MA_M1']
        tp_short_1 = (cci_ma_m1.shift(1) < 0) & (cci_ma_m1 >= 0)  # шорт
        tp_long_1  = (cci_ma_m1.shift(1) > 0) & (cci_ma_m1 <= 0)  # лонг

        # Финальные выходы (M5)
        final_short = cross0_up_m5   # шорт: CCI-MA_M5 ↑ через 0
        final_long  = cross0_dn_m5   # лонг:  CCI-MA_M5 ↓ через 0

        self.signals = pd.DataFrame({
            'entry_short': entry_short.astype(bool),
            'entry_long':  entry_long.astype(bool),
            'tp_short_1':  tp_short_1.astype(bool),
            'tp_long_1':   tp_long_1.astype(bool),
            'final_short': final_short.astype(bool),
            'final_long':  final_long.astype(bool),
            'is_m5_close': is_m5_close
        }, index=df_m1.index)

        # --- Серии для стопов на нативных ТФ ---
        m5 = self.native['m5']
        m1 = self.native['m1']

        # Для шорта: первое ВОСХ. пересечение CCI vs CCI_MA И (CCI_MA > 0) — база для SL
        m5_up_x = self._cross_up(m5['CCI'], m5['CCI_MA']) & (m5['CCI_MA'] > 0)
        self.m5_up_cross_above0_open = self.frames['m5']['open'][m5_up_x]

        m1_up_x = self._cross_up(m1['CCI'], m1['CCI_MA']) & (m1['CCI_MA'] > 0)
        self.m1_up_cross_above0_open = self.frames['m1']['open'][m1_up_x]

        # Для лонга: НИСХ. пересечение CCI vs CCI_MA И (CCI_MA < 0)
        m5_dn_x = self._cross_down(m5['CCI'], m5['CCI_MA']) & (m5['CCI_MA'] < 0)
        self.m5_down_cross_below0_open = self.frames['m5']['open'][m5_dn_x]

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

        # ----- ШОРТ -----
        if side in ('short', 'both'):
            entry_ts = sig.index[sig['entry_short']]
            for t in entry_ts:
                # Вход -1
                orders.append(dict(ts=t, size=-1.0, price=np.nan))

                # Начальный SL: выше open первого M5 up-cross > 0 до входа, иначе ближайшего после
                stop_open = last_before(self.m5_up_cross_above0_open, t)
                if np.isnan(stop_open):
                    stop_open = first_after(self.m5_up_cross_above0_open, t)
                init_sl = float(stop_open) + self.tick_buffer if not np.isnan(stop_open) else np.nan

                # Частичные выхода: 20% + 8 * 10% при tp_short_1-событиях (каждый раз)
                tp_idx = sig.index[sig['tp_short_1']]
                sizes = [0.2] + [0.1] * 8
                for sz in sizes:
                    for ts in tp_idx:
                        if ts >= t:
                            orders.append(dict(ts=ts, size=+sz, price=np.nan))

                # Финальный выход: первое событие final_short после входа
                fin_idx = sig.index[sig['final_short']]
                fin_after = fin_idx[fin_idx >= t]
                if len(fin_after):
                    fin_ts = fin_after[0]
                    orders.append(dict(ts=fin_ts, size=+1.0, price=np.nan))

                # Перенос SL после первого частичного выхода:
                tp_after = tp_idx[tp_idx >= t]
                if len(tp_after):
                    tp1 = tp_after[0]
                    m1_stop_open = last_before(self.m1_up_cross_above0_open, tp1)
                    trail_sl = float(m1_stop_open) + self.tick_buffer if not np.isnan(m1_stop_open) else init_sl
                else:
                    trail_sl = init_sl

                # Материализация SL: первое касание > SL после входа
                if not np.isnan(trail_sl):
                    touched = px_close.loc[t:]
                    touched = touched[touched > trail_sl]
                    if len(touched):
                        sl_ts = touched.index[0]
                        orders.append(dict(ts=sl_ts, size=+1.0, price=np.nan))

        # ----- ЛОНГ -----
        if side in ('long', 'both'):
            entry_ts = sig.index[sig['entry_long']]
            for t in entry_ts:
                # Вход +1
                orders.append(dict(ts=t, size=+1.0, price=np.nan))

                # Начальный SL: ниже open первого M5 down-cross < 0 до входа, иначе ближайшего после
                stop_open = last_before(self.m5_down_cross_below0_open, t)
                if np.isnan(stop_open):
                    stop_open = first_after(self.m5_down_cross_below0_open, t)
                init_sl = float(stop_open) - self.tick_buffer if not np.isnan(stop_open) else np.nan

                # Частичные выхода: 20% + 8 * 10% при tp_long_1-событиях
                tp_idx = sig.index[sig['tp_long_1']]
                sizes = [0.2] + [0.1] * 8
                for sz in sizes:
                    for ts in tp_idx:
                        if ts >= t:
                            orders.append(dict(ts=ts, size=-sz, price=np.nan))

                # Финальный выход: первое событие final_long после входа
                fin_idx = sig.index[sig['final_long']]
                fin_after = fin_idx[fin_idx >= t]
                if len(fin_after):
                    fin_ts = fin_after[0]
                    orders.append(dict(ts=fin_ts, size=-1.0, price=np.nan))

                # Перенос SL после первого частичного:
                tp_after = tp_idx[tp_idx >= t]
                if len(tp_after):
                    tp1 = tp_after[0]
                    m1_stop_open = last_before(self.m1_down_cross_below0_open, tp1)
                    trail_sl = float(m1_stop_open) - self.tick_buffer if not np.isnan(m1_stop_open) else init_sl
                else:
                    trail_sl = init_sl

                if not np.isnan(trail_sl):
                    touched = px_close.loc[t:]
                    touched = touched[touched < trail_sl]
                    if len(touched):
                        sl_ts = touched.index[0]
                        orders.append(dict(ts=sl_ts, size=-1.0, price=np.nan))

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
        Визуализировать входы/индикаторы с опциональным ограничением по времени.

        Parameters
        ----------
        start : str | pd.Timestamp | None
            Начало диапазона (включительно). Можно '2025-10-10', '2025-10-10 09:30', и т.п.
            Время будет приведено к UTC. Если None — от начала данных.
        end : str | pd.Timestamp | None
            Конец диапазона (включительно). Приводится к UTC. Если None — до конца данных.
        """
        if not self._computed:
            raise RuntimeError("Сначала вызовите compute_all().")
        if not self._signals_built:
            self.build_signals()

        import plotly.graph_objects as go
        from plotly.subplots import make_subplots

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

        # включительно по правой границе
        def cut(df):
            if ts_start is not None and ts_end is not None:
                return df.loc[(df.index >= ts_start) & (df.index <= ts_end)]
            elif ts_start is not None:
                return df.loc[df.index >= ts_start]
            elif ts_end is not None:
                return df.loc[df.index <= ts_end]
            return df

        # --- данные и индикаторы (ничего не пересчитываем) ---
        df_m1 = cut(self.frames['m1'])
        df_m5 = cut(self.frames['m5'])
        df_m15 = cut(self.frames['m15'])

        if df_m1.empty or df_m5.empty or df_m15.empty:
            raise ValueError("В выбранном диапазоне нет данных для отображения.")

        # нативные индикаторы для панелей
        cci_m5 = cut(self.native['m5']['CCI'])
        cci_m5_ma = cut(self.native['m5']['CCI_MA'])
        cci_m15_ma = cut(self.native['m15']['CCI_MA'])

        # точки входов по срезу
        sig_slice = cut(self.signals)
        long_ts = sig_slice.index[sig_slice['entry_long']]
        short_ts = sig_slice.index[sig_slice['entry_short']]

        # --- фигура ---
        fig = make_subplots(
            rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.03,
            row_heights=[0.60, 0.20, 0.20],
            subplot_titles=("M1: Цена и входы по условиям M5/M15",
                            "M5: CCI и CCI-MA",
                            "M15: CCI-MA")
        )

        # Свечи M1
        fig.add_trace(go.Candlestick(
            x=df_m1.index, open=df_m1['open'], high=df_m1['high'],
            low=df_m1['low'], close=df_m1['close'], name="M1"
        ), row=1, col=1)

        # Маркеры входов
        if len(long_ts):
            fig.add_trace(go.Scatter(
                x=long_ts, y=df_m1.reindex(long_ts)['close'],
                mode='markers', name='Long entry (M5)',
                marker_symbol='triangle-up', marker_size=10
            ), row=1, col=1)
        if len(short_ts):
            fig.add_trace(go.Scatter(
                x=short_ts, y=df_m1.reindex(short_ts)['close'],
                mode='markers', name='Short entry (M5)',
                marker_symbol='triangle-down', marker_size=10
            ), row=1, col=1)

        # Панель M5
        fig.add_trace(go.Scatter(x=cci_m5.index, y=cci_m5, name='CCI M5', line=dict(width=1)), row=2, col=1)
        fig.add_trace(go.Scatter(x=cci_m5_ma.index, y=cci_m5_ma, name='CCI-MA M5', line=dict(width=2)), row=2, col=1)
        fig.add_hline(y=0, line_width=1, line_dash='dot', row=2, col=1)

        # Панель M15
        fig.add_trace(go.Scatter(x=cci_m15_ma.index, y=cci_m15_ma, name='CCI-MA M15', line=dict(width=2)), row=3, col=1)
        fig.add_hline(y=0, line_width=1, line_dash='dot', row=3, col=1)

        fig.update_layout(
            template='plotly_white',
            xaxis_rangeslider_visible=False,
            legend_orientation='h',
            legend_y=-0.08,
            margin=dict(l=40, r=20, t=50, b=50),
        )

        return fig


