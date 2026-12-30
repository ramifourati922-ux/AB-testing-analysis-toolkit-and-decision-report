"""Fast subset of the validation suite, with wide tolerances. Published results: docs/validation.md."""

import pytest

from validation.run import document
from validation.simulations import run_all


@pytest.fixture(scope="module")
def results():
    return run_all(scale=0.06, workers=2)


def test_error_rates_are_close_to_their_targets(results):
    for row in results["methods"]:
        n = row["n_sims"]
        name = f"{row['method']} / {row['metric']}"
        assert abs(row["false_positive_rate"] - 0.05) < 4.5 * (0.05 * 0.95 / n) ** 0.5 + 0.005, name
        if row["coverage"] is not None:
            assert abs(row["coverage"] - 0.95) < 4.5 * (0.05 * 0.95 / (2 * n)) ** 0.5 + 0.01, name
        if row["expected_power"] is not None:
            assert row["power"] == pytest.approx(row["expected_power"], abs=0.12), name


def test_sequential_methods(results):
    for block in results["sequential"].values():
        rate = block["false_positive_rate"]
        assert rate["naive"] > 0.10
        assert rate["obrien_fleming"] < 0.075 and rate["msprt"] < 0.075
    assert results["always_valid_coverage"] > 0.94


def test_other_results(results):
    for row in results["cuped"]:
        assert row["reported"] == pytest.approx(row["theory"], abs=0.02)
    assert results["naive_ratio"] > 0.08
    assert results["multiple_testing"]["fwer_holm"] < 0.075
    assert results["srm"]["detect_51_49"] > 0.99
    assert results["shrinkage"]["rmse_shrunk"] < results["shrinkage"]["rmse_raw"]


def test_document_renders(results):
    assert "| Two-proportion z-test | binary |" in document(results)
