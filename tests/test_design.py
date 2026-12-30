import pytest
from statsmodels.stats.power import NormalIndPower, zt_ind_solve_power

from abkit import design


def test_known_sample_size():
    # Textbook example: 10% -> 12%, alpha 5%, power 80% gives about 3,841 users per arm.
    assert design.sample_size_proportions(0.10, 0.02).control == pytest.approx(3841, abs=1)


@pytest.mark.parametrize("share", [0.5, 0.3, 0.1])
def test_means_match_statsmodels(share):
    ours = design.sample_size_means(10, 0.5, treatment_share=share)
    n1 = zt_ind_solve_power(effect_size=0.05, alpha=0.05, power=0.8, ratio=(1 - share) / share)
    assert ours.treatment == pytest.approx(n1, abs=1.5)
    theirs = NormalIndPower().power(0.05, ours.treatment, 0.05, ratio=ours.control / ours.treatment)
    assert design.power_means(10, 0.5, ours.total, treatment_share=share) == pytest.approx(theirs, abs=1e-3)


def test_round_trips():
    n = design.sample_size_proportions(0.12, 0.006, power=0.9, treatment_share=0.4)
    assert design.power_proportions(0.12, 0.006, n.total, treatment_share=0.4) == pytest.approx(0.9, abs=1e-3)
    mde = design.mde_proportions(0.12, n.total, power=0.9, treatment_share=0.4)
    assert mde == pytest.approx(0.006, rel=1e-3)
    m = design.sample_size_means(3, 0.1)
    assert design.mde_means(3, m.total) == pytest.approx(0.1, rel=1e-3)


def test_power_under_null_is_alpha_and_cuped_helps():
    assert design.power_means(1, 0.0, 1000) == pytest.approx(0.05)
    full = design.sample_size_means(1, 0.05).total
    assert design.sample_size_means(1, 0.05, cuped_correlation=0.7).total == pytest.approx(
        0.51 * full, rel=1e-3
    )


def test_duration_and_errors():
    assert design.duration_days(10_000, 1_000) == 14
    assert design.duration_days(100, 1_000) == 7
    with pytest.raises(ValueError):
        design.sample_size_proportions(0.1, 0)
    with pytest.raises(ValueError):
        design.sample_size_proportions(0.99, 0.02)
    with pytest.raises(ValueError):
        design.duration_days(10, 0)
