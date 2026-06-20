from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"


def load_countries(path: Path | None = None) -> pd.DataFrame:
    source = path or DATA_DIR / "countries.csv"
    countries = pd.read_csv(source)
    dimensions = ["pdi", "idv", "mas", "uai", "lto", "ivr"]
    countries[dimensions + ["price_level"]] = countries[
        dimensions + ["price_level"]
    ].apply(pd.to_numeric, errors="coerce")
    return countries


def load_geojson(path: Path | None = None) -> dict[str, Any]:
    source = path or DATA_DIR / "countries.geojson"
    with source.open(encoding="utf-8") as handle:
        return json.load(handle)


def load_provenance(path: Path | None = None) -> dict[str, Any]:
    source = path or DATA_DIR / "provenance.json"
    with source.open(encoding="utf-8") as handle:
        return json.load(handle)

