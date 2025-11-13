import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from plot.plot_utils import cut_dataframe
from src.logger import log


def test_resample_real_h1(resample_df_h1, real_df_h1):
    times = resample_df_h1.index.symmetric_difference(real_df_h1.index)



    real_frame = cut_dataframe(real_df_h1, np.min(times), np.max(times))

    fig = make_subplots(
        rows=2, cols=1,
        shared_xaxes=True,  # опционально – синхронно двигаются
        vertical_spacing=0.03
    )

    fig.add_trace(
        go.Candlestick(
            x=real_frame.index,
            open=real_frame['open'],
            high=real_frame['high'],
            low=real_frame['low'],
            close=real_frame['close'],
            name="M1_top"
        ),
        row=1, col=1
    )


    resample_frame = cut_dataframe(resample_df_h1, np.min(times), np.max(times))

    fig.add_trace(
        go.Candlestick(
            x=resample_frame.index,
            open=resample_frame['open'],
            high=resample_frame['high'],
            low=resample_frame['low'],
            close=resample_frame['close'],
            name="M1_bottom"
        ),
        row=2, col=1
    )

    real_diff_part = real_df_h1.index.difference(resample_df_h1.index)
    resample_df_h1 = real_df_h1.index.difference(real_df_h1.index)

    log.info(real_diff_part)

    fig.add_scatter(
        x=real_diff_part,
        y=real_df_h1.loc[real_diff_part]['close'],
        mode='markers',
        name='M1 Close',
        line=dict(color='red', width=2),
        row=1,
        col=1)
    # fig.add_scatter(x=resample_df_h1, y=resample_df_h1['close'], mode='lines', name='M1 Close')

    fig.update_layout(
        template='plotly_white',
        xaxis_rangeslider_visible=False,
        height=700,
        title="M1 Market Price"
    )
    fig.show()