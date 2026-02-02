from copy import copy, deepcopy

import numpy as np
import pandas as pd
import pytest

from src.algorithms.DirectionalIndexMTF.v2.FirstPart import FirstPart
from src.logger import log


@pytest.fixture(scope="session")
def self(mtfv2):
    mtfv2.compute_all()
    # mtfv2.build_entries_raw()
    fp = FirstPart(mtfv2)
    fp.build()
    return fp

def test_sign_string(self):
    log.info(f'{self.sign_string}')
    assert np.any(np.char.not_equal(self.sign_string, ''))
    wn = self.sign_string[np.char.not_equal(self.sign_string, '')]
    log.info(wn)
def test_fh_string(self):
    assert np.sum(self.fh_max_index != 0) == np.sum(self.fh_summary)
    # assert np.sum(self.fh_sign_string != None) == np.sum(self.fh_summary)
    log.info(f'{self.fh_sign_string}')