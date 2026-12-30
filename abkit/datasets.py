"""Download and prepare the public datasets.

Raw files stay in data/raw/ (git-ignored): two of the three have no stated licence, so they are used
locally and never redistributed. Only the CC0 marketing data and simulated data go in data/demo/.
"""

from __future__ import annotations

import hashlib
import io
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from abkit.simulate import simulate_checkout

RAW = Path("data/raw")
PROCESSED = Path("data/processed")
DEMO = Path("data/demo")


@dataclass(frozen=True)
class Source:
    slug: str
    kaggle: str
    filename: str
    sha256: str
    licence: str


SOURCES = {
    "landing_page": Source(
        "landing_page",
        "zhangluyuan/ab-testing",
        "ab_data.csv",
        "d56e2accec25e99ac21cb3d76c5df516dd19cc7a77c14c9014f94e1ea1301beb",
        "not stated",
    ),
    "cookie_cats": Source(
        "cookie_cats",
        "yufengsui/mobile-games-ab-testing",
        "cookie_cats.csv",
        "9f53027065840672e77303281289988371d4a6b67c7dcd3bd4e6306a2a263dc8",
        "not stated",
    ),
    "marketing": Source(
        "marketing",
        "faviovaz/marketing-ab-testing",
        "marketing_AB.csv",
        "de6ce8def1a6559e9e5ab364fce07cfe2e84f02dd407c3586eea55743c7e17f2",
        "CC0 1.0 (public domain)",
    ),
}


def download(name: str, raw_dir: Path = RAW) -> Path:
    """Download one dataset from Kaggle (no token needed) and verify its checksum."""
    source = SOURCES[name]
    target = raw_dir / name / source.filename
    if not target.exists():
        url = f"https://www.kaggle.com/api/v1/datasets/download/{source.kaggle}"
        request = urllib.request.Request(url, headers={"User-Agent": "abkit"})
        with urllib.request.urlopen(request, timeout=120) as response:
            archive = zipfile.ZipFile(io.BytesIO(response.read()))
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(archive.read(source.filename))
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    if digest != source.sha256:
        raise ValueError(f"{target}: checksum mismatch, the file differs from the one analysed here")
    return target


def prepare_landing_page(raw: pd.DataFrame) -> pd.DataFrame:
    """Keep every row, bad ones included: the sanity checks must find them."""
    out = raw.copy()
    ts = pd.to_datetime(out["timestamp"])
    out["timestamp"] = ts
    out["day_type"] = np.where(ts.dt.dayofweek >= 5, "weekend", "weekday")
    out["day_part"] = pd.cut(
        ts.dt.hour, [-1, 5, 11, 17, 23], labels=["night", "morning", "afternoon", "evening"]
    ).astype(str)
    return out


def prepare_cookie_cats(raw: pd.DataFrame) -> pd.DataFrame:
    out = raw.copy()
    for col in ("retention_1", "retention_7"):
        out[col] = out[col].astype(bool).astype(int)
    return out


def prepare_marketing(raw: pd.DataFrame) -> pd.DataFrame:
    out = raw.drop(columns=[c for c in raw.columns if c.startswith("Unnamed")])
    out.columns = [c.strip().replace(" ", "_") for c in out.columns]
    out["converted"] = out["converted"].astype(bool).astype(int)
    return out


PREPARE = {
    "landing_page": prepare_landing_page,
    "cookie_cats": prepare_cookie_cats,
    "marketing": prepare_marketing,
}


def prepare_all() -> list[Path]:
    PROCESSED.mkdir(parents=True, exist_ok=True)
    DEMO.mkdir(parents=True, exist_ok=True)
    written = []
    for name, function in PREPARE.items():
        frame = function(pd.read_csv(download(name)))
        folder = DEMO if name == "marketing" else PROCESSED
        path = folder / f"{name}.parquet"
        frame.to_parquet(path, index=False, compression="zstd")
        written.append(path)
    path = DEMO / "checkout.parquet"
    simulate_checkout().to_parquet(path, index=False, compression="zstd")
    written.append(path)
    return written


def read_table(path: str | Path) -> pd.DataFrame:
    path = Path(path)
    return pd.read_parquet(path) if path.suffix == ".parquet" else pd.read_csv(path)
