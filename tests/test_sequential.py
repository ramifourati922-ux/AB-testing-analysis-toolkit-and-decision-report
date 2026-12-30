import numpy as np
import pytest
from scipy import stats

from abkit import sequential as sq


def test_obrien_fleming_reference_values():
    # Lan-DeMets O'Brien-Fleming spending, 5 equal looks, two-sided 5% (R packages ldbounds / gsDesign).
    b = sq.boundaries([0.2, 0.4, 0.6, 0.8, 1.0])
    assert b == pytest.approx([4.877, 3.357, 2.680, 2.290, 2.031], abs=0.002)


def test_boundaries_spend_exactly_alpha():
    rng = np.random.default_rng(0)
    for spending in ("obrien_fleming", "pocock"):
        b = sq.boundaries(np.arange(1, 11) / 10, spending=spending)
        z = rng.standard_normal((200_000, 10)).cumsum(1) / np.sqrt(np.arange(1, 11))
        assert (np.abs(z) > b).any(1).mean() == pytest.approx(0.05, abs=0.002)


def test_single_look_is_the_usual_test():
    assert sq.boundaries([1.0])[0] == pytest.approx(stats.norm.ppf(0.975), abs=1e-6)
    assert sq.critical_value(1.0, 1) == pytest.approx(1.96, abs=1e-3)
    assert sq.critical_value(0.5, 1) > 2.9


def test_invalid_fractions():
    for bad in ([], [0.5, 0.5], [0, 1], [0.5, 1.1]):
        with pytest.raises(ValueError):
            sq.boundaries(bad)


def test_msprt_pvalue_and_ci_agree():
    se, tau = 0.01, 0.02
    for d in np.linspace(0, 0.08, 50):
        low, _ = sq.always_valid_ci(d, se, tau)
        assert (low > 0) == bool(sq.msprt_pvalue(d, se, tau) < 0.05)


def test_peeking_inflates_and_corrections_hold():
    r = sq.simulate_peeking(looks=14, n_sims=8000, seed=1)
    assert r.rejection_rate["naive"] > 0.18
    assert r.rejection_rate["fixed"] == pytest.approx(0.05, abs=0.01)
    assert r.rejection_rate["obrien_fleming"] == pytest.approx(0.05, abs=0.01)
    assert r.rejection_rate["msprt"] < 0.05
    assert (np.diff(r.naive_by_look) >= 0).all()


def test_sequential_designs_save_sample_under_an_effect():
    r = sq.simulate_peeking(effect=0.015, n_sims=3000, seed=2)
    assert r.average_sample["obrien_fleming"] < 0.8
    assert r.rejection_rate["obrien_fleming"] > r.rejection_rate["fixed"] - 0.02
