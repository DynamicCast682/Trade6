


def test_trading_view_equal(mtfv2_rendered, mtfv2_ttt1):
    close = mtfv2_rendered.frames['m30']['close'][mtfv2_ttt1.target]
    assert 85 <= float(close) <= 86
