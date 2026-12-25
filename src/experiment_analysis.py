"""Randomized experiment analysis for Night Free-Delivery (A/B test)."""

from __future__ import annotations

from typing import Dict

import numpy as np
import pandas as pd
from scipy import stats


def _bootstrap_diff_ci(
    a: np.ndarray,
    b: np.ndarray,
    n_boot: int = 2000,
    seed: int = 42,
) -> tuple[float, float]:
    """Bootstrap 95% CI for mean(a) - mean(b)."""
    rng = np.random.default_rng(seed)
    na, nb = len(a), len(b)
    # Use vectorized chunked bootstrap for speed on 42k users
    diffs = np.empty(n_boot, dtype=np.float64)
    for i in range(n_boot):
        diffs[i] = a[rng.integers(0, na, na)].mean() - b[rng.integers(0, nb, nb)].mean()
    return float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))


def _welch_ci(a: np.ndarray, b: np.ndarray, alpha: float = 0.05) -> Dict[str, float]:
    mean_a = float(np.mean(a))
    mean_b = float(np.mean(b))
    diff = mean_a - mean_b
    var_a = float(np.var(a, ddof=1))
    var_b = float(np.var(b, ddof=1))
    na, nb = len(a), len(b)
    se = float(np.sqrt(var_a / na + var_b / nb))
    t_stat, p_val = stats.ttest_ind(a, b, equal_var=False)
    df_welch = (var_a / na + var_b / nb) ** 2 / (
        (var_a / na) ** 2 / (na - 1) + (var_b / nb) ** 2 / (nb - 1)
    )
    t_crit = float(stats.t.ppf(1 - alpha / 2, df_welch))
    return {
        "mean_treatment": mean_a,
        "mean_control": mean_b,
        "diff": diff,
        "pct_lift": (diff / mean_b * 100.0) if mean_b != 0 else np.nan,
        "se": se,
        "ci_low": diff - t_crit * se,
        "ci_high": diff + t_crit * se,
        "t_stat": float(t_stat),
        "p_value": float(p_val),
    }


def _two_prop_ztest(x1: int, n1: int, x2: int, n2: int) -> Dict[str, float]:
    p1 = x1 / n1
    p2 = x2 / n2
    diff = p1 - p2
    p_pool = (x1 + x2) / (n1 + n2)
    se_pool = float(np.sqrt(p_pool * (1 - p_pool) * (1 / n1 + 1 / n2)))
    z_stat = diff / se_pool if se_pool > 0 else 0.0
    p_val = float(2 * (1 - stats.norm.cdf(abs(z_stat))))
    se_unpooled = float(np.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2))
    return {
        "prop_treatment": p1,
        "prop_control": p2,
        "diff": diff,
        "pct_lift": (diff / p2 * 100.0) if p2 > 0 else np.nan,
        "ci_low": diff - 1.96 * se_unpooled,
        "ci_high": diff + 1.96 * se_unpooled,
        "z_stat": float(z_stat),
        "p_value": p_val,
    }


