"""Central paths, constants, and cost assumptions loaded from raw JSON/CSV."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_RAW_DIR = PROJECT_ROOT / "data" / "raw"
DATA_PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
SQL_DIR = PROJECT_ROOT / "sql"
REPORTS_DIR = PROJECT_ROOT / "reports"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
CHARTS_DIR = OUTPUTS_DIR / "charts"
CLEANED_OUT_DIR = OUTPUTS_DIR / "cleaned_data"

DUCKDB_PATH = DATA_PROCESSED_DIR / "zippto.duckdb"
ORDERS_CLEAN_PARQUET = DATA_PROCESSED_DIR / "orders_delivered_clean.parquet"
REFUNDS_CLEAN_PARQUET = DATA_PROCESSED_DIR / "refunds_clean.parquet"
CANCELLED_CLEAN_PARQUET = DATA_PROCESSED_DIR / "cancelled_clean.parquet"
STORE_NIGHTS_PARQUET = DATA_PROCESSED_DIR / "store_nights.parquet"
DQ_REPORT_CSV = DATA_PROCESSED_DIR / "data_quality_report.csv"
DQ_SUMMARY_JSON = DATA_PROCESSED_DIR / "data_quality_summary.json"

# Canonical dates (IST, naive timestamps representing Asia/Kolkata wall clock)
DATASET_START_IST = pd.Timestamp("2026-08-03 00:00:00")
LAUNCH_DATE_IST = pd.Timestamp("2026-09-28 00:00:00")
DATASET_END_DATE_IST = pd.Timestamp("2026-11-22 23:59:59")
NIGHT_START_HOUR = 0
NIGHT_END_HOUR = 4  # exclusive: 00:00 <= t < 04:00 IST

CITY_MAP: Dict[str, str] = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "bom": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "ggn": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
    "hyderbad": "Hyderabad",
}

CANONICAL_CITIES = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]


def load_cost_assumptions(raw_dir: Path | None = None) -> dict:
    """Load cost_sheet.json directly from data/raw using pathlib (CWD-independent)."""
    base = Path(raw_dir).resolve() if raw_dir is not None else DATA_RAW_DIR.resolve()
    cost_path = base / "cost_sheet.json"
    if not cost_path.is_file():
        raise FileNotFoundError(
            f"Missing required configuration file: '{cost_path.name}'. "
            f"Expected at: {cost_path}. "
            "Place cost_sheet.json inside data/raw/."
        )
    with cost_path.open("r", encoding="utf-8") as f:
        return json.load(f)


def ensure_directories() -> None:
    for p in [DATA_PROCESSED_DIR, REPORTS_DIR, CHARTS_DIR, CLEANED_OUT_DIR]:
        p.mkdir(parents=True, exist_ok=True)
