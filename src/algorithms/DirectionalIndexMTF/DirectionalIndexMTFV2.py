from __future__ import annotations

from typing import Dict, Optional, Tuple

import numpy as np
import pandas as pd

from src.algorithms.DirectionalIndexMTF.BuildRepo import BuildRepo
from src.algorithms.DirectionalIndexMTF.DirectionalIndexMTF import DirectionalIndexMTF


class DirectionalIndexMTFV2(DirectionalIndexMTF):
    """
    Обновлённая версия DirectionalIndexMTF под новые условия (LONG/SHORT).

    Таймфреймы поиска входа (сверху вниз):
        H1 -> M45 -> M30 -> M15 -> M10 -> M7 -> M5 -> M3

    Ключевые понятия (на TF):
      - "ADX выше обоих DI"     : ADX > +DI и ADX > -DI
      - "ADX между DI" (тренд) : +DI > -DI и -DI < ADX < +DI   (для long)
                                -DI > +DI и +DI < ADX < -DI   (для short)

    Вход LONG:
      Режим 1 (H1 неопределённость): на H1 +DI > -DI и ADX > +DI и -DI.
        - Если на текущем TF ADX пересекает +DI сверху вниз и попадает "между DI" -> вход на этом TF.
        - Если на TF нет пересечения -> ищем то же самое последовательно на младших TF.

      Режим 2 (H1 тренд вверх): на H1 +DI > -DI и ADX "между DI".
        - Ищем на младших TF событие:
            ADX пересекает +DI или -DI сверху вниз и после пересечения оказывается "между DI".
          (то есть: до пересечения ADX был >= линии, после — ниже неё и при этом между -DI и +DI)

      Режим 3 (H1 боковик): на H1 ADX < +DI и ADX < -DI.
        - Ищем на младших TF повтор условия из п.2.
        - При этом допускается “спуск режима”: если на M45 уже +DI > -DI и ADX между DI,
          то далее ищем п.2 на ещё более младших TF.

    SHORT — зеркально:
      - везде меняются роли +DI и -DI.

    Стоп-лосс:
      - 100% объёма: за пересечение +DI и -DI на TF входа (логика уровня сигналов; цена уровня в этом классе не считается).

    Выход (упрощённый сигналинг под новые правила):
      - После входа фиксируем "текущий TF контроля" = TF входа.
      - Если на этом TF ADX был между DI (при направлении сделки), держим до тех пор,
        пока ADX не станет выше ключевой линии (+DI для long, -DI для short).
      - В момент ADX > ключа: закрыть 10% и переходить к следующему более старшему TF по цепочке.
      - Если на каком-то TF ADX > ключа, а на более старших TF ADX уже НЕ между DI,
        то остаток закрывается при финальном флипе (+DI < -DI для long / +DI > -DI для short)
        на последнем TF, где ADX был между DI.
    """

    TF_ORDER: Tuple[str, ...] = ("h1", "m45", "m30", "m15", "m10", "m7", "m5", "m3")
    TF_ORDER_LEN = len(TF_ORDER)
    TF_TO_RULE: Dict[str, str] = {
        "m1": "1T",
        "m3": "3T",
        "m5": "5T",
        "m7": "7T",
        "m10": "10T",
        "m15": "15T",
        "m30": "30T",
        "m45": "45T",
        "h1": "1H",
    }
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.build_repo = BuildRepo()
    # ----------------- V2 helpers -----------------

    def _pdi(self, tf: str) -> str:
        return f"+DI_{tf.upper()}"

    def _mdi(self, tf: str) -> str:
        return f"-DI_{tf.upper()}"

    def _adx_col(self, tf: str) -> str:
        return f"ADX_{tf.upper()}"

    @staticmethod
    def _cross_any_down(adx: pd.Series, line: pd.Series) -> pd.Series:
        """ADX пересекает line сверху вниз."""
        return (adx.shift(1) >= line.shift(1)) & (adx < line)

    # --- regime predicates on a TF (already on M1 timeline via ind DataFrame) ---

    def _is_up_trend_between_long(self, tf: str, ind: pd.DataFrame) -> pd.Series:
        """+DI > -DI and -DI < ADX < +DI"""
        adx = ind[self._adx_col(tf)]
        pdi = ind[self._pdi(tf)]
        mdi = ind[self._mdi(tf)]
        return (pdi > mdi) & (adx > mdi) & (adx < pdi)

    def _is_down_trend_between_short(self, tf: str, ind: pd.DataFrame) -> pd.Series:
        """-DI > +DI and +DI < ADX < -DI"""
        adx = ind[self._adx_col(tf)]
        pdi = ind[self._pdi(tf)]
        mdi = ind[self._mdi(tf)]
        return (mdi > pdi) & (adx > pdi) & (adx < mdi)

    def _is_adx_above_both(self, tf: str, ind: pd.DataFrame) -> pd.Series:
        """ADX > +DI and ADX > -DI"""
        adx = ind[self._adx_col(tf)]
        pdi = ind[self._pdi(tf)]
        mdi = ind[self._mdi(tf)]
        return (adx > pdi) & (adx > mdi)

    def _is_adx_below_both(self, tf: str, ind: pd.DataFrame) -> pd.Series:
        """ADX < +DI and ADX < -DI"""
        adx = ind[self._adx_col(tf)]
        pdi = ind[self._pdi(tf)]
        mdi = ind[self._mdi(tf)]
        return (adx < pdi) & (adx < mdi)

    # ----------------- entry triggers V2 -----------------

    def _long_trigger_mode1_on_tf(self, tf: str, ind: pd.DataFrame) -> pd.Series:
        """
        Режим 1: ADX > +DI и -DI, +DI > -DI, и ADX пересекает +DI сверху вниз,
        после чего ADX оказывается между DI (ADX > -DI и ADX < +DI).
        """
        adx = ind[self._adx_col(tf)]
        pdi = ind[self._pdi(tf)]
        mdi = ind[self._mdi(tf)]
        pre = (pdi > mdi) & (adx.shift(1) > pdi.shift(1)) & (adx.shift(1) > mdi.shift(1))
        cross = self._cross_any_down(adx, pdi)
        post_between = (pdi > mdi) & (adx > mdi) & (adx < pdi)
        return pre & cross & post_between

    def _long_trigger_mode2_on_tf(self, tf: str, ind: pd.DataFrame) -> pd.Series:
        """
        Режим 2: на младшем TF ищем пересечение ADX сверху вниз через +DI или -DI,
        и после пересечения ADX оказывается между DI (при +DI > -DI).
        """
        adx = ind[self._adx_col(tf)]
        pdi = ind[self._pdi(tf)]
        mdi = ind[self._mdi(tf)]
        cross_p = self._cross_any_down(adx, pdi)
        cross_m = self._cross_any_down(adx, mdi)
        post_between = (pdi > mdi) & (adx > mdi) & (adx < pdi)
        return (cross_p | cross_m) & post_between

    def _short_trigger_mode1_on_tf(self, tf: str, ind: pd.DataFrame) -> pd.Series:
        """Зеркально LONG режим 1: ADX > +DI и -DI, -DI > +DI, ADX пересекает -DI сверху вниз и попадает между DI."""
        adx = ind[self._adx_col(tf)]
        pdi = ind[self._pdi(tf)]
        mdi = ind[self._mdi(tf)]
        pre = (mdi > pdi) & (adx.shift(1) > pdi.shift(1)) & (adx.shift(1) > mdi.shift(1))
        cross = self._cross_any_down(adx, mdi)
        post_between = (mdi > pdi) & (adx > pdi) & (adx < mdi)
        return pre & cross & post_between

    def _short_trigger_mode2_on_tf(self, tf: str, ind: pd.DataFrame) -> pd.Series:
        """Зеркально LONG режим 2: пересечение ADX сверху вниз через +DI или -DI и далее ADX между DI при -DI > +DI."""
        adx = ind[self._adx_col(tf)]
        pdi = ind[self._pdi(tf)]
        mdi = ind[self._mdi(tf)]
        cross_p = self._cross_any_down(adx, pdi)
        cross_m = self._cross_any_down(adx, mdi)
        post_between = (mdi > pdi) & (adx > pdi) & (adx < mdi)
        return (cross_p | cross_m) & post_between

    # ----------------- compute -----------------

    def compute_all(self):
        """
        Пересчитывает DMI/ADX на TF_TO_RULE и формирует m1_ind.
        Использует базовые _dmi/_adx/_to_m1 из родителя.
        """
        n = self.params.dmi_n

        # frames уже созданы в __init__ родителя; но V2 меняет TF_TO_RULE.
        # если в родителе frames не содержит нужных TF — пересоздадим безопасно.
        if not hasattr(self, "frames") or "m1" not in self.frames:
            self.frames = {"m1": self.df_m1}

        # ресемплинг по V2 mapping
        for tf, rule in self.TF_TO_RULE.items():
            if tf == "m1":
                continue
            self.frames[tf] = self.frames_work.m1_to(rule)

        # native индикаторы
        self.native = {}
        for tf, df in self.frames.items():
            plus, minus, adx = self._dmi(df, n)
            self.native[tf] = {"+DI": plus, "-DI": minus, "ADX": adx}

        # m1_ind (ffill) для TF_ORDER
        self.m1_ind = {tf: pd.DataFrame(index=self.df_m1.index) for tf in self.TF_ORDER}
        for tf in self.TF_ORDER:
            self.m1_ind[tf]["+DI"] = self._to_m1(self.native[tf]["+DI"])
            self.m1_ind[tf]["-DI"] = self._to_m1(self.native[tf]["-DI"])
            self.m1_ind[tf]["ADX"] = self._to_m1(self.native[tf]["ADX"])

        self._computed = True
        self._signals_built = False

    # ----------------- build_signals pipeline -----------------

    def build_signals(self):
        if not self._computed or self.m1_ind is None:
            raise RuntimeError("Сначала вызовите compute_all().")

        self._ind = self.m1_ind
        self._idx = self._ind.index

        self.build_entries_raw()
        self._build_is_tf_close_map_v2()
        self._build_entries_aligned_v2()
        self._build_exits_v2()
        self._assemble_signals_v2()

        self._signals_built = True

    # ----------------- entries V2 -----------------
    def build_entries_raw(self):
        self.build_first_part()

    def build_first_part(self):
        self.first_part_first_half_frame = pd.DataFrame([], columns=list(self.TF_ORDER))
        self.first_part_second_half_frame = pd.DataFrame([], columns=list(self.TF_ORDER[1:]))

        for i in range(self.TF_ORDER_LEN):
            tf = self.TF_ORDER[i]
            self.first_part_first_half_frame[tf] = (self.m1_ind[tf]["+DI"] > self.m1_ind[tf]["-DI"])
            self.first_part_first_half_frame[tf] &= (self.m1_ind[tf]["ADX"] > self.m1_ind[tf]["+DI"])
            self.first_part_first_half_frame[tf] &= (self.m1_ind[tf]["ADX"] > self.m1_ind[tf]["-DI"])
            self.first_part_first_half_frame[tf] |= self._cross_down(self.m1_ind[tf]["ADX"], self.m1_ind[tf]["+DI"])

            if i + 1 < self.TF_ORDER_LEN:
                tf1 = self.TF_ORDER[i + 1]
                self.first_part_second_half_frame[tf1] = (self.m1_ind["h1"]["ADX"] > self.m1_ind["h1"]["-DI"])
                self.first_part_second_half_frame[tf1] &= (self.m1_ind["h1"]["+DI"] > self.m1_ind["h1"]["ADX"])

                self.first_part_second_half_frame[tf1] &= self._cross_down(self.m1_ind[tf1]["ADX"],
                                                                           self.m1_ind[tf1]["+DI"])
                self.first_part_second_half_frame[tf1] &= (self.m1_ind[tf1]["ADX"] > self.m1_ind[tf1]["-DI"])
                self.first_part_second_half_frame[tf1] &= (self.m1_ind[tf1]["+DI"] > self.m1_ind[tf1]["ADX"])

            self.first_part_first_half_array = self.first_part_first_half_frame.to_numpy(dtype=np.bool8)
            self.first_part_first_half_summary = np.any(self.first_part_first_half_array, axis=1)

            self.first_part_second_half_array = self.first_part_second_half_frame.to_numpy(dtype=np.bool8)
            self.first_part_second_half_summary = np.any(self.first_part_second_half_array, axis=1)

            self.first_part_long_cond = self.first_part_first_half_summary | self.first_part_second_half_summary

    def _build_entries_raw_v2(self):
        ind = self._ind
        idx = self._idx

        tfs = list(self.TF_ORDER)
        lower_tfs = tfs[1:]  # ниже H1

        # -------------------- LONG: режим H1 --------------------
        h1_p_gt = ind[self._pdi("h1")] > ind[self._mdi("h1")]
        h1_adx_above_both = self._is_adx_above_both("h1", ind)
        h1_adx_between_long = self._is_up_trend_between_long("h1", ind)
        h1_adx_below_both = self._is_adx_below_both("h1", ind)

        self.h1_regime_long_mode1 = h1_p_gt & h1_adx_above_both
        self.h1_regime_long_mode2 = h1_adx_between_long
        self.h1_regime_long_mode3 = h1_adx_below_both

        # триггеры long
        self.long_trig_mode1_raw = {tf: self._long_trigger_mode1_on_tf(tf, ind) for tf in tfs}
        self.long_trig_mode2_raw = {tf: self._long_trigger_mode2_on_tf(tf, ind) for tf in lower_tfs}

        self.entry_long_raw = pd.Series(False, index=idx)
        self.entry_tf_long_raw = pd.Series(index=idx, dtype="object")

        # helper: применить список (tf -> signal) по TF_ORDER, заполнив entry + entry_tf
        def fill_first_hits(entry: pd.Series, entry_tf: pd.Series, allow: pd.Series, trig_map: dict,
                            tf_list: list[str]):
            for tf in tf_list:
                m = trig_map[tf] & allow & (~entry)
                if m.any():
                    entry |= m
                    entry_tf[m] = tf
            return entry, entry_tf

        # Case A: H1 mode1 -> mode1 по всем TF (включая H1)
        self.entry_long_raw, self.entry_tf_long_raw = fill_first_hits(
            self.entry_long_raw,
            self.entry_tf_long_raw,
            self.h1_regime_long_mode1.copy(),
            self.long_trig_mode1_raw,
            tfs,
        )

        # Case B: H1 mode2 -> mode2 только ниже H1
        self.entry_long_raw, self.entry_tf_long_raw = fill_first_hits(
            self.entry_long_raw,
            self.entry_tf_long_raw,
            self.h1_regime_long_mode2 & (~self.entry_long_raw),
            self.long_trig_mode2_raw,
            lower_tfs,
        )

        # Case C: H1 mode3 -> mode2, но если M45 "между", то искать ниже M45 (c M30)
        allow_mode3 = self.h1_regime_long_mode3 & (~self.entry_long_raw)

        self.m45_regime_like_mode2_long = allow_mode3 & self._is_up_trend_between_long("m45", ind)
        if self.m45_regime_like_mode2_long.any():
            # ниже M45: M30..M3
            tf_from_m30 = tfs[tfs.index("m30"):]
            local_trig = {tf: self._long_trigger_mode2_on_tf(tf, ind) for tf in tf_from_m30}
            self.entry_long_raw, self.entry_tf_long_raw = fill_first_hits(
                self.entry_long_raw,
                self.entry_tf_long_raw,
                self.m45_regime_like_mode2_long & (~self.entry_long_raw),
                local_trig,
                tf_from_m30,
            )

        # fallback: mode2 по всем lower_tfs
        self.entry_long_raw, self.entry_tf_long_raw = fill_first_hits(
            self.entry_long_raw,
            self.entry_tf_long_raw,
            allow_mode3 & (~self.entry_long_raw),
            {tf: self._long_trigger_mode2_on_tf(tf, ind) for tf in lower_tfs},
            lower_tfs,
        )

        # -------------------- SHORT: режим H1 --------------------
        h1_m_gt = ind[self._mdi("h1")] > ind[self._pdi("h1")]
        h1_adx_between_short = self._is_down_trend_between_short("h1", ind)

        self.h1_regime_short_mode1 = h1_m_gt & h1_adx_above_both
        self.h1_regime_short_mode2 = h1_adx_between_short
        self.h1_regime_short_mode3 = h1_adx_below_both

        self.short_trig_mode1_raw = {tf: self._short_trigger_mode1_on_tf(tf, ind) for tf in tfs}
        self.short_trig_mode2_raw = {tf: self._short_trigger_mode2_on_tf(tf, ind) for tf in lower_tfs}

        self.entry_short_raw = pd.Series(False, index=idx)
        self.entry_tf_short_raw = pd.Series(index=idx, dtype="object")

        # Case A: H1 mode1 -> mode1 по всем TF
        self.entry_short_raw, self.entry_tf_short_raw = fill_first_hits(
            self.entry_short_raw,
            self.entry_tf_short_raw,
            self.h1_regime_short_mode1.copy(),
            self.short_trig_mode1_raw,
            tfs,
        )

        # Case B: H1 mode2 -> mode2 ниже H1
        self.entry_short_raw, self.entry_tf_short_raw = fill_first_hits(
            self.entry_short_raw,
            self.entry_tf_short_raw,
            self.h1_regime_short_mode2 & (~self.entry_short_raw),
            self.short_trig_mode2_raw,
            lower_tfs,
        )

        # Case C: H1 mode3 -> mode2; если M45 "между", то ниже M45
        allow_mode3 = self.h1_regime_short_mode3 & (~self.entry_short_raw)

        self.m45_regime_like_mode2_short = allow_mode3 & self._is_down_trend_between_short("m45", ind)
        if self.m45_regime_like_mode2_short.any():
            tf_from_m30 = tfs[tfs.index("m30"):]
            local_trig = {tf: self._short_trigger_mode2_on_tf(tf, ind) for tf in tf_from_m30}
            self.entry_short_raw, self.entry_tf_short_raw = fill_first_hits(
                self.entry_short_raw,
                self.entry_tf_short_raw,
                self.m45_regime_like_mode2_short & (~self.entry_short_raw),
                local_trig,
                tf_from_m30,
            )

        # fallback: mode2 по всем lower_tfs
        self.entry_short_raw, self.entry_tf_short_raw = fill_first_hits(
            self.entry_short_raw,
            self.entry_tf_short_raw,
            allow_mode3 & (~self.entry_short_raw),
            {tf: self._short_trigger_mode2_on_tf(tf, ind) for tf in lower_tfs},
            lower_tfs,
        )

    def _build_is_tf_close_map_v2(self):
        idx = self._idx
        self.is_tf_close_map = {}
        for tf in self.TF_ORDER:
            self.is_tf_close_map[tf] = pd.Series(idx.isin(self.frames[tf].index), index=idx)

    def _build_entries_aligned_v2(self):
        idx = self._idx

        # align LONG to TF close of its chosen TF
        entry_long_aligned = pd.Series(False, index=idx)
        for tf in self.TF_ORDER:
            m = self.entry_tf_long_raw == tf
            if m.any():
                entry_long_aligned |= (m & self.is_tf_close_map[tf])

        self.entry_long_aligned = entry_long_aligned
        self.entry_tf_long_aligned = self.entry_tf_long_raw.where(self.entry_long_aligned, other=None)

        # align SHORT
        entry_short_aligned = pd.Series(False, index=idx)
        for tf in self.TF_ORDER:
            m = self.entry_tf_short_raw == tf
            if m.any():
                entry_short_aligned |= (m & self.is_tf_close_map[tf])

        self.entry_short_aligned = entry_short_aligned
        self.entry_tf_short_aligned = self.entry_tf_short_raw.where(self.entry_short_aligned, other=None)

    # ----------------- exits V2 -----------------

    def _build_exits_v2(self):
        """
        Выходные сигналы (уровень “сигналов”, не исполнения):
          - tp10_long_{tf}: событие ADX > +DI (при +DI>-DI) на tf
          - tp10_short_{tf}: событие ADX > -DI (при -DI>+DI) на tf
          - final_long_{tf}: +DI < -DI на tf
          - final_short_{tf}: +DI > -DI на tf

        Это не полноценная симуляция “перехода контроля TF вверх”, но даёт
        диагностические события под новую логику.
        """
        ind = self._ind
        idx = self._idx

        chain = tuple(reversed(self.TF_ORDER))  # от младших к старшим для эскалации

        def long_between(tf: str) -> pd.Series:
            adx = ind[self._adx_col(tf)]
            pdi = ind[self._pdi(tf)]
            mdi = ind[self._mdi(tf)]
            return (pdi > mdi) & (adx > mdi) & (adx < pdi)

        def long_adx_above_key(tf: str) -> pd.Series:
            adx = ind[self._adx_col(tf)]
            pdi = ind[self._pdi(tf)]
            mdi = ind[self._mdi(tf)]
            return (pdi > mdi) & (adx > pdi)

        def long_flip(tf: str) -> pd.Series:
            pdi = ind[self._pdi(tf)]
            mdi = ind[self._mdi(tf)]
            return pdi < mdi

        def short_between(tf: str) -> pd.Series:
            adx = ind[self._adx_col(tf)]
            pdi = ind[self._pdi(tf)]
            mdi = ind[self._mdi(tf)]
            return (mdi > pdi) & (adx > pdi) & (adx < mdi)

        def short_adx_above_key(tf: str) -> pd.Series:
            adx = ind[self._adx_col(tf)]
            pdi = ind[self._pdi(tf)]
            mdi = ind[self._mdi(tf)]
            return (mdi > pdi) & (adx > mdi)

        def short_flip(tf: str) -> pd.Series:
            pdi = ind[self._pdi(tf)]
            mdi = ind[self._mdi(tf)]
            return pdi > mdi

        self.between_long_map = {tf: long_between(tf) for tf in chain}
        self.between_short_map = {tf: short_between(tf) for tf in chain}

        self.tp10_long = pd.DataFrame({f"tp10_long_{tf}": long_adx_above_key(tf) for tf in chain}, index=idx)
        self.tp10_short = pd.DataFrame({f"tp10_short_{tf}": short_adx_above_key(tf) for tf in chain}, index=idx)

        self.final_long = pd.DataFrame({f"final_long_{tf}": long_flip(tf) for tf in chain}, index=idx)
        self.final_short = pd.DataFrame({f"final_short_{tf}": short_flip(tf) for tf in chain}, index=idx)

        # “экстренное закрытие”: если ADX > ключа, а на двух следующих (старших) TF уже не between
        self.emergency_long = pd.DataFrame(index=idx)
        self.emergency_short = pd.DataFrame(index=idx)
        for i, tf in enumerate(chain):
            next1 = chain[i + 1] if i + 1 < len(chain) else None
            next2 = chain[i + 2] if i + 2 < len(chain) else None
            if next1 is None or next2 is None:
                self.emergency_long[f"emergency_long_{tf}"] = False
                self.emergency_short[f"emergency_short_{tf}"] = False
                continue
            self.emergency_long[f"emergency_long_{tf}"] = (
                    self.tp10_long[f"tp10_long_{tf}"] & (~self.between_long_map[next1]) & (
                ~self.between_long_map[next2])
            )
            self.emergency_short[f"emergency_short_{tf}"] = (
                    self.tp10_short[f"tp10_short_{tf}"] & (~self.between_short_map[next1]) & (
                ~self.between_short_map[next2])
            )

    # ----------------- assemble -----------------

    def _assemble_signals_v2(self):
        idx = self._idx

        base = pd.DataFrame(
            {
                "entry_long": self.entry_long_aligned.astype(bool),
                "entry_short": self.entry_short_aligned.astype(bool),
                "entry_tf_long": self.entry_tf_long_aligned.astype("object"),
                "entry_tf_short": self.entry_tf_short_aligned.astype("object"),
                **{f"is_{tf}_close": self.is_tf_close_map[tf].astype(bool) for tf in self.TF_ORDER},
                # regimes for debugging
                "h1_mode1_long": self.h1_regime_long_mode1.astype(bool),
                "h1_mode2_long": self.h1_regime_long_mode2.astype(bool),
                "h1_mode3_long": self.h1_regime_long_mode3.astype(bool),
                "h1_mode1_short": self.h1_regime_short_mode1.astype(bool),
                "h1_mode2_short": self.h1_regime_short_mode2.astype(bool),
                "h1_mode3_short": self.h1_regime_short_mode3.astype(bool),
            },
            index=idx,
        )

        blocks = [base]

        # exits blocks (tp10/emergency/final)
        blocks += [self.tp10_long, self.tp10_short, self.emergency_long, self.emergency_short, self.final_long,
                   self.final_short]

        self.signals = pd.concat(blocks, axis=1)

        # финальные алиасы (как в V1)
        self.entry_long = self.entry_long_aligned
        self.entry_short = self.entry_short_aligned
        self.entry_tf_long = self.entry_tf_long_aligned
        self.entry_tf_short = self.entry_tf_short_aligned
