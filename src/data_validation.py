"""Data validation assertions guaranteeing data integrity after cleaning."""

from __future__ import annotations

from typing import Dict, List

import pandas as pd

from src.config import CANONICAL_CITIES, LAUNCH_DATE_IST
from src.data_cleaning import CleaningResult
from src.data_loader import RawDataset


def validate_cleaned_data(clean: CleaningResult, raw: RawDataset) -> List[Dict[str, object]]:
    """Run explicit integrity checks and return structured pass/fail results."""
    d = clean.delivered_clean
    r = clean.refunds_clean
    checks: List[Dict[str, object]] = []

    def add(name: str, passed: bool, detail: str) -> None:
        checks.append({"check": name, "passed": bool(passed), "detail": detail})

    add(
        "Unique order_id in delivered_clean",
        d["order_id"].is_unique,
        f"{len(d):,} rows, {d['order_id'].nunique():,} unique order_ids",
    )
    add(
        "Unique order_id in refunds_clean",
        r["order_id"].is_unique,
        f"{len(r):,} rows, {r['order_id'].nunique():,} unique refund ids",
    )
    add(
        "No test orders in delivered_clean",
        int(d["is_test"].sum()) == 0 and int(d["customer_id"].str.contains("TEST", na=False).sum()) == 0,
        f"test rows={int(d['is_test'].sum())}",
    )
    add(
        "Only canonical city names",
        set(d["city"].dropna().unique()).issubset(set(CANONICAL_CITIES)),
        f"cities={sorted(d['city'].dropna().unique().tolist())}",
    )
    add(
        "No NaT timestamps after IST conversion",
        int(d["created_at_ist"].isna().sum()) == 0,
        f"min={d['created_at_ist'].min()}, max={d['created_at_ist'].max()}",
    )
    add(
        "No pre-launch delivered night orders (00:00-04:00 IST)",
        int(((d["created_at_ist"] < LAUNCH_DATE_IST) & (d["created_at_ist"].dt.hour < 4)).sum()) == 0,
        "Pre-launch night delivered orders count = "
        f"{int(((d['created_at_ist'] < LAUNCH_DATE_IST) & (d['created_at_ist'].dt.hour < 4)).sum())}",
    )
    add(
        "100% refunds matched to original delivered order",
        int(r["orig_gmv"].isna().sum()) == 0,
        f"unmatched={int(r['orig_gmv'].isna().sum())} of {len(r):,}",
    )
    add(
        "Delivered GMV strictly positive & no negative refunds mixed in",
        bool((d["gmv"] > 0).all()) and bool((d["status"] == "DELIVERED").all()),
        f"min GMV={d['gmv'].min():.2f}",
    )
    add(
        "No null delivered_minutes on delivered orders",
        int(d["delivered_minutes"].isna().sum()) == 0,
        f"nulls={int(d['delivered_minutes'].isna().sum())}",
    )
    add(
        "100% FK match to customers, stores, riders, experiment",
        bool(d["customer_id"].isin(raw.customers["customer_id"]).all())
        and bool(d["store_id"].isin(raw.stores["store_id"]).all())
        and bool(d["rider_id"].isin(raw.riders["rider_id"]).all())
        and bool(d["customer_id"].isin(raw.experiment_assignment["customer_id"]).all()),
        "All foreign keys resolved cleanly",
    )
    add(
        "All post-launch night orders from night_enabled stores",
        bool(
            d.loc[(d["created_at_ist"] >= LAUNCH_DATE_IST) & (d["created_at_ist"].dt.hour < 4), "store_id"]
            .isin(raw.stores.loc[raw.stores["night_enabled"], "store_id"])
            .all()
        ),
        "Verified against stores.csv night_enabled flag",
    )
    add(
        "Refund total conservation (sum refund_gmv delivered == sum |gmv| refunds)",
        abs(float(d["refund_gmv"].sum()) - float(r["refund_gmv"].sum())) < 0.01,
        f"diff={abs(float(d['refund_gmv'].sum()) - float(r['refund_gmv'].sum())):.4f}",
    )
    return checks
