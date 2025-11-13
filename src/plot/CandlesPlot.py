from src.market_data.FramesWork import FramesWork


class CandlesPlot:
    def __init__(self, frames_work: FramesWork):
        self.frames_work = frames_work
        self.frames = self.frames_work.frames

    def plot_m1(self, start=None, end=None):
        """
        Простая визуализация M1 свечей без индикаторов.
        Можно указать start/end (строки или datetime).
        """
        import pandas as pd
        import plotly.graph_objects as go

        if 'm1' not in self.frames:
            raise ValueError("В объекте нет данных для M1 (self.frames['m1']).")

        # --- Приводим границы диапазона ---
        def to_utc(ts):
            if ts is None:
                return None
            ts = pd.to_datetime(ts, utc=True, errors='coerce')
            if pd.isna(ts):
                raise ValueError("Невозможно распарсить дату/время.")
            return ts

        ts_start = to_utc(start)
        ts_end = to_utc(end)

        df = self.frames['m1']

        # --- Отрезаем диапазон ---
        if ts_start is not None:
            df = df[df.index >= ts_start]
        if ts_end is not None:
            df = df[df.index <= ts_end]

        if df.empty:
            raise ValueError("Нет данных M1 в указанном диапазоне.")

        # --- Строим график ---
        fig = go.Figure()
        assert len(df.index) == len(df['close'])
        fig.add_scatter(x=df.index, y=df['close'], mode='lines', name='M1 Close')
        fig.add_scatter(x=df.index, y=df['open'], mode='lines', name='M1 Close')

        fig.add_trace(
            go.Candlestick(
                x=df.index,
                open=df['open'],
                high=df['high'],
                low=df['low'],
                close=df['close'],
                name="M1"
            )
        )

        fig.update_layout(
            template='plotly_white',
            xaxis_rangeslider_visible=False,
            height=700,
            title="M1 Market Price"
        )
        fig.show()

    # ---------- ВИЗУАЛИЗАЦИЯ ----------
    # def plot_entries(self, start=None, end=None):
    #     """
    #     Отрисовывает:
    #       Row 1:  M1 свечи + маркеры входов
    #       Rows 2-5:  CCI (+MA) для H1, M15, M3, M1
    #       Rows 6-9:  DMI (ADX, +DI, -DI) для H1, M15, M3, M1
    #     """
    #     if not self._computed:
    #         raise RuntimeError("Сначала вызовите compute_all().")
    #     if not self._signals_built:
    #         self.build_signals()
    #
    #     import plotly.graph_objects as go
    #     from plotly.subplots import make_subplots
    #     import pandas as pd
    #
    #     # --- подготовка диапазона ---
    #     def to_utc(ts):
    #         if ts is None:
    #             return None
    #         ts = pd.to_datetime(ts, utc=True, errors='coerce')
    #         if pd.isna(ts):
    #             raise ValueError("Невозможно распарсить дату/время для start/end")
    #         return ts
    #
    #     ts_start = to_utc(start)
    #     ts_end = to_utc(end)
    #
    #     def cut(df):
    #         if ts_start is not None and ts_end is not None:
    #             return df.loc[(df.index >= ts_start) & (df.index <= ts_end)]
    #         elif ts_start is not None:
    #             return df.loc[df.index >= ts_start]
    #         elif ts_end is not None:
    #             return df.loc[df.index <= ts_end]
    #         return df
    #
    #     # --- данные (ничего не пересчитываем) ---
    #     df_m1 = cut(self.frames['m1'])
    #     df_m3 = cut(self.frames['m3'])
    #     df_m15 = cut(self.frames['m15'])
    #     df_h1 = cut(self.frames['h1'])
    #
    #     if df_m1.empty or df_m3.empty or df_m15.empty or df_h1.empty:
    #         raise ValueError("В выбранном диапазоне нет данных для одного из ТФ (M1/M3/M15/H1).")
    #
    #     # Нативные CCI/MA
    #     n = self.native
    #     cci_h1, ma_h1 = cut(n['h1']['CCI']), cut(n['h1']['CCI_MA'])
    #     cci_m15, ma_m15 = cut(n['m15']['CCI']), cut(n['m15']['CCI_MA'])
    #     cci_m3, ma_m3 = cut(n['m3']['CCI']), cut(n['m3']['CCI_MA'])
    #     cci_m1, ma_m1 = cut(n['m1']['CCI']), cut(n['m1']['CCI_MA'])
    #
    #     # Нативные DMI
    #     dmi_h1 = dict(ADX=cut(n['h1']['ADX']), plus=cut(n['h1']['+DI']), minus=cut(n['h1']['-DI']))
    #     dmi_m15 = dict(ADX=cut(n['m15']['ADX']), plus=cut(n['m15']['+DI']), minus=cut(n['m15']['-DI']))
    #     dmi_m3 = dict(ADX=cut(n['m3']['ADX']), plus=cut(n['m3']['+DI']), minus=cut(n['m3']['-DI']))
    #     dmi_m1 = dict(ADX=cut(n['m1']['ADX']), plus=cut(n['m1']['+DI']), minus=cut(n['m1']['-DI']))
    #
    #     # точки входов (по выбранному диапазону)
    #     sig_slice = cut(self.signals)
    #     long_ts = sig_slice.index[sig_slice['entry_long']]
    #     short_ts = sig_slice.index[sig_slice['entry_short']]
    #
    #     # --- фигура ---
    #     titles = [
    #         "M1: Price & Entries",
    #         "H1: CCI & CCI-MA", "M15: CCI & CCI-MA", "M3: CCI & CCI-MA", "M1: CCI & CCI-MA",
    #         "H1: DMI (ADX, +DI, -DI)", "M15: DMI", "M3: DMI", "M1: DMI"
    #     ]
    #     fig = make_subplots(
    #         rows=9, cols=1, shared_xaxes=True, vertical_spacing=0.02,
    #         row_heights=[0.50, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10],
    #         subplot_titles=titles
    #     )
    #
    #     # --- Row 1: свечи M1 + входы ---
    #     fig.add_trace(go.Candlestick(
    #         x=df_m1.index, open=df_m1['open'], high=df_m1['high'],
    #         low=df_m1['low'], close=df_m1['close'], name="M1"
    #     ), row=1, col=1)
    #
    #     if len(long_ts):
    #         fig.add_trace(go.Scatter(
    #             x=long_ts, y=df_m1.reindex(long_ts)['close'],
    #             mode='markers', name='Long entry',
    #             marker_symbol='triangle-up', marker_size=9
    #         ), row=1, col=1)
    #     if len(short_ts):
    #         fig.add_trace(go.Scatter(
    #             x=short_ts, y=df_m1.reindex(short_ts)['close'],
    #             mode='markers', name='Short entry',
    #             marker_symbol='triangle-down', marker_size=9
    #         ), row=1, col=1)
    #
    #     # helper: CCI panel
    #     def add_cci(row, x1, y_cci, y_ma, label):
    #         fig.add_trace(go.Scatter(x=x1, y=y_cci, name=f'{label} CCI', line=dict(width=1)), row=row, col=1)
    #         fig.add_trace(go.Scatter(x=x1, y=y_ma, name=f'{label} CCI-MA', line=dict(width=2)), row=row, col=1)
    #         fig.add_hline(y=0, line_width=1, line_dash='dot', row=row, col=1)
    #
    #     # helper: DMI panel
    #     def add_dmi(row, dmi_dict, label):
    #         fig.add_trace(
    #             go.Scatter(x=dmi_dict['ADX'].index, y=dmi_dict['ADX'], name=f'{label} ADX', line=dict(width=2)),
    #             row=row, col=1)
    #         fig.add_trace(
    #             go.Scatter(x=dmi_dict['plus'].index, y=dmi_dict['plus'], name=f'{label} +DI', line=dict(width=1)),
    #             row=row, col=1)
    #         fig.add_trace(
    #             go.Scatter(x=dmi_dict['minus'].index, y=dmi_dict['minus'], name=f'{label} -DI', line=dict(width=1)),
    #             row=row, col=1)
    #
    #     # Rows 2-5: CCI(+MA)
    #     add_cci(2, cci_h1.index, cci_h1, ma_h1, "H1")
    #     add_cci(3, cci_m15.index, cci_m15, ma_m15, "M15")
    #     add_cci(4, cci_m3.index, cci_m3, ma_m3, "M3")
    #     add_cci(5, cci_m1.index, cci_m1, ma_m1, "M1")
    #
    #     # Rows 6-9: DMI
    #     add_dmi(6, dmi_h1, "H1")
    #     add_dmi(7, dmi_m15, "M15")
    #     add_dmi(8, dmi_m3, "M3")
    #     add_dmi(9, dmi_m1, "M1")
    #
    #     fig.update_layout(
    #         template='plotly_white',
    #         xaxis_rangeslider_visible=False,
    #         legend_orientation='h',
    #         legend_y=-0.08,
    #         margin=dict(l=40, r=20, t=60, b=50),
    #         height=1200
    #     )
    #
    #     return fig

    def plot_entries(self, start=None, end=None, show=None):
        """
        Отрисовка выбранных таймфреймов.
        show: список tf: ['m1', 'm3', 'm15', 'h1']
              по умолчанию все ТФ
        """
        if not self._computed:
            raise RuntimeError("Сначала вызовите compute_all().")
        if not self._signals_built:
            self.build_signals()

        import plotly.graph_objects as go
        from plotly.subplots import make_subplots
        import pandas as pd

        # -------------------------
        # Парсинг входа show
        # -------------------------
        all_tfs = ['h1', 'm15', 'm3', 'm1']
        if show is None:
            show = all_tfs
        else:
            show = [tf.lower() for tf in show if tf.lower() in all_tfs]

        if not show:
            raise ValueError("Нет валидных ТФ в параметре show.")

        # -------------------------
        # Обработка start/end
        # -------------------------
        def to_utc(ts):
            if ts is None:
                return None
            ts = pd.to_datetime(ts, utc=True, errors='coerce')
            if pd.isna(ts):
                raise ValueError("Невозможно распарсить дату/время.")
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

        # -------------------------
        # Заготовка данных
        # -------------------------
        frames = {tf: cut(self.frames[tf]) for tf in show}

        # Проверка на пустые
        for tf in show:
            if frames[tf].empty:
                raise ValueError(f"Нет данных в диапазоне для таймфрейма {tf}.")

        native = self.native

        cci = {tf: cut(native[tf]['CCI']) for tf in show}
        cma = {tf: cut(native[tf]['CCI_MA']) for tf in show}

        dmi = {
            tf: dict(
                ADX=cut(native[tf]['ADX']),
                plus=cut(native[tf]['+DI']),
                minus=cut(native[tf]['-DI'])
            )
            for tf in show
        }

        sig_slice = cut(self.signals)
        long_ts = sig_slice.index[sig_slice['entry_long']]
        short_ts = sig_slice.index[sig_slice['entry_short']]

        # -------------------------
        # Динамическая сборка subplot панели
        # row 1: свечи M1 (только если M1 в show)
        # далее блоки CCI и DMI для каждого выбранного TF
        # -------------------------

        rows = []
        titles = []

        # Row 1: свечи M1
        if 'm1' in show:
            rows.append(('price', 'm1'))
            titles.append("M1: Price & Entries")

        # CCI panels
        for tf in show:
            rows.append(('cci', tf))
            titles.append(f"{tf.upper()}: CCI & CCI-MA")

        # DMI panels
        for tf in show:
            rows.append(('dmi', tf))
            titles.append(f"{tf.upper()}: DMI (ADX, +DI, -DI)")

        n_rows = len(rows)
        fig = make_subplots(
            rows=n_rows,
            cols=1,
            shared_xaxes=True,
            vertical_spacing=0.02,
            subplot_titles=titles,
            row_heights=[0.50] + [0.25] * (n_rows - 1)
        )

        # -------------------------
        # Рендеринг
        # -------------------------
        row_i = 1

        for block_type, tf in rows:

            if block_type == 'price':
                df = frames['m1']
                fig.add_trace(go.Candlestick(
                    x=df.index, open=df['open'], high=df['high'],
                    low=df['low'], close=df['close'],
                    name='M1'
                ), row=row_i, col=1)

                # markers
                if len(long_ts):
                    fig.add_trace(go.Scatter(
                        x=long_ts,
                        y=df.reindex(long_ts)['close'],
                        mode='markers',
                        marker_symbol='triangle-up',
                        marker_size=9,
                        name='Long entry'
                    ), row=row_i, col=1)

                if len(short_ts):
                    fig.add_trace(go.Scatter(
                        x=short_ts,
                        y=df.reindex(short_ts)['close'],
                        mode='markers',
                        marker_symbol='triangle-down',
                        marker_size=9,
                        name='Short entry'
                    ), row=row_i, col=1)

            elif block_type == 'cci':
                fig.add_trace(go.Scatter(
                    x=cci[tf].index, y=cci[tf],
                    name=f"{tf.upper()} CCI", line=dict(width=1)
                ), row=row_i, col=1)
                fig.add_trace(go.Scatter(
                    x=cma[tf].index, y=cma[tf],
                    name=f"{tf.upper()} CCI-MA", line=dict(width=2)
                ), row=row_i, col=1)
                fig.add_hline(y=0, line_width=1, line_dash='dot', row=row_i, col=1)

            elif block_type == 'dmi':
                d = dmi[tf]
                fig.add_trace(go.Scatter(
                    x=d['ADX'].index, y=d['ADX'],
                    name=f"{tf.upper()} ADX", line=dict(width=2)
                ), row=row_i, col=1)
                fig.add_trace(go.Scatter(
                    x=d['plus'].index, y=d['plus'],
                    name=f"{tf.upper()} +DI", line=dict(width=1)
                ), row=row_i, col=1)
                fig.add_trace(go.Scatter(
                    x=d['minus'].index, y=d['minus'],
                    name=f"{tf.upper()} -DI", line=dict(width=1)
                ), row=row_i, col=1)

            row_i += 1

        fig.update_layout(
            template='plotly_white',
            xaxis_rangeslider_visible=False,
            height=300 * n_rows,
            margin=dict(l=40, r=20, t=60, b=60)
        )

        return fig
