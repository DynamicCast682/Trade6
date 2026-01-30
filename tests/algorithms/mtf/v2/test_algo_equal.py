from src.logger import log


def test_algo_equal(mtfv2_rendered, mtfv2_ttt1):
    adx = mtfv2_rendered.native["m30"]["ADX"][mtfv2_ttt1.target]
    plus = mtfv2_rendered.native["m30"]["+DI"][mtfv2_ttt1.target]
    minus = mtfv2_rendered.native["m30"]["-DI"][mtfv2_ttt1.target]

    assert plus > adx
    assert adx > minus

    assert plus > 22


def test_equal_ttt4(mtfv2_rendered, mtfv2_ttt4):
    adx = mtfv2_rendered.native["m15"]["ADX"][mtfv2_ttt4.target]
    plus = mtfv2_rendered.native["m15"]["+DI"][mtfv2_ttt4.target]
    minus = mtfv2_rendered.native["m15"]["-DI"][mtfv2_ttt4.target]

    assert plus > adx
    assert adx > minus

    assert plus > 30
    log.info(f'{adx} {minus} {plus}')