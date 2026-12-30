import numpy as np
import pandas as pd
import pytest
from scipy import stats

from abkit import sanity
from abkit.simulate import simulate


def by_name(checks):
    return {c.name: c for c in checks}


def test_srm_matches_scipy_and_detects_mismatch():
    stat, p = sanity.srm_test(5000, 5200)
    assert (stat, p) == pytest.approx(tuple(stats.chisquare([5000, 5200])))
    assert sanity.check_srm(50_000, 50_100, 0.5).status == "pass"
    assert sanity.check_srm(50_000, 52_000, 0.5).status == "fail"
    assert sanity.check_srm(9_000, 1_000, 0.1).status == "pass"
    assert sanity.check_srm(44_700, 45_489, 0.5).status == "warn"


def test_srm_false_alarm_rate():
    rng = np.random.default_rng(0)
    t = rng.binomial(10_000, 0.5, 4000)
    p = stats.chisquare([10_000 - t, t]).pvalue  # same test, vectorised (equality checked above)
    assert (p < 0.05).mean() == pytest.approx(0.05, abs=0.012)


def test_clean_removes_bad_rows(make_config):
    data = simulate(5_000, seed=1).data
    dup = data.iloc[:10]
    crossed = data.iloc[10:15].assign(
        group=lambda d: np.where(d["group"] == "control", "treatment", "control")
    )
    frame, checks = sanity.clean(pd.concat([data, dup, crossed]), make_config())
    found = by_name(checks)
    assert found["both_groups"].values["count"] == 5
    assert found["duplicates"].values["count"] == 10
    assert len(frame) == 5_000 - 5
    assert frame["user_id"].is_unique


def test_mismatch_rule(make_config):
    data = simulate(1_000, seed=1).data
    data["page"] = data["group"].map({"control": "old", "treatment": "new"})
    data.loc[:9, "page"] = "neither"
    rule = {"column": "page", "control": "old", "treatment": "new"}
    frame, checks = sanity.clean(data, make_config(consistency=rule))
    assert by_name(checks)["assignment_mismatch"].values["count"] == 10
    assert len(frame) == 990


def test_input_errors(make_config):
    data = simulate(100, seed=1).data
    with pytest.raises(ValueError, match="columns not found"):
        sanity.clean(data.drop(columns="date"), make_config())
    with pytest.raises(ValueError, match="binary metric"):
        sanity.clean(data.assign(metric=2), make_config())
    with pytest.raises(ValueError, match="fewer than two rows"):
        sanity.clean(data.assign(group="control"), make_config())


def test_novelty_detects_a_fading_effect(make_config):
    config = make_config("continuous", 0.0, 0.1)
    data = simulate(40_000, "continuous", baseline=0.0, seed=2).data
    assert sanity.check_novelty(data, config).status == "pass"
    day = (data["date"] - data["date"].min()).dt.days
    data["metric"] += (data["group"] == "treatment") * (0.4 - 0.03 * day)
    check = sanity.check_novelty(data, config)
    assert check.status == "warn"
    assert check.values["slope"] == pytest.approx(-0.03, abs=0.01)


def test_unbalanced_dates_fail(make_config):
    data = simulate(20_000, seed=3).data
    late = data["date"] > data["date"].min() + pd.Timedelta(days=7)
    data = data[~(late & (data["group"] == "treatment") & (data.index % 3 == 0))]
    assert sanity.check_dates(data, make_config()).status == "fail"


def test_aa_test_is_calibrated():
    values = simulate(20_000, "revenue", seed=4).data["metric"].to_numpy()
    result = sanity.aa_test(values, 1000)
    assert result["ok"] and result["ks_p"] > 0.001
