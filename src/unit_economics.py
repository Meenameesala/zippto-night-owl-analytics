"""Detailed unit economics calculations for Zippto Night Owl."""

from __future__ import annotations

from typing import Dict

import numpy as np
import pandas as pd


def compute_unit_economics_summary(
    orders_sl: pd.DataFrame,
    store_nights: pd.DataFrame,
) -> Dict[str, object]:
    """Compute complete P&L breakdown across Day/Night, City, Hour, Week, and Store.

    Zero-order store-nights are explicitly included from `store_nights` in total
    contribution and per-order aggregate profitability.
    """
    night_orders = orders_sl[orders_sl["is_night"]]
    day_orders = orders_sl[~orders_sl["is_night"]]

    total_store_night_cost = float(store_nights["store_night_cost"].sum())
    zero_order_nights = int(store_nights["is_zero_order_night"].sum())
    zero_order_cost = float(store_nights.loc[store_nights["is_zero_order_night"], "store_night_cost"].sum())

    def agg_block(df: pd.DataFrame, include_zero_night_cost: float = 0.0) -> Dict[str, float]:
        n = len(df)
        gmv = float(df["gmv"].sum())
        discount = float(df["discount"].sum())
        refund_gmv = float(df["refund_gmv"].sum())
        net_gmv = float(df["net_gmv"].sum())
        merch_pre = float(df["merch_rev_pre_refund"].sum())
        refund_merch = float(df["refund_merch_loss"].sum())
        merch_net = float(df["merch_rev_net"].sum())
        deliv_fee = float(df["delivery_fee"].sum())
        net_rev = float(df["net_revenue"].sum())
        rider_cost = float(df["rider_cost"].sum())
        pack_cost = float(df["packaging_cost"].sum())
        sn_cost = float(df["store_night_cost"].sum()) + include_zero_night_cost
        total_cost = rider_cost + pack_cost + sn_cost
        contrib = net_rev - total_cost
        contrib_pre = float(df["net_revenue_pre_refund"].sum()) - total_cost
        return {
            "orders": int(n),
            "gmv": gmv,
            "discount": discount,
            "refund_gmv": refund_gmv,
            "net_gmv": net_gmv,
            "aov": gmv / n if n else 0.0,
            "merch_rev_pre_refund": merch_pre,
            "refund_merch_loss": refund_merch,
            "merch_rev_net": merch_net,
            "delivery_fee": deliv_fee,
            "net_revenue": net_rev,
            "net_rev_per_order": net_rev / n if n else 0.0,
            "rider_cost": rider_cost,
            "rider_cost_per_order": rider_cost / n if n else 0.0,
            "packaging_cost": pack_cost,
            "packaging_cost_per_order": pack_cost / n if n else 0.0,
            "store_night_cost": sn_cost,
            "store_night_cost_per_order": sn_cost / n if n else 0.0,
            "total_cost": total_cost,
            "contribution": contrib,
            "cm_per_order": contrib / n if n else 0.0,
            "contribution_pre_refund": contrib_pre,
            "cm_per_order_pre_refund": contrib_pre / n if n else 0.0,
            "contribution_ex_store": net_rev - rider_cost - pack_cost,
            "cm_ex_store_per_order": (net_rev - rider_cost - pack_cost) / n if n else 0.0,
            "breakeven_orders_per_store_night": (
                (2300.0 / ((net_rev - rider_cost - pack_cost) / n))
                if (n and (net_rev - rider_cost - pack_cost) > 0)
                else float("inf")
            ),
        }

    # Verify allocation reconciliation
    alloc_sn_cost = float(night_orders["store_night_cost"].sum())

    by_day_part = pd.DataFrame(
        [
            {"day_part": "Night", **agg_block(night_orders, include_zero_night_cost=zero_order_cost)},
            {"day_part": "Day", **agg_block(day_orders)},
        ]
    )

    by_city_night = _group_ue(night_orders, ["city"])
    by_city_all = _group_ue(orders_sl, ["city", "day_part"])
    by_hour = _group_ue(orders_sl, ["hour_ist", "day_part"]).sort_values("hour_ist")
    by_week = _group_ue(orders_sl, ["week_num", "week_label", "day_part"]).sort_values("week_num")
    by_store_night = _group_ue(night_orders, ["store_id", "city"]).sort_values("cm_per_order")

    return {
        "night_totals": agg_block(night_orders, include_zero_night_cost=zero_order_cost),
        "day_totals": agg_block(day_orders),
        "all_totals": agg_block(orders_sl, include_zero_night_cost=zero_order_cost),
        "store_night_audit": {
            "total_store_nights": int(len(store_nights)),
            "observed_store_nights": int((~store_nights["is_zero_order_night"]).sum()),
            "zero_order_store_nights": zero_order_nights,
            "total_store_night_cost": total_store_night_cost,
            "allocated_store_night_cost": alloc_sn_cost,
            "zero_order_store_night_cost": zero_order_cost,
            "reconciliation_diff": abs(total_store_night_cost - (alloc_sn_cost + zero_order_cost)),
        },
        "by_day_part": by_day_part,
        "by_city_night": by_city_night,
        "by_city_all": by_city_all,
        "by_hour": by_hour,
        "by_week": by_week,
        "by_store_night": by_store_night,
    }


def _group_ue(df: pd.DataFrame, group_cols: list[str]) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    g = (
        df.groupby(group_cols, as_index=False)
        .agg(
            orders=("order_id", "count"),
            gmv=("gmv", "sum"),
            discount=("discount", "sum"),
            refund_gmv=("refund_gmv", "sum"),
            net_gmv=("net_gmv", "sum"),
            merch_rev_net=("merch_rev_net", "sum"),
            delivery_fee=("delivery_fee", "sum"),
            net_revenue=("net_revenue", "sum"),
            rider_cost=("rider_cost", "sum"),
            packaging_cost=("packaging_cost", "sum"),
            store_night_cost=("store_night_cost", "sum"),
            contribution=("contribution", "sum"),
            contribution_pre_refund=("contribution_pre_refund", "sum"),
            contribution_ex_store=("contribution_ex_store_cost", "sum"),
            on_time_pct=("is_on_time", "mean"),
        )
    )
    g["aov"] = g["gmv"] / g["orders"]
    g["net_rev_per_order"] = g["net_revenue"] / g["orders"]
    g["rider_cost_per_order"] = g["rider_cost"] / g["orders"]
    g["store_night_cost_per_order"] = g["store_night_cost"] / g["orders"]
    g["cm_per_order"] = g["contribution"] / g["orders"]
    g["cm_per_order_pre_refund"] = g["contribution_pre_refund"] / g["orders"]
    g["cm_ex_store_per_order"] = g["contribution_ex_store"] / g["orders"]
    g["refund_rate_pct"] = np.where(g["gmv"] > 0, g["refund_gmv"] / g["gmv"] * 100.0, 0.0)
    g["on_time_pct"] = g["on_time_pct"] * 100.0
    return g
