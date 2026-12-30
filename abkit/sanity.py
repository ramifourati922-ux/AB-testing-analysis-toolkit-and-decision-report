"""Checks that run before any result is shown. A failed critical check blocks the decision."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

import numpy as np
import pandas as pd
from scipy import stats

from abkit.config import ExperimentConfig

Status = Literal["pass", "warn", "fail", "skipped"]


@dataclass(frozen=True)
class Check:
    name: str
    status: Status
    values: dict[str, Any] = field(default_factory=dict)
    """Numbers used by the report templates."""


def srm_test(n_control: int, n_treatment: int, treatment_share: float = 0.5) -> tuple[float, float]:
    """Sample ratio mismatch: chi-square goodness of fit. Returns (statistic, p-value)."""
    total = n_control + n_treatment
    if total == 0:
        raise ValueError("no users")
    result = stats.chisquare(
        [n_control, n_treatment], [total * (1 - treatment_share), total * treatment_share]
    )
    return float(result.statistic), float(result.pvalue)


def check_srm(n_control: int, n_treatment: int, treatment_share: float, alpha: float = 0.001) -> Check:
    """Fail below ``alpha`` (0.001 is the usual industry threshold), warn below 0.01."""
    statistic, p = srm_test(n_control, n_treatment, treatment_share)
    status: Status = "fail" if p < alpha else "warn" if p < max(0.01, alpha) else "pass"
    total = n_control + n_treatment
    return Check(
        "srm",
        status,
        {
            "n_control": n_control,
            "n_treatment": n_treatment,
            "observed": n_treatment / total,
            "expected": treatment_share,
            "chi2": statistic,
            "p": p,
            "threshold": alpha,
        },
    )


def clean(data: pd.DataFrame, config: ExperimentConfig) -> tuple[pd.DataFrame, list[Check]]:
    """Validate and clean the raw table.

    Removes rows from other groups, rows that contradict the assignment, users seen in both groups
    (all their rows) and repeated rows of the same user (the first one is kept).
    """
    c = config.columns
    needed = [c.group, c.user_id, c.date, c.covariate, *c.segments]
    needed += [m.column for m in config.metrics] + [m.denominator for m in config.metrics]
    if config.consistency:
        needed.append(config.consistency.column)
    missing = sorted({col for col in needed if col is not None and col not in data.columns})
    if missing:
        raise ValueError(f"columns not found in the data: {', '.join(missing)}")

    if not isinstance(data[c.group].dtype, (pd.StringDtype, pd.CategoricalDtype)):
        # Labels such as 0/1 or True/False are compared as text.
        text = data[c.group].astype(str).where(data[c.group].notna())
        data = data.assign(**{c.group: text})
    checks: list[Check] = []
    frame = data[data[c.group].isin([config.control, config.treatment])]
    counts = frame[c.group].value_counts()
    for label in (config.control, config.treatment):
        if counts.get(label, 0) < 2:
            raise ValueError(f"group '{label}' has fewer than two rows in column '{c.group}'")

    if config.consistency:
        rule = config.consistency
        expected = frame[c.group].map({config.control: rule.control, config.treatment: rule.treatment})
        bad = frame[rule.column] != expected
        checks.append(_share_check("assignment_mismatch", int(bad.sum()), len(frame)))
        frame = frame[~bad]

    if c.user_id:
        # Counted on the raw rows: this is where a broken assignment shows.
        raw = data[data[c.group].isin([config.control, config.treatment])]
        raw_groups = raw.groupby(c.user_id)[c.group].nunique()
        n_groups = frame.groupby(c.user_id)[c.group].transform("nunique")
        checks.append(
            _share_check(
                "both_groups",
                int((raw_groups > 1).sum()),
                len(raw_groups),
                removed=int(frame.loc[n_groups > 1, c.user_id].nunique()),
            )
        )
        frame = frame[n_groups == 1]
        repeated = frame.duplicated(c.user_id, keep="first")
        checks.append(_share_check("duplicates", int(repeated.sum()), len(frame)))
        frame = frame[~repeated]
    else:
        checks += [Check("both_groups", "skipped"), Check("duplicates", "skipped")]

    metric_columns = {m.column for m in config.metrics} | {
        m.denominator for m in config.metrics if m.denominator
    }
    invalid = frame[sorted(metric_columns)].isna().any(axis=1)
    checks.append(_share_check("missing_values", int(invalid.sum()), len(frame)))
    frame = frame[~invalid]
    _check_metric_values(frame, config)
    labels = pd.CategoricalDtype([config.control, config.treatment])
    return frame.assign(**{c.group: frame[c.group].astype(labels)}).reset_index(drop=True), checks


def _check_metric_values(frame: pd.DataFrame, config: ExperimentConfig) -> None:
    for m in config.metrics:
        values = frame[m.column]
        if not (pd.api.types.is_numeric_dtype(values) or pd.api.types.is_bool_dtype(values)):
            raise ValueError(f"metric '{m.name}': column '{m.column}' is not numeric")
        if m.type == "binary" and not values.isin([0, 1]).all():
            raise ValueError(f"metric '{m.name}': a binary metric must only contain 0 and 1")
        if m.type == "revenue" and (values < 0).any():
            raise ValueError(f"metric '{m.name}': a revenue metric cannot be negative")


def _share_check(name: str, count: int, total: int, **extra: Any) -> Check:
    """Warn when something had to be removed, fail when it concerns more than 5% of the data."""
    share = count / total if total else 0.0
    status: Status = "pass" if count == 0 else "fail" if share > 0.05 else "warn"
    return Check(name, status, {"count": count, "share": share, "total": total, **extra})


def check_dates(frame: pd.DataFrame, config: ExperimentConfig) -> Check:
    """Both groups must be enrolled over the same period, at a stable ratio, for at least one full week."""
    col = config.columns.date
    if col is None:
        return Check("dates", "skipped")
    dates = pd.to_datetime(frame[col], errors="coerce")
    if dates.isna().any():
        return Check("dates", "fail", {"reason": "unparseable", "count": int(dates.isna().sum())})
    day = dates.dt.normalize()
    table = pd.crosstab(day, frame[config.columns.group])
    table = table[table.sum(axis=1) >= 10]
    span = int((day.max() - day.min()).days) + 1
    p = float(stats.chi2_contingency(table).pvalue) if len(table) > 1 and table.shape[1] == 2 else 1.0
    status: Status = "fail" if p < 0.001 else "warn" if span < 7 else "pass"
    return Check(
        "dates",
        status,
        {"start": str(day.min().date()), "end": str(day.max().date()), "days": span, "p": p},
    )


def daily_effects(frame: pd.DataFrame, config: ExperimentConfig, freq: str = "D") -> pd.DataFrame:
    """Effect on the primary metric for each enrolment period (not cumulative)."""
    from abkit.frequentist import analyse_metric

    col = config.columns.date
    if col is None:
        raise ValueError("a date column is required")
    period = pd.to_datetime(frame[col]).dt.to_period(freq).dt.start_time
    rows = []
    for start, part in frame.groupby(period):
        sizes = part[config.columns.group].value_counts()
        if len(sizes) < 2 or sizes.min() < 30:
            continue
        e = analyse_metric(part, config, config.primary)
        if e.se > 0:
            rows.append({"period": start, "diff": e.diff, "se": e.se, "n": len(part)})
    return pd.DataFrame(rows, columns=["period", "diff", "se", "n"])


def check_novelty(frame: pd.DataFrame, config: ExperimentConfig) -> Check:
    """Does the effect drift with the enrolment date? Weighted regression of daily effects on time.

    With one row per user this measures calendar drift, which mixes novelty with seasonality.
    """
    if config.columns.date is None:
        return Check("novelty", "skipped")
    daily = daily_effects(frame, config)
    if len(daily) < 5:
        return Check("novelty", "skipped")
    x = (daily["period"] - daily["period"].min()).dt.days.to_numpy(float)
    w = 1 / daily["se"].to_numpy() ** 2
    x = x - np.average(x, weights=w)
    slope = float((w * x * daily["diff"]).sum() / (w * x**2).sum())
    z = slope * float(np.sqrt((w * x**2).sum()))
    p = float(2 * stats.norm.sf(abs(z)))
    return Check("novelty", "warn" if p < 0.01 else "pass", {"slope": slope, "p": p, "days": len(daily)})


def aa_test(
    values: np.ndarray, n_splits: int = 1000, alpha: float = 0.05, seed: int = 0
) -> dict[str, float | np.ndarray]:
    """A/A test: split one group at random many times and test each split (Welch).

    The share of p-values below alpha must be close to alpha. On real data the splits reuse the same
    users, so this checks the test on this metric's distribution, not the assignment service.
    """
    values = np.asarray(values, dtype=float)
    rng = np.random.default_rng(seed)
    n = len(values)
    total, total_sq = values.sum(), (values**2).sum()
    pvalues = np.empty(n_splits)
    for i in range(n_splits):
        a = values[rng.random(n) < 0.5]
        n_a, s_a, q_a = len(a), a.sum(), (a**2).sum()
        n_b, s_b, q_b = n - n_a, total - s_a, total_sq - q_a
        v_a = (q_a - s_a**2 / n_a) / (n_a - 1)
        v_b = (q_b - s_b**2 / n_b) / (n_b - 1)
        z = (s_a / n_a - s_b / n_b) / np.sqrt(v_a / n_a + v_b / n_b)
        pvalues[i] = 2 * stats.norm.sf(abs(z))
    rate = float((pvalues < alpha).mean())
    noise = 3 * np.sqrt(alpha * (1 - alpha) / n_splits)
    return {
        "false_positive_rate": rate,
        "alpha": alpha,
        "n_splits": float(n_splits),
        "ks_p": float(stats.kstest(pvalues, "uniform").pvalue),
        "ok": float(abs(rate - alpha) <= noise),
        "pvalues": pvalues,
    }


def check_aa(frame: pd.DataFrame, config: ExperimentConfig, n_splits: int = 500) -> Check:
    """A/A test on the control group of the real data (first 100,000 users for speed)."""
    if config.primary.type == "ratio":
        return Check("aa", "skipped")
    control = frame.loc[frame[config.columns.group] == config.control, config.primary.column]
    result = aa_test(control.to_numpy()[:100_000], n_splits, config.design.alpha)
    return Check(
        "aa",
        "pass" if result["ok"] else "warn",
        {"rate": result["false_positive_rate"], "alpha": config.design.alpha, "n_splits": n_splits},
    )


def run_checks(data: pd.DataFrame, config: ExperimentConfig) -> tuple[pd.DataFrame, list[Check]]:
    """All sanity checks. SRM is computed on the cleaned users, the ones that are analysed."""
    frame, checks = clean(data, config)
    counts = frame[config.columns.group].value_counts()
    n_c, n_t = int(counts.get(config.control, 0)), int(counts.get(config.treatment, 0))
    if min(n_c, n_t) < 2:
        raise ValueError("fewer than two valid users in one of the groups after cleaning")
    srm = check_srm(n_c, n_t, config.design.treatment_share, config.srm_alpha)
    checks = [srm, *checks, check_dates(frame, config), check_novelty(frame, config), check_aa(frame, config)]
    return frame, checks
