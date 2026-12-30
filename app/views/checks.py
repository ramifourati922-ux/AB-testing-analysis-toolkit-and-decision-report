from __future__ import annotations

import pandas as pd
import streamlit as st

from abkit.decision import decide
from abkit.i18n import Formatter
from abkit.report import ReportBuilder
from abkit.sanity import daily_effects
from app.state import current_analysis, show_blocks
from app.strings import labels, lang, ui

st.title(ui("nav_checks"))
analysis = current_analysis()
failed = sum(c.status == "fail" for c in analysis.checks)
warned = sum(c.status == "warn" for c in analysis.checks)
if failed:
    st.error(ui("n_problems", n=failed, w=warned))
elif warned:
    st.warning(ui("n_problems", n=failed, w=warned))
else:
    st.success(ui("all_good"))
show_blocks(ReportBuilder(analysis, decide(analysis), lang()).checks()[1:])

if analysis.config.columns.date:
    st.subheader(ui("daily"))
    freq = st.segmented_control(
        ui("period"), ["D", "W"], default="W", format_func=labels("freq_", ["D", "W"]), required=True
    )
    f, metric = Formatter(lang()), analysis.config.primary
    rows = [
        {
            ui("period"): str(r.period.date()),
            ui("m_effect"): f.diff(metric, r.diff),
            "95%": f"{f.diff(metric, r.diff - 1.96 * r.se)} … {f.diff(metric, r.diff + 1.96 * r.se)}",
            "n": f.number(r.n),
        }
        for r in daily_effects(analysis.frame, analysis.config, freq or "W").itertuples()
    ]
    st.dataframe(pd.DataFrame(rows), hide_index=True)
