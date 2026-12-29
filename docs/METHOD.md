# Methodology

**Execution.** The position for each bar is determined using data available at its close, is assumed to be executed at that close, and earns the return to the next close. The delay test measures the sensitivity of results to this assumption. Returns are summed rather than compounded within the tests. Intraday returns are aggregated by day before the Sharpe ratio, multiple testing, concentration and stability are measured. If the price data contains a `last` column, positions are closed at the end of each session.

**Look-ahead.** The strategy is calculated once on the full price history. It is then recalculated for 60 dates distributed over the final three quarters of the history, with all later prices removed. The position on each date must be unchanged. The test also identifies scaling based on full-sample statistics.

**Price data.** Each closing price is compared with the median of the five surrounding observations. A deviation above 30% results in a failure. A deviation above 10%, or above eight times the typical daily move if higher, is reported as a concern that requires verification against a second source. A sustained price move shifts the median and is not reported.

**Trading costs.** The break-even cost is gross profit divided by total turnover. The test fails if there is no net profit. A concern is reported if the break-even cost is below twice the assumed cost.

**Multiple testing.** The test uses the deflated Sharpe ratio (Bailey and Lopez de Prado, 2014). The observed Sharpe ratio is compared with the highest ratio expected from N strategies without skill, adjusted for skewness and kurtosis. The test passes at 95% and reports a concern from 80%. The original method uses the dispersion of Sharpe ratios across trials. As this is not available, the sampling error under zero skill is used and trials are treated as independent. This is conservative for closely related variants. An automated test confirms that the best of 50 strategies without skill passes less than 10% of the time.

**Concentration.** The best 1% of days are removed while the worst days are retained. Most long-only strategies raise a concern under this test, which should be interpreted as a description of the return profile.

**Stability.** The Sharpe ratio is calculated for each third of the period. A concern is reported if any ratio is zero or below.

**Opinion.** Any failure results in an ADVERSE opinion. Any concern or untested area results in a QUALIFIED opinion. All other results receive a CLEAN opinion. The terms are adopted from financial audit reports. The review is not an audit performed under any auditing standard.
