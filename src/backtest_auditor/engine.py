"""A small backtest engine for one instrument, on daily or intraday bars.

Timing: the position returned for a bar is decided using data up to that bar's close.
It is assumed to be traded at that close and earns the return to the next close.
`delay=1` trades one bar later. Costs are charged on every change in position.

For intraday work add a boolean column `last`, true on the final bar of each session.
Positions are then closed at that bar and nothing is held overnight.
"""

import numpy as np
import pandas as pd

DAYS = 252


def backtest(prices: pd.DataFrame, positions: pd.Series, cost_bps: float, delay: int = 0) -> pd.DataFrame:
    close = prices["close"]
    held = positions.reindex(close.index).fillna(0.0).shift(1 + delay).fillna(0.0)
    if "last" in prices:
        held[prices["last"].shift(1, fill_value=True).astype(bool)] = 0.0
    turnover = held.diff().abs().fillna(held.abs())
    gross = held * close.pct_change().fillna(0.0)
    return pd.DataFrame({
        "position": held, "turnover": turnover, "gross": gross,
        "net": gross - turnover * cost_bps / 10_000,
    })


def by_day(values: pd.Series) -> pd.Series:
    return values.groupby(values.index.normalize()).sum()


def sharpe(returns: pd.Series, days_per_year: int = DAYS) -> float:
    """From daily returns. Annualised, with no risk-free deduction."""
    sd = returns.std()
    return 0.0 if not sd > 1e-12 else float(returns.mean() / sd * np.sqrt(days_per_year))
