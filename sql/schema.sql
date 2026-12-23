DROP TABLE IF EXISTS fact_daily_inventory CASCADE;
DROP TABLE IF EXISTS fact_purchase_orders CASCADE;
DROP TABLE IF EXISTS dim_skus CASCADE;
DROP TABLE IF EXISTS dim_suppliers CASCADE;
DROP TABLE IF EXISTS dim_warehouses CASCADE;

CREATE TABLE dim_warehouses (
    warehouse_id INT PRIMARY KEY,
    warehouse_code VARCHAR(20) NOT NULL UNIQUE,
    region VARCHAR(40) NOT NULL,
    storage_capacity_units INT NOT NULL CHECK (storage_capacity_units > 0),
    holding_cost_mult NUMERIC(4,2) NOT NULL CHECK (holding_cost_mult > 0)
);

CREATE TABLE dim_suppliers (
    supplier_id INT PRIMARY KEY,
    supplier_name VARCHAR(100) NOT NULL,
    country VARCHAR(50) NOT NULL,
    promised_lead_days INT NOT NULL CHECK (promised_lead_days > 0),
    actual_lead_mean NUMERIC(5,2) NOT NULL,
    actual_lead_std NUMERIC(5,2) NOT NULL,
    fill_rate_base NUMERIC(5,3) NOT NULL,
    freight_per_unit_usd NUMERIC(8,2) NOT NULL CHECK (freight_per_unit_usd >= 0)
);

CREATE TABLE dim_skus (
    sku_id INT PRIMARY KEY,
    sku_code VARCHAR(20) NOT NULL UNIQUE,
    category VARCHAR(50) NOT NULL,
    supplier_id INT NOT NULL REFERENCES dim_suppliers(supplier_id),
    unit_cost_usd NUMERIC(10,2) NOT NULL CHECK (unit_cost_usd > 0),
    unit_price_usd NUMERIC(10,2) NOT NULL CHECK (unit_price_usd > unit_cost_usd),
    annual_holding_rate NUMERIC(4,2) NOT NULL,
    service_level_target NUMERIC(4,3) NOT NULL,
    base_daily_demand NUMERIC(8,2) NOT NULL
);

CREATE TABLE fact_purchase_orders (
    po_id INT PRIMARY KEY,
    order_date DATE NOT NULL,
    warehouse_id INT NOT NULL REFERENCES dim_warehouses(warehouse_id),
    sku_id INT NOT NULL REFERENCES dim_skus(sku_id),
    supplier_id INT NOT NULL REFERENCES dim_suppliers(supplier_id),
    ordered_qty INT NOT NULL CHECK (ordered_qty > 0),
    received_qty INT NOT NULL CHECK (received_qty > 0 AND received_qty <= ordered_qty),
    promised_lead_days INT NOT NULL,
    actual_lead_days INT NOT NULL CHECK (actual_lead_days >= 1),
    on_time_flag SMALLINT NOT NULL CHECK (on_time_flag IN (0, 1)),
    in_full_flag SMALLINT NOT NULL CHECK (in_full_flag IN (0, 1)),
    freight_cost_usd NUMERIC(12,2) NOT NULL
);

CREATE TABLE fact_daily_inventory (
    record_date DATE NOT NULL,
    warehouse_id INT NOT NULL REFERENCES dim_warehouses(warehouse_id),
    sku_id INT NOT NULL REFERENCES dim_skus(sku_id),
    demand_units INT NOT NULL CHECK (demand_units >= 0),
    units_sold INT NOT NULL CHECK (units_sold >= 0),
    stockout_units INT NOT NULL CHECK (stockout_units >= 0),
    received_units INT NOT NULL CHECK (received_units >= 0),
    ending_inventory INT NOT NULL CHECK (ending_inventory >= 0),
    revenue_usd NUMERIC(12,2) NOT NULL,
    holding_cost_usd NUMERIC(10,2) NOT NULL,
    stockout_cost_usd NUMERIC(12,2) NOT NULL,
    PRIMARY KEY (record_date, warehouse_id, sku_id)
);

CREATE INDEX idx_inv_date ON fact_daily_inventory(record_date);
CREATE INDEX idx_inv_sku ON fact_daily_inventory(sku_id);
CREATE INDEX idx_po_supplier ON fact_purchase_orders(supplier_id);
CREATE INDEX idx_po_sku ON fact_purchase_orders(sku_id);
