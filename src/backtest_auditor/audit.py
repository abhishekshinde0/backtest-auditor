"""The audit: run each test, then form an opinion. Methods and limits: docs/METHOD.md."""

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.stats import kurtosis, norm, skew

from .engine import DAYS, backtest, by_day, sharpe

Strategy = Callable[[pd.DataFrame], pd.Series]
PASS, CONCERN, FAIL, UNTESTED = "PASS", "CONCERN", "FAIL", "NOT TESTED"


@dataclass
class Declarations:
    """Facts the auditor cannot see in the data. None means the author has not said."""

    trials: int | None = None  # every variant tried, including the ones thrown away
    universe_free_of_survivorship_bias: bool | None = None


@dataclass
class Finding:
    test: str
    result: str
    evidence: str


@dataclass
class Report:
    findings: list[Finding]
    opinion: str
    basis: str
    net_sharpe: float

    def __getitem__(self, test: str) -> Finding:
        return next(f for f in self.findings if f.test == test)

    def __str__(self) -> str:
        w = max(len(f.test) for f in self.findings)
        rows = [f"  {f.result:<11}{f.test:<{w}}  {f.evidence}" for f in self.findings]
        return "\n".join([f"OPINION: {self.opinion}", f"Basis: {self.basis}", "", *rows])


