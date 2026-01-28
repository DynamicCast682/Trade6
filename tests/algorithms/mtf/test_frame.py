

def test_frame(mtf_rendered):
    assert mtf_rendered.df_m1.index[0].to_pydatetime().month == 9
    assert mtf_rendered.df_m1.index[-1].to_pydatetime().month == 1
