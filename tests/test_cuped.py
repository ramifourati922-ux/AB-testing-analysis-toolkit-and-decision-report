import numpy as np
import pytest
import statsmodels.api as sm

from abkit.cuped import cuped, cuped_metric
from abkit.simulate import simulate


def arms(data):
    t = data["group"] == "treatment"
    return [data.loc[m, c].to_numpy() for c in ("metric", "covariate") for m in (~t, t)]


def test_variance_reduction_is_rho_squared():
    data = simulate(100_000, "continuous", 0.05, covariate_corr=0.7, seed=1).data
    r = cuped(*arms(data))
    assert r.variance_reduction == pytest.approx(0.49, abs=0.01)
    assert r.ci_width_ratio == pytest.approx(np.sqrt(0.51), abs=0.01)
    assert r.effect.diff == pytest.approx(0.05, abs=4 * r.effect.se)


def test_matches_ancova():
    data = simulate(5_000, "continuous", 0.05, covariate_corr=0.6, seed=2).data
    r = cuped(*arms(data))
    t = (data["group"] == "treatment").to_numpy(float)
    fit = sm.OLS(data["metric"], sm.add_constant(np.column_stack([t, data["covariate"]]))).fit()
    assert r.effect.diff == pytest.approx(fit.params.iloc[1], rel=1e-8)
    assert r.effect.se == pytest.approx(fit.bse.iloc[1], rel=0.01)


def test_missing_and_constant_covariate(make_config):
    data = simulate(5_000, "continuous", covariate_corr=0.6, seed=3).data
    data.loc[::3, "covariate"] = np.nan
    result = cuped_metric(
        data, config := make_config("continuous", 0, 0.1, covariate="covariate"), config.primary
    )
    assert 0 < result.variance_reduction < 0.36
    y_c, y_t, x_c, x_t = arms(data)
    with pytest.raises(ValueError, match="constant"):
        cuped(y_c, y_t, x_c * 0 + 1, x_t * 0 + 1)
    assert cuped_metric(data, make_config(), make_config().primary) is None
