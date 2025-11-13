# from src.market_data.FramesWork import FramesWork
# import pandas as pd
# import plotly.graph_objects as go
#
# from src.plot.BasePlot import BasePlot
#
#
# class CandlesPlot(BasePlot):
#     def __init__(self, frames_work: FramesWork):
#         self.frames_work = frames_work
#         self.frames = self.frames_work.frames
#         if 'm1' not in self.frames:
#             raise ValueError("В объекте нет данных для M1 (self.frames['m1']).")
#
#
#
#     def plot_m1(self, start=None, end=None):
#         df = self.get_dataframe(start, end)
#         # --- Строим график ---
#         fig = go.Figure()
#         fig.add_scatter(x=df.index, y=df['close'], mode='lines', name='M1 Close')
#         fig.add_scatter(x=df.index, y=df['open'], mode='lines', name='M1 Close')
#
#         fig.add_trace(
#             go.Candlestick(
#                 x=df.index,
#                 open=df['open'],
#                 high=df['high'],
#                 low=df['low'],
#                 close=df['close'],
#                 name="M1"
#             )
#         )
#
#         fig.update_layout(
#             template='plotly_white',
#             xaxis_rangeslider_visible=False,
#             height=700,
#             title="M1 Market Price"
#         )
#         fig.show()
