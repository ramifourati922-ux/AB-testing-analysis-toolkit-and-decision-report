"""Matplotlib charts shared by the reports and the app. Each function returns a new Figure."""

from __future__ import annotations

import matplotlib.dates as mdates
import numpy as np
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from scipy import stats

from abkit.analysis import Analysis
from abkit.i18n import Lang, tr
from abkit.sequential import PeekingResult

BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
INK, MUTED, GRID = "#191919", "#666666", "#e4e4e4"


def _axes(width: float = 7.5, height: float = 3.6) -> tuple[Figure, Axes]:
    fig = Figure(figsize=(width, height), dpi=160, layout="constrained", facecolor="white")
    ax = fig.add_subplot()
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=MUTED, labelsize=9, length=0)
    ax.set_axisbelow(True)
    return fig, ax


def _title(ax: Axes, text: str) -> None:
    ax.set_title(text, loc="left", fontsize=11, color=INK, fontweight="bold", pad=10)


def _legend(ax: Axes, columns: int = 3) -> None:
    ax.legend(
        loc="upper left",
        bbox_to_anchor=(0, -0.16),
        ncols=columns,
        frameon=False,
        fontsize=8.5,
        labelcolor=MUTED,
    )


def _unit(analysis: Analysis, lang: Lang) -> tuple[float, str]:
    """Scale and unit of absolute effects: percentage points for rates."""
    if analysis.primary.metric.type == "binary":
        return 100.0, "pp" if lang == "en" else "pt"
    return 1.0, tr(lang, "ch_unit")


def ci_chart(analysis: Analysis, lang: Lang = "en") -> Figure:
    rows = [r for r in analysis.results if not np.isnan(r.used.rel_low)]
    fig, ax = _axes(height=1.5 + 0.45 * len(rows))
    ax.axvline(0, color=MUTED, lw=1)
    for y, r in enumerate(reversed(rows)):
        e = r.used
        ax.plot([100 * e.rel_low, 100 * e.rel_high], [y, y], color=BLUE, lw=2, solid_capstyle="round")
        ax.plot(100 * e.rel, y, "o", color=BLUE, ms=8, mec="white", mew=1.5)
    ax.set_yticks(
        range(len(rows)),
        [f"{r.metric.name}\n({tr(lang, r.role).lower()})" for r in reversed(rows)],
        color=INK,
    )
    ax.set_ylim(-0.6, len(rows) - 0.4)
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.set_xlabel(tr(lang, "ch_rel_axis"), color=MUTED, fontsize=9)
    _title(ax, tr(lang, "ch_ci"))
    return fig


