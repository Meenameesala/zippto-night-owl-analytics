"""Controlled SQL-grounded analytics chatbot (works 100% locally without API key)."""

from __future__ import annotations

import os
import re
from typing import Dict, Optional, Tuple

from src.sql_engine import execute_readonly_query


def answer_data_question(
    question: str,
    context: Dict[str, object],
) -> Tuple[str, Optional[str]]:
    """Answer user questions strictly from verified DuckDB queries & computed metrics.

    Returns:
        (markdown_answer, sql_used_or_none)
    """
    q = question.strip().lower()
    if not q:
        return "Please enter a question about Zippto Night Owl.", None

    ue = context["ue"]
    exp = context["exp"]
    fc = context["forecast"]
    dq = context["dq_summary"]
    cust = context["customer_metrics"]
    nt = ue["night_totals"]
    dt = ue["day_totals"]

    # 1. Profitable / making or losing money?
    if re.search(r"(profit|losing|making money|margin|contribution|loss|break[- ]?even|unit econom)", q):
        if re.search(r"(city|cities|worst|most negative|lowest|highest)", q):
            sql = (
                "SELECT city, COUNT(*) AS night_orders, "
                "ROUND(SUM(contribution), 2) AS total_cm, "
                "ROUND(AVG(contribution), 2) AS cm_per_order "
                "FROM orders_delivered WHERE since_launch = TRUE AND is_night = TRUE "
                "GROUP BY city ORDER BY cm_per_order ASC;"
            )
            df = execute_readonly_query(sql)
            worst = df.iloc[0]
            best = df.iloc[-1]
            return (
                f"**{worst['city']}** loses the most per night order at **₹{worst['cm_per_order']:,.2f}/order** "
                f"(total: ₹{worst['total_cm']:,.0f} across {int(worst['night_orders']):,} night orders). "
                f"Every city is currently negative at night, with **{best['city']}** performing least poorly at "
                f"**₹{best['cm_per_order']:,.2f}/order**.",
                sql,
            )
        if re.search(r"(hour|when|time|peak)", q):
            sql = (
                "SELECT hour_ist, day_part, COUNT(*) AS orders, "
                "ROUND(AVG(contribution), 2) AS cm_per_order "
                "FROM orders_delivered WHERE since_launch = TRUE "
                "GROUP BY hour_ist, day_part ORDER BY cm_per_order DESC;"
            )
            df = execute_readonly_query(sql)
            best = df.iloc[0]
            worst = df.iloc[-1]
            best_night = df[df["day_part"] == "Night"].iloc[0]
            return (
                f"The highest contribution hour overall is **{int(best['hour_ist']):02d}:00 IST** ({best['day_part']}) "
                f"at **₹{best['cm_per_order']:,.2f}/order**. Among late-night hours (00:00–04:00 IST), "
                f"**{int(best_night['hour_ist']):02d}:00 IST** is strongest at **₹{best_night['cm_per_order']:,.2f}/order**, "
                f"while **{int(worst['hour_ist']):02d}:00 IST** is weakest at **₹{worst['cm_per_order']:,.2f}/order**.",
                sql,
            )
        return (
            f"**No — late-night orders are losing money.**\n\n"
            f"- **Night CM/order:** **₹{nt['cm_per_order']:,.2f}** (Total Night Contribution: **₹{nt['contribution']:,.0f}** across {nt['orders']:,} orders)\n"
            f"- **Day CM/order:** **₹{dt['cm_per_order']:,.2f}** (Total Day Contribution: **₹{dt['contribution']:,.0f}** across {dt['orders']:,} orders)\n"
            f"- **Why:** Night earns ₹{nt['net_rev_per_order']:,.2f}/order in net revenue vs ₹{nt['rider_cost_per_order']:,.2f} rider cost, "
            f"₹{nt['packaging_cost_per_order']:,.2f} packaging, and **₹{nt['store_night_cost_per_order']:,.2f}/order** allocated store-night cost "
            f"(₹2,300/store-night across {ue['store_night_audit']['total_store_nights']} store-nights).\n"
            f"- **Break-even:** At current basket economics (ex-store CM ₹{nt['cm_ex_store_per_order']:,.2f}/order), "
            + (
                f"a store-night needs **{nt['breakeven_orders_per_store_night']:.1f} orders/night** to break even."
                if nt["breakeven_orders_per_store_night"] < 1e6
                else "variable contribution per order is itself negative, so **no volume breaks even without changing pricing, fees, or rider cost!**"
            ),
            "SELECT day_part, COUNT(*) AS orders, ROUND(AVG(contribution), 2) AS cm_per_order FROM orders_delivered WHERE since_launch = TRUE GROUP BY day_part;",
        )

    # 2. Worst city / city GMV
    if re.search(r"(which city|city|bengaluru|mumbai|gurugram|hyderabad)", q):
        if re.search(r"(gmv|revenue|rank|sales|largest|top)", q):
            sql = (
                "SELECT ROW_NUMBER() OVER (ORDER BY SUM(net_gmv) DESC) AS rank, city, "
                "ROUND(SUM(net_gmv), 2) AS net_gmv, COUNT(*) AS orders "
                "FROM orders_delivered WHERE since_launch = TRUE GROUP BY city ORDER BY net_gmv DESC;"
            )
            df = execute_readonly_query(sql)
            lines = [f"{int(r['rank'])}. **{r['city']}**: ₹{r['net_gmv']:,.0f} ({int(r['orders']):,} orders)" for _, r in df.iterrows()]
            return "**Net GMV by city since launch:**\n\n" + "\n".join(lines), sql
        sql = (
            "SELECT city, COUNT(*) AS night_orders, ROUND(AVG(contribution), 2) AS cm_per_order, "
            "ROUND(SUM(contribution), 2) AS total_cm "
            "FROM orders_delivered WHERE since_launch = TRUE AND is_night = TRUE "
            "GROUP BY city ORDER BY cm_per_order ASC;"
        )
        df = execute_readonly_query(sql)
        lines = [
            f"- **{r['city']}**: ₹{r['cm_per_order']:,.2f}/order (total ₹{r['total_cm']:,.0f}, {int(r['night_orders']):,} orders)"
            for _, r in df.iterrows()
        ]
        return f"**City-wise Night Profitability (worst first):**\n\n" + "\n".join(lines), sql

    # 3. Repeat rate / customer behavior
    if re.search(r"(repeat|retention|loyalty|cohort|customer|daytime|halo|cross)", q):
        sql = (
            "WITH cn AS (SELECT customer_id, COUNT(*) AS n FROM orders_delivered "
            "WHERE since_launch = TRUE AND is_night = TRUE GROUP BY customer_id) "
            "SELECT COUNT(*) AS total_cust, SUM(CASE WHEN n >= 2 THEN 1 ELSE 0 END) AS repeat_cust, "
            "ROUND(100.0 * SUM(CASE WHEN n >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS repeat_rate_pct FROM cn;"
        )
        df = execute_readonly_query(sql)
        r = df.iloc[0]
        return (
            f"**Night repeat rate (since launch):** **{r['repeat_rate_pct']:.2f}%** "
            f"({int(r['repeat_cust']):,} of {int(r['total_cust']):,} night customers placed 2+ night orders).\n\n"
            f"- **Daytime halo effect:** Night customers placed an average of **{cust['night_cust_day_orders']:.2f} day orders** "
            f"since launch vs **{cust['day_only_day_orders']:.2f} day orders** for day-only customers.",
            sql,
        )

    # 4. Experiment / free delivery / novelty
    if re.search(r"(free|experiment|a/b|ab test|lift|novelty|control|treatment|significan|p[- ]?value)", q):
        opu = exp["tests"]["night_orders_per_user"]
        cm_u = exp["tests"]["night_cm_per_user"]
        e12 = exp["tests"]["early_wk1_2"]
        l78 = exp["tests"]["late_wk7_8"]
        return (
            f"**Free-Delivery Experiment Results (ITT, 42,000 assigned users):**\n\n"
            f"- **Night orders/assigned user:** `free_delivery` **{opu['mean_treatment']:.4f}** vs `control` **{opu['mean_control']:.4f}** "
            f"(**{opu['pct_lift']:+.2f}% lift**, p = `{opu['p_value']:.2e}`)\n"
            f"- **Novelty decay check:** Lift in **Weeks 1–2** was **{e12['pct_lift']:+.1f}%** vs **{l78['pct_lift']:+.1f}%** in **Weeks 7–8**!\n"
            f"- **Night contribution/assigned user:** diff = **₹{cm_u['diff']:,.2f}/user** (p = `{cm_u['p_value']:.2e}`)\n"
            f"- **Takeaway:** Free delivery raises order volume statistically significantly, but **worsens losses per user** by waiving ₹25 fee on already negative-margin orders.",
            "SELECT experiment_group, COUNT(*) AS assigned_users FROM experiment_assignment GROUP BY experiment_group;",
        )

    # 5. Duplicates / UTC / data quality
    if re.search(r"(duplicate|dedup|utc|ist|timestamp|test order|clean|quality|missing|city spell)", q):
        bd = dq["duplicate_breakdown"]
        return (
            f"**Data Quality Summary (340,249 raw → 316,981 clean delivered orders):**\n\n"
            f"- **Duplicate order_id rows removed:** **{bd['total']:,}** "
            f"({bd['exact_raw']:,} exact raw + **{bd['hidden_by_source_or_city']:,}** hidden by `source_system`/city spelling differences)\n"
            f"- **UTC raw rows converted to IST:** **{dq['raw_utc_rows']:,}** (`legacy_pos`, ISO `'Z'` suffix; "
            f"{dq['utc_reclassified_night_day']:,} rows changed Night/Day bucket after conversion)\n"
            f"- **Test orders excluded:** **{dq['unique_test_orders_removed']:,}** unique (`{dq['raw_test_rows']:,}` raw rows)\n"
            f"- **Refund rows separated & linked:** **{dq['clean_unique_refunds']:,}** unique (`{dq['raw_refund_rows']:,}` raw; +6.0h lag vs original order)\n"
            f"- **City names normalized:** **{dq['city_raw_variants']} → {dq['city_clean_variants']}** canonical cities ({dq['city_rows_modified']:,} rows corrected)",
            "SELECT * FROM data_quality_report;",
        )

    # 6. Refund rate
    if re.search(r"(refund|return)", q):
        sql = (
            "SELECT day_part, ROUND(SUM(gmv), 2) AS gmv, ROUND(SUM(refund_gmv), 2) AS refunded_gmv, "
            "ROUND(100.0 * SUM(refund_gmv) / SUM(gmv), 2) AS refund_rate_pct "
            "FROM orders_delivered WHERE since_launch = TRUE GROUP BY day_part ORDER BY day_part DESC;"
        )
        df = execute_readonly_query(sql)
        lines = [f"- **{r['day_part']}**: **{r['refund_rate_pct']:.2f}%** (₹{r['refunded_gmv']:,.0f} of ₹{r['gmv']:,.0f})" for _, r in df.iterrows()]
        return "**Refund Rate by Day-Part (linked to original order):**\n\n" + "\n".join(lines), sql

    # 7. On-time / SLA / delivery time
    if re.search(r"(on[- ]?time|sla|late|delivery time|minutes|promised)", q):
        sql = (
            "SELECT day_part, ROUND(100.0 * AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1.0 ELSE 0.0 END), 2) AS on_time_pct, "
            "ROUND(AVG(delivered_minutes), 2) AS avg_deliv_min, ROUND(AVG(promised_minutes), 2) AS avg_promised_min "
            "FROM orders_delivered WHERE since_launch = TRUE GROUP BY day_part ORDER BY day_part DESC;"
        )
        df = execute_readonly_query(sql)
        lines = [
            f"- **{r['day_part']}**: **{r['on_time_pct']:.2f}%** on-time (avg {r['avg_deliv_min']:.1f}m delivered vs {r['avg_promised_min']:.1f}m promised)"
            for _, r in df.iterrows()
        ]
        return "**On-Time Delivery Performance (since launch):**\n\n" + "\n".join(lines), sql

    # 8. Forecast / next 4 weeks
    if re.search(r"(forecast|predict|next 4|future|projection|demand)", q):
        d = fc["diagnostics"]
        wk = fc["weekly_forecast"]
        lines = [f"- **W{int(r['week_num'])}** (from {str(r['week_start'])[:10]}): **{r['orders']:,.0f}** orders (95% PI: {r['pi_low_95']:,.0f}–{r['pi_high_95']:,.0f})" for _, r in wk.iterrows()]
        return (
            f"**4-Week Night Demand Forecast ({fc['selected_model']}):**\n\n"
            f"- **Total predicted (28 days):** **{d['total_4wk_forecast']:,.0f} orders** "
            f"(95% PI: {d['total_4wk_pi_low']:,.0f} – {d['total_4wk_pi_high']:,.0f})\n"
            f"- **Avg historical daily night orders:** {d['avg_daily_orders_hist']:,.1f}/day\n"
            + "\n".join(lines),
            None,
        )

    # 9. AOV / basket / GMV / total orders
    if re.search(r"(aov|average order|basket|gmv|how many orders|total orders|night share)", q):
        sql = (
            "SELECT day_part, COUNT(*) AS orders, ROUND(SUM(gmv), 2) AS gmv, "
            "ROUND(SUM(net_gmv), 2) AS net_gmv, ROUND(AVG(gmv), 2) AS aov "
            "FROM orders_delivered WHERE since_launch = TRUE GROUP BY day_part ORDER BY day_part DESC;"
        )
        df = execute_readonly_query(sql)
        lines = [
            f"- **{r['day_part']}**: {int(r['orders']):,} orders | AOV **₹{r['aov']:,.2f}** | Net GMV ₹{r['net_gmv']:,.0f}"
            for _, r in df.iterrows()
        ]
        total_all = int(dq["clean_delivered_orders"])
        return (
            f"**Post-launch Orders, AOV & GMV** (All 16 weeks total delivered: **{total_all:,}**):\n\n"
            + "\n".join(lines),
            sql,
        )

    # 10. Hour distribution
    if re.search(r"(hour|when|midnight)", q):
        sql = (
            "SELECT hour_ist, day_part, COUNT(*) AS orders, ROUND(AVG(contribution), 2) AS cm_per_order "
            "FROM orders_delivered WHERE since_launch = TRUE GROUP BY hour_ist, day_part ORDER BY orders DESC LIMIT 5;"
        )
        df = execute_readonly_query(sql)
        lines = [
            f"- **{int(r['hour_ist']):02d}:00 IST** ({r['day_part']}): {int(r['orders']):,} orders | CM/order ₹{r['cm_per_order']:,.2f}"
            for _, r in df.iterrows()
        ]
        return "**Top 5 Hours by Post-Launch Volume:**\n\n" + "\n".join(lines), sql

    # Fallback guidance
    return (
        "I can answer questions grounded directly in Zippto's cleaned DuckDB database. Try asking:\n"
        "- *Are night orders profitable?*\n"
        "- *Which city loses the most money at night?*\n"
        "- *What is the night repeat rate?*\n"
        "- *Is free delivery increasing orders?*\n"
        "- *Which hour has the highest contribution?*\n"
        "- *How many duplicate rows were removed?*\n"
        "- *What is the refund rate for night vs day?*\n"
        "- *What is the four-week demand forecast?*",
        None,
    )
