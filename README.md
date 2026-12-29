# Backtest auditor

A backtest is a set of accounts prepared by the person who wants the good result. This tool audits it: nine tests, evidence for each, and an opinion of CLEAN, QUALIFIED or ADVERSE.

**[Open the live page](https://abhishekshinde0.github.io/backtest-auditor/)** to see it on the Nifty 50, S&P 500, gold and Bitcoin, or to audit your own CSV. Your file is processed inside your browser and is not sent anywhere.

## Does it catch anything?

`python examples/planted_flaws.py` gives it strategies with known flaws, on simulated prices.

| Strategy | Net Sharpe shown | Opinion | What it found |
|---|---|---|---|
| Peeks at tomorrow's price | 2.78 | ADVERSE | position changed on 31 of 60 dates once later data was hidden |
| Best of 200 coin tosses, 200 declared | 0.38 | ADVERSE | 6% confidence it is not luck |
| The same coin toss, 1 declared | 0.38 | QUALIFIED | 89% confidence it is not luck |
| Trend rule in a market built to trend | 1.97 | CLEAN | no exceptions |
| The same trend rule, nothing declared | 1.97 | QUALIFIED | number of tries and survivorship not disclosed |

Rows two and three are the same worthless strategy. Hiding the 199 discarded attempts is enough to avoid a fail.

It has also caught a real one. The free Yahoo Finance history for the Nifty 50 ETF (NIFTYBEES.NS) shows a price of 13.02 on 19 December 2019, against 129.25 the day before. With that error left in, buy-and-hold appears to have fallen 90%. The first version of this tool missed it, which is why the price data test exists. The second was too strict and rejected the real 14% rally of 13 October 2008, so smaller spikes now raise a question and only huge ones fail.

## The tests

| Test | Question |
|---|---|
| Look-ahead | Does the position change when later data is hidden? |
| Price data | Are there spikes that look like errors? |
| Trading costs | How much cost can it bear before the profit is gone? |
| Delay | Does it survive trading one bar late? |
| Multiple testing | Is it better than the best of N lucky strategies? |
| Sample size | Are there at least 30 position changes? |
| Concentration | Is there profit without the best 1% of days? |
| Stability | Did it make money in each third of the period? |
| Survivorship | Does the author say the universe includes dead companies? |

Survivorship cannot be seen in the prices of companies that survived. If the author says nothing, the result is NOT TESTED and the opinion is qualified. It is never passed by default.

## Use it

```python
from backtest_auditor import Declarations, audit

def my_rule(prices):                       # daily prices in, position wanted at each close out
    return (prices["close"] > prices["close"].rolling(200).mean()).astype(float)

print(audit(my_rule, prices, cost_bps=15, declared=Declarations(trials=12)))
```

`pip install -e .` to install, `pip install -e ".[dev]" && pytest` to test.

## Limits

- One instrument at a time, on daily or intraday bars. No options or portfolios.
- Look-ahead is tested on 60 dates. A rule that peeks only rarely could get through.
- The number of trials is the author's word.
- CLEAN means no exceptions in these tests. It is not a forecast of profit.

Methods: [docs/METHOD.md](docs/METHOD.md). Built by Abhishek Shinde with AI coding assistance (Claude). Not investment advice.
