"""Safe raw data loaders with explicit schemas and caching helpers."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import pandas as pd

from src.config import DATA_RAW_DIR, load_cost_assumptions


@dataclass
class RawDataset:
    orders: pd.DataFrame
    customers: pd.DataFrame
    stores: pd.DataFrame
    riders: pd.DataFrame
    experiment_assignment: pd.DataFrame
    cost_rider_by_hour: pd.DataFrame
    cost_sheet: dict


def load_raw_dataset(raw_dir: Optional[Path] = None) -> RawDataset:
    """Load all raw CSV and JSON files without modifying originals."""
    base = Path(raw_dir) if raw_dir else DATA_RAW_DIR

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

    cost_sheet = load_cost_assumptions() if raw_dir is None else _load_json(base / "cost_sheet.json")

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
    import json

    with path.open("r", encoding="utf-8") as f:
        return json.load(f)
