import io
import re
import string

import numpy as np
import pytest
from docx import Document

from abkit.analysis import analyse
from abkit.cli import main
from abkit.config import Metric, load_config, save_config
from abkit.decision import decide
from abkit.i18n import TEXT, Formatter
from abkit.preregistration import preregistration
from abkit.report import ReportBuilder, to_docx, to_markdown, to_pdf
from abkit.simulate import simulate_checkout

CONFIGS = ["landing_page", "cookie_cats", "marketing", "checkout"]


@pytest.fixture(scope="module")
def checkout():
    config = load_config("configs/checkout.yml")
    analysis = analyse(simulate_checkout(20_000), config, n_boot=200)
    return analysis, decide(analysis)


def fields(text):
    return {name for _, name, _, _ in string.Formatter().parse(text) if name}


def test_translations_use_the_same_fields():
    for key, (en, fr) in TEXT.items():
        assert fields(en) == fields(fr), key


@pytest.mark.parametrize("lang", ["en", "fr"])
def test_markdown_is_complete(checkout, lang):
    text = to_markdown(ReportBuilder(*checkout, lang).build(), "images")
    assert not re.search(r"\{\w+\}|\bnan\b|None", text)
    assert text.count("![") == 4
    effect = checkout[0].primary.used
    assert Formatter(lang).diff(checkout[0].primary.metric, effect.diff) in text


def test_docx_and_pdf(checkout):
    blocks = ReportBuilder(*checkout, "fr").build()
    document = Document(io.BytesIO(to_docx(blocks)))
    assert document.paragraphs[0].text == checkout[0].config.title
    assert len(document.inline_shapes) == 4
    pdf = to_pdf(blocks)
    assert pdf.startswith(b"%PDF") and len(pdf) > 50_000


def test_formatter():
    rate, money = Metric(name="r", type="binary", column="r"), Metric(name="m", type="revenue", column="m")
    en, fr = Formatter("en"), Formatter("fr")
    assert en.diff(rate, 0.0123) == "+1.23 pp"
    assert en.diff(rate, -0.0123) == "\u22121.23 pp"
    assert fr.diff(rate, 0.0123) == "+1,23\u00a0pt"
    assert en.number(1234567) == "1,234,567" and fr.number(1234567) == "1\u00a0234\u00a0567"
    assert en.percent(-0.00001) == "0.0%"
    assert en.p(0.00001) == "p < 0.001" and en.probability(0.99999) == "> 99.9%"
    assert en.diff(rate, 1e-9, signed=False) == "< 0.001 pp"
    assert en.number(float("nan")) == "n/a" and en.level(money, 3.14159) == "3.14"


@pytest.mark.parametrize("name", CONFIGS)
def test_configs_round_trip_and_fill_the_template(name, tmp_path):
    config = load_config(f"configs/{name}.yml")
    save_config(config, tmp_path / "c.yml")
    assert load_config(tmp_path / "c.yml") == config
    text = preregistration(config)
    assert config.hypothesis in text
    # Same sections as the blank template.
    with open("docs/experiment_template.md", encoding="utf-8") as fh:
        blank = [line for line in fh.read().splitlines() if line.startswith("## ")]
    assert [line for line in text.splitlines() if line.startswith("## ")] == blank


def test_cli(tmp_path, capsys):
    data = tmp_path / "d.csv"
    simulate_checkout(6_000).to_csv(data, index=False)
    out = tmp_path / "out"
    args = ["analyze", "configs/checkout.yml", "--data", str(data), "--out", str(out), "--formats", "md"]
    assert main(args) == 0
    assert (out / "checkout.md").exists() and (out / "images" / "checkout" / "posterior.png").exists()
    assert main(["power", "--baseline", "0.1", "--mde", "0.02", "--daily", "1000"]) == 0
    assert "control: 3,841" in capsys.readouterr().out
    assert main(["analyze", "configs/missing.yml"]) == 1
    assert np.char.startswith(capsys.readouterr().err, "error:")
