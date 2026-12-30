import os

# One BLAS thread per pytest worker: more only makes the workers fight for the CPU.
for _name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_name, "1")

import pytest  # noqa: E402

from abkit.config import ExperimentConfig  # noqa: E402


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
