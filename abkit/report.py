"""Decision report: one list of blocks, three renderers (Markdown, DOCX, PDF).

Numbers come from the analysis, and sentences from the templates in abkit/i18n.py.
"""

from __future__ import annotations

import io
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

import matplotlib
from docx import Document
from docx.shared import Inches as DocxInches
from docx.shared import Pt, RGBColor
from fpdf import FPDF
from fpdf.enums import XPos, YPos
from fpdf.fonts import FontFace
from matplotlib.figure import Figure

from abkit import charts
from abkit.analysis import Analysis, MetricResult
from abkit.decision import Decision
from abkit.design import duration_days
from abkit.i18n import Formatter, Lang, tr
from abkit.sanity import Check


@dataclass(frozen=True)
class Heading:
    text: str
    level: int = 2


@dataclass(frozen=True)
class Paragraph:
    text: str
    style: str = "normal"
    """normal, strong (verdict) or note."""


@dataclass(frozen=True)
class Bullets:
    items: Sequence[str]


@dataclass(frozen=True)
class Table:
    header: Sequence[str]
    rows: Sequence[Sequence[str]]


@dataclass(frozen=True)
class Image:
    name: str
    figure: Figure
    alt: str


Block = Heading | Paragraph | Bullets | Table | Image


def _png(figure: Figure) -> bytes:
    buffer = io.BytesIO()
    figure.savefig(buffer, format="png")
    return buffer.getvalue()


