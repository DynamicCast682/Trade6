import pytest
import pandas as pd
import pytest

from utils.timeutils import TimeTargetTransform

from fixtures.real_frames import get_frame
from src.algorithms.DirectionalIndexMTF.DirectionalIndexMTF import DirectionalIndexMTF
from test_consts import crh2026_file_path_1min


@pytest.fixture(scope="session")
async def mtf():
    return DirectionalIndexMTF(await get_frame(crh2026_file_path_1min))


async def test_mtf(mtf):
    ...


@pytest.fixture(scope="session")
def mtf_rendered(mtf):
    mtf.compute_all()  # посчитать всё один раз
    mtf.build_signals()  # построить сигналы из уже посчитанных индикаторов
    return mtf


async def test_mtf_rendered(mtf_rendered):
    ...


h1_target1 = pd.to_datetime("2025-12-29 18:00", utc=True)

@pytest.fixture(scope='session')
def mtf_ttt1(mtf):
    return TimeTargetTransform(h1_target1,'H1', mtf.df_m1)


















