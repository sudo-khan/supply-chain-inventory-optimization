# Multi-Echelon Supply Chain & Inventory Optimization

[![CI](https://github.com/sudo-khan/supply-chain-inventory-optimization/actions/workflows/ci.yml/badge.svg)](https://github.com/sudo-khan/supply-chain-inventory-optimization/actions/workflows/ci.yml)

## Problem Statement
Multi-echelon retail distribution networks frequently suffer from asymmetric inventory costs: setting static reorder points (ROPs) from promised supplier lead times ignores both demand seasonality and supplier lead-time volatility, triggering recurring stockouts on high-margin Class-A SKUs while tying up working capital elsewhere.

This end-to-end analytics engineering and modeling pipeline simulates **36,500** daily warehouse-SKU inventory records and **3,281** purchase orders across **4 regional warehouses**, **6 global suppliers**, and **25 SKUs**, validates all tables via pre-load data contracts, loads a PostgreSQL star schema for CTE/window-function analytics, benchmarks three time-series demand forecasting models on a strict chronological holdout, and solves for stochastic safety stock and reorder points.

## Executive Dashboard
![Multi-Echelon Supply Chain & Inventory Optimization Dashboard](supply_chain_dashboard.png)

## Architecture & Pipeline Layers
1. **Multi-Table Synthetic Data Engine (`src/generate_supply_chain_data.py`):** Simulates 365 days of multi-echelon demand (trend, annual & Q4 seasonality, weekday/weekend cycles, promotions), stochastic overseas supplier delays, port disruptions, partial fills, and legacy ROP replenishment across 5 relational tables.
2. **Pre-Load Data Contracts (`tests/test_supply_chain_contracts.py`):** Automated assertion gates validating primary/composite keys, foreign-key referential integrity, zero unexpected nulls, positive margins (`unit_price_usd > unit_cost_usd`), `received_qty <= ordered_qty`, and exact daily demand balance (`units_sold + stockout_units == demand_units`).
3. **PostgreSQL Star Schema & Analytical SQL (`sql/schema.sql`, `sql/metrics.sql`):** Enforces relational integrity and runs 4 modular SQL models using CTEs and window functions (`LAG`, `LEAD`, `ROW_NUMBER`, `SUM() OVER`) for monthly fill-rate/stockout momentum, supplier OTIF & lead-time std dev ranking, ABC SKU revenue concentration, and warehouse carrying efficiency.
4. **Demand Forecasting & Stochastic Safety Stock Optimization (`src/optimize_inventory.py`):** Evaluates **HistGradientBoosting**, **Ridge Regression**, and **Seasonal Naive (Lag-7)** on a chronological 70-day holdout with strictly train-fitted preprocessing pipelines, computes stochastic safety stock ($SS = z\sqrt{\bar{L}\sigma_D^2 + \bar{D}^2\sigma_L^2}$), exports optimization tables, and generates the 300 DPI executive dashboard.

## Key Findings (Verified Run Outputs)
* **Forecast Accuracy (70-Day Chronological Holdout):** `HistGradientBoosting` achieved **MAE 5.275 / RMSE 7.244 / MAPE 19.52%**, outperforming `Ridge Regression` (**MAE 5.651 / RMSE 7.600**) and beating the `Seasonal Naive (Lag-7)` baseline (**MAE 6.665 / RMSE 9.016**) by **19.7% on RMSE**.
* **Supplier Lead-Time Risk Concentration:** Overseas electronics suppliers drove the highest lead-time volatility — **Pacific Rim Components** averaged **22.78 days** vs. 18.0 promised (**+4.78d delay, 5.77d std dev, 0.00% OTIF**) and **Shenzhen MicroTech Ltd** averaged **21.13 days** vs. 16.0 promised (**+5.13d delay, 5.11d std dev, 0.55% OTIF**), compared to domestic **Heartland Industrial Co** (**5.39d avg, 1.02d std dev**).
* **ABC Stockout Exposure:** Network-wide stockout costs totaled **\$13,830,822.70** vs. **\$532,262.93** in annual holding costs. The top 3 Class-A Electronics SKUs alone (`ELE-01` **\$2.44M**, `ELE-05` **\$1.99M**, `ELE-02` **\$1.83M**) accounted for **45.2%** of total network stockout cost.
* **Regional Bottleneck:** `WH-WE` (West) incurred the highest stockout cost (**\$3,995,774.17**, **28.89%** share, **89.18%** fill rate), followed by `WH-NE` (**\$3,703,283.12**, **26.78%** share).
* **Stochastic ROP Financial Impact:** Updating reorder points to absorb observed lead-time variance projects **\$11,341,274.60** in annual stockout savings against **\$254,750.68** in incremental carrying cost — a **\$11,086,523.92** projected annual net benefit.

## Repository Structure
```text
.
├── .github/workflows/ci.yml              # Automated pipeline & pytest CI
├── data/
│   ├── dim_warehouses.csv                # 4 regional distribution centers
│   ├── dim_suppliers.csv                 # 6 global suppliers & SLA terms
│   ├── dim_skus.csv                      # 25 SKUs across 5 categories
│   ├── fact_purchase_orders.csv          # 3,281 PO shipments & actual lead times
│   ├── fact_daily_inventory.csv          # 36,500 daily inventory & stockout rows
│   ├── forecast_model_comparison.csv     # Holdout MAE, RMSE & MAPE benchmark
│   ├── supplier_performance_summary.csv  # Observed lead-time std dev & OTIF
│   └── sku_safety_stock_policy.csv       # Legacy vs. stochastic ROP & net benefit
├── sql/
│   ├── schema.sql                        # PostgreSQL star-schema DDL & constraints
│   └── metrics.sql                       # CTE & window-function SQL models
├── src/
│   ├── generate_supply_chain_data.py     # Multi-echelon supply chain simulator
│   └── optimize_inventory.py             # Forecasting, safety stock & 4-panel dashboard
├── tests/
│   └── test_supply_chain_contracts.py    # Pre-load PK, FK & balance contracts
├── supply_chain_dashboard.png            # 300 DPI executive dashboard
├── requirements.txt
├── LICENSE
└── README.md
```

## How to Run Locally
```bash
git clone https://github.com/sudo-khan/supply-chain-inventory-optimization.git
cd supply-chain-inventory-optimization
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 1. Generate data & validate pre-load contracts
python src/generate_supply_chain_data.py
pytest -v

# 2. Load into PostgreSQL and run analytical SQL models
psql --pset=pager=off -d <your_db> -f sql/schema.sql
psql --pset=pager=off -d <your_db> -c "\copy dim_warehouses FROM 'data/dim_warehouses.csv' CSV HEADER;" \
  -c "\copy dim_suppliers FROM 'data/dim_suppliers.csv' CSV HEADER;" \
  -c "\copy dim_skus FROM 'data/dim_skus.csv' CSV HEADER;" \
  -c "\copy fact_purchase_orders FROM 'data/fact_purchase_orders.csv' CSV HEADER;" \
  -c "\copy fact_daily_inventory FROM 'data/fact_daily_inventory.csv' CSV HEADER;"
psql --pset=pager=off -d <your_db> -f sql/metrics.sql

# 3. Run forecasting, safety stock optimization & generate dashboard
python src/optimize_inventory.py
```
