# ----------------- backtest via vectorbt (long+short) -----------------
from typing import Literal, Optional

import pandas as pd

from src.logger import log


def test_backtest_vectorbt(mtf_rendered):
    """
        Бэктест через vectorbt с поддержкой LONG и SHORT (одна позиция одновременно).

        Ордеры в targetpercent:
          LONG:  entry +1.0, partial -0.5, final -0.5 (или -1.0 если без partial)
          SHORT: entry -1.0, partial +0.5, final +0.5 (или +1.0 если без partial)

        entry_priority:
          что брать, если на одном баре одновременно entry_long и entry_short.
        """
    self = mtf_rendered
    init_cash: float = 10000.0
    fees: float = 0.0
    slippage: float = 0.0
    freq: str = "1T"
    mode: Literal["both", "long", "short"] = "both"
    entry_priority: Literal["long", "short"] = "long"

    if not self._signals_built or self.signals is None:
        raise RuntimeError("Сначала вызовите compute_all() и build_signals().")

    import vectorbt as vbt

    close = self.df_m1["close"].copy()
    sig = self.signals.reindex(close.index)

    exit_chain = ("m5", "m7", "m15", "m30", "m45", "h1", "h2", "h4")
    next_tf_map = {
        exit_chain[i]: (exit_chain[i + 1] if i + 1 < len(exit_chain) else None)
        for i in range(len(exit_chain))
    }

    order_size = pd.Series(0.0, index=close.index)

    in_pos = False
    side: Optional[Literal["long", "short"]] = None
    monitor_tf: Optional[str] = None
    partial_done = False

    entry_long = sig["entry_long"].fillna(False).astype(bool)
    entry_short = sig["entry_short"].fillna(False).astype(bool)
    entry_tf_long = sig["entry_tf_long"]
    entry_tf_short = sig["entry_tf_short"]

    def try_enter_long(t) -> bool:
        nonlocal in_pos, side, monitor_tf, partial_done
        if mode not in ("both", "long"):
            return False
        if not bool(entry_long.loc[t]):
            return False
        tf0 = entry_tf_long.loc[t]
        if not (isinstance(tf0, str) and tf0 in exit_chain):
            return False
        order_size.loc[t] = 1.0
        in_pos = True
        side = "long"
        monitor_tf = tf0
        partial_done = False
        return True

    def try_enter_short(t) -> bool:
        nonlocal in_pos, side, monitor_tf, partial_done
        if mode not in ("both", "short"):
            return False
        if not bool(entry_short.loc[t]):
            return False
        tf0 = entry_tf_short.loc[t]
        if not (isinstance(tf0, str) and tf0 in exit_chain):
            return False
        order_size.loc[t] = -1.0
        in_pos = True
        side = "short"
        monitor_tf = tf0
        partial_done = False
        return True

    for t in close.index:
        if not in_pos:
            # приоритет входа, если оба сигнала одновременно
            if entry_priority == "long":
                if try_enter_long(t):
                    continue
                if try_enter_short(t):
                    continue
            else:
                if try_enter_short(t):
                    continue
                if try_enter_long(t):
                    continue
            continue

        if monitor_tf is None or monitor_tf not in exit_chain:
            monitor_tf = "m5"

        if side == "long":
            # partial
            colp = f"partial_50_long_{monitor_tf}"
            if (not partial_done) and (colp in sig.columns) and bool(sig.at[t, colp]):
                order_size.loc[t] = -0.5
                partial_done = True
                continue

            # final
            colf = f"final_long_{monitor_tf}"
            if (colf in sig.columns) and bool(sig.at[t, colf]):
                order_size.loc[t] = -0.5 if partial_done else -1.0
                in_pos = False
                side = None
                monitor_tf = None
                partial_done = False
                continue

            # step up (без сделки)
            cole = f"exit_step_up_long_{monitor_tf}"
            if (cole in sig.columns) and bool(sig.at[t, cole]):
                monitor_tf = next_tf_map.get(monitor_tf, None)

        elif side == "short":
            # partial (закрываем 50% шорта => +0.5)
            colp = f"partial_50_short_{monitor_tf}"
            if (not partial_done) and (colp in sig.columns) and bool(sig.at[t, colp]):
                order_size.loc[t] = 0.5
                partial_done = True
                continue

            # final (закрываем остаток шорта)
            colf = f"final_short_{monitor_tf}"
            if (colf in sig.columns) and bool(sig.at[t, colf]):
                order_size.loc[t] = 0.5 if partial_done else 1.0
                in_pos = False
                side = None
                monitor_tf = None
                partial_done = False
                continue

            # step up (без сделки)
            cole = f"exit_step_up_short_{monitor_tf}"
            if (cole in sig.columns) and bool(sig.at[t, cole]):
                monitor_tf = next_tf_map.get(monitor_tf, None)

    pf = vbt.Portfolio.from_orders(
        close=close,
        size=order_size,
        size_type="targetpercent",
        init_cash=init_cash,
        fees=fees,
        slippage=slippage,
        freq=freq,
        direction="both",
    )
    stats = pf.stats()
    log.info(f"{stats}")
