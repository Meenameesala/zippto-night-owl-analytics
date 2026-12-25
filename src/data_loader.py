"""Safe raw data loaders with explicit schemas and clear missing-file diagnostics."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple

import pandas as pd

from src.config import DATA_RAW_DIR, load_cost_assumptions

REQUIRED_RAW_FILES: Tuple[str, ...] = (
    "orders.csv",
    "customers.csv",
    "stores.csv",
    "riders.csv",
    "experiment_assignment.csv",
    "cost_rider_by_hour.csv",
    "cost_sheet.json",
)


@dataclass
class RawDataset:
    orders: pd.DataFrame
    customers: pd.DataFrame
    stores: pd.DataFrame
    riders: pd.DataFrame
    experiment_assignment: pd.DataFrame
    cost_rider_by_hour: pd.DataFrame
    cost_sheet: dict


def find_missing_raw_files(raw_dir: Optional[Path] = None) -> Tuple[Path, List[str]]:
    """Return resolved raw directory path and list of any missing required files."""
    base = Path(raw_dir).resolve() if raw_dir is not None else DATA_RAW_DIR.resolve()
    missing = [name for name in REQUIRED_RAW_FILES if not (base / name).is_file()]
    return base, missing


def validate_raw_files(raw_dir: Optional[Path] = None) -> Path:
    """Validate that all required raw dataset files exist; raise informative error otherwise."""
    base, missing = find_missing_raw_files(raw_dir)
    if missing:
        present = (
            sorted(p.name for p in base.iterdir() if p.is_file())
            if base.exists()
            else []
        )
        missing_str = ", ".join(missing)
        present_str = ", ".join(present) if present else "(directory missing or empty)"
        raise FileNotFoundError(
            f"Missing required Zippto Night Owl dataset file(s): [{missing_str}].\n"
            f"Expected directory: {base}\n"
            f"Files found there: {present_str}\n"
            "Note: .gitignore excludes data/raw/*.csv (except cost_rider_by_hour.csv) "
            "to avoid publishing restricted competition data. "
            "Place all required files in data/raw/ locally, or verify your private "
            "deployment source / pre-built data/processed/ artifacts before deploying."
        )
    return base


def load_raw_dataset(raw_dir: Optional[Path] = None) -> RawDataset:
    """Load all raw CSV and JSON files using pathlib (independent of CWD)."""
    base = validate_raw_files(raw_dir)

    orders = pd.read_csv(
        base / "orders.csv",
        dtype={
            "order_id": "string",
            "customer_id": "string",
            "store_id": "string",
            "rider_id": "string",
            "city": "string",
            "created_at": "string",
            "source_system": "string",
            "status": "string",
            "gmv": "float64",
            "discount": "float64",
            "delivery_fee": "float64",
            "promo_code": "string",
            "promised_minutes": "int64",
            "delivered_minutes": "float64",
            "is_test": "bool",
        },
        keep_default_na=True,
    )

    customers = pd.read_csv(
        base / "customers.csv",
        dtype={"customer_id": "string", "city": "string"},
        parse_dates=["signup_date"],
    )

    stores = pd.read_csv(
        base / "stores.csv",
        dtype={"store_id": "string", "city": "string", "night_enabled": "bool"},
    )

    riders = pd.read_csv(
        base / "riders.csv",
        dtype={"rider_id": "string", "city": "string"},
    )

    experiment_assignment = pd.read_csv(
        base / "experiment_assignment.csv",
        dtype={"customer_id": "string", "experiment_group": "string"},
        parse_dates=["assigned_at"],
    )

    cost_rider_by_hour = pd.read_csv(
        base / "cost_rider_by_hour.csv",
        dtype={"hour": "int64", "rider_cost_per_order": "float64"},
    )

    cost_sheet = load_cost_assumptions(raw_dir=base) if raw_dir is not None else load_cost_assumptions()

    return RawDataset(
        orders=orders,
        customers=customers,
        stores=stores,
        riders=riders,
        experiment_assignment=experiment_assignment,
        cost_rider_by_hour=cost_rider_by_hour,
        cost_sheet=cost_sheet,
    )


def _load_json(path: Path) -> dict:
    target = Path(path).resolve()
    if not target.is_file():
        raise FileNotFoundError(f"Missing required JSON file: '{target.name}'. Expected at: {target}")
    with target.open("r", encoding="utf-8") as f:
        return json.load(f)
