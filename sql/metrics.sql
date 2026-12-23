-- ============================================================================
-- MODEL 1: Monthly Network Demand, Stockout Cost & MoM/Next-Month Trajectory
-- Uses CTEs, LAG(), LEAD(), and cumulative SUM() OVER window functions.
-- ============================================================================
WITH monthly_network AS (
    SELECT
        DATE_TRUNC('month', record_date)::DATE AS month_start,
        SUM(demand_units) AS total_demand_units,
        SUM(stockout_units) AS total_stockout_units,
        ROUND(SUM(revenue_usd), 2) AS total_revenue_usd,
        ROUND(SUM(holding_cost_usd), 2) AS total_holding_cost_usd,
        ROUND(SUM(stockout_cost_usd), 2) AS total_stockout_cost_usd
    FROM fact_daily_inventory
    GROUP BY 1
)
SELECT
    month_start,
    total_demand_units,
    total_stockout_units,
    ROUND((1.0 - total_stockout_units::NUMERIC / NULLIF(total_demand_units, 0)) * 100, 2) AS fill_rate_pct,
    total_stockout_cost_usd,
    ROUND(
        ((total_stockout_cost_usd - LAG(total_stockout_cost_usd) OVER (ORDER BY month_start))
        / NULLIF(LAG(total_stockout_cost_usd) OVER (ORDER BY month_start), 0)) * 100,
        2
    ) AS mom_stockout_cost_pct,
    LEAD(total_demand_units) OVER (ORDER BY month_start) AS next_month_demand,
    ROUND(SUM(total_stockout_cost_usd) OVER (ORDER BY month_start), 2) AS ytd_stockout_cost_usd
FROM monthly_network
ORDER BY month_start;

-- ============================================================================
-- MODEL 2: Supplier Lead-Time Variance & OTIF Reliability Ranking
-- ============================================================================
WITH supplier_perf AS (
    SELECT
        s.supplier_id,
        s.supplier_name,
        s.country,
        COUNT(p.po_id) AS total_pos,
        ROUND(AVG(p.promised_lead_days), 1) AS avg_promised_days,
        ROUND(AVG(p.actual_lead_days), 2) AS avg_actual_days,
        ROUND(STDDEV_SAMP(p.actual_lead_days), 2) AS lead_time_std_days,
        ROUND(AVG(CASE WHEN p.on_time_flag = 1 AND p.in_full_flag = 1 THEN 1.0 ELSE 0.0 END) * 100, 2) AS otif_pct,
        ROUND(SUM(p.freight_cost_usd), 2) AS total_freight_usd
    FROM fact_purchase_orders p
    JOIN dim_suppliers s ON p.supplier_id = s.supplier_id
    GROUP BY s.supplier_id, s.supplier_name, s.country
)
SELECT
    ROW_NUMBER() OVER (ORDER BY otif_pct DESC, lead_time_std_days ASC) AS reliability_rank,
    supplier_name,
    country,
    total_pos,
    avg_promised_days,
    avg_actual_days,
    ROUND(avg_actual_days - avg_promised_days, 2) AS avg_delay_days,
    lead_time_std_days,
    otif_pct,
    total_freight_usd
FROM supplier_perf
ORDER BY reliability_rank;

-- ============================================================================
-- MODEL 3: ABC Revenue Segmentation & Cumulative Stockout Exposure by SKU
-- ============================================================================
WITH sku_rollup AS (
    SELECT
        sk.sku_code,
        sk.category,
        sup.supplier_name,
        SUM(i.demand_units) AS annual_demand,
        SUM(i.stockout_units) AS annual_stockouts,
        ROUND(SUM(i.revenue_usd), 2) AS annual_revenue_usd,
        ROUND(SUM(i.stockout_cost_usd), 2) AS annual_stockout_cost_usd,
        ROUND(SUM(i.holding_cost_usd), 2) AS annual_holding_cost_usd
    FROM fact_daily_inventory i
    JOIN dim_skus sk ON i.sku_id = sk.sku_id
    JOIN dim_suppliers sup ON sk.supplier_id = sup.supplier_id
    GROUP BY sk.sku_code, sk.category, sup.supplier_name
),
abc_calc AS (
    SELECT
        *,
        ROW_NUMBER() OVER (ORDER BY annual_revenue_usd DESC) AS rev_rank,
        ROUND(
            SUM(annual_revenue_usd) OVER (ORDER BY annual_revenue_usd DESC ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
            / NULLIF(SUM(annual_revenue_usd) OVER (), 0) * 100,
            2
        ) AS cum_rev_pct
    FROM sku_rollup
)
SELECT
    rev_rank,
    sku_code,
    category,
    supplier_name,
    CASE
        WHEN cum_rev_pct <= 70 THEN 'A'
        WHEN cum_rev_pct <= 90 THEN 'B'
        ELSE 'C'
    END AS abc_class,
    annual_revenue_usd,
    cum_rev_pct,
    annual_stockout_cost_usd,
    annual_holding_cost_usd
FROM abc_calc
ORDER BY annual_stockout_cost_usd DESC
LIMIT 10;

-- ============================================================================
-- MODEL 4: Warehouse-Level Stockout Share & Carrying Cost Efficiency
-- ============================================================================
WITH wh_metrics AS (
    SELECT
        w.warehouse_code,
        w.region,
        SUM(i.demand_units) AS demand_units,
        SUM(i.stockout_units) AS stockout_units,
        ROUND(SUM(i.revenue_usd), 2) AS revenue_usd,
        ROUND(SUM(i.holding_cost_usd), 2) AS holding_cost_usd,
        ROUND(SUM(i.stockout_cost_usd), 2) AS stockout_cost_usd
    FROM fact_daily_inventory i
    JOIN dim_warehouses w ON i.warehouse_id = w.warehouse_id
    GROUP BY w.warehouse_code, w.region
)
SELECT
    warehouse_code,
    region,
    ROUND((1.0 - stockout_units::NUMERIC / NULLIF(demand_units, 0)) * 100, 2) AS fill_rate_pct,
    revenue_usd,
    holding_cost_usd,
    stockout_cost_usd,
    ROUND(stockout_cost_usd / NULLIF(SUM(stockout_cost_usd) OVER (), 0) * 100, 2) AS stockout_cost_share_pct
FROM wh_metrics
ORDER BY stockout_cost_usd DESC;
