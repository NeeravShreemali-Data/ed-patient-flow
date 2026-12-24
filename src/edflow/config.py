"""Paths, reporting period and the Ontario benchmarks the simulation is calibrated to."""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = ROOT / "data" / "raw"
SEED_DIR = ROOT / "data" / "seeds"
OUT_DIR = ROOT / "outputs"
SQL_DIR = ROOT / "sql"
DB_PATH = ROOT / "data" / "ed.db"

PERIOD_START = pd.Timestamp("2025-10-01")
PERIOD_END = pd.Timestamp("2026-10-01")          # exclusive
SEED = 2026

# Ontario targets, in minutes.
TARGET_MIN = {"LOW_DISCHARGED": 240, "HIGH_DISCHARGED": 480, "ADMITTED": 480}

# Ontario Health, "Time Spent in Emergency Departments", January 2026 (hours; shares within target).
BENCHMARK = {
    "pia_mean_h": 1.7,
    "low_mean_h": 3.0, "low_within": 0.77,
    "high_mean_h": 4.5, "high_within": 0.89,
    "adm_mean_h": 20.3, "adm_within": 0.26,
}