class ReportBuilder:
    def __init__(self, analysis: Analysis, decision: Decision, lang: Lang = "en") -> None:
        self.a, self.d, self.lang = analysis, decision, lang
        self.c = analysis.config
        self.f = Formatter(lang)
        self.level = self.f.percent(1 - self.c.design.alpha, digits=0)

    def t(self, key: str, **values: object) -> str:
        return tr(self.lang, key, **values)

    def _range(self, r: MetricResult, low: float, high: float) -> str:
        to = "to" if self.lang == "en" else "à"
        return f"{self.f.diff(r.metric, low)} {to} {self.f.diff(r.metric, high)}"

    @staticmethod
    def _equals(text: str) -> str:
        return text if text[0] in "<>" else f"= {text}"

    def _rel_range(self, low: float, high: float) -> str:
        to = "to" if self.lang == "en" else "à"
        return f"{self.f.percent(low, True)} {to} {self.f.percent(high, True)}"

    def build(self) -> list[Block]:
        blocks: list[Block] = [Heading(self.c.title, 1)]
        if self.c.simulated:
            blocks.append(Paragraph(self.t("simulated"), "note"))
        for part in (
            self.decision, self.context, self.checks, self.primary, self.over_time, self.cuped,
            self.sensitivity, self.other_metrics, self.robustness, self.segments, self.impact,
            self.takeaways, self.limits,
        ):  # fmt: skip
            blocks += part()
        blocks.append(Paragraph(self.t("footer"), "note"))
        return blocks

    # --- Sections ----------------------------------------------------------------------------------

    def summary(self) -> str:
        e, b = self.a.primary.used, self.a.primary.bayes
        m = self.a.primary.metric
        return self.t(
            "summary",
            treatment=self.c.treatment,
            control=self.c.control,
            n=self.f.number(self.a.n_users),
            metric=m.name,
            c=self.f.level(m, e.control),
            t=self.f.level(m, e.treatment),
            diff=self.f.diff(m, e.diff),
            level=self.level,
            low=self.f.diff(m, e.ci_low),
            high=self.f.diff(m, e.ci_high),
            rel=self.f.percent(e.rel, True),
            prob=self.f.probability(b.prob_better),
            verdict_sentence=self.t(f"v_{self.d.verdict}"),
        )

    def reasons(self) -> list[str]:
        m, e, d = self.a.primary.metric, self.a.primary.used, self.c.design
        mde = self.f.diff(m, d.mde_abs, signed=False)
        names = ", ".join(g.result.metric.name for g in self.d.guardrails if g.status != "safe")
        out = [
            self.t(
                f"r_{self.d.rule}",
                checks=", ".join(self.t(f"c_{c}") for c in self.d.failed_checks),
                names=names,
                mde=mde,
                fraction=self.f.percent(self.a.progress.fraction, digits=0),
            )
        ]
        sign = self.a.primary.sign
        low = min(sign * self.a.progress.ci_low, sign * self.a.progress.ci_high)
        key = "proven" if low >= d.mde_abs else "above" if sign * e.diff >= d.mde_abs else "below"
        if self.d.rule not in ("useful_effect_excluded", "too_small", "primary_worse"):
            out.append(self.t(f"s_mde_{key}", mde=mde))
        out.append(
            self.t(
                "s_loss",
                treatment=self.c.treatment,
                loss=self.f.diff(m, self.a.primary.bayes.loss_treatment, signed=False),
                threshold=self.f.diff(m, self.c.loss_threshold, signed=False),
            )
        )
        if not self.d.guardrails:
            out.append(self.t("s_guardrails_none"))
        for g in self.d.guardrails:
            out.append(
                self.t(
                    "s_guardrail",
                    name=g.result.metric.name,
                    status=self.t(f"g_{g.status}"),
                    worst=self.f.diff(g.result.metric, g.worst_case, signed=False),
                    margin=self.f.diff(g.result.metric, g.margin, signed=False),
                )
            )
        out.append(self._impact_sentence())
        warned = [self.t(f"c_{c.name}") for c in self.a.checks if c.status == "warn"]
        if warned:
            out.append(self.t("s_checks_warn", checks=", ".join(warned)))
        return out

    def next_step(self) -> str:
        if self.d.verdict == "keep_running":
            p = self.a.progress
            missing = p.required.total - p.observed_control - p.observed_treatment
            if self.d.rule == "guardrail_unclear" or missing <= 0:
                return self.t("n_keep_running_guardrail")
            return self.t("n_keep_running", missing=self.f.number(missing))
        if self.d.rule == "failed_checks":
            return self.t("n_redesign_checks")
        return self.t(f"n_{self.d.verdict}", control=self.c.control)

    def decision(self) -> list[Block]:
        return [
            Heading(f"{self.t('h_decision')}: {self.t(self.d.verdict)}"),
            Paragraph(self.summary()),
            Heading(self.t("h_reasons"), 3),
            Bullets(self.reasons()),
            Heading(self.t("h_next"), 3),
            Paragraph(self.next_step()),
        ]

    def context(self) -> list[Block]:
        c, d, p = self.c, self.c.design, self.a.progress
        none = self.t("p_none")
        rows = [
            (self.t("p_h1"), c.hypothesis),
            (self.t("p_h0"), c.null_hypothesis),
            (self.t("p_primary"), c.primary.name),
            (self.t("p_secondary"), ", ".join(m.name for m in c.secondary) or none),
            (self.t("p_guardrails"), ", ".join(m.name for m in c.guardrails) or none),
            (self.t("p_mde"), self.f.diff(c.primary, d.mde_abs, signed=False)),
            (
                self.t("p_errors"),
                f"{self.f.percent(d.alpha, digits=0)} / {self.f.percent(d.power, digits=0)}",
            ),
            (self.t("p_split", treatment=c.treatment), self.f.percent(d.treatment_share, digits=0)),
            (self.t("p_required"), self.f.number(p.required.total)),
            (self.t("p_observed"), self.f.number(self.a.n_users)),
            (self.t("p_info"), self.f.percent(p.fraction, digits=0)),
        ]
        if d.daily_users:
            days = duration_days(p.required.total, d.daily_users)
            rows.append((self.t("p_duration"), self.t("days", n=days)))
        blocks: list[Block] = [Heading(self.t("h_context"))]
        blocks += [Paragraph(x) for x in (c.narrative.background, c.narrative.data_notes) if x]
        return [*blocks, Table([self.t("t_item"), self.t("t_value")], rows)]

    def check_detail(self, check: Check) -> str:
        v, f = check.values, self.f
        if check.status == "skipped":
            return self.t("d_skipped")
        if check.name == "srm":
            return self.t(
                "d_srm",
                observed=f.percent(v["observed"], digits=2),
                expected=f.percent(v["expected"], digits=2),
                treatment=self.c.treatment,
                p=f.p(v["p"]),
            )
        if check.name == "dates":
            if "reason" in v:
                return self.t("d_dates_bad", count=f.number(v["count"]))
            return self.t("d_dates", start=v["start"], end=v["end"], days=v["days"], p=f.p(v["p"]))
        if check.name == "novelty":
            return self.t("d_novelty", slope=f.diff(self.c.primary, v["slope"]), p=f.p(v["p"]))
        if check.name == "aa":
            return self.t(
                "d_aa", rate=f.percent(v["rate"]), n_splits=v["n_splits"], alpha=f.percent(v["alpha"])
            )
        if v["count"] == 0:
            return self.t("d_clean")
        share = f.percent(v["share"], digits=2)
        if check.name == "both_groups":
            return self.t("d_both", count=f.number(v["count"]), share=share, removed=f.number(v["removed"]))
        return self.t("d_count", count=f.number(v["count"]), share=share)

    def checks(self) -> list[Block]:
        rows = [(self.t(f"c_{c.name}"), self.t(c.status), self.check_detail(c)) for c in self.a.checks]
        blocks: list[Block] = [
            Heading(self.t("h_checks")),
            Table([self.t("t_check"), self.t("t_status"), self.t("t_detail")], rows),
        ]
        srm = next(c for c in self.a.checks if c.name == "srm")
        if srm.status in ("fail", "warn"):
            text = self.t(
                f"srm_{srm.status}",
                p=self.f.p(srm.values["p"]),
                threshold=self.f.number(srm.values["threshold"], digits=3),
            )
            blocks.append(Paragraph(text, "strong" if srm.status == "fail" else "normal"))
        return blocks

    def comparison_rows(self) -> list[tuple[str, str, str]]:
        r, f = self.a.primary, self.f
        e, b, m = r.used, r.bayes, r.metric
        alpha = f.percent(self.c.design.alpha, digits=0)
        rope = f.diff(m, b.rope, signed=False)
        label, _, distribution = b.prior.partition(": ")
        prior = f"{self.t('t_prior').lower()} {distribution} ({self.t('prior_' + label).lower()})"
        return [
            (self.t("b_method"), e.method, f"{b.model}, {prior}"),
            (self.t("b_effect"), f.diff(m, e.diff), f.diff(m, b.diff)),
            (
                self.t("b_interval", level=self.level),
                self._range(r, e.ci_low, e.ci_high),
                self._range(r, b.ci_low, b.ci_high),
            ),
            (
                self.t("b_relative"),
                f"{f.percent(e.rel, True)} ({self._rel_range(e.rel_low, e.rel_high)})",
                f"{f.percent(b.rel, True)} ({self._rel_range(b.rel_low, b.rel_high)})",
            ),
            (
                self.t("b_evidence"),
                f.p(e.p_value),
                self.t("b_prob", prob=self._equals(f.probability(b.prob_better))),
            ),
            (
                self.t("b_risk", treatment=self.c.treatment),
                self.t("b_na"),
                self.t("b_loss", loss=f.diff(m, b.loss_treatment, signed=False)),
            ),
            (
                self.t("b_rule"),
                self.t("b_sig" if e.significant else "b_not_sig", alpha=alpha),
                self.t(f"rope_{b.rope_decision}", rope=rope),
            ),
        ]

    def agreement(self) -> str:
        e, b, half = self.a.primary.used, self.a.primary.bayes, self.c.design.alpha / 2
        bayes_clear = b.prob_better > 1 - half or b.prob_better < half
        if e.significant != bayes_clear:
            return self.t("disagree")
        return self.t("agree_sig" if bayes_clear else "agree_null")

    def primary(self) -> list[Block]:
        header = [self.a.primary.metric.name, self.t("t_freq"), self.t("t_bayes")]
        return [
            Heading(self.t("h_primary")),
            Table(header, self.comparison_rows()),
            Paragraph(f"{self.agreement()} {self.t('reading')}"),
            Image("posterior", charts.posterior_chart(self.a, self.lang), self.t("ch_post")),
        ]

    def over_time(self) -> list[Block]:
        p, m = self.a.progress, self.a.primary.metric
        values = {
            "fraction": self.f.percent(p.fraction, digits=0),
            "crit": self.f.number(p.critical_z, digits=2),
            "looks": self.c.design.planned_looks,
            "low": self.f.diff(m, p.ci_low),
            "high": self.f.diff(m, p.ci_high),
        }
        notes = []
        if p.early:
            notes.append(self.t("early", **values))
        else:
            if self.c.design.planned_looks > 1:
                notes.append(self.t("looks", **values))
            if p.fraction > 1.05:
                notes.append(self.t("over", **values))
        figure = charts.cumulative_chart(self.a, self.lang)
        if figure is not None:
            notes.append(self.t("cumulative_note"))
        if not notes:
            return []
        blocks: list[Block] = [Heading(self.t("h_sequential")), Paragraph(" ".join(notes))]
        if figure is not None:
            blocks.append(Image("cumulative", figure, self.t("ch_cum", metric=m.name)))
        return blocks

    def cuped(self) -> list[Block]:
        r = self.a.primary
        if r.cuped is None:
            return []
        blocks: list[Block] = [Heading(self.t("h_cuped"))]
        if r.used is r.raw:
            blocks.append(Paragraph(self.t("cuped_off")))
        else:
            text = self.t(
                "cuped",
                covariate=self.c.columns.covariate,
                metric=r.metric.name,
                rho=self.f.number(r.cuped.correlation, digits=2),
                reduction=self.f.percent(r.cuped.variance_reduction),
                narrower=self.f.percent(1 - r.cuped.ci_width_ratio),
                extra=self.f.percent(1 / r.cuped.ci_width_ratio**2 - 1, digits=0),
                raw=self.f.diff(r.metric, r.raw.diff),
                low=self.f.diff(r.metric, r.raw.ci_low),
                high=self.f.diff(r.metric, r.raw.ci_high),
            )
            blocks.append(Paragraph(text))
        if r.cuped.covariate_p < 0.001:
            blocks.append(Paragraph(self.t("cuped_imbalance", p=self.f.p(r.cuped.covariate_p)), "strong"))
        return blocks

    def sensitivity(self) -> list[Block]:
        r, f = self.a.primary, self.f
        rows = []
        for b in self.a.sensitivity:
            label, _, distribution = b.prior.partition(": ")
            rows.append(
                (
                    f"{self.t('prior_' + label)}: {distribution}",
                    f"{f.diff(r.metric, b.diff)} ({self._range(r, b.ci_low, b.ci_high)})",
                    f.probability(b.prob_better),
                    f.diff(r.metric, b.loss_treatment, signed=False),
                )
            )
        half = self.c.design.alpha / 2
        states = {
            1 if b.prob_better > 1 - half else -1 if b.prob_better < half else 0 for b in self.a.sensitivity
        }
        return [
            Heading(self.t("h_sensitivity")),
            Table([self.t("t_prior"), self.t("t_effect"), self.t("t_prob"), self.t("t_loss")], rows),
            Paragraph(self.t("sens_stable" if len(states) == 1 else "sens_unstable")),
        ]

    def other_metrics(self) -> list[Block]:
        others = [*self.a.secondary, *self.a.guardrails]
        if not others:
            return []
        f, rows = self.f, []
        for r in others:
            e = r.used
            corrected = r.role == "secondary"
            rows.append(
                (
                    r.metric.name,
                    self.t(r.role),
                    f"{f.level(r.metric, e.control)} → {f.level(r.metric, e.treatment)}",
                    f"{f.percent(e.rel, True)} ({self._rel_range(e.rel_low, e.rel_high)})",
                    f.p(e.p_value).removeprefix("p = ").removeprefix("p "),
                    f.p(r.p_holm).removeprefix("p = ").removeprefix("p ") if corrected else "–",
                    f.p(r.p_bh).removeprefix("p = ").removeprefix("p ") if corrected else "–",
                    f.probability(r.bayes.prob_better),
                )
            )
        header = [
            self.t(k)
            for k in ("t_metric", "t_role", "t_effect", "t_relative", "t_p", "t_holm", "t_bh", "t_prob")
        ]
        return [
            Heading(self.t("h_metrics")),
            Table(header, rows),
            Paragraph(self.t("correction_note")),
            Image("metrics", charts.ci_chart(self.a, self.lang), self.t("ch_ci")),
        ]

    def robustness(self) -> list[Block]:
        skewed = [r for r in self.a.results if r.bootstrap]
        if not skewed:
            return []
        rows, notes = [], []
        for r in skewed:
            raw = r.raw
            rows.append(
                (r.metric.name, self.t("m_mean_t"), self.f.diff(r.metric, raw.diff),
                 self._range(r, raw.ci_low, raw.ci_high))
            )  # fmt: skip
            for b in r.bootstrap:
                name = self.t(f"m_{b.statistic}_{b.method}")
                rows.append(
                    (
                        r.metric.name,
                        name,
                        self.f.diff(r.metric, b.estimate),
                        self._range(r, b.ci_low, b.ci_high),
                    )
                )
            if r.revenue_model is not None:
                model = r.revenue_model
                rows.append(
                    (r.metric.name, self.t("m_model"), self.f.diff(r.metric, model.diff),
                     self._range(r, model.ci_low, model.ci_high))
                )  # fmt: skip
            assert r.rank is not None
            notes.append(
                self.t(
                    "robust_rank",
                    metric=r.metric.name,
                    treatment=self.c.treatment,
                    control=self.c.control,
                    prob=self.f.percent(r.rank.prob_superiority, digits=2),
                    p=self.f.p(r.rank.p_value),
                )
            )
            if raw.significant != (r.rank.p_value < self.c.design.alpha):
                notes.append(self.t("robust_disagree", metric=r.metric.name))
            if r.predictive:
                failed = [self.t(f"ppc_{c.statistic}") for c in r.predictive if not c.ok]
                key = "ppc_bad" if failed else "ppc_ok"
                notes.append(self.t(key, metric=r.metric.name, failed=", ".join(failed)))
        header = [
            self.t("t_metric"), self.t("b_method"), self.t("t_effect"), self.t("b_interval", level=self.level)
        ]  # fmt: skip
        return [Heading(self.t("h_robust")), Table(header, rows), Bullets(notes)]

    def segments(self) -> list[Block]:
        if not self.a.segments:
            return []
        r, f = self.a.primary, self.f
        blocks: list[Block] = [Heading(self.t("h_segments")), Paragraph(self.t("exploratory"), "strong")]
        rows, notes = [], []
        for s in self.a.segments:
            for row in s.table.to_dict("records"):
                rows.append(
                    (
                        f"{s.column}: {row['segment']}",
                        f.number(row["n"]),
                        f"{f.diff(r.metric, row['diff'])} ({self._range(r, row['ci_low'], row['ci_high'])})",
                        f.p(row["p_holm"]).removeprefix("p = ").removeprefix("p "),
                        f.p(row["p_bh"]).removeprefix("p = ").removeprefix("p "),
                        f"{f.diff(r.metric, row['shrunk'])} "
                        f"({self._range(r, row['shrunk_low'], row['shrunk_high'])})",
                    )
                )
            if s.simpson:
                notes.append(
                    self.t(
                        "seg_simpson",
                        column=s.column,
                        pooled=f.diff(r.metric, s.pooled.diff),
                        stratified=f.diff(r.metric, s.stratified),
                    )
                )
            if s.opposite:
                notes.append(self.t("seg_opposite", column=s.column, names=", ".join(s.opposite)))
            key = "seg_heterogeneous" if s.heterogeneity_p < 0.05 else "seg_homogeneous"
            notes.append(self.t(key, column=s.column, p=f.p(s.heterogeneity_p)))
            if s.skipped:
                notes.append(self.t("seg_skipped", names=", ".join(s.skipped)))
        header = [self.t(k) for k in ("t_segment", "t_users", "t_effect", "t_holm", "t_bh", "t_shrunk")]
        blocks += [Table(header, rows), Bullets(notes)]
        figure = charts.forest_chart(self.a, self.lang)
        if figure is not None:
            blocks.append(Image("segments", figure, self.t("ch_forest")))
        return blocks

    def _impact_sentence(self) -> str:
        i, f = self.d.impact, self.f
        scope = self.t("scope_month" if i.monthly else "scope_100k", users=f.number(i.users))
        units = self.t("impact_units", units=f.number(i.units, True, 0), metric=self.a.primary.metric.name)
        return self.t(
            "s_impact",
            scope=scope,
            units=units,
            low=f.number(i.units_low, True, 0),
            high=f.number(i.units_high, True, 0),
        )

    def impact(self) -> list[Block]:
        i, f, text = self.d.impact, self.f, self._impact_sentence()
        if i.value is not None and i.value_low is not None and i.value_high is not None:
            price = self.c.impact.value_per_unit
            assert price is not None
            text += " " + self.t(
                "impact_value",
                price=f.number(price),
                currency=self.c.impact.currency,
                value=f.number(i.value, True, 0),
                low=f.number(i.value_low, True, 0),
                high=f.number(i.value_high, True, 0),
            )
        note = self.t("impact_note", treatment=self.c.treatment)
        return [Heading(self.t("h_impact")), Paragraph(f"{text} {note}")]

    def takeaways(self) -> list[Block]:
        items = self.c.narrative.takeaways
        return [Heading(self.t("h_takeaways")), Bullets(items)] if items else []

    def limits(self) -> list[Block]:
        items = self.c.narrative.limitations
        return [Heading(self.t("h_limits")), Bullets(items)] if items else []


