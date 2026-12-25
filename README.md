# 🦉 Zippto Night Owl — Data Analytics & Gen AI Dashboard

> **Business Question:** *Are Zippto Night Owl late-night orders (00:00–04:00 IST) making or losing money?*

**Answer:** **No — late-night orders currently lose ₹24.36/order (₹-714,893 total over 8 post-launch weeks)** versus **₹+94.88/order** during the day. Ending the free-delivery subsidy (whose headline **+14.86%** lift decayed to **-0.03%** by Week 8) and consolidating Gurugram & Hyderabad from 4 → 2 night-enabled dark stores puts the program on a clear path to profitability.

---

## Key Highlights

- **100% Real Data & Verified SQL:** 340,249 raw rows → **316,981** clean delivered orders across 16 weeks (`03 Aug – 22 Nov 2026 IST`).
- **Two Major Data Traps Caught:**
  1. Naive `drop_duplicates()` catches only **1,133** duplicates; normalizing city spellings + converting **102,224** `legacy_pos` UTC rows to IST first uncovers all **3,702** duplicate `order_id` rows (**+2,569 hidden duplicates**).
  2. All **10,005** refund rows carry timestamps shifted **+6.0 hours** after their original order — linking by base `order_id` prevents misclassifying 2,946 evening refunds as night orders.
- **Textbook Novelty Decay:** Free delivery lifted night orders/user by **+36.6%** in Week 1, collapsing to **-0.03%** in Week 8 (*p* = 0.994), while hurting Night CM/order from **₹-11.17** (`control`) to **₹-35.74** (`free_delivery`).
- **Premium Streamlit BI Suite (8 Pages):** Executive Overview, Data Quality, Unit Economics, Experiment Analysis, Customer Insights, 4-Week Demand Forecast, Ask the Data (zero-API-key SQL-grounded assistant), and read-only DuckDB SQL Explorer.

---

## Official 12 Business Questions Summary

See [`reports/answer_table.csv`](reports/answer_table.csv) for exact SQL queries and interpretations.

| # | Metric | Verified Answer |
|---|---|---|
| Q1 | Delivered orders (all 16 weeks) | **316,981** |
| Q2 | Net GMV by city (post-launch) | **#1 Bengaluru ₹3.21 Cr \| #2 Mumbai ₹2.92 Cr \| #3 Gurugram ₹1.70 Cr \| #4 Hyderabad ₹1.68 Cr** |
| Q3 | Night order share | **16.89%** (29,343 / 173,726) |
| Q4 | AOV (Night vs Day) | **Night ₹475.08 \| Day ₹575.30** |
| Q5 | On-time % | **Night 80.31% \| Day 66.58%** |
| Q6 | Contribution margin / order | **Night ₹-24.36 \| Day ₹+94.88** |
| Q7 | Worst city (night CM/order) | **Hyderabad (₹-54.67/order)** |
| Q8 | Night repeat rate | **85.72%** (7,687 / 8,968 customers) |
| Q9 | Refund rate (Night vs Day) | **Night 2.72% \| Day 1.81%** |
| Q10 | Duplicates removed | **3,702** (1,133 exact + 2,569 hidden) |
| Q11 | Raw UTC rows | **102,224** (`legacy_pos`, ISO `'Z'`) |
| Q12 | Experiment lift (orders/user) | **0.7467 vs 0.6501 (+14.86% overall; W8: -0.03%)** |

---

## Project Architecture

```text
Zippto_Night_Owl/
├── data/
│   ├── raw/                  # Original raw files (never modified)
│   └── processed/            # Parquet outputs & DuckDB database
├── src/                      # Modular ETL, SQL, economics, stats, ML, AI & PDF
├── sql/                      # All 12 business Qs + DQ, UE, Experiment SQL files
├── dashboard/                # Custom dark-navy Streamlit SaaS BI app (8 pages)
│   ├── app.py
│   ├── pages/
│   ├── components/
│   └── styles/custom.css
├── reports/                  # answer_table.csv, cfo_memo.md, ai_judgment.md, final_report.pdf
├── outputs/charts/           # Exported high-res analytical charts
├── notebooks/                # exploratory_analysis.ipynb
├── tests/                    # Pytest suite (cleaning, SQL cross-checks, margin, experiment)
├── main.py                   # End-to-end pipeline runner
└── requirements.txt
```

---

## Quick Start (Windows PowerShell)

```powershell
cd Zippto_Night_Owl
python -m venv --system-site-packages .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 1. Run full ETL, DuckDB SQL, modeling & PDF report pipeline
.\.venv\Scripts\python.exe -c "from main import run_pipeline; run_pipeline(generate_reports=True)"

# 2. Run automated test suite
.\.venv\Scripts\pytest.exe -v

# 3. Launch the Streamlit dashboard
.\.venv\Scripts\python.exe -m streamlit run dashboard/app.py
```

---

## Dataset Sharing Note
Raw competition CSVs (`orders.csv`, `customers.csv`, `experiment_assignment.csv`, etc.) are excluded from Git via `.gitignore` to respect dataset distribution rules. Place the dataset files in `data/raw/` before running `main.py`.
