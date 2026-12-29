"""Fetch fresh prices, audit the example rules, write docs/data.js. Run every weekday by GitHub Actions.

Only results are published, not the prices themselves.
"""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import yfinance as yf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "src"))

from backtest_auditor import Declarations  # noqa: E402
from backtest_auditor.web import RULES, analyse  # noqa: E402

START = "2007-01-01"
# name, Yahoo symbol, cost per side in bps, trading days a year, is the universe free of survivorship bias?
# An index carries its dropped companies while they were members. Gold and Bitcoin were picked knowing they lasted.
MARKETS = {
    "nifty": ("Nifty 50", "^NSEI", 10, 252, True),
    "spy": ("S&P 500 (SPY ETF)", "SPY", 3, 252, True),
    "gold": ("Gold (GLD ETF)", "GLD", 3, 252, None),
    "btc": ("Bitcoin", "BTC-USD", 12, 365, None),
}
NAMES = {
    "trend": ("200-day moving average", "The strategy is long while the closing price is above its 200-day moving average and is otherwise in cash."),
    "momentum": ("12-month momentum", "The strategy is long while the 12-month return, excluding the most recent month, is positive and is otherwise in cash."),
    "breakout": ("55-day breakout", "The strategy buys at a new 55-day closing high and exits at a new 20-day closing low."),
    "cheat": ("Look-ahead control case", "This control case deliberately uses the following day's price. It is included to demonstrate that the audit identifies look-ahead bias."),
}


def prices(symbol: str) -> pd.DataFrame:
    raw = yf.Ticker(symbol).history(start=START, auto_adjust=True)
    if len(raw) < 1000:
        raise RuntimeError(f"{symbol}: only {len(raw)} days came back")
    close = raw["Close"].dropna()
    close.index = close.index.tz_localize(None).normalize()
    close = close[close.index < pd.Timestamp(datetime.now(timezone.utc).date())]  # today may still be trading
    age = (pd.Timestamp(datetime.now(timezone.utc).date()) - close.index[-1]).days
    if age > 7:
        raise RuntimeError(f"{symbol}: newest price is {age} days old")
    return close.to_frame("close")


def main() -> None:
    results, latest = {}, []
    for key, (name, symbol, cost, days, clean) in MARKETS.items():
        p = prices(symbol)
        latest.append(str(p.index[-1].date()))
        declared = Declarations(trials=len(MARKETS) * 3, universe_free_of_survivorship_bias=clean)
        results[key] = {rule: analyse(fn, p, cost, declared, days) for rule, fn in RULES.items()}
        print(name, p.index[-1].date(), {k: v["opinion"] for k, v in results[key].items()})
    flawed = [k for k, v in results.items() if v["cheat"]["opinion"] != "ADVERSE"]
    if flawed:
        raise RuntimeError(f"the look-ahead control case was not identified on: {flawed}")
    package = HERE / "src" / "backtest_auditor"
    data = {
        "built": datetime.now(timezone.utc).isoformat(timespec="seconds"), "data_to": min(latest),
        "markets": {k: {"name": v[0]} for k, v in MARKETS.items()},
        "rules": {k: {"name": n, "about": a} for k, (n, a) in NAMES.items()},
        "results": results,
        "sources": {f"backtest_auditor/{f.name}": f.read_text(encoding="utf-8") for f in sorted(package.glob("*.py"))},
    }
    text = json.dumps(data, allow_nan=False, separators=(",", ":"))
    (HERE / "docs" / "data.js").write_text(f"window.DATA={text};\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