def cumulative_chart(analysis: Analysis, lang: Lang = "en") -> Figure | None:
    data = analysis.cumulative
    if data is None:
        return None
    k, unit = _unit(analysis, lang)
    fig, ax = _axes(height=4.0)
    x = data["date"].to_numpy()
    ax.fill_between(x, k * data["seq_low"], k * data["seq_high"], color=BLUE, alpha=0.14, lw=0,
                    label=tr(lang, "ch_seq"))  # fmt: skip
    ax.fill_between(x, k * data["low"], k * data["high"], color=BLUE, alpha=0.32, lw=0,
                    label=tr(lang, "ch_naive"))  # fmt: skip
    ax.plot(x, k * data["diff"], color=BLUE, lw=2, label=tr(lang, "ch_est"))
    mde = analysis.config.design.mde_abs * analysis.primary.sign
    ax.axhline(0, color=MUTED, lw=1)
    ax.axhline(k * mde, color=ORANGE, lw=1.5, ls=(0, (4, 3)), label=tr(lang, "ch_mde"))
    # The first days are very uncertain; the axis is set by the later ones so that they stay readable.
    late = data.iloc[len(data) // 4 :]
    bound = 1.15 * k * max(late["high"].abs().max(), late["low"].abs().max(), abs(mde))
    ax.set_ylim(-bound, bound)
    ax.xaxis.set_major_locator(mdates.AutoDateLocator(maxticks=7))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m" if lang == "fr" else "%b %d"))
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_ylabel(tr(lang, "ch_effect_axis", unit=unit), color=MUTED, fontsize=9)
    _title(ax, tr(lang, "ch_cum", metric=analysis.primary.metric.name))
    _legend(ax, 2)
    return fig


def posterior_chart(analysis: Analysis, lang: Lang = "en") -> Figure:
    k, unit = _unit(analysis, lang)
    b = analysis.primary.bayes
    draws = k * b.draws
    fig, ax = _axes()
    left, right = np.quantile(draws, [0.0005, 0.9995])
    grid = np.linspace(float(left), float(right), 300)
    density = stats.gaussian_kde(draws, bw_method=0.2)(grid)
    ax.axvspan(-k * b.rope, k * b.rope, color="#efefef", lw=0, label=tr(lang, "ch_rope"))
    ax.plot(grid, density, color=BLUE, lw=2)
    inside = (grid >= k * b.ci_low) & (grid <= k * b.ci_high)
    level = f"{100 * (1 - analysis.config.design.alpha):g}%"
    ax.fill_between(grid[inside], density[inside], color=BLUE, alpha=0.25, lw=0,
                    label=tr(lang, "b_interval", level=level))  # fmt: skip
    ax.axvline(0, color=MUTED, lw=1)
    ax.set_ylim(0, None)
    ax.set_yticks([])
    ax.set_xlabel(tr(lang, "ch_effect_axis", unit=unit), color=MUTED, fontsize=9)
    _title(ax, tr(lang, "ch_post"))
    _legend(ax)
    return fig


def forest_chart(analysis: Analysis, lang: Lang = "en") -> Figure | None:
    if not analysis.segments:
        return None
    k, unit = _unit(analysis, lang)
    rows = [(s.column, row) for s in analysis.segments for row in s.table.to_dict("records")]
    fig, ax = _axes(height=1.8 + 0.42 * len(rows))
    ax.axvline(0, color=MUTED, lw=1)
    overall = k * analysis.segments[0].pooled.diff
    ax.axvline(overall, color=AQUA, lw=1.5, ls=(0, (4, 3)), label=tr(lang, "ch_overall"))
    for i, (_, row) in enumerate(rows):
        y = len(rows) - 1 - i
        first = i == 0
        for offset, color, mid, low, high, label in (
            (0.13, BLUE, "diff", "ci_low", "ci_high", "ch_raw"),
            (-0.13, ORANGE, "shrunk", "shrunk_low", "shrunk_high", "ch_shrunk"),
        ):
            ax.plot([k * row[low], k * row[high]], [y + offset] * 2, color=color, lw=2)
            ax.plot(k * row[mid], y + offset, "o", color=color, ms=7, mec="white", mew=1.2,
                    label=tr(lang, label) if first else None)  # fmt: skip
    ax.set_yticks(range(len(rows)), [f"{c}: {r['segment']}" for c, r in reversed(rows)], color=INK)
    ax.set_ylim(-0.6, len(rows) - 0.4)
    ax.grid(axis="x", color=GRID, lw=0.8)
    ax.set_xlabel(tr(lang, "ch_effect_axis", unit=unit), color=MUTED, fontsize=9)
    _title(ax, tr(lang, "ch_forest"))
    # Fixed distance below the axis, whatever the height of the chart.
    ax.legend(loc="upper left", bbox_to_anchor=(0, -0.55 / (0.9 + 0.42 * len(rows))), ncols=3, frameon=False,
              fontsize=8.5, labelcolor=MUTED)  # fmt: skip
    return fig


def peeking_chart(result: PeekingResult, lang: Lang = "en") -> Figure:
    fig, ax = _axes()
    x = np.arange(1, result.looks + 1)
    ax.plot(x, 100 * result.naive_by_look, color=BLUE, lw=2)
    ax.plot(x[-1], 100 * result.naive_by_look[-1], "o", color=BLUE, ms=8, mec="white", mew=1.5)
    ax.annotate(f"{100 * result.naive_by_look[-1]:.1f}%", (x[-1], 100 * result.naive_by_look[-1]),
                xytext=(0, 8), textcoords="offset points", ha="right", color=INK, fontsize=10)  # fmt: skip
    ax.axhline(100 * result.alpha, color=ORANGE, lw=1.5, ls=(0, (4, 3)))
    ax.annotate(tr(lang, "ch_promised"), (x[-1], 100 * result.alpha), xytext=(0, -12),
                textcoords="offset points", ha="right", color=MUTED, fontsize=9)  # fmt: skip
    ax.set_ylim(0, 125 * max(result.naive_by_look[-1], result.alpha))
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_xlabel(tr(lang, "ch_look"), color=MUTED, fontsize=9)
    ax.set_ylabel(tr(lang, "ch_fpr"), color=MUTED, fontsize=9)
    _title(ax, tr(lang, "ch_peek"))
    return fig
