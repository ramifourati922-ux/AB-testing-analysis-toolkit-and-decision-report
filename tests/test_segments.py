import numpy as np
import pandas as pd
import pytest

from abkit.segments import analyse_segment, analyse_segments, shrink
from abkit.simulate import simulate


def test_shrinkage_reduces_error_of_noisy_segments():
    rng = np.random.default_rng(0)
    raw, shrunk = [], []
    for i in range(100):
        truth = rng.normal(0.02, 0.005, 8)
        se = np.full(8, 0.02)
        y = rng.normal(truth, se)
        fit = shrink(y, se, 0.01, n_draws=2000, seed=i)
        raw.append(((y - truth) ** 2).mean())
        shrunk.append(((fit.mean - truth) ** 2).mean())
    assert np.mean(shrunk) < 0.5 * np.mean(raw)


def test_no_shrinkage_when_segments_are_precise():
    y = np.array([-0.05, 0.05])
    fit = shrink(y, np.array([0.0005, 0.0005]), 0.05)
    assert fit.mean == pytest.approx(y, abs=0.001)


def _simpson_frame():
    """Treatment is better in both segments but is mostly given to the low-converting one."""
    rows = []
    for seg, group, n, rate in [
        ("mobile", "treatment", 9000, 0.05), ("mobile", "control", 1000, 0.03),
        ("desktop", "treatment", 1000, 0.25), ("desktop", "control", 9000, 0.21),
    ]:  # fmt: skip
        y = np.zeros(n, dtype=int)
        y[: int(n * rate)] = 1
        rows.append(pd.DataFrame({"group": group, "metric": y, "device": seg}))
    return pd.concat(rows, ignore_index=True)


def test_simpson_detected(make_config):
    r = analyse_segment(_simpson_frame(), make_config(), "device")
    assert r.pooled.diff < 0 < r.stratified
    assert r.simpson


def test_opposite_segment_and_heterogeneity(make_config):
    data = simulate(60_000, "continuous", seed=1).data
    seg = np.random.default_rng(99).random(len(data)) < 0.2  # independent of the assignment
    data["device"] = np.where(seg, "tablet", "mobile")
    data["metric"] += (data["group"] == "treatment") * np.where(seg, -0.15, 0.15)
    r = analyse_segment(data, make_config("continuous", 0, 0.1), "device")
    assert r.opposite == ["tablet"]
    assert r.heterogeneity_p < 1e-6
    assert not r.simpson


def test_no_false_alarm_and_joint_correction(make_config):
    data = simulate(40_000, "binary", 0.02, seed=2).data
    rng = np.random.default_rng(2)
    data["a"], data["b"] = rng.integers(0, 4, len(data)), rng.integers(0, 3, len(data))
    data.loc[:20, "a"] = 99
    config = make_config()
    config.columns.segments = ["a", "b"]
    results = analyse_segments(data, config)
    assert results[0].skipped == ["99"]
    assert not any(r.simpson or r.opposite for r in results)
    alone = analyse_segment(data, config, "a").table["p_holm"]
    assert (results[0].table["p_holm"] >= alone - 1e-12).all()
