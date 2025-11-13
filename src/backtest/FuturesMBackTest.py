
import pandas as pd
import numpy as np
import vectorbt as vbt

class FuturesMBackTest:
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