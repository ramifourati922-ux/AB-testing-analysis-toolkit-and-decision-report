from __future__ import annotations

import pandas as pd
import streamlit as st
from pydantic import ValidationError

from abkit.config import ExperimentConfig
from app.state import demo_data, demos, guess_columns, set_experiment
from app.strings import labels, ui


def show_demo() -> None:
    options = demos()
    name = st.selectbox(ui("demo_pick"), list(options), format_func=lambda n: options[n].title)
    config = options[name]
    st.write(config.narrative.background)
    st.caption(config.hypothesis)
    data = demo_data(config.data or "")
    st.dataframe(data.head(5), hide_index=True)
    if st.button(ui("load"), type="primary"):
        set_experiment(config, data)
        st.success(ui("loaded"))


def optional(label: str, columns: list[str], key: str, default: str | None = None) -> str | None:
    none = ui("no_column")
    index = columns.index(default) + 1 if default in columns else 0
    choice = st.selectbox(label, [none, *columns], index=index, key=key)
    return None if choice == none else choice


def show_upload() -> None:
    file = st.file_uploader(ui("upload"), type="csv", help=ui("upload_help"))
    st.caption(ui("upload_help"))
    if file is None:
        return
    try:
        data = pd.read_csv(file, sep=None, engine="python") if file.size < 5_000_000 else pd.read_csv(file)
    except (ValueError, UnicodeDecodeError) as error:
        st.error(ui("bad_csv", error=error))
        return
    data.columns = data.columns.astype(str)
    st.markdown(f"**{ui('preview')}**")
    st.dataframe(data.head(5), hide_index=True)
    columns = list(data.columns)
    numeric = [
        c for c in columns if pd.api.types.is_numeric_dtype(data[c]) or pd.api.types.is_bool_dtype(data[c])
    ]
    few = [c for c in columns if 2 <= data[c].nunique() <= 20]
    if not few or not numeric:
        st.error(ui("one_group"))
        return

    user_guess, date_guess = guess_columns(data)
    st.subheader(ui("columns"))
    left, right = st.columns(2)
    with left:
        group = st.selectbox(ui("group"), few)
        values = sorted(data[group].dropna().astype(str).unique())
        control = st.selectbox(ui("control"), values)
        treatment = st.selectbox(ui("treatment"), [x for x in values if x != control])
        others = [c for c in numeric if c not in (group, user_guess)]
        metric = st.selectbox(ui("metric"), others, index=None)
        kinds = ["binary", "continuous", "revenue", "ratio"]
        is_binary = metric is not None and data[metric].dropna().isin([0, 1]).all()
        kind = st.selectbox(ui("mtype"), kinds, index=0 if is_binary else 1, format_func=labels("ty_", kinds))
        denominator = (
            st.selectbox(ui("denominator"), [c for c in others if c != metric]) if kind == "ratio" else None
        )
        lower = st.checkbox(ui("lower_better"))
    with right:
        user = optional(ui("user"), columns, "col_user", user_guess)
        date = optional(ui("date"), columns, "col_date", date_guess)
        covariate = optional(ui("covariate"), [c for c in others if c != metric], "col_cov")
        segments = st.multiselect(
            ui("segments"), [c for c in few if c not in (group, metric)], help=ui("segments_help")
        )
        guardrails = st.multiselect(
            ui("guardrails"), [c for c in others if c != metric], help=ui("guardrails_help")
        )
    if metric is None:
        st.info(ui("pick_metric"))
        return

    st.subheader(ui("plan"))
    st.caption(ui("plan_help"))
    reference = data.loc[data[group].astype(str) == control, metric].astype(float)
    level = float(reference.mean())
    if denominator:
        level /= float(data.loc[data[group].astype(str) == control, denominator].astype(float).mean()) or 1.0
    a, b, c, d = st.columns(4)
    baseline = a.number_input(ui("baseline"), value=level, format="%.4f")
    mde = b.number_input(ui("mde"), value=max(abs(level) * 0.05, 1e-4), min_value=1e-6, format="%.4f")
    share = c.number_input(ui("share"), value=0.5, min_value=0.01, max_value=0.99, step=0.05)
    sd = None
    if kind != "binary":
        sd = d.number_input(ui("sd"), value=max(float(reference.std()), 1e-6), min_value=1e-6, format="%.4f")

    if st.button(ui("analyse"), type="primary"):
        raw = {
            "name": "upload",
            "title": f"{metric}: {treatment} vs {control}",
            "hypothesis": f"'{treatment}' {'decreases' if lower else 'increases'} {metric}.",
            "control": control,
            "treatment": treatment,
            "columns": {
                "group": group, "user_id": user, "date": date, "covariate": covariate, "segments": segments,
            },
            "primary": {
                "name": metric, "type": kind, "column": metric, "denominator": denominator,
                "direction": "decrease" if lower else "increase",
            },
            "guardrails": [
                {
                    "name": g,
                    "type": "binary" if data[g].dropna().isin([0, 1]).all() else "continuous",
                    "column": g,
                    "direction": "decrease",
                }
                for g in guardrails
            ],
            "design": {"baseline": baseline, "mde_abs": mde, "treatment_share": share, "sd": sd},
        }  # fmt: skip
        try:
            config = ExperimentConfig.model_validate(raw)
        except ValidationError as error:
            st.error(ui("error", error="; ".join(e["msg"] for e in error.errors())))
            return
        set_experiment(config, data)
        st.success(ui("loaded"))


st.title(ui("nav_setup"))
source = st.radio(
    ui("source"), ["demo", "upload"], format_func=labels("src_", ["demo", "upload"]), horizontal=True
)
if source == "demo":
    show_demo()
else:
    show_upload()
