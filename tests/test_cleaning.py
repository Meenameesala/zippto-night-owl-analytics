"""Automated tests for data cleaning, timezone conversion, deduplication, and refunds."""

from __future__ import annotations

import pandas as pd
import pytest

from src.config import ORDERS_CLEAN_PARQUET, REFUNDS_CLEAN_PARQUET, DQ_SUMMARY_JSON
from src.data_cleaning import normalize_city_series, parse_timestamps_to_ist
import json


def test_normalize_city_variants():
    raw = pd.Series(["Bengaluru", "bengaluru ", "Bangalore", "BLR", "Bombay", "mumbai ", "Gurgaon", "Hyd"])
    clean = normalize_city_series(raw).tolist()
    assert clean == [
        "Bengaluru", "Bengaluru", "Bengaluru", "Bengaluru",
        "Mumbai", "Mumbai", "Gurugram", "Hyderabad",
    ]


def test_parse_timestamps_mixed_utc_ist():
    ts = pd.Series(["2026-10-01T19:00:00Z", "2026-10-01T00:15:00Z", "2026-10-01 00:30:00"])
    src = pd.Series(["legacy_pos", "legacy_pos", "app"])
    ist, is_utc = parse_timestamps_to_ist(ts, src)
    assert is_utc.tolist() == [True, True, False]
    # 19:00 UTC == 00:30 IST next day (Night!)
    assert ist.iloc[0] == pd.Timestamp("2026-10-02 00:30:00")
    # 00:15 UTC == 05:45 IST same day (Day!)
    assert ist.iloc[1] == pd.Timestamp("2026-10-01 05:45:00")
    # app naive kept as IST
    assert ist.iloc[2] == pd.Timestamp("2026-10-01 00:30:00")


def test_cleaned_dataset_integrity():
    orders = pd.read_parquet(ORDERS_CLEAN_PARQUET)
    refunds = pd.read_parquet(REFUNDS_CLEAN_PARQUET)
    dq = json.loads(DQ_SUMMARY_JSON.read_text(encoding="utf-8"))

    assert orders["order_id"].is_unique
    assert len(orders) == 316981
    assert dq["duplicate_order_id_removed"] == 3702
    assert dq["raw_utc_rows"] == 102224
    assert int(orders["is_test"].sum()) == 0
    assert int(orders["customer_id"].str.contains("TEST", na=False).sum()) == 0
    assert set(orders["city"].unique()) == {"Bengaluru", "Mumbai", "Gurugram", "Hyderabad"}
    assert int(orders["created_at_ist"].isna().sum()) == 0
    assert int(((~orders["since_launch"]) & orders["is_night"]).sum()) == 0
    assert (orders["gmv"] > 0).all()
    assert int(refunds["orig_gmv"].isna().sum()) == 0
    assert abs(float(orders["refund_gmv"].sum()) - float(refunds["refund_gmv"].sum())) < 0.01
