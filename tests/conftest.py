import pytest

from abkit.config import ExperimentConfig


@pytest.fixture
def make_config():
    """Config matching the simulator's columns."""

    def build(metric="binary", baseline=0.10, mde=0.02, sd=1.0, covariate=None, **extra):
        raw = {
            "name": "sim",
            "title": "Simulated",
            "hypothesis": "h",
            "control": "control",
            "treatment": "treatment",
            "columns": {"group": "group", "user_id": "user_id", "date": "date", "covariate": covariate},
            "primary": {"name": "metric", "type": metric, "column": "metric"},
            "design": {"baseline": baseline, "mde_abs": mde, "sd": None if metric == "binary" else sd},
        }
        raw.update(extra)
        return ExperimentConfig.model_validate(raw)

    return build
