# Backtest Auditor

Backtest Auditor performs an independent review of a trading backtest. It applies nine tests, documents the evidence for each, and issues a CLEAN, QUALIFIED or ADVERSE opinion.

**[Open the dashboard](https://abhishekshinde0.github.io/backtest-auditor/)**

The dashboard presents audits of three established strategies on the Nifty 50, S&P 500, gold and Bitcoin, and is updated every weekday. Users can also audit their own CSV file, which is processed in the browser and is not uploaded to a server.

## Validation

`python examples/planted_flaws.py` applies the audit to simulated strategies with known flaws.

| Strategy | Net Sharpe ratio | Opinion | Principal finding |
|---|---|---|---|
| Uses the following days' prices | 2.78 | ADVERSE | The position changed on 31 of 60 test dates when later data was withheld |
| Best of 200 random strategies, 200 declared | 0.38 | ADVERSE | The deflated Sharpe ratio is 6% |
| The same random strategy, 1 declared | 0.38 | QUALIFIED | The deflated Sharpe ratio is 89% |
| Trend strategy in a trending market | 1.97 | CLEAN | No exceptions were noted |
| The same trend strategy, no declarations | 1.97 | QUALIFIED | Multiple testing and survivorship were not tested |

The second and third rows are the same strategy. The comparison shows how undisclosed trials can change the conclusion.

The price data test was introduced after an error was identified in the Yahoo Finance history of the Nifty 50 ETF (NIFTYBEES.NS), which shows a price of 13.02 on 19 December 2019 compared with 129.25 on the previous day. An initial 10% threshold incorrectly rejected the genuine 14% rally of 13 October 2008. Smaller spikes are therefore reported as a concern, and only deviations above 30% result in a failure.

## Audit tests

| Test | Objective |
|---|---|
| Look-ahead | Confirm that positions do not depend on later data |
| Price data | Identify price spikes that may be data errors |
| Trading costs | Determine the cost at which the profit is eliminated |
| Delay | Measure the effect of executing one bar later |
| Multiple testing | Adjust the Sharpe ratio for the number of variants tested |
| Sample size | Confirm that there are at least 30 position changes |
| Concentration | Measure the return excluding the best 1% of days |
| Stability | Compare performance across three consecutive periods |
| Survivorship | Consider whether the universe includes delisted companies |

Survivorship cannot be assessed from the prices of surviving companies. If no declaration is provided, the test is reported as NOT TESTED and the opinion is qualified.

## Usage

```python
from backtest_auditor import Declarations, audit

def my_rule(prices):                       # returns the position at each daily close
    return (prices["close"] > prices["close"].rolling(200).mean()).astype(float)

print(audit(my_rule, prices, cost_bps=15, declared=Declarations(trials=12)))
```

Install the package with `pip install -e .`. Run the tests with `pip install -e ".[dev]" && pytest`.

## Limitations

- The audit covers one instrument at a time, using daily or intraday bars. Options and portfolios are not supported.
- Look-ahead is tested on 60 dates. Infrequent look-ahead may not be detected.
- The number of variants tested relies on the author's declaration.
- A CLEAN opinion means that no exceptions were identified in these tests. It is not a forecast of performance.

The methodology is documented in [docs/METHOD.md](docs/METHOD.md).

## Author

Abhishek Shinde

This project is provided for informational purposes only and does not constitute investment advice.
