# 🦉 Zippto Night Owl — Unit Economics & Experiment Analysis

**Business Question:** Are Zippto's midnight-to-4 AM orders making or losing money, and does waiving the ₹25 delivery fee build a profitable habit?

## Executive Verdict

**End the blanket ₹0 night delivery fee immediately, and keep Night Owl active selectively by city.** While night orders are **variable-margin positive (+₹48.71 CM1/order)**, allocating the fixed night store cost (₹2,300/store/night across 16 night-enabled stores and 56 calendar nights, including zero-order store-nights) pushes night delivery to **−₹21.52 CM2/order**. In the A/B test, waiving the ₹25 delivery fee produced a **novelty spike (+36.57% in W1)** that decayed to **−0.03% by W8**, while eroding **−₹24.73 CM1/order** and **−₹14.16 CM2/assigned user** across all hours.

## Deliverables

* **Live Dashboard (Streamlit):** `[Paste Streamlit Community Cloud URL here after deploying]`
* **1-Page CFO Memo & Report:** `report/cfo_memo.pdf`
* **Report:** `report/report.md`
* **Analysis Notebooks:**
  * `notebooks/01_data_quality.ipynb` (M1: cleaning & UTC→IST standardization)
  * `notebooks/02_unit_economics_and_12q.ipynb` (M2 & M3: unit economics & 12 business questions)
  * `notebooks/03_experiment_and_bonus.ipynb` (M4 & Bonus: A/B test, novelty decay, daytime halo, 4-week forecast)
* **SQL Queries & Reproducible Runner:**
  * `sql/12_business_questions.sql`
  * `sql/run_sql_check.py` (DuckDB setup & verification script)
* **Dashboard App:** `app/dashboard.py`
* **Dependencies:** `requirements.txt`

## Summary of Key Findings

| Metric / Analysis | Result |
| :--- | :--- |
| **Delivered Orders (16 Weeks)** | **316,981** (3,702 duplicates & 900 test rows removed; 102,224 UTC rows converted to IST) |
| **Net GMV (Post-Launch, Linked Refunds)** | **Bengaluru:** ₹3,21,23,771.74 · **Mumbai:** ₹2,91,64,027.49 · **Gurugram:** ₹1,70,17,372.66 · **Hyderabad:** ₹1,68,15,852.52 |
| **Night Order Share (Since Sep 28)** | **16.89%** (29,343 / 173,726) |
| **AOV (Night vs. Day)** | **₹475.08** (Night) vs. **₹575.30** (Day) |
| **On-Time % (Night vs. Day)** | **80.31%** (Night) vs. **66.58%** (Day) |
| **Night Repeat Rate** | **85.72%** (7,687 / 8,968 night buyers placed 2+ orders) |
| **Refund Rate (Night vs. Day)** | **2.72%** (Night) vs. **1.81%** (Day) *(linked to original order via `-R` suffix removal)* |
| **CM / Order (Since Launch)** | **−₹21.52** (Night CM2 incl. 0-order store-nights) vs. **+₹97.17** (Day) |
| **Most Negative City (Night CM2)** | **Hyderabad (−₹52.14/order)**; Gurugram (−₹50.65), Mumbai (−₹9.41), Bengaluru (−₹1.77) |
| **A/B Test Lift (Night Orders/User)** | **+14.85%** overall (0.7467 vs. 0.6501), decaying from **+36.57% (W1)** to **−0.03% (W8)** |
| **Daytime Halo Effect (Bonus DiD)** | **−0.053 day orders/user** (*p* = 0.0889, not statistically significant) |
| **4-Week Night Forecast (Bonus)** | **−51.61 orders/week** trend (*R*² = 0.705) — W9: ~3,436 · W10: ~3,384 · W11: ~3,332 · W12: ~3,281 |

## AI Judgment Log (M7)

* **Where AI helped:** Accelerated initial data profiling across 7 raw files (340,249 rows in `orders.csv`), city standardization, UTC→IST conversion (102,224 rows), SRM/Welch's t-test/novelty breakdown, and Streamlit dashboard scaffolding.
* **How we checked it:** Verified exact row-count reconciliation (`340,249` raw − `1,133` exact dupes − `2,569` ID dupes − `900` test − `10,005` refunds − `8,661` cancelled = `316,981` delivered) and cross-verified every Q1–Q12 metric in DuckDB against Pandas and `cost_sheet.json`.
* **One place AI was wrong:** The first AI-written SQL classified refunds by the refund row instead of the original order, giving refund rates of 3.71% night and 1.66% day. Linking refunds to their orders gives **2.72% and 1.81%**.

## Repository Structure

```text
zippto_night_owl_v1/
├── app/
│   └── dashboard.py
├── data/
│   ├── orders.csv
│   ├── cost_sheet.json
│   ├── cost_rider_by_hour.csv
│   ├── customers.csv
│   ├── experiment_assignment.csv
│   ├── riders.csv
│   └── stores.csv
├── notebooks/
│   ├── 01_data_quality.ipynb
│   ├── 02_unit_economics_and_12q.ipynb
│   └── 03_experiment_and_bonus.ipynb
├── report/
│   └── cfo_memo.pdf
├── sql/
│   ├── 12_business_questions.sql
│   └── run_sql_check.py
├── README.md
└── requirements.txt
```

## How to Run Locally

```bash
git clone https://github.com/manvi-bit-tech/zippto-night-owl.git
cd zippto-night-owl
python -m pip install -r requirements.txt
jupyter nbconvert --to notebook --execute --inplace notebooks/01_data_quality.ipynb   # creates data/orders_clean.csv
python sql/run_sql_check.py
python -m streamlit run app/dashboard.py
```