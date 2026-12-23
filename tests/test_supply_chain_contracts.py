import pandas as pd


def test_dimension_primary_keys():
    df_wh = pd.read_csv("data/dim_warehouses.csv")
    df_sup = pd.read_csv("data/dim_suppliers.csv")
    df_skus = pd.read_csv("data/dim_skus.csv")

    assert df_wh["warehouse_id"].is_unique, "Duplicate warehouse_id found."
    assert df_sup["supplier_id"].is_unique, "Duplicate supplier_id found."
    assert df_skus["sku_id"].is_unique, "Duplicate sku_id found."
    assert df_skus["sku_code"].is_unique, "Duplicate sku_code found."


def test_fact_primary_keys_and_no_nulls():
    df_po = pd.read_csv("data/fact_purchase_orders.csv")
    df_inv = pd.read_csv("data/fact_daily_inventory.csv")

    assert df_po["po_id"].is_unique, "Duplicate po_id found."
    assert not df_inv.duplicated(subset=["record_date", "warehouse_id", "sku_id"]).any(), (
        "Duplicate composite key (record_date, warehouse_id, sku_id)."
    )
    assert df_po.isna().sum().sum() == 0, "Unexpected nulls in fact_purchase_orders."
    assert df_inv.isna().sum().sum() == 0, "Unexpected nulls in fact_daily_inventory."


def test_foreign_key_referential_integrity():
    df_wh = pd.read_csv("data/dim_warehouses.csv")
    df_sup = pd.read_csv("data/dim_suppliers.csv")
    df_skus = pd.read_csv("data/dim_skus.csv")
    df_po = pd.read_csv("data/fact_purchase_orders.csv")
    df_inv = pd.read_csv("data/fact_daily_inventory.csv")

    assert set(df_skus["supplier_id"]).issubset(set(df_sup["supplier_id"])), "Invalid supplier_id in dim_skus."
    assert set(df_po["warehouse_id"]).issubset(set(df_wh["warehouse_id"])), "Invalid warehouse_id in fact_purchase_orders."
    assert set(df_po["sku_id"]).issubset(set(df_skus["sku_id"])), "Invalid sku_id in fact_purchase_orders."
    assert set(df_po["supplier_id"]).issubset(set(df_sup["supplier_id"])), "Invalid supplier_id in fact_purchase_orders."
    assert set(df_inv["warehouse_id"]).issubset(set(df_wh["warehouse_id"])), "Invalid warehouse_id in fact_daily_inventory."
    assert set(df_inv["sku_id"]).issubset(set(df_skus["sku_id"])), "Invalid sku_id in fact_daily_inventory."


def test_business_rule_bounds():
    df_skus = pd.read_csv("data/dim_skus.csv")
    df_po = pd.read_csv("data/fact_purchase_orders.csv")
    df_inv = pd.read_csv("data/fact_daily_inventory.csv")

    assert (df_skus["unit_price_usd"] > df_skus["unit_cost_usd"]).all(), "SKU selling price must exceed unit cost."
    assert df_skus["service_level_target"].between(0.80, 0.999).all(), "Service level outside realistic bounds."
    assert (df_po["actual_lead_days"] >= 1).all(), "Non-positive lead time detected."
    assert (df_po["received_qty"] <= df_po["ordered_qty"]).all(), "Received qty exceeded ordered qty."
    assert (df_inv["demand_units"] >= 0).all(), "Negative demand detected."
    assert (df_inv["ending_inventory"] >= 0).all(), "Negative ending inventory detected."
    assert (df_inv["units_sold"] + df_inv["stockout_units"] == df_inv["demand_units"]).all(), (
        "Demand balance violated: units_sold + stockout_units != demand_units."
    )


if __name__ == "__main__":
    test_dimension_primary_keys()
    test_fact_primary_keys_and_no_nulls()
    test_foreign_key_referential_integrity()
    test_business_rule_bounds()
    print("All 4 Supply Chain Pre-Load Data Contract Suites Passed!")
