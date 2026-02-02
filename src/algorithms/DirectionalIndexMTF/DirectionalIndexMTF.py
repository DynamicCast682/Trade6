from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional, Tuple, Literal

import pandas as pd
import talib as ta

from src.market_data.FramesWork import FramesWork


@dataclass(frozen=True)
class DMIParams:
    dmi_n: int = 14


class DirectionalIndexMTF:
    """
    Мульти-таймфреймовый алгоритм входа/выхода по ADX / +DI / -DI.

    Таймфреймы поиска входа (сверху вниз):
        H4 -> H2 -> H1 -> M45 -> M30 -> M15 -> M7 -> M5

    Вход:
      LONG:
        - На TF: +DI > -DI и ADX пересекает +DI сверху вниз.
        - Приоритет: если на H4 есть сигнал -> вход.
        - Иначе, если на H4 +DI > -DI и ADX между -DI и +DI -> ищем такой же сигнал ниже по TF_ORDER.

      SHORT (зеркально):
        - На TF: -DI > +DI и ADX пересекает -DI сверху вниз.
        - Приоритет: если на H4 есть сигнал -> вход.
        - Иначе, если на H4 -DI > +DI и ADX между +DI и -DI -> ищем такой же сигнал ниже.

    Выход (эскалация контроля TF вверх по цепочке):
      LONG:
        - Пока ADX между +DI и -DI при +DI > -DI, держим.
        - Когда ADX становится выше +DI на текущем TF -> переходим на следующий TF вверх.
        - Если ADX > +DI на текущем TF, но на следующих двух TF ADX НЕ между (+DI,-DI) (при +DI > -DI) ->
          частично закрываем 50%, остаток закрываем при +DI < -DI.

      SHORT (зеркально):
        - Пока ADX между +DI и -DI при -DI > +DI, держим.
        - Когда ADX становится выше -DI на текущем TF -> переходим на следующий TF вверх.
        - Если ADX > -DI на текущем TF, но на следующих двух TF ADX НЕ между (+DI,-DI) (при -DI > +DI) ->
          частично закрываем 50%, остаток закрываем при +DI > -DI.
    """

    TF_ORDER: Tuple[str, ...] = ("h4", "h2", "h1", "m45", "m30", "m15", "m7", "m5")
    TF_TO_RULE: Dict[str, str] = {
        "m1": "1T",
        "m5": "5T",
        "m7": "7T",
        "m15": "15T",
        "m30": "30T",
        "m45": "45T",
        "h1": "1H",
        "h2": "2H",
        "h4": "4H",
    }

    def __init__(self, df_m1: pd.DataFrame, **kwargs):
        """
        df_m1: DataFrame с индексом DatetimeIndex и колонками open, high, low, close, volume (volume опционально).
        kwargs:
            - dmi_n: период DMI/ADX (по умолчанию 14)
        """
        self.df_m1 = df_m1
        self.l = len(df_m1)
        self.frames_work = FramesWork(df_m1)

        self.params = DMIParams(dmi_n=int(kwargs.get("dmi_n", 14)))

        # Ресемплинг под нужные ТФ
        self.frames: Dict[str, pd.DataFrame] = {"m1": self.df_m1}
        for tf, rule in self.TF_TO_RULE.items():
            if tf == "m1":
                continue
            self.frames[tf] = self.frames_work.m1_to(rule)

        # Нативные индикаторы по каждому ТФ (без ffill)
        self.native: Dict[str, Dict[str, pd.Series]] = {}

        # Индикаторы приведённые к M1 (ffill) для построения сигналов на M1-шкале
        self.m1_ind: Optional[pd.DataFrame] = None

        self.signals: Optional[pd.DataFrame] = None
        self._computed = False
        self._signals_built = False

        # На каком ТФ сработал вход
        self.entry_tf_long: Optional[pd.Series] = None
        self.entry_tf_short: Optional[pd.Series] = None

    # ----------------- helpers -----------------
    @staticmethod
    def _adx(df: pd.DataFrame, n: int) -> pd.Series:
        return pd.Series(
            ta.ADX(df["high"], df["low"], df["close"], timeperiod=n),
            index=df.index,
            name="ADX",
        )

    @staticmethod
    def _dmi(df: pd.DataFrame, n: int) -> Tuple[pd.Series, pd.Series, pd.Series]:
        plus = pd.Series(
            ta.PLUS_DI(df["high"], df["low"], df["close"], timeperiod=n),
            index=df.index,
            name="+DI",
        )
        minus = pd.Series(
            ta.MINUS_DI(df["high"], df["low"], df["close"], timeperiod=n),
            index=df.index,
            name="-DI",
        )
        adx = DirectionalIndexMTF._adx(df, n)
        return plus, minus, adx

    def _to_m1(self, s: pd.Series) -> pd.Series:
        return s.reindex(self.df_m1.index, method="ffill")

    @staticmethod
    def _cross_down(a: pd.Series, b: pd.Series) -> pd.Series:
        # a пересекает b сверху вниз
        return (a.shift(1) >= b.shift(1)) & (a < b)

    @staticmethod
    def _cross_up(a: pd.Series, b: pd.Series) -> pd.Series:
        # a пересекает b сверху вниз
        return (a > b) & (a.shift(1) <= b.shift(1))

    @staticmethod
    def _cross_any(a: pd.Series, b: pd.Series):
        return ((a - b) * (a.shift(1) - b.shift(1)) <= 0) & (a != b)

    @staticmethod
    def _between_sorted(x: pd.Series, a: pd.Series, b: pd.Series) -> pd.Series:
        lo = pd.concat([a, b], axis=1).min(axis=1)
        hi = pd.concat([a, b], axis=1).max(axis=1)
        return (x >= lo) & (x <= hi)



    # ----------------- entry triggers -----------------
    def _long_trigger_on_tf(self, tf: str, ind: pd.DataFrame) -> pd.Series:
        """LONG: +DI > -DI и ADX пересекает +DI сверху вниз."""
        adx = ind[f"ADX_{tf.upper()}"]
        pdi = ind[f"+DI_{tf.upper()}"]
        mdi = ind[f"-DI_{tf.upper()}"]
        return (pdi > mdi) & self._cross_down(adx, pdi)

    def _short_trigger_on_tf(self, tf: str, ind: pd.DataFrame) -> pd.Series:
        """SHORT: -DI > +DI и ADX пересекает -DI сверху вниз."""
        adx = ind[f"ADX_{tf.upper()}"]
        pdi = ind[f"+DI_{tf.upper()}"]
        mdi = ind[f"-DI_{tf.upper()}"]
        return (mdi > pdi) & self._cross_down(adx, mdi)

    def _h4_mode_allows_search_long(self, ind: pd.DataFrame) -> pd.Series:
        """
        LONG: на H4 +DI > -DI и ADX между -DI и +DI (по тексту: ADX > -DI и ADX < +DI)
        """
        adx = ind["ADX_H4"]
        pdi = ind["+DI_H4"]
        mdi = ind["-DI_H4"]
        return (pdi > mdi) & self._between_sorted(adx, mdi, pdi)

    def _h4_mode_allows_search_short(self, ind: pd.DataFrame) -> pd.Series:
        """
        SHORT: на H4 -DI > +DI и ADX между +DI и -DI (ADX > +DI и ADX < -DI)
        """
        adx = ind["ADX_H4"]
        pdi = ind["+DI_H4"]
        mdi = ind["-DI_H4"]
        return (mdi > pdi) & self._between_sorted(adx, pdi, mdi)

    # ----------------- compute -----------------
    def compute_all(self):
        """Единоразовый расчёт DMI/ADX на всех ТФ и сборка m1_ind."""
        n = self.params.dmi_n

        for tf, df in self.frames.items():
            plus, minus, adx = self._dmi(df, n)
            self.native[tf] = {"+DI": plus, "-DI": minus, "ADX": adx}

        cols = {}
        for tf in self.TF_ORDER:
            cols[f"+DI_{tf.upper()}"] = self._to_m1(self.native[tf]["+DI"])
            cols[f"-DI_{tf.upper()}"] = self._to_m1(self.native[tf]["-DI"])
            cols[f"ADX_{tf.upper()}"] = self._to_m1(self.native[tf]["ADX"])

        self.m1_ind = pd.DataFrame(cols, index=self.df_m1.index)

        self._computed = True
        self._signals_built = False

    # ВСТАВЬ ВНУТРЬ КЛАССА DirectionalIndexMTF

    def build_signals(self):
        if not self._computed or self.m1_ind is None:
            raise RuntimeError("Сначала вызовите compute_all().")

        # контекст
        self._ind = self.m1_ind
        self._idx = self._ind.index
        self._lower_tfs = [tf for tf in self.TF_ORDER if tf != "h4"]
        self._exit_chain = ("m5", "m7", "m15", "m30", "m45", "h1", "h2", "h4")

        # pipeline (каждый шаг создаёт НОВЫЕ поля)
        self._build_entries_raw()
        self._build_is_tf_close_map()
        self._build_entries_aligned()
        self._build_exit_matrices_raw()
        self._assemble_signals()

        self._signals_built = True

    # ------------------------ ENTRIES ------------------------

    def _build_entries_raw(self):
        """Формирует сырые сигналы входа (raw), НЕ перезаписывая aligned."""
        ind = self._ind
        idx = self._idx
        lower_tfs = self._lower_tfs

        # LONG raw
        self.entry_h4_long_raw = self._long_trigger_on_tf("h4", ind)
        self.can_search_lower_long = self._h4_mode_allows_search_long(ind)
        self.tf_triggers_long_raw = {tf: self._long_trigger_on_tf(tf, ind) for tf in lower_tfs}

        self.entry_long_raw = self.entry_h4_long_raw.copy()
        self.entry_tf_long_raw = pd.Series(index=idx, dtype="object")
        self.entry_tf_long_raw[self.entry_h4_long_raw] = "h4"

        self.remaining_long = self.can_search_lower_long & (~self.entry_h4_long_raw)
        for tf in lower_tfs:
            sig_tf = self.tf_triggers_long_raw[tf] & self.remaining_long & (~self.entry_long_raw)
            if sig_tf.any():
                self.entry_long_raw |= sig_tf
                self.entry_tf_long_raw[sig_tf] = tf

        # SHORT raw
        self.entry_h4_short_raw = self._short_trigger_on_tf("h4", ind)
        self.can_search_lower_short = self._h4_mode_allows_search_short(ind)
        self.tf_triggers_short_raw = {tf: self._short_trigger_on_tf(tf, ind) for tf in lower_tfs}

        self.entry_short_raw = self.entry_h4_short_raw.copy()
        self.entry_tf_short_raw = pd.Series(index=idx, dtype="object")
        self.entry_tf_short_raw[self.entry_h4_short_raw] = "h4"

        remaining_short = self.can_search_lower_short & (~self.entry_h4_short_raw)
        for tf in lower_tfs:
            sig_tf = self.tf_triggers_short_raw[tf] & remaining_short & (~self.entry_short_raw)
            if sig_tf.any():
                self.entry_short_raw |= sig_tf
                self.entry_tf_short_raw[sig_tf] = tf

    def _build_is_tf_close_map(self):
        """Формирует self.is_tf_close_map (не перезаписывает прочие поля)."""
        idx = self._idx
        self.is_tf_close_map = {}
        for tf in self.TF_ORDER:
            tf_close_idx = self.frames[tf].index
            self.is_tf_close_map[tf] = pd.Series(idx.isin(tf_close_idx), index=idx)

    def _build_entries_aligned(self):
        """
        Формирует aligned-версии входов:
          - self.entry_long_aligned
          - self.entry_tf_long_aligned
          - self.entry_short_aligned
          - self.entry_tf_short_aligned

        Исходники raw не трогаются.
        """
        idx = self._idx

        # LONG aligned
        entry_long_aligned = pd.Series(False, index=idx)
        for tf in self.TF_ORDER:
            m = self.entry_tf_long_raw == tf
            if m.any():
                entry_long_aligned |= (m & self.is_tf_close_map[tf])

        self.entry_long_aligned = entry_long_aligned
        self.entry_tf_long_aligned = self.entry_tf_long_raw.where(self.entry_long_aligned, other=None)

        # SHORT aligned
        entry_short_aligned = pd.Series(False, index=idx)
        for tf in self.TF_ORDER:
            m = self.entry_tf_short_raw == tf
            if m.any():
                entry_short_aligned |= (m & self.is_tf_close_map[tf])

        self.entry_short_aligned = entry_short_aligned
        self.entry_tf_short_aligned = self.entry_tf_short_raw.where(self.entry_short_aligned, other=None)

    # ------------------------ EXITS ------------------------

    def _build_exit_matrices_raw(self):
        """
        Формирует матрицы выходов (raw):
          - exit_step_up_long_raw / exit_step_up_short_raw
          - partial_50_long_raw / partial_50_short_raw
          - final_long_raw / final_short_raw
        """
        ind = self._ind
        idx = self._idx
        exit_chain = self._exit_chain

        def long_between(tf: str) -> pd.Series:
            adx = ind[f"ADX_{tf.upper()}"]
            pdi = ind[f"+DI_{tf.upper()}"]
            mdi = ind[f"-DI_{tf.upper()}"]
            return (pdi > mdi) & self._between_sorted(adx, pdi, mdi)

        def long_above(tf: str) -> pd.Series:
            adx = ind[f"ADX_{tf.upper()}"]
            pdi = ind[f"+DI_{tf.upper()}"]
            mdi = ind[f"-DI_{tf.upper()}"]
            return (pdi > mdi) & (adx > pdi)

        def long_flip(tf: str) -> pd.Series:
            pdi = ind[f"+DI_{tf.upper()}"]
            mdi = ind[f"-DI_{tf.upper()}"]
            return pdi < mdi

        def short_between(tf: str) -> pd.Series:
            adx = ind[f"ADX_{tf.upper()}"]
            pdi = ind[f"+DI_{tf.upper()}"]
            mdi = ind[f"-DI_{tf.upper()}"]
            return (mdi > pdi) & self._between_sorted(adx, pdi, mdi)

        def short_above(tf: str) -> pd.Series:
            adx = ind[f"ADX_{tf.upper()}"]
            pdi = ind[f"+DI_{tf.upper()}"]
            mdi = ind[f"-DI_{tf.upper()}"]
            return (mdi > pdi) & (adx > mdi)

        def short_flip(tf: str) -> pd.Series:
            pdi = ind[f"+DI_{tf.upper()}"]
            mdi = ind[f"-DI_{tf.upper()}"]
            return pdi > mdi

        self.exit_step_up_long_raw = pd.DataFrame(
            {f"exit_step_up_long_{tf}": long_above(tf) for tf in exit_chain},
            index=idx,
        )
        self.exit_step_up_short_raw = pd.DataFrame(
            {f"exit_step_up_short_{tf}": short_above(tf) for tf in exit_chain},
            index=idx,
        )

        self.partial_50_long_raw = pd.DataFrame(index=idx)
        self.partial_50_short_raw = pd.DataFrame(index=idx)

        long_between_map = {tf: long_between(tf) for tf in exit_chain}
        short_between_map = {tf: short_between(tf) for tf in exit_chain}
        long_above_map = {tf: long_above(tf) for tf in exit_chain}
        short_above_map = {tf: short_above(tf) for tf in exit_chain}

        for i, tf in enumerate(exit_chain):
            next1 = exit_chain[i + 1] if i + 1 < len(exit_chain) else None
            next2 = exit_chain[i + 2] if i + 2 < len(exit_chain) else None
            if next1 is None or next2 is None:
                self.partial_50_long_raw[f"partial_50_long_{tf}"] = False
                self.partial_50_short_raw[f"partial_50_short_{tf}"] = False
                continue

            self.partial_50_long_raw[f"partial_50_long_{tf}"] = long_above_map[tf] & (~long_between_map[next1]) & (
                ~long_between_map[next2])
            self.partial_50_short_raw[f"partial_50_short_{tf}"] = short_above_map[tf] & (~short_between_map[next1]) & (
                ~short_between_map[next2])

        self.final_long_raw = pd.DataFrame(
            {f"final_long_{tf}": long_flip(tf) for tf in exit_chain},
            index=idx,
        )
        self.final_short_raw = pd.DataFrame(
            {f"final_short_{tf}": short_flip(tf) for tf in exit_chain},
            index=idx,
        )

    # ------------------------ ASSEMBLE ------------------------

    def _assemble_signals(self):
        """
        Собирает self.signals только из промежуточных (raw/aligned) полей.
        Ничего из них не меняет.
        """
        idx = self._idx

        base = pd.DataFrame(
            {
                # используем aligned как финальные входы
                "entry_long": self.entry_long_aligned.astype(bool),
                "entry_short": self.entry_short_aligned.astype(bool),
                "entry_tf_long": self.entry_tf_long_aligned.astype("object"),
                "entry_tf_short": self.entry_tf_short_aligned.astype("object"),
                **{f"is_{tf}_close": self.is_tf_close_map[tf].astype(bool) for tf in self.TF_ORDER},
            },
            index=idx,
        )

        self.signals = pd.concat(
            [
                base,
                self.exit_step_up_long_raw,
                self.exit_step_up_short_raw,
                self.partial_50_long_raw,
                self.partial_50_short_raw,
                self.final_long_raw,
                self.final_short_raw,
            ],
            axis=1,
        )

        # если хочешь сохранить "финальные" поля под прежними именами:
        self.entry_long = self.entry_long_aligned
        self.entry_short = self.entry_short_aligned
        self.entry_tf_long = self.entry_tf_long_aligned
        self.entry_tf_short = self.entry_tf_short_aligned



