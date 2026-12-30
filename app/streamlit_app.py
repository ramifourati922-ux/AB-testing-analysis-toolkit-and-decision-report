"""Entry point: streamlit run app/streamlit_app.py --server.address 127.0.0.1"""

from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.strings import ui  # noqa: E402

VIEWS = Path(__file__).parent / "views"

st.set_page_config(page_title="abkit", page_icon=":material/science:", layout="wide")
with st.sidebar:
    st.segmented_control(
        "Language / Langue", ["en", "fr"], format_func=str.upper, key="lang", default="en", required=True
    )
    if "experiment" in st.session_state:
        st.caption(ui("current", title=st.session_state["experiment"][0].title))


def page(name: str, icon: str, default: bool = False) -> object:
    return st.Page(
        VIEWS / f"{name}.py",
        title=ui(f"nav_{name}"),
        icon=f":material/{icon}:",
        url_path=name,
        default=default,
    )


st.navigation(
    {
        ui("sec_analysis"): [
            page("setup", "upload_file", default=True),
            page("checks", "fact_check"),
            page("results", "bar_chart"),
            page("report", "description"),
        ],
        ui("sec_tools"): [page("power", "calculate"), page("peeking", "visibility")],
    }
).run()
