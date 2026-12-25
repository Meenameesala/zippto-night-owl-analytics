# AI Judgment & Human Verification Log

## Where AI Accelerated Development
- Rapidly scaffolded the modular Python architecture (`src/`, `sql/`, `dashboard/`, `tests/`), DuckDB SQL queries, Plotly/Matplotlib visualizations, and ReportLab PDF pipeline.
- Designed the complete `store_nights` cross-join grid (16 stores × 56 nights = 896 store-nights) and statistical testing suite (SRM, chi-square balance, Welch t-tests, bootstrap CIs, Mann-Whitney U, and weekly novelty decay).
- Created a responsive, zero-API-key dark-navy Streamlit BI suite with 8 pages and a read-only SQL guard.

## How AI-Generated Code & Queries Were Validated
1. **Cross-engine reconciliation:** Every single metric in the 12-question answer table was computed twice — once in DuckDB SQL (`sql/business_questions.sql`) and independently in pure Pandas (`compute_python_crosschecks`) — and verified via automated `pytest` assertions.
2. **Data integrity assertions:** 12 automated validation checks (`src/data_validation.py`) confirmed zero duplicate `order_id`s, zero test rows, 100% FK integrity, 0 pre-launch delivered night orders, 100% refund linkage, and exact refund GMV conservation.
3. **Raw-data inspection before trusting assumptions:** We inspected distributions of timestamps, `source_system`, refund lag, partial refund ratios, and weekly experiment slices *before* accepting headline summaries.

## Real Mistakes Caught During Development (Never Fabricated)

### Mistake #1 — Naive Exact Deduplication Misses Hidden Cross-System Duplicates
- **What happened initially:** Running a standard `orders.drop_duplicates()` check flagged only **1,133** duplicate rows in `orders.csv`.
- **How it was discovered:** Comparing `orders.duplicated()` against `orders.duplicated(subset=["order_id"])` exposed a gap of **2,569** rows! Inspecting sample pairs (e.g., `O0000129`) revealed the *exact same order* ingested once from `app` (IST, e.g. `2026-08-03 07:09:24`, city `mumbai `) and once from `legacy_pos` (UTC, `2026-08-03T01:39:24Z`, city `Mumbai`).
- **Fix:** Normalized city spellings **and** converted UTC→IST *first*, verified business-column equality across all 3,702 pairs, and only then deduplicated deterministically on `order_id` — increasing duplicates removed from **1,133 → 3,702**.

### Mistake #2 — Headline Metric Trap & PowerShell Verification Bugs
- **What happened:**
  1. Looking only at the 8-week aggregate experiment lift (**+14.86%**) makes free delivery appear successful; slicing weekly revealed lift collapsed from **+36.6% (W1)** to **-0.03% (W8)**!
  2. During ad-hoc CLI scenario checks on Windows PowerShell 5.1, inline `python -c` scripts containing nested quotes threw `SyntaxError` twice before we switched to standalone scripts and checked exact numerical outputs.
- **Fix:** Always slice time-series experiments by week for novelty decay, run complex validation via saved Python scripts rather than fragile shell one-liners, and verify every metric against unit economics (`control` at ₹25 fee vs `free_delivery` at ₹0).

### Mistake #3 — Refund Timestamp Misattribution Risk
- **What was discovered:** Early inspection found **1,473** "night" rows *before* launch and **640** "night" rows at `night_enabled=False` stores. Rather than deleting them blindly as corrupted records, we cross-checked their `status` and lag: **100%** were `REFUNDED` rows stamped **exactly +6.0 hours** after evening orders (pushing 18:00–22:00 IST into 00:00–04:00 IST).
- **Fix:** Separated refunds, linked each `-R` row to its original `DELIVERED` order via `order_id`, and attributed refund GMV to the **original order's** date, hour, and day-part.

## Why Human Verification Matters
Automated code generation is fast at writing syntactically valid SQL and Python — but *silent semantic errors* (like keeping 2,569 hidden duplicates, dropping zero-order store-nights, misattributing +6h shifted refunds, or cheering an aggregate +14.86% lift that decayed to zero in Week 8) pass without runtime exceptions. Business intuition and rigorous data audits are what turn code into trustworthy decisions.
