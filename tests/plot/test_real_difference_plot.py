

import plotly.graph_objects as go

from plot.plot_utils import cut_dataframe


async def test_plot(real_df_h1, resample_df_h1):
    real_df_h1 = cut_dataframe(real_df_h1, None, None)
    resample_df_h1 = cut_dataframe(resample_df_h1, None, None)

    fig = go.Figure()
    fig.add_scatter(x=resample_df_h1.index, y=resample_df_h1['close'], mode='lines', name='M1 Close')
    fig.add_trace(
        go.Candlestick(
            x=real_df_h1.index,
            open=real_df_h1['open'],
            high=real_df_h1['high'],
            low=real_df_h1['low'],
            close=real_df_h1['close'],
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