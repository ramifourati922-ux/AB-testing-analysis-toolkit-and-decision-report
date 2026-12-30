from __future__ import annotations

import streamlit as st

from abkit.decision import decide
from abkit.i18n import Formatter, tr
from abkit.report import ReportBuilder
from app.state import current_analysis, show_blocks
from app.strings import lang, ui

st.title(ui("nav_results"))
if "experiment" in st.session_state:
    config = st.session_state["experiment"][0]
    available = config.columns.covariate is not None and config.primary.type != "ratio"
    st.session_state["use_cuped"] = st.toggle(
        ui("cuped"),
        value=st.session_state["use_cuped"],
        disabled=not available,
        help=None if available else ui("cuped_na"),
    )
analysis = current_analysis()
decision = decide(analysis)
builder, f = ReportBuilder(analysis, decision, lang()), Formatter(lang())
if decision.failed_checks:
    st.error(ui("blocked"))

r = analysis.primary
kind = {"ship": st.success, "dont_ship": st.error}.get(decision.verdict, st.warning)
kind(f"**{tr(lang(), 'h_decision')}: {tr(lang(), decision.verdict)}.** {builder.reasons()[0]}")
a, b, c, d = st.columns(4)
a.metric(ui("m_effect"), f.diff(r.metric, r.used.diff), f.percent(r.used.rel, True), delta_color="off")
b.metric(ui("m_p"), f.p(r.used.p_value).removeprefix("p = ").removeprefix("p "))
c.metric(ui("m_prob"), f.probability(r.bayes.prob_better))
d.metric(ui("m_loss"), f.diff(r.metric, r.bayes.loss_treatment, signed=False))

st.subheader(ui("side"))
show_blocks(builder.primary()[1:])
for section in (
    builder.over_time,
    builder.cuped,
    builder.sensitivity,
    builder.other_metrics,
    builder.robustness,
    builder.segments,
):
    show_blocks(section())
