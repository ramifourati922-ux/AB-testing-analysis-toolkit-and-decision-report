from __future__ import annotations

import pandas as pd
import streamlit as st

from abkit.charts import peeking_chart
from abkit.i18n import Formatter
from abkit.sequential import PeekingResult, simulate_peeking
from app.strings import lang, ui

N_SIMS = 5000


@st.cache_data(show_spinner=False)
def run(looks: int, users: int, rate: float, effect: float) -> PeekingResult:
    return simulate_peeking(looks, users, rate, effect, n_sims=N_SIMS, seed=1)


st.title(ui("nav_peeking"))
st.write(ui("pk_intro"))
a, b, c, d = st.columns(4)
looks = a.slider(ui("pk_looks"), 2, 40, 14)
users = b.slider(ui("pk_users"), 100, 5000, 1000, 100)
rate = c.slider(ui("pk_rate"), 1, 50, 10) / 100
effect = d.slider(ui("pk_effect"), 0.0, 5.0, 0.0, 0.1, help=ui("pk_effect_help")) / 100

f = Formatter(lang())
null = run(looks, users, rate, 0.0)
st.error(ui("pk_result", rate=f.percent(null.rejection_rate["naive"]), alpha=f.percent(null.alpha, digits=0)))
st.pyplot(peeking_chart(null, lang()), width="content")

alternative = run(looks, users, rate, effect) if effect else None
rows = []
for method in ("fixed", "naive", "obrien_fleming", "msprt"):
    row = {ui("pk_method"): ui(f"pk_{method}"), ui("pk_fpr"): f.percent(null.rejection_rate[method])}
    if alternative:
        row[ui("pk_power")] = f.percent(alternative.rejection_rate[method])
        row[ui("pk_sample")] = f.percent(alternative.average_sample[method], digits=0)
    rows.append(row)
st.dataframe(pd.DataFrame(rows), hide_index=True)
st.caption(ui("pk_note", n=f.number(N_SIMS)))
