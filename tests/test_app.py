from pathlib import Path

import pandas as pd
import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest

from abkit.config import load_config
from abkit.simulate import simulate_checkout
from app.state import guess_columns
from app.strings import UI
from tests.test_report import fields

ROOT = Path(__file__).resolve().parents[1]
MAIN = str(ROOT / "app" / "streamlit_app.py")


def open_page(name, lang="en", experiment=False):
    app = AppTest.from_file(MAIN, default_timeout=60)
    app.session_state["lang"] = lang
    if experiment:
        app.session_state["experiment"] = (load_config("configs/checkout.yml"), simulate_checkout(8_000))
        app.session_state["analyses"] = {}
        app.session_state["use_cuped"] = True
    app.run()
    if name != "setup":
        app.switch_page(f"views/{name}.py").run()
    assert not app.exception, app.exception
    return app


def test_strings_have_both_languages():
    for key, (en, fr) in UI.items():
        assert fields(en) == fields(fr), key


def test_column_guesses():
    assert guess_columns(simulate_checkout(10)) == ("user_id", "date")
    assert guess_columns(pd.DataFrame({"paid": [1], "group": [0]})) == (None, None)


@pytest.mark.parametrize("lang", ["en", "fr"])
@pytest.mark.parametrize("name", ["power", "peeking"])
def test_tools(name, lang):
    app = open_page(name, lang)
    assert app.title[0].value == UI[f"nav_{name}"][lang == "fr"]


def test_demo_can_be_loaded():
    app = open_page("setup")
    app.button[0].click().run()
    assert not app.exception and app.success
    assert app.session_state["experiment"][0].name == "checkout"


def test_pages_ask_for_data_first():
    assert open_page("results").info


@pytest.mark.parametrize("name", ["checks", "report"])
def test_analysis_pages(name):
    assert open_page(name, "fr", experiment=True).dataframe


def test_cuped_toggle_changes_the_result():
    app = open_page("results", experiment=True)
    before = app.metric[0].value
    app.toggle[0].set_value(False).run()
    assert not app.exception
    assert app.metric[0].value != before
