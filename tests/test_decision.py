import numpy as np
import pandas as pd
import pytest

from abkit.analysis import analyse
from abkit.decision import decide
from abkit.simulate import simulate

N = 60_000


def exact(n, effect):
    """Data whose observed rates are exactly 10% and 10% + effect: no luck involved."""
    half = n // 2
    y = np.zeros(2 * half, dtype=int)
    y[: round(0.10 * half)] = 1
    y[half : half + round((0.10 + effect) * half)] = 1
    return pd.DataFrame(
        {
            "user_id": np.arange(2 * half),
            "group": np.repeat(["control", "treatment"], half),
            "date": pd.Timestamp("2026-01-05") + pd.to_timedelta(np.arange(2 * half) % 14, unit="D"),
            "metric": y,
        }
    )


def run(make_config, effect=0.0, n=N, mutate=None, **kw):
    data = exact(n, effect)
    if mutate is not None:
        data = mutate(data)
    return decide(analyse(data, make_config(**kw), n_boot=100))


def guardrail(shift):
    def mutate(d):
        # The same noise in both arms: the observed difference is exactly the shift.
        noise = np.random.default_rng(5).normal(100, 10, len(d) // 2)
        d["latency"] = np.tile(noise, 2) + shift * (d["group"] == "treatment")
        return d

    metric = {"name": "lat", "type": "continuous", "column": "latency", "direction": "decrease"}
    return {"mutate": mutate, "guardrails": [metric]}


def test_ship(make_config):
    d = run(make_config, 0.02)
    assert (d.verdict, d.rule) == ("ship", "primary_better")
    assert d.impact.units == pytest.approx(2000) and not d.impact.monthly


def test_dont_ship_when_worse(make_config):
    assert run(make_config, -0.02).rule == "primary_worse"


def test_dont_ship_when_useful_effect_is_excluded(make_config):
    assert run(make_config, 0.0).rule == "useful_effect_excluded"


def test_dont_ship_when_real_but_too_small(make_config):
    assert run(make_config, 0.008, n=400_000, mde=0.02).rule == "too_small"


def test_keep_running_then_redesign(make_config):
    assert run(make_config, 0.0, n=1_000).rule == "sample_not_reached"
    # Full planned sample, true effect of half the MDE: neither proven nor excluded.
    d = run(make_config, 0.01, n=7_900)
    assert (d.verdict, d.rule) == ("redesign", "inconclusive_at_full_sample")


def test_srm_blocks_even_a_good_result(make_config):
    def drop(d):
        return d[~((d["group"] == "treatment") & (d["user_id"] % 10 == 0))]

    d = run(make_config, 0.03, mutate=drop)
    assert d.verdict == "redesign" and "srm" in d.failed_checks


def test_guardrails(make_config):
    assert run(make_config, 0.02, **guardrail(0.0)).verdict == "ship"
    assert run(make_config, 0.02, **guardrail(5.0)).rule == "guardrail_harmed"
    # +1.95% latency: clearly worse, but the estimate is inside the 2% margin.
    assert run(make_config, 0.02, **guardrail(1.95)).rule == "guardrail_unclear"


def test_decrease_metric(make_config):
    primary = {"name": "m", "type": "binary", "column": "metric", "direction": "decrease"}
    assert run(make_config, -0.02, primary=primary).verdict == "ship"
    assert run(make_config, 0.02, primary=primary).rule == "primary_worse"


def test_early_look_needs_more_evidence(make_config):
    data = simulate(2_000, "binary", 0.05, seed=3).data
    a = analyse(data, make_config(), n_boot=100)
    assert a.progress.early and a.progress.critical_z > 2.5
    assert a.progress.ci_high - a.progress.ci_low > a.primary.used.ci_high - a.primary.used.ci_low


def test_cuped_switch(make_config):
    data = simulate(20_000, "continuous", 0.05, covariate_corr=0.7, seed=1).data
    config = make_config("continuous", 0.1, 0.05, covariate="covariate")
    on, off = analyse(data, config, True, 100), analyse(data, config, False, 100)
    assert on.primary.used.se == pytest.approx(off.primary.used.se * 0.714, rel=0.03)
    assert off.primary.cuped is not None and off.primary.used is off.primary.raw
