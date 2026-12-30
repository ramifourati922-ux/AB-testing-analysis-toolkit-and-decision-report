from __future__ import annotations

import streamlit as st

from abkit.decision import decide
from abkit.report import ReportBuilder, to_docx, to_markdown, to_pdf
from app.state import current_analysis, show_blocks
from app.strings import lang, ui

st.title(ui("nav_report"))
analysis = current_analysis()
blocks = ReportBuilder(analysis, decide(analysis), lang()).build()
name = f"{analysis.config.name}_{lang()}"
docx_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
files = [
    ("PDF", to_pdf(blocks), "pdf", "application/pdf"),
    ("Word", to_docx(blocks), "docx", docx_type),
    ("Markdown", to_markdown(blocks), "md", "text/markdown"),
]
for column, (label, content, extension, mime) in zip(st.columns(3), files, strict=True):
    column.download_button(
        f"{ui('download')} {label}", content, f"{name}.{extension}", mime, width="stretch", on_click="ignore"
    )
st.caption(ui("note_lang"))
with st.container(border=True):
    show_blocks(blocks)
