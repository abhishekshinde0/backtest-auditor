"""Results as plain data for the web page. The daily build and the visitor's browser both call this,
so an uploaded file is judged by the same code as the published examples."""

import io

import numpy as np
import pandas as pd

from .audit import UNTESTED, Declarations, Finding, audit, form_opinion
from .engine import DAYS, backtest, by_day, sharpe

MAX_POINTS = 700  # enough for a chart; keeps the page small


def trend(p, days=200):
    """Hold while the price is above its average of the last `days` days."""
    return (p["close"] > p["close"].rolling(days).mean()).astype(float)


def momentum(p, days=252, skip=21):
    """Hold while the return over the past year, leaving out the latest month, is positive."""
    return (p["close"].shift(skip) / p["close"].shift(days) - 1 > 0).astype(float)


def breakout(p, high=55, low=20):
    """Buy a new 55-day high, sell a new 20-day low."""
    c = p["close"]
    state = pd.Series(np.nan, index=c.index)
    state[c < c.rolling(low).min().shift(1)] = 0.0
    state[c > c.rolling(high).max().shift(1)] = 1.0
    return state.ffill().fillna(0.0)


def cheat(p):
    """Planted flaw: hold today if tomorrow will be up. The audit has to catch this."""
    return (p["close"].shift(-1) > p["close"]).astype(float)


RULES = {"trend": trend, "momentum": momentum, "breakout": breakout, "cheat": cheat}


def _dates(raw: pd.Series) -> pd.DatetimeIndex:
    """Day-first or month-first is settled by which one puts the file in order."""
    text = raw.astype(str).str.strip()
    if text.str.match(r"\d{4}-\d\d?-\d\d?").all():
        found = [pd.to_datetime(text, errors="coerce", format="mixed", utc=text.str.contains(r"[+Z]|\d-\d\d:\d\d$").any())]
    else:
        found = [pd.to_datetime(text, errors="coerce", format="mixed", dayfirst=first) for first in (True, False)]
    for d in found:
        if d.notna().all() and (d.is_monotonic_increasing or d.is_monotonic_decreasing):
            return pd.DatetimeIndex(d).tz_localize(None)
    raise ValueError("The dates could not be read in chronological order. Use the format 2026-12-29 with one row per trading day.")


def read_csv(text: str) -> pd.DataFrame:
    """Needs a date column and a close (or price) column. A `position` column is optional."""
    raw = pd.read_csv(io.StringIO(text.lstrip("\ufeff")))
    raw.columns = [str(c).strip().lower().replace(" ", "_") for c in raw.columns]

    def pick(*names):
        return next((n for n in names if n in raw), None)

    when, close = pick("date", "time", "datetime", "timestamp"), pick("adj_close", "close", "price", "close_price", "ltp")
    if when is None or close is None:
        raise ValueError(f"The file must contain a date column and a close column. Columns found: {', '.join(raw.columns)}")
    raw = raw.dropna(subset=[when])

    def number(name):
        return pd.to_numeric(raw[name].astype(str).str.replace(",", "").str.strip(), errors="coerce").to_numpy()

    out = pd.DataFrame({"close": number(close)}, index=_dates(raw[when]))
    if "position" in raw:
        out["position"] = number("position")
        if out["position"].isna().any():
            raise ValueError("The position column contains blank or non-numeric values. Use 1 for long, 0 for cash and -1 for short.")
    out = out[out["close"].notna()].sort_index()
    if out.index.has_duplicates:
        raise ValueError("The file contains duplicate dates.")
    return out


def _curve(net: pd.Series) -> pd.Series:
    return (1 + net).cumprod()


def _stats(book: pd.DataFrame, days: int) -> dict:
    net = by_day(book["net"])
    equity = _curve(net)
    fall = (equity / equity.cummax().clip(lower=1) - 1).min()
    return {"return": float(equity.iloc[-1] ** (days / len(net)) - 1) if equity.iloc[-1] > 0 else -1.0, "sharpe": sharpe(net, days),
            "fall": float(fall), "time_in": float((book["position"] != 0).mean())}


def analyse(rule, prices: pd.DataFrame, cost_bps: float, declared: Declarations | None = None, days: int = DAYS,
            recorded: bool = False) -> dict:
    """Audit plus everything the page draws. `recorded` means positions came from a file, not from a rule."""
    report = audit(rule, prices, cost_bps, declared, days)
    findings, opinion, basis = report.findings, report.opinion, report.basis
    if recorded:
        findings = [Finding("Look-ahead", UNTESTED, "Look-ahead cannot be assessed from recorded positions because the strategy rule is required."), *findings[1:]]
        opinion, basis = form_opinion(findings)
    positions = rule(prices.copy())
    books = {"strategy": backtest(prices, positions, cost_bps),
             "hold": backtest(prices.drop(columns="last", errors="ignore"), pd.Series(1.0, index=prices.index), 0.0)}
    net = {k: by_day(b["net"]) for k, b in books.items()}
    curves = pd.DataFrame({k: _curve(v) for k, v in net.items()})
    falls = curves / curves.cummax().clip(lower=1) - 1
    keep = np.unique(np.linspace(0, len(curves) - 1, min(MAX_POINTS, len(curves))).astype(int))
    years = pd.DataFrame(net).groupby(lambda d: d.year).apply(lambda x: (1 + x).prod() - 1)
    costs = [{"bps": c, "return": _stats(backtest(prices, positions, c), days)["return"]} for c in (0, 2, 5, 10, 20, 40)]
    return {
        "from": str(prices.index[0].date()), "to": str(prices.index[-1].date()), "cost_bps": float(cost_bps),
        "opinion": opinion, "basis": basis, "findings": [vars(f) for f in findings],
        "stats": {k: _stats(b, days) for k, b in books.items()},
        "dates": [str(d.date()) for d in curves.index[keep]],
        "curve": {k: [round(float(v) * 100, 2) for v in curves[k].iloc[keep]] for k in curves},
        "fall": {k: [round(float(v), 4) for v in falls[k].iloc[keep]] for k in falls},
        "years": [{"year": int(y), "strategy": round(float(r["strategy"]), 4), "hold": round(float(r["hold"]), 4)} for y, r in years.iterrows()],
        "costs": costs,
    }


def from_upload(text: str, rule: str, cost_bps: float, trials: int | None, days: int = DAYS) -> dict:
    prices, declared = read_csv(text), Declarations(trials=trials)
    if prices.index.normalize().has_duplicates:
        raise ValueError("Only daily prices are supported. The file contains more than one row for the same day.")
    if rule == "positions":
        if "position" not in prices:
            raise ValueError("The file does not contain a position column. Add the column, or select one of the available strategies.")
        held = prices.pop("position")
        return analyse(lambda p: held.reindex(p.index), prices, cost_bps, declared, days, recorded=True)
    return analyse(RULES[rule], prices[["close"]], cost_bps, declared, days)
