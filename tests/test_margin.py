"""Unit economics, store-night allocation, and contribution margin tests."""

from __future__ import annotations

import pandas as pd

from src.config import ORDERS_CLEAN_PARQUET, STORE_NIGHTS_PARQUET, load_cost_assumptions
from src.unit_economics import compute_unit_economics_summary


def test_store_night_cost_reconciliation():
    orders = pd.read_parquet(ORDERS_CLEAN_PARQUET)
    store_nights = pd.read_parquet(STORE_NIGHTS_PARQUET)
    cs = load_cost_assumptions()

    # 16 night-enabled stores × 56 post-launch nights = 896 store-nights
    assert len(store_nights) == 896
    expected_total_cost = 896 * float(cs["night_store_cost_per_store_per_night_inr"])
    assert abs(float(store_nights["store_night_cost"].sum()) - expected_total_cost) < 1e-6

    ue = compute_unit_economics_summary(orders[orders["since_launch"]], store_nights)
    audit = ue["store_night_audit"]
    assert audit["reconciliation_diff"] < 1e-6
    assert abs(audit["total_store_night_cost"] - expected_total_cost) < 1e-6


def test_contribution_formula_exactness():
    orders = pd.read_parquet(ORDERS_CLEAN_PARQUET)
    cs = load_cost_assumptions()
    gm = float(cs["gross_margin_on_goods"])
    pack = float(cs["packaging_cost_per_order"])

    sample = orders[orders["since_launch"]].head(500)
    expected_net_rev = gm * (sample["gmv"] - sample["discount"] - sample["refund_gmv"]) + sample["delivery_fee"]
    expected_cm = expected_net_rev - sample["rider_cost"] - pack - sample["store_night_cost"]

    assert (sample["net_revenue"] - expected_net_rev).abs().max() < 1e-6
    assert (sample["contribution"] - expected_cm).abs().max() < 1e-6


def test_zero_order_store_night_not_dropped():
    # Synthetic check: verify compute_unit_economics_summary retains cost of zero-order store-nights
    orders = pd.read_parquet(ORDERS_CLEAN_PARQUET)
    sn = pd.read_parquet(STORE_NIGHTS_PARQUET).copy()
    # Add 1 artificial zero-order store-night with ₹2,300 cost
    extra = pd.DataFrame([{
        "store_id": "SBEN00",
        "city": "Bengaluru",
        "date_ist": pd.Timestamp("2026-11-23"),
        "night_orders": 0,
        "store_night_cost": 2300.0,
        "is_zero_order_night": True,
        "allocated_cost_per_order": 0.0,
    }])
    sn2 = pd.concat([sn, extra], ignore_index=True)
    ue1 = compute_unit_economics_summary(orders[orders["since_launch"]], sn)
    ue2 = compute_unit_economics_summary(orders[orders["since_launch"]], sn2)
    assert abs((ue1["night_totals"]["contribution"] - ue2["night_totals"]["contribution"]) - 2300.0) < 1e-6
    assert ue2["store_night_audit"]["zero_order_store_nights"] == 1
