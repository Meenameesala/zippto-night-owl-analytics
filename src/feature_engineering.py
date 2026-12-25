"""Feature engineering and complete store-night cost allocation."""

from __future__ import annotations

from typing import Tuple

import numpy as np
import pandas as pd

from src.config import DATASET_START_IST, LAUNCH_DATE_IST, NIGHT_END_HOUR, NIGHT_START_HOUR
from src.data_loader import RawDataset


def engineer_features(
    delivered_clean: pd.DataFrame,
    raw: RawDataset,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Attach temporal, dimension, SLA, and unit-economics features.

    Returns:
        orders_enriched: 1 row per unique non-test DELIVERED order.
        store_nights: complete (night_enabled_store × calendar_date since launch) grid,
            ensuring zero-order store-nights are NEVER silently dropped.
    """
    cs = raw.cost_sheet
    gross_margin = float(cs["gross_margin_on_goods"])
    packaging_cost = float(cs["packaging_cost_per_order"])
    night_store_cost = float(cs["night_store_cost_per_store_per_night_inr"])

    df = delivered_clean.copy()

    # Temporal features (IST)
    df["date_ist"] = df["created_at_ist"].dt.normalize()
    df["hour_ist"] = df["created_at_ist"].dt.hour.astype("int64")
    df["day_of_week"] = df["created_at_ist"].dt.day_name()
    df["dow_num"] = df["created_at_ist"].dt.dayofweek.astype("int64")
    df["is_weekend"] = df["dow_num"].isin([5, 6])

    # Core definitions from questions.md
    df["is_night"] = (df["hour_ist"] >= NIGHT_START_HOUR) & (df["hour_ist"] < NIGHT_END_HOUR)
    df["day_part"] = np.where(df["is_night"], "Night", "Day")
    df["since_launch"] = df["created_at_ist"] >= LAUNCH_DATE_IST

    # Weeks: 1..16 starting 2026-08-03 IST
    days_since_start = (df["date_ist"] - DATASET_START_IST).dt.days
    df["week_num"] = (days_since_start // 7 + 1).astype("int64")
    df["week_start"] = DATASET_START_IST + pd.to_timedelta((df["week_num"] - 1) * 7, unit="D")
    df["week_label"] = "W" + df["week_num"].astype(str).str.zfill(2)

    # Experiment week: 1..8 starting 2026-09-28 IST (0/NA pre-launch)
    days_since_launch = (df["date_ist"] - LAUNCH_DATE_IST).dt.days
    df["exp_week"] = np.where(df["since_launch"], (days_since_launch // 7 + 1), 0).astype("int64")

    # SLA metrics
    df["delay_minutes"] = df["delivered_minutes"] - df["promised_minutes"]
    df["is_on_time"] = df["delivered_minutes"] <= df["promised_minutes"]

    # Join dimensions
    stores_dim = raw.stores[["store_id", "night_enabled"]].copy()
    df = df.merge(stores_dim, on="store_id", how="left")

    cust_dim = raw.customers[["customer_id", "signup_date"]].rename(
        columns={"signup_date": "customer_signup_date"}
    )
    df = df.merge(cust_dim, on="customer_id", how="left")

    exp_dim = raw.experiment_assignment[["customer_id", "experiment_group", "assigned_at"]].copy()
    df = df.merge(exp_dim, on="customer_id", how="left")

    # Rider cost lookup by hour
    rider_cost_map = raw.cost_rider_by_hour.set_index("hour")["rider_cost_per_order"].to_dict()
    df["rider_cost"] = df["hour_ist"].map(rider_cost_map).astype("float64")
    df["packaging_cost"] = packaging_cost

    # Build COMPLETE store-night grid (all night-enabled stores × every date since launch)
    min_post_date = df.loc[df["since_launch"], "date_ist"].min()
    max_post_date = df.loc[df["since_launch"], "date_ist"].max()
    all_dates = pd.date_range(start=min_post_date, end=max_post_date, freq="D")
    night_stores = raw.stores.loc[raw.stores["night_enabled"], ["store_id", "city"]].copy()

    grid = night_stores.merge(pd.DataFrame({"date_ist": all_dates}), how="cross")
    sn_orders = (
        df.loc[df["since_launch"] & df["is_night"]]
        .groupby(["store_id", "date_ist"], as_index=False)
        .agg(night_orders=("order_id", "count"))
    )
    store_nights = grid.merge(sn_orders, on=["store_id", "date_ist"], how="left")
    store_nights["night_orders"] = store_nights["night_orders"].fillna(0).astype("int64")
    store_nights["store_night_cost"] = night_store_cost
    store_nights["is_zero_order_night"] = store_nights["night_orders"] == 0
    store_nights["allocated_cost_per_order"] = np.where(
        store_nights["night_orders"] > 0,
        night_store_cost / store_nights["night_orders"],
        0.0,
    )

    # Merge allocated store-night cost back to night orders post-launch
    sn_lookup = store_nights[["store_id", "date_ist", "night_orders", "allocated_cost_per_order"]].rename(
        columns={
            "night_orders": "store_night_order_count",
            "allocated_cost_per_order": "store_night_cost_alloc",
        }
    )
    df = df.merge(sn_lookup, on=["store_id", "date_ist"], how="left")
    # Store-night cost applies strictly to night orders since launch
    df["store_night_cost"] = np.where(
        df["since_launch"] & df["is_night"],
        df["store_night_cost_alloc"].fillna(0.0),
        0.0,
    )
    df["store_night_order_count"] = np.where(
        df["since_launch"] & df["is_night"],
        df["store_night_order_count"].fillna(0),
        0,
    ).astype("int64")
    df = df.drop(columns=["store_night_cost_alloc"])

    # Revenue & Contribution calculations
    # GMV net of refunds
    df["net_gmv"] = df["gmv"] - df["refund_gmv"]

    # Revenue formula per cost_sheet.json:
    # Net merchandise revenue = 22% * (GMV - discount)
    # Refund merchandise adjustment = 22% * refunded GMV (deducted once via linked refund)
    # Net revenue (after refunds) = 22% * (GMV - discount - refund_gmv) + delivery_fee
    # Note: we store pre-refund revenue & contribution too for full audit transparency.
    df["merch_rev_pre_refund"] = gross_margin * (df["gmv"] - df["discount"])
    df["refund_merch_loss"] = gross_margin * df["refund_gmv"]
    df["merch_rev_net"] = df["merch_rev_pre_refund"] - df["refund_merch_loss"]

    df["net_revenue_pre_refund"] = df["merch_rev_pre_refund"] + df["delivery_fee"]
    df["net_revenue"] = df["merch_rev_net"] + df["delivery_fee"]

    df["total_variable_cost"] = df["rider_cost"] + df["packaging_cost"]
    df["total_cost"] = df["total_variable_cost"] + df["store_night_cost"]

    # Contribution margin (post-refund & pre-refund)
    df["contribution_pre_refund"] = df["net_revenue_pre_refund"] - df["total_cost"]
    df["contribution"] = df["net_revenue"] - df["total_cost"]
    df["contribution_ex_store_cost"] = df["net_revenue"] - df["total_variable_cost"]

    # Discount ratio & refund flag convenience columns
    df["has_discount"] = df["discount"] > 0
    df["is_free_delivery_order"] = df["delivery_fee"] == 0

    return df, store_nights
