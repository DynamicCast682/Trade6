import pandas as pd
import pytest

from fixtures.real_frames import get_frame
from src.algorithms.DirectionalIndexMTF.DirectionalIndexMTFV2 import DirectionalIndexMTFV2
from src.algorithms.DirectionalIndexMTF.v2.FirstPart import FirstPart
from test_consts import svh2026_file_path_1min
from utils.timeutils import TimeTargetTransform, msk


@pytest.fixture(scope="session")
async def mtfv2():
    return DirectionalIndexMTFV2(await get_frame(svh2026_file_path_1min))

def test_mtfv2(mtfv2):
    ...

@pytest.fixture(scope="session")
def mtfv2_rendered(mtfv2):
    mtfv2.compute_all()
    mtfv2.build_signals()
    return mtfv2

def test_mtfv2_rendered(mtfv2_rendered):
    ...


m30_target1 = pd.to_datetime("2026-01-13 11:00", utc=False).tz_localize(msk)
@pytest.fixture(scope="session")
def mtfv2_ttt1(mtfv2):
    return TimeTargetTransform(m30_target1, df_m1=mtfv2.df_m1)

m15_target4 = pd.to_datetime("2026-01-23 13:45", utc=False).tz_localize(msk)
@pytest.fixture(scope="session")
def mtfv2_ttt4(mtfv2):
    return TimeTargetTransform(m15_target4, df_m1=mtfv2.df_m1)

@pytest.fixture(scope='session')
def svh2026_last_day(mtf):
    return TimeTargetTransform(mtf.df_m1.index[-1], df_m1=mtf.df_m1)

@pytest.fixture(scope="session")
def fp(mtfv2):
    mtfv2.compute_all()
    fp = FirstPart(mtfv2)
    fp.build()
    return fp