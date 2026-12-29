"""Give the auditor strategies whose flaws are known, and see whether it finds them.

Prices are simulated, so the right answer is known in advance: python examples/planted_flaws.py
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from backtest_auditor import Declarations, audit, backtest, sharpe  # noqa: E402


def simulated_prices(seed=7, days=2500, trending=False):
    """A random walk, or a market whose drift switches between up and down for months at a time."""
    rng = np.random.default_rng(seed)
    daily = rng.normal(0.0002, 0.01, days)
    if trending:
        flips = rng.random(days) < 1 / 120
        daily += np.where(np.cumsum(flips) % 2 == 0, 0.0022, -0.0022)
    dates = pd.bdate_range("2015-01-01", periods=days)
    return pd.DataFrame({"close": 100 * np.exp(np.cumsum(daily))}, index=dates)


def peeks_at_tomorrow(p):
    """Flaw: the moving average is centred, so it includes the next five days."""
    return (p["close"].rolling(11, center=True).mean() > p["close"]).astype(float)


def whole_sample_scaling(p):
    """Flaw: today's z-score uses the mean and deviation of the full history."""
    r = p["close"].pct_change(20)
    return ((r - r.mean()) / r.std() < 0).astype(float)


def overtrades(p):
    """Flaw: flips on every wiggle, so costs eat it."""
    return (p["close"].diff() < 0).astype(float)


def trend(p, days=50):
    """No planted flaw: long above the moving average, short below it."""
    ma = p["close"].rolling(days).mean()
    return pd.Series(np.sign(p["close"] - ma), index=p.index).fillna(0.0)


def random_rule(seed):
    """No skill at all: a coin toss each month, fixed by date so it cannot look ahead."""
    def rule(p):
        months = (p.index.year - 2015) * 12 + p.index.month
        coins = np.random.default_rng(seed).integers(0, 2, 200)
        return pd.Series(coins[months].astype(float), index=p.index)
    return rule


def best_of(prices, n=200, cost_bps=15):
    """Flaw: try many worthless rules, show only the winner."""
    return max((random_rule(s) for s in range(n)),
               key=lambda rule: sharpe(backtest(prices, rule(prices), cost_bps)["net"]))


def cases():
    walk, trending = simulated_prices(), simulated_prices(trending=True)
    honest = {"universe_free_of_survivorship_bias": True}
    return [
        ("Peeks at tomorrow", peeks_at_tomorrow, walk, Declarations(1, **honest)),
        ("Scales with whole-sample statistics", whole_sample_scaling, walk, Declarations(1, **honest)),
        ("Overtrades", overtrades, walk, Declarations(1, **honest)),
        ("Best of 200 coin tosses, declared as 200", best_of(walk), walk, Declarations(200, **honest)),
        ("Same coin toss, declared as 1", best_of(walk), walk, Declarations(1, **honest)),
        ("Trend rule in a trending market", trend, trending, Declarations(1, **honest)),
        ("Same trend rule, nothing declared", trend, trending, Declarations()),
    ]


if __name__ == "__main__":
    for name, rule, prices, declared in cases():
        report = audit(rule, prices, declared=declared)
        print(f"\n=== {name} (net Sharpe {report.net_sharpe:.2f})\n{report}")
