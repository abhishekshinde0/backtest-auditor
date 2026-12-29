import numpy as np
import pandas as pd
import pytest
from planted_flaws import cases, random_rule, simulated_prices, trend

from backtest_auditor import Declarations, audit, backtest
from backtest_auditor.audit import deflated_sharpe


@pytest.fixture(scope="module")
def reports():
    return {name: audit(rule, prices, declared=d) for name, rule, prices, d in cases()}


def test_planted_lookahead_is_caught(reports):
    for name in ("Peeks at tomorrow", "Scales with whole-sample statistics"):
        assert reports[name]["Look-ahead"].result == "FAIL"
        assert reports[name].opinion == "ADVERSE"


def test_overtrading_fails_on_costs(reports):
    assert reports["Overtrades"]["Trading costs"].result == "FAIL"


def test_declaring_the_trials_changes_the_verdict_on_a_lucky_rule(reports):
    # The same worthless rule: hiding the 199 discarded tries is all it takes to avoid a fail.
    assert reports["Best of 200 coin tosses, declared as 200"]["Multiple testing"].result == "FAIL"
    assert reports["Best of 200 coin tosses, declared as 200"].opinion == "ADVERSE"
    assert reports["Same coin toss, declared as 1"]["Multiple testing"].result != "FAIL"
    assert reports["Same coin toss, declared as 1"].opinion == "QUALIFIED"


def test_sound_rule_is_clean_but_silence_is_qualified(reports):
    assert reports["Trend rule in a trending market"].opinion == "CLEAN"
    silent = reports["Same trend rule, nothing declared"]
    assert silent.opinion == "QUALIFIED"
    assert silent["Survivorship"].result == silent["Multiple testing"].result == "NOT TESTED"


def test_false_alarm_rate_of_lookahead_test_is_zero_on_causal_rules():
    prices = simulated_prices(days=600)
    for rule in [trend, *[random_rule(s) for s in range(10)]]:
        assert audit(rule, prices)["Look-ahead"].result == "PASS"


def test_engine_timing_and_costs_by_hand():
    dates = pd.bdate_range("2024-01-01", periods=4)
    prices = pd.DataFrame({"close": [100.0, 110.0, 99.0, 99.0]}, index=dates)
    book = backtest(prices, pd.Series([1.0, 0.0, 0.0, 0.0], index=dates), cost_bps=10)
    # Decided at the first close: earns the second day only, pays to enter and to leave.
    assert book["net"].tolist() == pytest.approx([0, 0.10 - 0.001, -0.001, 0])


def test_deflated_sharpe_falls_as_trials_rise():
    r = pd.Series(np.random.default_rng(1).normal(0.0006, 0.01, 2000))
    values = [deflated_sharpe(r, n) for n in (1, 10, 100, 1000)]
    assert values == sorted(values, reverse=True)


def test_deflated_sharpe_is_calibrated_on_worthless_strategies():
    # Best of 50 zero-skill strategies should clear the 95% bar about 5% of the time.
    rng = np.random.default_rng(3)
    hits = 0
    for _ in range(300):
        r = rng.normal(0, 0.01, (50, 750))
        best = r[np.argmax(r.mean(axis=1) / r.std(axis=1))]
        hits += deflated_sharpe(pd.Series(best), 50) >= 0.95
    assert hits / 300 < 0.10


@pytest.mark.parametrize("bad", [[100.0] * 10, [100.0] * 299 + [0.0]])
def test_unusable_prices_are_refused(bad):
    index = pd.bdate_range("2020-01-01", periods=len(bad))
    with pytest.raises(ValueError):
        audit(trend, pd.DataFrame({"close": bad}, index=index), declared=Declarations())


def test_misplaced_decimal_is_caught_but_a_real_crash_is_not():
    prices = simulated_prices(days=600)
    crash = prices.copy()
    crash.iloc[300:] *= 0.7
    assert audit(trend, crash)["Price data"].result == "PASS"
    prices.iloc[300:302] /= 10
    report = audit(trend, prices)
    assert report["Price data"].result == "FAIL" and report.opinion == "ADVERSE"


def test_intraday_positions_are_closed_overnight():
    times = pd.to_datetime(["2024-01-01 10:00", "2024-01-01 11:00", "2024-01-02 10:00", "2024-01-02 11:00"])
    prices = pd.DataFrame({"close": [100.0, 110.0, 220.0, 242.0], "last": [False, True, False, True]}, index=times)
    book = backtest(prices, pd.Series(1.0, index=times), cost_bps=0)
    # The 100% overnight jump is not earned, on time or one bar late.
    assert book["gross"].tolist() == pytest.approx([0, 0.10, 0, 0.10])
    assert backtest(prices, pd.Series(1.0, index=times), cost_bps=0, delay=1)["gross"].max() < 0.11


def test_intraday_report_matches_the_same_returns_seen_daily():
    daily = simulated_prices(days=400)
    noon = daily.copy()
    noon["close"] = noon["close"].shift(1).fillna(daily["close"].iloc[0])
    noon.index = noon.index + pd.Timedelta(hours=12)
    evening = daily.set_axis(daily.index + pd.Timedelta(hours=16))
    both = pd.concat([noon, evening]).sort_index()

    def hold(p):
        return pd.Series(1.0, index=p.index)

    assert audit(hold, both, cost_bps=0).net_sharpe == pytest.approx(audit(hold, daily, cost_bps=0).net_sharpe)


def test_a_sharp_real_day_is_a_concern_not_a_failure():
    prices = simulated_prices(days=600)
    prices.iloc[300] *= 1.15
    assert audit(trend, prices)["Price data"].result == "CONCERN"


def test_everyday_volatility_is_not_mistaken_for_bad_data():
    noise = np.random.default_rng(5).normal(0, 0.04, 2000)
    wild = pd.DataFrame({"close": 100 * np.exp(np.cumsum(noise))}, index=pd.bdate_range("2015-01-01", periods=2000))
    assert audit(trend, wild)["Price data"].result == "PASS"
