# Zippto Night Owl — Final Business Analytics Report

**Business Question:** *Are late-night orders (00:00–04:00 IST) making or losing money?*  
**Reporting Period:** 3 August 2026 – 22 November 2026 IST (16 weeks; Night launched Week 9 on 28 Sep 2026)  
**Headline Verdict:** **No — Night orders lose ₹24.36/order (total ₹-714,893 over 8 weeks)**, vs **₹+94.88/order** during the day.

---

## 1. Data Quality Audit Summary

| Data Quality Issue | Raw Count | Rows Affected | Cleaning Action | Final Count |
|---|---:|---:|---|---:|
| Duplicate order rows (normalized order_id) | 3,702 | 3,702 | Converted UTC→IST & normalized city first, then removed 3,702 duplicate order_id rows (1,133 exact raw + 2,569 hidden by source_system/city spelling) | 0 |
| Mixed UTC & IST timestamps (legacy_pos) | 102,224 | 102,224 | Identified via source_system='legacy_pos' & ISO 'Z' suffix; converted UTC→IST (+05:30). 17,710 UTC rows changed Night/Day bucket after conversion | 0 |
| Inconsistent city spellings / casing / whitespace | 13 | 102,359 | Mapped 13 raw variants (Bangalore/BLR/bengaluru, Bombay/mumbai, Gurgaon/gurugram, Hyd/hyderabad) to 4 canonical cities | 0 |
| Test / QA orders (is_test=True, C_TEST_QA) | 917 | 900 | Excluded 900 unique test orders (917 raw incl. 17 duplicate test rows) from business metrics | 0 |
| Negative refund rows (status=REFUNDED, -R suffix) | 10,128 | 10,005 | Separated 10,005 unique refund rows (avg +6.0h lag vs original order), linked to original DELIVERED order_id; kept separate to prevent double counting | 0 |
| Cancelled orders (status=CANCELLED) | 8,793 | 8,661 | Excluded 8,661 unique non-test cancelled orders from delivered metrics; preserved in cancelled_clean table for funnel audit | 0 |
| Missing delivered_minutes | 18,921 | 18,921 | Verified all missing delivered_minutes occur strictly on CANCELLED/REFUNDED rows | 0 |
| Missing promo_code | 280,899 | 280,899 | Expected nulls (no promo applied); retained raw NULL and created promo_code_clean='NONE' | 0 |
| Broken foreign keys (customers/stores/riders/experiment) | 917 | 0 | C_TEST_QA rows removed with test orders; verified 100% FK integrity on non-test orders | 0 |
| Order city vs Store city mismatch | 0 | 0 | Cross-checked normalized order city against stores.csv canonical city | 0 |
| Invalid numeric values on delivered orders | 0 | 0 | Checked GMV>0, discount<=GMV, delivered_minutes>0 across all delivered orders | 0 |

---

## 2. Official 12 Business Questions & Answers

| Q# | Business Question | Verified Answer |
|---|---|---|
| Q1 | How many delivered orders are there after cleaning (all 16 weeks)? | 316,981 delivered orders |
| Q2 | What is the net GMV (GMV minus refunds) by city since launch? Rank the cities. | #1 Bengaluru: ₹32,123,771.74 | #2 Mumbai: ₹29,164,027.49 | #3 Gurugram: ₹17,017,372.66 | #4 Hyderabad: ₹16,815,852.52 |
| Q3 | What share of orders since launch are night orders (%)? | 16.89% (29,343 of 173,726 orders) |
| Q4 | What is the average order value (GMV) of night orders and of day orders since launch? | Night: ₹475.08 | Day: ₹575.30 |
| Q5 | What is the on-time % (delivered within promised minutes) for night and day since launch? | Night: 80.31% | Day: 66.58% |
| Q6 | What is the contribution margin per order for night and day since launch (incl. store-nights with zero orders)? | Night: ₹-24.36/order | Day: ₹94.88/order (pre-refund CM: Night ₹-21.52 | Day ₹97.17) |
| Q7 | Which city has the most negative contribution margin per night order? | Hyderabad (₹-54.67 per night order) |
| Q8 | What is the night repeat rate (2+ night orders / 1+ night order customers since launch)? | 85.72% (7,687 of 8,968 customers) |
| Q9 | What is the refund rate (refunded GMV as % of GMV) for night and day since launch? | Night: 2.72% | Day: 1.81% |
| Q10 | How many duplicate order rows did you remove? | 3,702 duplicate order_id rows (1,133 exact raw + 2,569 hidden by source/city) |
| Q11 | How many raw rows have timestamps stamped in UTC? | 102,224 raw rows (100% legacy_pos / ISO 'Z' suffix) |
| Q12 | Experiment: night orders per assigned user in free_delivery vs control since launch, and % lift? | free_delivery: 0.7467 | control: 0.6501 | Lift: +14.86% |

---

## 3. Unit Economics Summary (Post-Launch, W09–W16)

- **Night:** 29,343 orders | AOV ₹475.08 | Net Rev/ord ₹110.87 | Rider ₹58.00 | Pack ₹7.00 | Store-Night ₹70.23 | **CM/ord ₹-24.36** (Total **₹-714,893**)
- **Day:** 144,383 orders | AOV ₹575.30 | Net Rev/ord ₹136.69 | Rider ₹34.81 | Pack ₹7.00 | Store-Night ₹0.00 | **CM/ord ₹94.88** (Total **₹13,699,482**)
- **Break-even (blended fee):** 50.1 orders/store-night (vs actual 32.7).
- **Break-even (₹25 fee, no subsidy):** ~39 orders/store-night — Bengaluru already hits +₹7.57/order in `control`.

---

## 4. Experiment Analysis (Free Delivery vs Control)

- **Assigned users:** 21,098 `free_delivery` vs 20,902 `control` (SRM *p* = 0.339).
- **Primary KPI (ITT):** 0.7467 vs 0.6501 (**+14.85%**, *p* = 1.66e-10).
- **Novelty decay:** Early Weeks 1–2 lift **+31.90%** → Late Weeks 7–8 lift **+3.67%** (*p* = 0.229); Week 8 alone was **-0.03%**.
- **Night CM/assigned user diff:** **₹-19.43/user** (*p* = 5.10e-166).

---

## 5. Customer Insights & 4-Week Demand Forecast

- **Night Repeat Rate:** **85.72%** (7,687 / 8,968 customers).
- **Daytime Halo:** Night adopters changed day orders by **-0.01** vs **+0.24** for day-only customers — no incremental daytime lift.
- **4-Week Forecast (OLS (Trend + Day-of-Week)):** **13,433 orders** (95% PI: 13,169–13,697), holdout MAPE **4.61%**.

---

## 6. See Also
- One-page executive memo: `reports/cfo_memo.md`
- AI verification log: `reports/ai_judgment.md`
- Complete SQL + answers CSV: `reports/answer_table.csv`
- Full PDF presentation: `reports/final_report.pdf`