def run_experiment_analysis(
    orders_enriched: pd.DataFrame,
    experiment_assignment: pd.DataFrame,
    customers: pd.DataFrame,
    n_boot: int = 1000,
) -> Dict[str, object]:
    """Complete ITT (Intent-to-Treat) analysis using all assigned users as denominator."""
    # Base universe: EVERY assigned user in experiment_assignment.csv
    base = experiment_assignment[["customer_id", "experiment_group", "assigned_at"]].merge(
        customers[["customer_id", "city", "signup_date"]],
        on="customer_id",
        how="left",
    )
    base["signup_cohort"] = base["signup_date"].dt.to_period("Q").astype(str)

    sl = orders_enriched[orders_enriched["since_launch"]]
    pre = orders_enriched[~orders_enriched["since_launch"]]
    night_sl = sl[sl["is_night"]]

    # Aggregate user-level post-launch metrics
    night_user = (
        night_sl.groupby("customer_id", as_index=False)
        .agg(
            night_orders=("order_id", "count"),
            night_gmv=("gmv", "sum"),
            night_net_gmv=("net_gmv", "sum"),
            night_delivery_fee=("delivery_fee", "sum"),
            night_contrib=("contribution", "sum"),
            night_contrib_ex_store=("contribution_ex_store_cost", "sum"),
        )
    )
    all_user = (
        sl.groupby("customer_id", as_index=False)
        .agg(
            total_orders=("order_id", "count"),
            total_gmv=("gmv", "sum"),
            total_contrib=("contribution", "sum"),
        )
    )
    pre_user = (
        pre.groupby("customer_id", as_index=False)
        .agg(pre_orders=("order_id", "count"), pre_gmv=("gmv", "sum"))
    )

    users = base.merge(night_user, on="customer_id", how="left").merge(
        all_user, on="customer_id", how="left"
    ).merge(pre_user, on="customer_id", how="left")

    fill_zero_cols = [
        "night_orders", "night_gmv", "night_net_gmv", "night_delivery_fee",
        "night_contrib", "night_contrib_ex_store",
        "total_orders", "total_gmv", "total_contrib",
        "pre_orders", "pre_gmv",
    ]
    for c in fill_zero_cols:
        users[c] = users[c].fillna(0.0)
    users["converted_night"] = (users["night_orders"] >= 1).astype(int)

    t = users[users["experiment_group"] == "free_delivery"]
    c = users[users["experiment_group"] == "control"]

    # 1. Sample Ratio Mismatch (SRM) check (50/50 split)
    srm_chi2, srm_p = stats.chisquare([len(t), len(c)])

    # 2. Randomization balance checks (city, signup_cohort, pre-launch orders)
    city_ct = pd.crosstab(users["city"], users["experiment_group"])
    city_chi2, city_p, _, _ = stats.chi2_contingency(city_ct)

    cohort_ct = pd.crosstab(users["signup_cohort"], users["experiment_group"])
    cohort_chi2, cohort_p, _, _ = stats.chi2_contingency(cohort_ct)

    pre_orders_test = _welch_ci(t["pre_orders"].to_numpy(), c["pre_orders"].to_numpy())
    pre_gmv_test = _welch_ci(t["pre_gmv"].to_numpy(), c["pre_gmv"].to_numpy())

    # 3. Core ITT Treatment Effects
    conv_test = _two_prop_ztest(int(t["converted_night"].sum()), len(t), int(c["converted_night"].sum()), len(c))
    night_opu = _welch_ci(t["night_orders"].to_numpy(), c["night_orders"].to_numpy())
    total_opu = _welch_ci(t["total_orders"].to_numpy(), c["total_orders"].to_numpy())
    night_cm_user = _welch_ci(t["night_contrib"].to_numpy(), c["night_contrib"].to_numpy())
    night_cm_ex_store_user = _welch_ci(t["night_contrib_ex_store"].to_numpy(), c["night_contrib_ex_store"].to_numpy())
    total_cm_user = _welch_ci(t["total_contrib"].to_numpy(), c["total_contrib"].to_numpy())

    # Order-level AOV & CM per night order
    nt_orders = night_sl[night_sl["experiment_group"] == "free_delivery"]
    nc_orders = night_sl[night_sl["experiment_group"] == "control"]
    at_orders = sl[sl["experiment_group"] == "free_delivery"]
    ac_orders = sl[sl["experiment_group"] == "control"]

    night_aov = _welch_ci(nt_orders["gmv"].to_numpy(), nc_orders["gmv"].to_numpy())
    overall_aov = _welch_ci(at_orders["gmv"].to_numpy(), ac_orders["gmv"].to_numpy())
    night_cm_order = _welch_ci(nt_orders["contribution"].to_numpy(), nc_orders["contribution"].to_numpy())

    # Bootstrap 95% CI on primary KPI (night orders per assigned user) & CM per assigned user
    boot_opu_low, boot_opu_high = _bootstrap_diff_ci(
        t["night_orders"].to_numpy(), c["night_orders"].to_numpy(), n_boot=n_boot, seed=42
    )
    boot_cm_low, boot_cm_high = _bootstrap_diff_ci(
        t["night_contrib"].to_numpy(), c["night_contrib"].to_numpy(), n_boot=n_boot, seed=42
    )
    night_opu["boot_ci_low"] = boot_opu_low
    night_opu["boot_ci_high"] = boot_opu_high
    night_cm_user["boot_ci_low"] = boot_cm_low
    night_cm_user["boot_ci_high"] = boot_cm_high

    # 4. Non-parametric Mann-Whitney U test (skewed count data)
    mw_stat, mw_p = stats.mannwhitneyu(t["night_orders"], c["night_orders"], alternative="two-sided")

    # 5. Group summary table
    summary_table = pd.DataFrame(
        [
            {
                "experiment_group": grp_name,
                "assigned_users": len(grp_df),
                "night_converters": int(grp_df["converted_night"].sum()),
                "night_conversion_pct": float(grp_df["converted_night"].mean() * 100.0),
                "night_orders": int(grp_df["night_orders"].sum()),
                "night_orders_per_user": float(grp_df["night_orders"].mean()),
                "overall_orders": int(grp_df["total_orders"].sum()),
                "overall_orders_per_user": float(grp_df["total_orders"].mean()),
                "night_aov": float(ord_n["gmv"].mean()),
                "overall_aov": float(ord_a["gmv"].mean()),
                "night_cm_per_user": float(grp_df["night_contrib"].mean()),
                "night_cm_per_night_order": float(ord_n["contribution"].mean()),
                "total_night_contribution": float(grp_df["night_contrib"].sum()),
                "overall_cm_per_user": float(grp_df["total_contrib"].mean()),
            }
            for grp_name, grp_df, ord_n, ord_a in [
                ("free_delivery", t, nt_orders, at_orders),
                ("control", c, nc_orders, ac_orders),
            ]
        ]
    )

    # 6. Weekly novelty effect analysis (Exp weeks 1..8)
    group_counts = base["experiment_group"].value_counts().to_dict()
    weekly_raw = (
        night_sl.groupby(["exp_week", "experiment_group"], as_index=False)
        .agg(
            night_orders=("order_id", "count"),
            night_converters=("customer_id", "nunique"),
            night_gmv=("gmv", "sum"),
            night_contrib=("contribution", "sum"),
        )
    )
    weekly_raw["assigned_users"] = weekly_raw["experiment_group"].map(group_counts)
    weekly_raw["orders_per_user"] = weekly_raw["night_orders"] / weekly_raw["assigned_users"]
    weekly_raw["conv_pct"] = weekly_raw["night_converters"] / weekly_raw["assigned_users"] * 100.0
    weekly_raw["cm_per_user"] = weekly_raw["night_contrib"] / weekly_raw["assigned_users"]

    # Pivot lift by week
    piv = weekly_raw.pivot(index="exp_week", columns="experiment_group", values="orders_per_user").reset_index()
    piv["abs_diff"] = piv["free_delivery"] - piv["control"]
    piv["pct_lift"] = (piv["free_delivery"] - piv["control"]) / piv["control"] * 100.0

    # Add per-week p-values for novelty effect precision
    week_pvals = []
    for wk in sorted(night_sl["exp_week"].unique()):
        wk_cnt = night_sl[night_sl["exp_week"] == wk].groupby("customer_id")["order_id"].count()
        wk_u = base[["customer_id", "experiment_group"]].merge(
            wk_cnt.rename("n"), on="customer_id", how="left"
        )
        wk_u["n"] = wk_u["n"].fillna(0)
        res_wk = _welch_ci(
            wk_u.loc[wk_u["experiment_group"] == "free_delivery", "n"].to_numpy(),
            wk_u.loc[wk_u["experiment_group"] == "control", "n"].to_numpy(),
        )
        week_pvals.append(
            {
                "exp_week": int(wk),
                "ci_low": res_wk["ci_low"],
                "ci_high": res_wk["ci_high"],
                "p_value": res_wk["p_value"],
            }
        )
    weekly_lift = piv.merge(pd.DataFrame(week_pvals), on="exp_week", how="left")

    # Early vs Late half lift (novelty test: weeks 1-2 vs weeks 7-8)
    early_wk = night_sl[night_sl["exp_week"].isin([1, 2])].groupby("customer_id")["order_id"].count()
    late_wk = night_sl[night_sl["exp_week"].isin([7, 8])].groupby("customer_id")["order_id"].count()
    u_el = base[["customer_id", "experiment_group"]].merge(early_wk.rename("early"), on="customer_id", how="left").merge(
        late_wk.rename("late"), on="customer_id", how="left"
    ).fillna(0)
    early_test = _welch_ci(
        u_el.loc[u_el["experiment_group"] == "free_delivery", "early"].to_numpy(),
        u_el.loc[u_el["experiment_group"] == "control", "early"].to_numpy(),
    )
    late_test = _welch_ci(
        u_el.loc[u_el["experiment_group"] == "free_delivery", "late"].to_numpy(),
        u_el.loc[u_el["experiment_group"] == "control", "late"].to_numpy(),
    )

    # Treatment heterogeneity by city
    city_rows = []
    for city in sorted(users["city"].dropna().unique()):
        uc = users[users["city"] == city]
        ct_res = _welch_ci(
            uc.loc[uc["experiment_group"] == "free_delivery", "night_orders"].to_numpy(),
            uc.loc[uc["experiment_group"] == "control", "night_orders"].to_numpy(),
        )
        city_rows.append(
            {
                "city": city,
                "fd_opu": ct_res["mean_treatment"],
                "ctrl_opu": ct_res["mean_control"],
                "lift_pct": ct_res["pct_lift"],
                "diff": ct_res["diff"],
                "p_value": ct_res["p_value"],
            }
        )
    city_het = pd.DataFrame(city_rows)

    return {
        "summary_table": summary_table,
        "balance": {
            "srm_chi2": float(srm_chi2),
            "srm_p": float(srm_p),
            "city_chi2": float(city_chi2),
            "city_p": float(city_p),
            "city_table": (city_ct.div(city_ct.sum(axis=0), axis=1) * 100.0).round(2),
            "cohort_chi2": float(cohort_chi2),
            "cohort_p": float(cohort_p),
            "cohort_table": (cohort_ct.div(cohort_ct.sum(axis=0), axis=1) * 100.0).round(2),
            "pre_orders_test": pre_orders_test,
            "pre_gmv_test": pre_gmv_test,
        },
        "tests": {
            "night_conversion": conv_test,
            "night_orders_per_user": night_opu,
            "overall_orders_per_user": total_opu,
            "night_aov": night_aov,
            "overall_aov": overall_aov,
            "night_cm_per_user": night_cm_user,
            "night_cm_ex_store_per_user": night_cm_ex_store_user,
            "night_cm_per_night_order": night_cm_order,
            "overall_cm_per_user": total_cm_user,
            "mann_whitney_stat": float(mw_stat),
            "mann_whitney_p": float(mw_p),
            "early_wk1_2": early_test,
            "late_wk7_8": late_test,
        },
        "weekly_raw": weekly_raw,
        "weekly_lift": weekly_lift,
        "city_heterogeneity": city_het,
        "user_level_df": users,
    }
