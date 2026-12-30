import numpy as np
import pytest

from abkit.simulate import RevenueModel, simulate, simulate_checkout


def diff(sim):
    means = sim.data.groupby("group")["metric"].mean()
    return means["treatment"] - means["control"]


@pytest.mark.parametrize("metric,effect", [("binary", 0.02), ("continuous", 0.1), ("revenue", 0.2)])
def test_true_effect_is_recovered(metric, effect):
    sim = simulate(1_000_000, metric, effect, seed=1)
    se = 2 * sim.data["metric"].std() / np.sqrt(len(sim.data))
    assert abs(diff(sim) - sim.true_effect) < 4 * se


def test_revenue_moments():
    model = RevenueModel()
    y = simulate(1_000_000, "revenue", seed=2).data["metric"]
    assert y.mean() == pytest.approx(model.mean, rel=0.02)
    assert y.std() == pytest.approx(model.sd, rel=0.05)


def test_covariate_correlation_and_independence_from_assignment():
    data = simulate(300_000, "continuous", covariate_corr=0.7, seed=3).data
    assert data["metric"].corr(data["covariate"]) == pytest.approx(0.7, abs=0.01)
    assert abs((data["group"] == "treatment").corr(data["covariate"])) < 0.01


def test_seed_and_split():
    a, b = simulate(20_000, seed=5).data, simulate(20_000, seed=5).data
    assert a.equals(b)
    share = (simulate(200_000, treatment_share=0.2, seed=6).data["group"] == "treatment").mean()
    assert share == pytest.approx(0.2, abs=0.005)


def test_invalid_inputs():
    with pytest.raises(ValueError):
        simulate(10, "binary", 0.95, baseline=0.1)
    with pytest.raises(ValueError):
        simulate(10, covariate_corr=1.0)


def test_checkout_truth():
    d = simulate_checkout(600_000, seed=1)
    rate = d.groupby("variant")["converted"].mean()
    assert rate["one_page"] - rate["current"] == pytest.approx(0.01, abs=0.004)
