# CFO Decision Memo — Zippto Night Owl

**To:** Chief Financial Officer, Zippto  
**From:** Analytics & Strategy Team  
**Date:** 25 December 2026  
**Subject:** Night Delivery (00:00–04:00 IST) Profitability, Free-Delivery Verdict & Expansion Call

---

## Executive Decision

1. **Continue night delivery?** **SELECTIVELY — YES in Bengaluru & Mumbai; CONSOLIDATE in Gurugram & Hyderabad.** Do **not** kill the program outright, and do **not** run 4 night stores per city everywhere.
2. **Continue free night delivery?** **NO — END IT IMMEDIATELY.** The +14.86% headline lift is pure novelty decay and vanished completely by Week 8 (-0.03%).
3. **Expand into more cities?** **NO — PAUSE expansion** until unit economics hit positive contribution at steady state (≥39–40 orders/store-night at a ₹25 delivery fee).

---

## Three Core Evidence Points

### 1. Night Orders Are Currently Loss-Making, Driven by Low Density & Fee Waivers
- Across 8 post-launch weeks (28 Sep – 22 Nov 2026), **29,343 night orders** (16.89% share) generated **₹-714,893** in total contribution (**₹-24.36/order**) vs **₹94.88/order** during the day (**₹13,699,482** total).
- Night suffers lower baskets (**₹475.08** vs ₹575.30 day), higher rider cost (**₹58** vs ₹34), higher refund rate (**2.72%** vs 1.81%), and **₹20.61 lakh** in fixed night store overhead (16 stores × 56 nights × ₹2,300; 0 zero-order store-nights).
- At **₹25 delivery fee (`control` group only)**, ex-store variable margin jumps from **₹45.87** to **~₹59/order**, dropping break-even from **50.1 → ~39 orders/store-night**.

| City | Blended Night CM/Order | Control-Only (₹25 fee) CM/Order | Avg Orders / Store-Night |
|---|---:|---:|---:|
| Bengaluru | ₹-4.69 | ₹7.57 | 45.0 |
| Mumbai | ₹-12.34 | ₹1.33 | 40.1 |
| Gurugram | ₹-53.49 | ₹-40.16 | 23.4 |
| Hyderabad | ₹-54.67 | ₹-40.42 | 22.6 |

- **Hyderabad (₹-54.67/order)** and **Gurugram (₹-53.49/order)** generate **77.9%** of total night losses (₹-556,922 of ₹-714,893). Bengaluru is **already profitable** in `control` (**₹+7.57/order**).

### 2. Free Delivery Lift Is Pure Novelty Decay That Worsens Cash Burn
- Over 8 weeks (42,000 assigned users, balanced SRM *p* = 0.339), `free_delivery` achieved **0.7467** vs **0.6501** night orders/user (**+14.85%**, *p* = 1.66e-10).
- **Weekly lift collapsed monotonically:** Week 1 (**+36.6%**) → Week 2 (**+27.2%**) → Weeks 3–6 (**+10% to +14%**) → Week 7 (**+7.5%**, NS) → **Week 8 (-0.03%, *p* = 0.994)**.
- Weeks 1–2 lift was **+31.90%** vs **+3.67%** (*p* = 0.229) in Weeks 7–8.
- Meanwhile, waiving the ₹25 fee pushed Night CM/order from **₹-11.17** to **₹-35.74** (overall CM/user: **₹-19.43** night, **₹-14.45** total, *p* < 0.0001).

### 3. Strong Night Repeat Habit, But No Daytime Halo
- **85.72%** of night triers (7,687 of 8,968) placed 2+ night orders in 8 weeks — proving real late-night demand exists.
- However, night adopters did **not** boost daytime ordering (pre→post delta **-0.01** day orders vs **+0.24** for day-only customers), so losses cannot be justified as daytime customer acquisition.

---

## Key Risks & 90-Day Action Plan

**Risks:** (1) Consolidating dark stores in Gurugram/Hyderabad (4 → 2 stores) may lengthen delivery distance and dent the 80.3% on-time SLA; (2) Removing free delivery could temporarily trigger churn among price-sensitive users accustomed to ₹0 fees; (3) Longer post-launch horizon is needed beyond 8 weeks.

**Recommendations:**
1. **Day 1 — Restore ₹25 night delivery fee** (saves ~₹3.4 lakh/8 wks in direct fee leakage with near-zero Week-8 volume loss). Optionally test **free delivery above ₹599** to lift AOV.
2. **Days 15–30 — Consolidate Gurugram & Hyderabad from 4 → 2 night-enabled dark stores**, doubling orders/store-night from ~22 to ~43 (estimated swing of **~₹+5.1 lakh per 8 weeks** toward profitability, subject to SLA monitoring).
3. **Days 30–90 — Optimize basket & refunds** (late-night combo bundles targeting ₹550+ AOV; root-cause audit of night refunds at 2.72% vs 1.81% day). Revisit new-city expansion only after 2 consecutive profitable months.
