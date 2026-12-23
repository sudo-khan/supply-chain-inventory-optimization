from datetime import datetime, timedelta
from pathlib import Path
import numpy as np
import pandas as pd


def main() -> None:
    rng = np.random.default_rng(101)
    data_dir = Path("data")
    data_dir.mkdir(parents=True, exist_ok=True)

    # 1. Dimension: Warehouses (Multi-Echelon Regional Nodes)
    warehouses = [
        {"warehouse_id": 1, "warehouse_code": "WH-NE", "region": "Northeast", "storage_capacity_units": 65000, "holding_cost_mult": 1.15},
        {"warehouse_id": 2, "warehouse_code": "WH-MW", "region": "Midwest", "storage_capacity_units": 55000, "holding_cost_mult": 0.95},
        {"warehouse_id": 3, "warehouse_code": "WH-SO", "region": "South", "storage_capacity_units": 60000, "holding_cost_mult": 1.00},
        {"warehouse_id": 4, "warehouse_code": "WH-WE", "region": "West", "storage_capacity_units": 70000, "holding_cost_mult": 1.20},
    ]
    df_wh = pd.DataFrame(warehouses)
    df_wh.to_csv(data_dir / "dim_warehouses.csv", index=False)

    # 2. Dimension: Suppliers (Varied Lead-Time Reliability)
    suppliers = [
        {"supplier_id": 101, "supplier_name": "Apex Precision Mfg", "country": "Germany", "promised_lead_days": 10, "actual_lead_mean": 10.6, "actual_lead_std": 1.4, "fill_rate_base": 0.985, "freight_per_unit_usd": 3.40},
        {"supplier_id": 102, "supplier_name": "Pacific Rim Components", "country": "Vietnam", "promised_lead_days": 18, "actual_lead_mean": 22.4, "actual_lead_std": 5.2, "fill_rate_base": 0.920, "freight_per_unit_usd": 2.10},
        {"supplier_id": 103, "supplier_name": "Heartland Industrial Co", "country": "USA", "promised_lead_days": 5, "actual_lead_mean": 5.4, "actual_lead_std": 0.9, "fill_rate_base": 0.990, "freight_per_unit_usd": 1.85},
        {"supplier_id": 104, "supplier_name": "Shenzhen MicroTech Ltd", "country": "China", "promised_lead_days": 16, "actual_lead_mean": 20.8, "actual_lead_std": 4.8, "fill_rate_base": 0.935, "freight_per_unit_usd": 2.30},
        {"supplier_id": 105, "supplier_name": "Monterrey Logistics Mfg", "country": "Mexico", "promised_lead_days": 8, "actual_lead_mean": 9.3, "actual_lead_std": 2.1, "fill_rate_base": 0.965, "freight_per_unit_usd": 2.05},
        {"supplier_id": 106, "supplier_name": "Nordic MedSupply AB", "country": "Sweden", "promised_lead_days": 12, "actual_lead_mean": 12.8, "actual_lead_std": 1.7, "fill_rate_base": 0.980, "freight_per_unit_usd": 4.10},
    ]
    df_sup = pd.DataFrame(suppliers)
    df_sup.to_csv(data_dir / "dim_suppliers.csv", index=False)

    # 3. Dimension: SKUs (25 SKUs across 5 categories)
    categories = [
        ("Electronics", [102, 104], (85, 240), (1.42, 1.65), 0.24, 0.97, (14, 34)),
        ("Industrial Parts", [101, 103], (45, 160), (1.38, 1.58), 0.20, 0.95, (10, 26)),
        ("Medical Supplies", [106, 101], (60, 210), (1.45, 1.72), 0.22, 0.99, (12, 28)),
        ("Home & Kitchen", [105, 102], (22, 85), (1.48, 1.80), 0.26, 0.92, (20, 48)),
        ("Apparel", [105, 104], (18, 65), (1.60, 2.05), 0.30, 0.90, (24, 55)),
    ]
    skus = []
    sku_id = 1001
    for cat_name, sup_pool, cost_rng, margin_rng, hold_rate, svc_lvl, dem_rng in categories:
        for idx in range(1, 6):
            unit_cost = round(float(rng.uniform(*cost_rng)), 2)
            unit_price = round(unit_cost * float(rng.uniform(*margin_rng)), 2)
            base_daily_demand = round(float(rng.uniform(*dem_rng)), 1)
            skus.append({
                "sku_id": sku_id,
                "sku_code": f"{cat_name[:3].upper()}-{idx:02d}",
                "category": cat_name,
                "supplier_id": int(rng.choice(sup_pool)),
                "unit_cost_usd": unit_cost,
                "unit_price_usd": unit_price,
                "annual_holding_rate": hold_rate,
                "service_level_target": svc_lvl,
                "base_daily_demand": base_daily_demand,
            })
            sku_id += 1
    df_skus = pd.DataFrame(skus)
    df_skus.to_csv(data_dir / "dim_skus.csv", index=False)

    sup_lookup = {s["supplier_id"]: s for s in suppliers}
    wh_demand_mult = {1: 1.18, 2: 0.92, 3: 1.05, 4: 1.25}

    # 4. Simulate 365 days of multi-echelon daily inventory + Purchase Orders
    start_date = datetime(2025, 1, 1)
    num_days = 365
    inv_rows = []
    po_rows = []
    po_id = 50001

    for wh in warehouses:
        wid = wh["warehouse_id"]
        wh_mult = wh_demand_mult[wid]
        hold_mult = wh["holding_cost_mult"]

        for sku in skus:
            sid = sku["sku_id"]
            sup = sup_lookup[sku["supplier_id"]]
            base_d = sku["base_daily_demand"] * wh_mult
            unit_cost = sku["unit_cost_usd"]
            unit_margin = sku["unit_price_usd"] - unit_cost
            daily_hold_cost = (unit_cost * sku["annual_holding_rate"] * hold_mult) / 365.0

            # Naive legacy policy (uses promised lead time only, ignores lead-time variance!)
            naive_rop = int(round(base_d * (sup["promised_lead_days"] + 2.0)))
            order_qty = int(max(40, round(base_d * 14)))

            on_hand = int(round(naive_rop * 1.25))
            in_transit = {}  # arrival_day -> qty

            for day_idx in range(num_days):
                dt = start_date + timedelta(days=day_idx)
                dow = dt.weekday()

                # Receive inbound POs scheduled to arrive today
                received_today = in_transit.pop(day_idx, 0)
                on_hand += received_today

                # Realistic demand: upward trend + annual seasonality + weekday surge + occasional promo spike
                trend = 1.0 + 0.00035 * day_idx
                annual_season = 1.0 + 0.18 * np.sin(2 * np.pi * (day_idx - 30) / 365.0)
                if sku["category"] in ("Electronics", "Apparel") and 300 <= day_idx <= 355:
                    annual_season += 0.28  # Q4 holiday surge
                dow_mult = 1.15 if dow in (0, 1, 2, 3, 4) else 0.72
                promo = 1.35 if (day_idx % 45 in (0, 1) and rng.random() < 0.45) else 1.0

                lam = max(1.0, base_d * trend * annual_season * dow_mult * promo)
                demand_units = int(rng.poisson(lam))

                units_sold = min(on_hand, demand_units)
                stockout_units = max(0, demand_units - on_hand)
                on_hand -= units_sold

                # Stockout cost = lost gross margin + expedited backorder/churn penalty (25% of price)
                stockout_cost = round(stockout_units * (unit_margin + 0.25 * sku["unit_price_usd"]), 2)
                holding_cost = round(on_hand * daily_hold_cost, 2)

                # Trigger replenishment when inventory position <= naive ROP
                pending_qty = sum(in_transit.values())
                if (on_hand + pending_qty) <= naive_rop:
                    actual_lt = int(max(2, round(rng.normal(sup["actual_lead_mean"], sup["actual_lead_std"]))))
                    # Occasional port/supply disruption spike for overseas suppliers
                    if sup["country"] in ("Vietnam", "China") and rng.random() < 0.08:
                        actual_lt += int(rng.integers(5, 11))
                    fill_ratio = float(np.clip(rng.normal(sup["fill_rate_base"], 0.025), 0.78, 1.0))
                    rec_qty = int(max(1, round(order_qty * fill_ratio)))
                    arrival_day = day_idx + actual_lt
                    if arrival_day < num_days:
                        in_transit[arrival_day] = in_transit.get(arrival_day, 0) + rec_qty

                    po_rows.append({
                        "po_id": po_id,
                        "order_date": dt.strftime("%Y-%m-%d"),
                        "warehouse_id": wid,
                        "sku_id": sid,
                        "supplier_id": sup["supplier_id"],
                        "ordered_qty": order_qty,
                        "received_qty": rec_qty,
                        "promised_lead_days": sup["promised_lead_days"],
                        "actual_lead_days": actual_lt,
                        "on_time_flag": int(actual_lt <= sup["promised_lead_days"]),
                        "in_full_flag": int(rec_qty >= int(order_qty * 0.98)),
                        "freight_cost_usd": round(rec_qty * sup["freight_per_unit_usd"], 2),
                    })
                    po_id += 1

                inv_rows.append({
                    "record_date": dt.strftime("%Y-%m-%d"),
                    "warehouse_id": wid,
                    "sku_id": sid,
                    "demand_units": demand_units,
                    "units_sold": units_sold,
                    "stockout_units": stockout_units,
                    "received_units": received_today,
                    "ending_inventory": on_hand,
                    "revenue_usd": round(units_sold * sku["unit_price_usd"], 2),
                    "holding_cost_usd": holding_cost,
                    "stockout_cost_usd": stockout_cost,
                })

    df_inv = pd.DataFrame(inv_rows)
    df_po = pd.DataFrame(po_rows)
    df_inv.to_csv(data_dir / "fact_daily_inventory.csv", index=False)
    df_po.to_csv(data_dir / "fact_purchase_orders.csv", index=False)

    print("Generated Supply Chain & Inventory Optimization Dataset:")
    print(f" - {len(df_wh)} Warehouses, {len(df_sup)} Suppliers, {len(df_skus)} SKUs")
    print(f" - {len(df_po):,} Purchase Orders | Avg Lead Time: {df_po['actual_lead_days'].mean():.2f} days")
    print(f" - {len(df_inv):,} Daily Inventory Records | Total Stockout Cost: ${df_inv['stockout_cost_usd'].sum():,.2f}")


if __name__ == "__main__":
    main()
