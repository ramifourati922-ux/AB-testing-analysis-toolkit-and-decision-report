"""Session state: the loaded experiment and its cached analyses."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from abkit.analysis import Analysis, analyse
from abkit.config import ExperimentConfig, load_config
from abkit.datasets import read_table
from abkit.report import Bullets, Heading, Image, Paragraph, Table
from app.strings import ui

ROOT = Path(__file__).resolve().parents[1]


def demos() -> dict[str, ExperimentConfig]:
    """Demo experiments whose data is present. Only redistributable data ships with the repository."""
    found = {}
    for name in ("checkout", "marketing", "landing_page", "cookie_cats"):
        config = load_config(ROOT / "configs" / f"{name}.yml")
        if config.data and (ROOT / config.data).exists():
            found[name] = config
    return found


@st.cache_data(show_spinner=False)
def demo_data(path: str) -> pd.DataFrame:
    return read_table(ROOT / path)


def guess_columns(data: pd.DataFrame) -> tuple[str | None, str | None]:
    """Likely user ID and date columns, used as defaults in the upload form."""
    names = {c: c.lower().replace(" ", "_") for c in data.columns}
    user = next(
        (c for c, n in names.items() if n == "id" or n.endswith("_id") or n in ("userid", "user", "uid")),
        None,
    )
    date = next((c for c, n in names.items() if "date" in n or "timestamp" in n), None)
    return user, date


def set_experiment(config: ExperimentConfig, data: pd.DataFrame) -> None:
    st.session_state["experiment"] = (config, data)
    st.session_state["analyses"] = {}
    st.session_state["use_cuped"] = config.columns.covariate is not None and config.primary.type != "ratio"


def current_analysis() -> Analysis:
    """The analysis of the loaded experiment, or a message and a stopped page."""
    if "experiment" not in st.session_state:
        st.info(ui("none"))
        st.stop()
    config, data = st.session_state["experiment"]
    use_cuped = st.session_state["use_cuped"]
    cache = st.session_state["analyses"]
    if use_cuped not in cache:
        with st.spinner(ui("running")):
            try:
                cache[use_cuped] = analyse(data, config, use_cuped, n_boot=2000)
            except ValueError as error:
                st.error(ui("error", error=error))
                st.stop()
    return cache[use_cuped]


def show_blocks(blocks: list) -> None:
    """Render report blocks with Streamlit widgets."""
    for b in blocks:
        if isinstance(b, Heading):
            st.markdown(f"{'#' * min(b.level + 1, 5)} {b.text}")
        elif isinstance(b, Paragraph):
            st.markdown({"strong": f"**{b.text}**", "note": f"*{b.text}*"}.get(b.style, b.text))
        elif isinstance(b, Bullets):
            st.markdown("\n".join(f"- {x}" for x in b.items))
        elif isinstance(b, Table):
            header = [h or " " for h in b.header]
            st.dataframe(pd.DataFrame(b.rows, columns=header), hide_index=True, width="stretch")
        elif isinstance(b, Image):
            st.pyplot(b.figure, width="content")
