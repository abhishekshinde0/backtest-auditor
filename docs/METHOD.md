# Method

**Timing.** The position for a bar is decided on data up to its close, assumed traded at that close, and earns the return to the next close. The delay test trades one bar later and shows how much depends on that assumption. Returns are added up, not compounded, inside the tests. Intraday returns are totalled by day before Sharpe, luck, concentration and stability are measured. If the prices carry a `last` column, positions are closed at the end of each session.

**Look-ahead.** The strategy is run once on all prices. For 60 dates spread over the last three quarters of the history it is run again with every later price removed. The position on that date must be the same. This also catches scaling with whole-sample averages.

**Price data.** Each close is compared with the median of the five bars around it. More than 30% away is a fail, as with a misplaced decimal. More than 10% away, or eight times the usual daily move if that is larger, is a concern to check against a second source. A first version failed anything over 10% and wrongly rejected the real rally of 13 October 2008. A lasting move shifts the median and is ignored.

**Trading costs.** Break-even is gross profit divided by total turnover. Fail if there is no net profit, concern if break-even is under twice the assumed cost.

**Multiple testing.** The deflated Sharpe ratio (Bailey and Lopez de Prado, 2014). The observed Sharpe is compared with the best expected from N strategies with no skill, allowing for skew and fat tails. Pass at 95%, concern from 80%. The paper uses the spread of Sharpe ratios across the trials. That is not known here, so the sampling error under zero skill is used, which treats trials as independent. Similar variants are then penalised somewhat too much. A test checks that the best of 50 worthless strategies clears the bar less than 10% of the time.

**Concentration.** The best 1% of days are removed. This is a harsh test, as the worst days are left in. Most long-only strategies raise a concern here, so read it as a description, not a verdict.

**Stability.** Sharpe ratio in each third of the period. Concern if any is zero or below.

**Opinion.** Any fail is ADVERSE. Any concern or untested area is QUALIFIED. Otherwise CLEAN. The terms are borrowed from audit reports; this is not an audit under any auditing standard.