# --- Renderers -------------------------------------------------------------------------------------


def to_markdown(blocks: Sequence[Block], image_dir: str | None = None) -> str:
    """Images are linked from ``image_dir``; without it they are left out."""
    out: list[str] = []

    def cell(text: str) -> str:
        return text.replace("|", "\\|")

    for b in blocks:
        if isinstance(b, Heading):
            out.append(f"{'#' * b.level} {b.text}")
        elif isinstance(b, Paragraph):
            out.append({"strong": f"**{b.text}**", "note": f"*{b.text}*"}.get(b.style, b.text))
        elif isinstance(b, Bullets):
            out.append("\n".join(f"- {x}" for x in b.items))
        elif isinstance(b, Table):
            lines = ["| " + " | ".join(cell(x) for x in b.header) + " |", "|" + "---|" * len(b.header)]
            lines += ["| " + " | ".join(cell(x) for x in row) + " |" for row in b.rows]
            out.append("\n".join(lines))
        elif image_dir is not None:
            out.append(f"![{b.alt}]({image_dir}/{b.name}.png)")
    return "\n\n".join(out) + "\n"


def to_docx(blocks: Sequence[Block]) -> bytes:
    document = Document()
    document.styles["Normal"].font.name = "Calibri"  # type: ignore[attr-defined]
    document.styles["Normal"].font.size = Pt(10.5)  # type: ignore[attr-defined]
    for b in blocks:
        if isinstance(b, Heading):
            document.add_heading(b.text, level=b.level - 1)
        elif isinstance(b, Paragraph):
            run = document.add_paragraph().add_run(b.text)
            run.bold, run.italic = b.style == "strong", b.style == "note"
            if b.style == "note":
                run.font.color.rgb = RGBColor(0x66, 0x66, 0x66)
        elif isinstance(b, Bullets):
            for item in b.items:
                document.add_paragraph(item, style="List Bullet")
        elif isinstance(b, Table):
            table = document.add_table(rows=1, cols=len(b.header), style="Light Grid Accent 1")
            for row in [b.header, *b.rows]:
                cells = table.rows[0].cells if row is b.header else table.add_row().cells
                for target, text in zip(cells, row, strict=True):
                    target.text = ""
                    target.paragraphs[0].add_run(text).font.size = Pt(8.5)
            document.add_paragraph()
        else:
            document.add_picture(io.BytesIO(_png(b.figure)), width=DocxInches(6))
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def to_pdf(blocks: Sequence[Block]) -> bytes:
    pdf = FPDF(format="A4")
    fonts = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
    pdf.add_font("DejaVu", "", str(fonts / "DejaVuSans.ttf"))
    pdf.add_font("DejaVu", "B", str(fonts / "DejaVuSans-Bold.ttf"))
    pdf.add_font("DejaVu", "I", str(fonts / "DejaVuSans-Oblique.ttf"))
    pdf.set_margins(18, 16, 18)
    pdf.set_auto_page_break(True, 16)
    pdf.add_page()

    def write(
        text: str, size: float, style: str = "", gap: float = 2, color: int = 25, indent: float = 0
    ) -> None:
        pdf.set_font("DejaVu", style, size)
        pdf.set_text_color(color)
        if indent:
            pdf.set_x(pdf.l_margin + indent)
        pdf.multi_cell(0, size * 0.52, text, align="L", new_x=XPos.LMARGIN, new_y=YPos.NEXT)
        pdf.ln(gap)

    for b in blocks:
        if isinstance(b, Heading):
            # Keep a heading with the content that follows it.
            if pdf.will_page_break(30):
                pdf.add_page()
            pdf.ln(0 if b.level == 1 else 2)
            write(b.text, {1: 17, 2: 13}.get(b.level, 10.5), "B")
        elif isinstance(b, Paragraph):
            style = {"strong": "B", "note": "I"}.get(b.style, "")
            write(b.text, 9.5, style, color=100 if b.style == "note" else 25)
        elif isinstance(b, Bullets):
            for item in b.items:
                write(f"•  {item}", 9.5, gap=0.8, indent=3)
            pdf.ln(1.5)
        elif isinstance(b, Table):
            pdf.set_font("DejaVu", "", 7.5)
            pdf.set_text_color(25)
            pdf.set_draw_color(215)
            longest = [
                max([len(row[i]) for row in b.rows] + [len(b.header[i])]) for i in range(len(b.header))
            ]
            widths = tuple(min(max(n, 13), 55) for n in longest)
            head = FontFace(emphasis="BOLD", fill_color=(238, 243, 250))
            with pdf.table(
                col_widths=widths, text_align="LEFT", line_height=4.4, headings_style=head, padding=1
            ) as table:
                for row in [b.header, *b.rows]:
                    line = table.row()
                    for text in row:
                        line.cell(text)
            pdf.ln(3)
        else:
            width, height = b.figure.get_size_inches()
            scaled = pdf.epw * height / width
            if pdf.will_page_break(scaled):
                pdf.add_page()
            pdf.image(io.BytesIO(_png(b.figure)), w=pdf.epw)
            pdf.ln(3)
    return bytes(pdf.output())


def write_report(
    analysis: Analysis,
    decision: Decision,
    out_dir: str | Path,
    lang: Lang = "en",
    formats: Sequence[str] = ("md", "pdf", "docx"),
) -> list[Path]:
    """Write <out_dir>/<name>.<ext>, with the Markdown charts in <out_dir>/images/<name>/."""
    out, name = Path(out_dir), analysis.config.name
    out.mkdir(parents=True, exist_ok=True)
    blocks = ReportBuilder(analysis, decision, lang).build()
    written = []
    for extension in formats:
        path = out / f"{name}.{extension}"
        if extension == "md":
            images = out / "images" / name
            images.mkdir(parents=True, exist_ok=True)
            for b in blocks:
                if isinstance(b, Image):
                    (images / f"{b.name}.png").write_bytes(_png(b.figure))
            path.write_text(to_markdown(blocks, f"images/{name}"), encoding="utf-8", newline="\n")
        elif extension == "pdf":
            path.write_bytes(to_pdf(blocks))
        elif extension == "docx":
            path.write_bytes(to_docx(blocks))
        else:
            raise ValueError(f"unknown report format: {extension}")
        written.append(path)
    return written
