"""Experiment definition: hypotheses, metrics, design and decision parameters (YAML <-> pydantic)."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

MetricType = Literal["binary", "continuous", "revenue", "ratio"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Metric(_Strict):
    name: str
    type: MetricType
    column: str
    denominator: str | None = None
    """Denominator column, ratio metrics only (e.g. sessions for revenue per session)."""
    direction: Literal["increase", "decrease"] = "increase"
    """The direction that is good for the business."""
    margin_rel: float = Field(default=0.02, ge=0)
    """Guardrails only: relative harm that is tolerated (non-inferiority margin)."""

    @model_validator(mode="after")
    def _check(self) -> Metric:
        if (self.type == "ratio") != (self.denominator is not None):
            raise ValueError(
                f"metric '{self.name}': 'denominator' is required for ratio metrics, and only for them"
            )
        return self


class Columns(_Strict):
    group: str
    user_id: str | None = None
    date: str | None = None
    covariate: str | None = None
    """Pre-period covariate for CUPED. It must be measured BEFORE assignment."""
    segments: list[str] = Field(default_factory=list)


class Consistency(_Strict):
    """A column that must agree with the assigned group (e.g. the page that was really shown)."""

    column: str
    control: str
    treatment: str


class Design(_Strict):
    baseline: float
    """Expected control value of the primary metric."""
    sd: float | None = None
    """Expected standard deviation; required for non-binary metrics."""
    mde_abs: float = Field(gt=0)
    """Smallest effect worth acting on, in absolute units of the primary metric."""
    alpha: float = Field(default=0.05, gt=0, lt=1)
    power: float = Field(default=0.8, gt=0, lt=1)
    treatment_share: float = Field(default=0.5, gt=0, lt=1)
    daily_users: float | None = Field(default=None, gt=0)
    planned_looks: int = Field(default=1, ge=1)
    """Number of planned analyses, the final one included (O'Brien-Fleming spending)."""


class BayesSettings(_Strict):
    prior_strength: float = Field(default=2.0, gt=0)
    """Binary metrics: Beta prior pseudo-observations. 2 with mean 0.5 is the uniform prior."""
    prior_mean: float = Field(default=0.5, gt=0, lt=1)
    rope_abs: float | None = Field(default=None, gt=0)
    """Half-width of the region of practical equivalence. Default: half of the MDE."""
    loss_threshold_abs: float | None = Field(default=None, gt=0)
    """Largest expected loss accepted when shipping. Default: 5% of the MDE."""


class Impact(_Strict):
    monthly_users: float | None = Field(default=None, gt=0)
    value_per_unit: float | None = None
    """Money value of one unit of the primary metric (e.g. margin per conversion)."""
    currency: str = "EUR"


class Narrative(_Strict):
    """Human-written context. It must not contain computed results."""

    background: str = ""
    data_notes: str = ""
    takeaways: list[str] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)


class ExperimentConfig(_Strict):
    name: str
    title: str
    data: str | None = None
    """CSV/Parquet path, relative to the working directory."""
    simulated: bool = False
    hypothesis: str
    null_hypothesis: str = "The treatment has no effect on the primary metric."
    control: str
    treatment: str
    columns: Columns
    primary: Metric
    secondary: list[Metric] = Field(default_factory=list)
    guardrails: list[Metric] = Field(default_factory=list)
    design: Design
    consistency: Consistency | None = None
    srm_alpha: float = Field(default=0.001, gt=0, lt=1)
    bayes: BayesSettings = Field(default_factory=BayesSettings)
    impact: Impact = Field(default_factory=Impact)
    narrative: Narrative = Field(default_factory=Narrative)

    @model_validator(mode="after")
    def _check(self) -> ExperimentConfig:
        if self.control == self.treatment:
            raise ValueError("control and treatment labels must differ")
        names = [m.name for m in self.metrics]
        if len(set(names)) != len(names):
            raise ValueError("metric names must be unique")
        if self.primary.type == "binary":
            if not 0 < self.design.baseline < 1:
                raise ValueError("binary primary metric: baseline must be between 0 and 1")
        elif self.design.sd is None:
            raise ValueError("design.sd is required when the primary metric is not binary")
        return self

    @property
    def metrics(self) -> list[Metric]:
        return [self.primary, *self.secondary, *self.guardrails]

    @property
    def rope(self) -> float:
        return self.bayes.rope_abs if self.bayes.rope_abs is not None else self.design.mde_abs / 2

    @property
    def loss_threshold(self) -> float:
        value = self.bayes.loss_threshold_abs
        return value if value is not None else 0.05 * self.design.mde_abs


def load_config(path: str | Path) -> ExperimentConfig:
    with open(path, encoding="utf-8") as fh:
        return ExperimentConfig.model_validate(yaml.safe_load(fh))


def save_config(config: ExperimentConfig, path: str | Path) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        yaml.safe_dump(config.model_dump(exclude_none=True), fh, sort_keys=False, allow_unicode=True)
