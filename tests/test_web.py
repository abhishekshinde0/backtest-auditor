import json

import numpy as np
import pandas as pd
import pytest

from backtest_auditor.web import RULES, from_upload, read_csv


def prices(n=900, seed=1):
    r = np.random.default_rng(seed).normal(0.0004, 0.01, n)
    return pd.Series(100 * np.exp(np.cumsum(r)), index=pd.bdate_range("2020-01-01", periods=n))


def as_csv(p, fmt="%Y-%m-%d", **extra):
    return pd.DataFrame({"Date": p.index.strftime(fmt), "Close": p.values, **extra}).to_csv(index=False)


@pytest.mark.parametrize("fmt", ["%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y", "%d-%b-%Y"])
def test_common_date_styles_are_read_correctly(fmt):
    p = prices()
    assert list(read_csv(as_csv(p, fmt)).index) == list(p.index)


def test_newest_first_files_and_thousands_commas():
    text = 'Date,Price\n03/01/2024,"1,234.50"\n02/01/2024,"1,200.00"\n01/01/2024,"1,100.00"\n'
    got = read_csv(text)
    assert got.index[0] == pd.Timestamp("2024-01-01") and got["close"].iloc[-1] == 1234.5


@pytest.mark.parametrize("rule", list(RULES))
def test_every_rule_gives_a_result_the_page_can_read(rule):
    got = from_upload(as_csv(prices()), rule, 10, 5)
    json.dumps(got, allow_nan=False)
    assert len(got["dates"]) == len(got["curve"]["strategy"]) == len(got["fall"]["hold"])
    assert (got["opinion"] == "ADVERSE") >= (rule == "cheat")


def test_intraday_files_are_refused():
    p = prices()
    p.index = pd.date_range("2024-01-01 09:15", periods=len(p), freq="15min")
    with pytest.raises(ValueError, match="daily prices"):
        from_upload(as_csv(p, "%Y-%m-%d %H:%M"), "trend", 10, 1)


def test_uploaded_positions_never_pass_the_look_ahead_test():
    p = prices()
    peek = (p.shift(-1) > p).astype(float)
    got = from_upload(as_csv(p, position=peek.values), "positions", 5, 1)
    assert got["findings"][0]["result"] == "NOT TESTED" and got["opinion"] != "CLEAN"


@pytest.mark.parametrize("text,message", [("a,b\n1,2\n", "date"), ("date,close\nx,1\ny,2\n", "dates"), ("date,close\n2024-01-01,1\n2024-01-01,2\n", "duplicate")])
def test_unusable_files_are_explained(text, message):
    with pytest.raises(ValueError, match=message):
        read_csv(text)
