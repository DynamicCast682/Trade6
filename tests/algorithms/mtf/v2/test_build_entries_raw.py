import numpy as np
import pandas as pd
import pytest

from src.logger import log


@pytest.fixture(scope="session")
def self(mtfv2):
    mtfv2.compute_all()
    mtfv2.build_entries_raw()
    return mtfv2


def test_long_cond(self, mtfv2_ttt1):
    long_cond = self.first_part_long_cond[mtfv2_ttt1.target_index]
    assert long_cond
    assert np.sum(self.first_part_long_cond) < self.l / 1.5


def test_first_part_second_half_summary(self, mtfv2_ttt1):
    assert np.sum(self.first_part_second_half_array)
    assert np.sum(self.first_part_second_half_summary)


def test_first_part_first_half_frame(self, mtfv2_ttt1):
    self.first_part_first_half_frame = pd.DataFrame([], columns=list(self.TF_ORDER))
    for i in range(self.TF_ORDER_LEN):
        tf = self.TF_ORDER[i]
        self.first_part_first_half_frame[tf] = (self.m1_ind[tf]["+DI"] > self.m1_ind[tf]["-DI"])
        self.first_part_first_half_frame[tf] &= (self.m1_ind[tf]["ADX"] > self.m1_ind[tf]["+DI"])
        self.first_part_first_half_frame[tf] &= (self.m1_ind[tf]["ADX"] > self.m1_ind[tf]["-DI"])
        self.first_part_first_half_frame[tf] |= self._cross_down(self.m1_ind[tf]["ADX"], self.m1_ind[tf]["+DI"])
    assert np.sum(self.first_part_first_half_frame.to_numpy())

    self.first_part_first_half_frame = pd.DataFrame([], columns=list(self.TF_ORDER))
    for i in range(self.TF_ORDER_LEN):
        tf = self.TF_ORDER[i]
        self.first_part_first_half_frame[tf] = (self.m1_ind[tf]["+DI"] > self.m1_ind[tf]["-DI"])
        self.first_part_first_half_frame[tf] &= (self.m1_ind[tf]["ADX"] > self.m1_ind[tf]["+DI"])
        self.first_part_first_half_frame[tf] &= (self.m1_ind[tf]["ADX"] > self.m1_ind[tf]["-DI"])
    assert np.sum(self.first_part_first_half_frame.to_numpy())

    self.first_part_first_half_frame = pd.DataFrame([], columns=list(self.TF_ORDER))
    for i in range(self.TF_ORDER_LEN):
        tf = self.TF_ORDER[i]
        self.first_part_first_half_frame[tf] = self._cross_down(self.m1_ind[tf]["ADX"], self.m1_ind[tf]["+DI"])
    assert np.sum(self.first_part_first_half_frame.to_numpy())


def test_build_entries_raw(self, mtfv2_ttt1):
    log.info(self.first_part_first_half_array.shape)

    an = np.any(self.first_part_first_half_array, axis=1)
    assert len(an) == self.first_part_first_half_array.shape[0]
    log.info(np.sum(an))
    assert np.sum(self.first_part_first_half_array)