def lookahead(strategy: Strategy, prices: pd.DataFrame, checks: int = 60) -> Finding:
    """Hide the future and recompute. A position that changes was using data it could not have had."""
    full = strategy(prices.copy()).reindex(prices.index).fillna(0.0)
    points = np.unique(np.linspace(len(prices) // 4, len(prices) - 2, checks).astype(int))
    changed = []
    for i in points:
        cut = strategy(prices.iloc[: i + 1].copy()).reindex(prices.index[: i + 1]).fillna(0.0)
        if abs(cut.iloc[-1] - full.iloc[i]) > 1e-6:
            changed.append(prices.index[i])
    if changed:
        return Finding("Look-ahead", FAIL,
                       f"The position changed on {len(changed)} of {len(points)} test dates when later data was withheld.")
    return Finding("Look-ahead", PASS, f"The position was unchanged on all {len(points)} test dates when later data was withheld.")


def bad_prints(close: pd.Series, limit: float = 0.30) -> pd.Series:
    """Closes more than `limit` from the median of the five bars around them, such as a misplaced
    decimal. A lasting crash or rally shifts the median with it, so it is left alone."""
    middle = close.rolling(5, center=True, min_periods=3).median()
    return close[(close / middle - 1).abs() > limit]


def price_data(close: pd.Series) -> Finding:
    """Huge spikes fail. Smaller ones may be real (October 2008 had several), so they are only
    a concern, with a bar that rises for instruments that are volatile every day."""
    def dates(hits):
        return ", ".join(str(d.date()) for d in hits.index[:3]) + (" ..." if len(hits) > 3 else "")

    errors = bad_prints(close)
    if len(errors):
        return Finding("Price data", FAIL, f"Prices deviating by more than 30% from adjacent observations: {len(errors)} ({dates(errors)}).")
    usual = close.pct_change().abs().median() * 1.4826  # a standard deviation that outliers cannot distort
    odd = bad_prints(close, max(0.10, 8 * usual))
    if len(odd):
        return Finding("Price data", CONCERN, f"Price spikes requiring verification against a second source: {len(odd)} ({dates(odd)}).")
    return Finding("Price data", PASS, "No short-lived price spikes were identified.")


def deflated_sharpe(returns: pd.Series, trials: int) -> float:
    """Probability that the true Sharpe is above what the best of `trials` worthless
    strategies would show by luck (Bailey and Lopez de Prado, 2014)."""
    r = returns.to_numpy()
    n, sd = len(r), r.std(ddof=1)
    if sd < 1e-12:
        return 0.0
    sr = r.mean() / sd
    # Spread of Sharpe across trials is not known here, so use its sampling error under zero skill.
    luck = 0.0
    if trials > 1:
        g = np.euler_gamma
        luck = ((1 - g) * norm.ppf(1 - 1 / trials) + g * norm.ppf(1 - 1 / (trials * np.e))) / np.sqrt(n - 1)
    spread = 1 - skew(r) * sr + (kurtosis(r, fisher=False) - 1) / 4 * sr**2
    return float(norm.cdf((sr - luck) * np.sqrt(n - 1) / np.sqrt(max(spread, 1e-12))))


def audit(strategy: Strategy, prices: pd.DataFrame, cost_bps: float = 15.0,
          declared: Declarations | None = None, days_per_year: int = DAYS) -> Report:
    """`prices` needs a date or time index and a `close` column. `cost_bps` is per side, slippage
    included. Intraday bars are judged on their daily totals; see engine.py for the `last` column."""
    if "close" not in prices or not prices.index.is_monotonic_increasing or prices.index.has_duplicates:
        raise ValueError("The price data must contain a close column and unique dates in ascending order.")
    if prices["close"].isna().any() or (prices["close"] <= 0).any():
        raise ValueError("The price data contains missing, zero or negative closing prices.")
    days = prices.index.normalize().nunique()
    if days < DAYS:
        raise ValueError(f"At least {DAYS} trading days of prices are required.")
    declared = declared or Declarations()
    positions = strategy(prices.copy())
    book = backtest(prices, positions, cost_bps)
    net, gross = by_day(book["net"]), by_day(book["gross"])

    def yearly(returns):
        return sharpe(returns, days_per_year)

    out = [lookahead(strategy, prices), price_data(prices["close"])]

    # Costs
    turnover = book["turnover"].sum()
    breakeven = gross.sum() / turnover * 10_000 if turnover else 0.0
    result = FAIL if net.sum() <= 0 else CONCERN if breakeven < 2 * cost_bps else PASS
    out.append(Finding("Trading costs", result,
                       f"The break-even cost is {max(breakeven, 0):.0f} bps per side, compared with an assumed cost of {cost_bps:.0f} bps."))

    # Delay
    now, later = yearly(net), yearly(by_day(backtest(prices, positions, cost_bps, delay=1)["net"]))
    result = CONCERN if now > 0 and later < now / 2 else PASS
    out.append(Finding("Delay", result, f"The Sharpe ratio changes from {now:.2f} to {later:.2f} when execution is delayed by one bar."))

    # Multiple testing
    if declared.trials is None:
        out.append(Finding("Multiple testing", UNTESTED, "The number of variants tested was not declared."))
    else:
        p = deflated_sharpe(net, declared.trials)
        result = PASS if p >= 0.95 else CONCERN if p >= 0.80 else FAIL
        out.append(Finding("Multiple testing", result,
                           f"The deflated Sharpe ratio is {p:.0%}, based on {declared.trials} declared variant{'s' if declared.trials != 1 else ''}."))

    # Sample size: a trade is any day the position moves
    trades = int((book["turnover"] > 1e-9).sum())
    out.append(Finding("Sample size", PASS if trades >= 30 else CONCERN,
                       f"The backtest contains {trades} position changes over {days / days_per_year:.1f} years."))

    # Concentration
    best = max(1, round(len(net) * 0.01))
    rest = net.sum() - net.nlargest(best).sum()
    out.append(Finding("Concentration", CONCERN if net.sum() > 0 and rest <= 0 else PASS,
                       f"The total arithmetic return is {net.sum():.0%}, or {rest:.0%} excluding the best {best} days."))

    # Stability
    thirds = [yearly(net.iloc[ix]) for ix in np.array_split(np.arange(len(net)), 3)]
    out.append(Finding("Stability", PASS if min(thirds) > 0 else CONCERN,
                       "The Sharpe ratios for consecutive thirds of the period are " + ", ".join(f"{s:.2f}" for s in thirds) + "."))

    # Survivorship cannot be seen in the prices of the survivors
    clean = declared.universe_free_of_survivorship_bias
    out.append(Finding("Survivorship", {True: PASS, False: FAIL, None: UNTESTED}[clean],
                       {True: "The author declares that the universe includes delisted and removed constituents.",
                        False: "The author declares that the universe contains surviving constituents only.",
                        None: "Survivorship cannot be assessed from prices, and no declaration was provided."}[clean]))
    return Report(out, *form_opinion(out), net_sharpe=now)


def form_opinion(findings: list[Finding]) -> tuple[str, str]:
    def names(result):
        return ", ".join(f.test.lower() for f in findings if f.result == result)

    if findings[0].result == FAIL:
        return "ADVERSE", "The backtest uses information that was not available at the time of trading. The remaining results cannot be relied upon."
    if names(FAIL):
        return "ADVERSE", f"The backtest failed the following tests: {names(FAIL)}."
    reasons = [f"{label}: {names(r)}." for label, r in (("Concerns were identified in the following tests", CONCERN),
                                                         ("The following areas were not tested", UNTESTED)) if names(r)]
    if reasons:
        return "QUALIFIED", " ".join(reasons)
    return "CLEAN", "No exceptions were noted in the tests performed. The opinion is not a forecast of future performance."
