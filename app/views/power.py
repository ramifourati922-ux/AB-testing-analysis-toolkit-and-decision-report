from __future__ import annotations

import pandas as pd
import streamlit as st

from abkit import design
from abkit.i18n import Formatter
from app.strings import labels, lang, ui

st.title(ui("nav_power"))
f = Formatter(lang())
kind = st.radio(ui("pw_type"), ["rate", "mean"], format_func=labels("pw_", ["rate", "mean"]), horizontal=True)
left, right = st.columns(2)
baseline, sd, rho = 10.0, 1.0, 0.0
with left:
    if kind == "rate":
        baseline = st.number_input(ui("pw_baseline"), 0.01, 99.0, 10.0, 0.5)
        mde = st.number_input(ui("pw_mde_pp"), 0.01, 50.0, 1.0, 0.1) / 100
    else:
        sd = st.number_input(ui("pw_sd"), 0.0001, value=20.0)
        mde = st.number_input(ui("pw_mde"), 0.0001, value=1.0)
        rho = st.slider(ui("pw_rho"), 0.0, 0.95, 0.0, 0.05)
    daily = st.number_input(ui("pw_daily"), 1, value=2000, step=100)
with right:
    alpha = st.slider(ui("pw_alpha"), 1, 20, 5) / 100
    power = st.slider(ui("pw_power"), 50, 99, 80) / 100
    share = st.slider(ui("pw_share"), 5, 95, 50) / 100

try:
    if kind == "rate":
        size = design.sample_size_proportions(baseline / 100, mde, alpha, power, share)
    else:
        size = design.sample_size_means(sd, mde, alpha, power, share, rho)
except ValueError as error:
    st.error(ui("error", error=error))
    st.stop()

a, b, c, d = st.columns(4)
a.metric(ui("pw_total"), f.number(size.total))
b.metric(ui("pw_control"), f.number(size.control))
c.metric(ui("pw_treatment"), f.number(size.treatment))
d.metric(ui("pw_days"), ui("pw_days_v", n=f.number(design.duration_days(size.total, daily))))
st.caption(ui("pw_weeks"))

st.subheader(ui("pw_table"))
rows = []
for weeks in (1, 2, 3, 4, 6, 8):
    n = daily * 7 * weeks
    try:
        if kind == "rate":
            pp = "pp" if lang() == "en" else "pt"
            shown = f"{f.number(100 * design.mde_proportions(baseline / 100, n, alpha, power, share))} {pp}"
        else:
            shown = f.number(design.mde_means(sd * (1 - rho**2) ** 0.5, n, alpha, power, share))
    except ValueError:
        shown = "–"
    rows.append({ui("pw_week"): weeks, ui("pw_total"): f.number(n), ui("pw_det"): shown})
st.dataframe(pd.DataFrame(rows), hide_index=True)
