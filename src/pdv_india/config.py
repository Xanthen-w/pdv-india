"""Paths and fixed dates used everywhere."""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"

MAIN_SAMPLE_END = pd.Timestamp("2026-07-31")
VIX_START = pd.Timestamp("2009-03-02")
SEED = 20261220
