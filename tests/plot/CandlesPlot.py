from plot.plot_utils import cut_dataframe
from src.market_data.FramesWork import FramesWork
import pandas as pd
import plotly.graph_objects as go


class CandlesPlot:
    def __init__(self, frame):
        self.frame = frame


    def plot(self, start=None, end=None):
        df = cut_dataframe(self.frame, start, end)
        # --- Строим график ---
        fig = go.Figure()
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
