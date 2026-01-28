import datetime

import pandas as pd
import pytest
import vectorbt as vbt
from plot.plot_utils import cut_dataframe
from src.logger import log
from test_consts import m3_target
import plotly.graph_objects as go

@pytest.fixture(scope='session')
def easy_df(real_df_h1):
    start = m3_target.to_pydatetime().replace(hour=0)
    end = start + datetime.timedelta(days=1)
    df = cut_dataframe(real_df_h1, start, end)

    # 0 8



    return df

def test_back_test(easy_df):
    df = easy_df
    prices = df['close']
    index = df.index
    orders = pd.DataFrame([
        dict(ts=index[0], size=+1.0),
        dict(ts=index[8], size=-1.0),
        # dict(ts=index[7], size=-0.5),
    ])
    size_s = orders.groupby("ts")["size"].sum()
    size_s = size_s.reindex(index, fill_value=0.0)
    pf = vbt.Portfolio.from_orders(
        close=prices,
        size=size_s,
        price=prices,  # исполняем по close
        size_type='percent',
        direction='longonly',
        init_cash=100_000.0,
        freq='1H',
    )
    print(pf.stats())
    print(pf.trades.records_readable)
    pf.plot().show()
    # pf.trades.plot_pnl().show()

def test_show(easy_df):
    df = easy_df
    fig = go.Figure()
    # fig.add_scatter(x=df.index, y=df['close'], mode='lines', name='M1 Close')
    # fig.add_scatter(x=df.index, y=df['open'], mode='lines', name='M1 Close')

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


