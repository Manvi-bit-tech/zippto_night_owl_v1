import duckdb

con = duckdb.connect("zippto.duckdb")

# 1. Load CSVs directly into DuckDB tables
con.execute("CREATE OR REPLACE TABLE orders_raw AS SELECT * FROM read_csv_auto('data/orders.csv');")
con.execute("CREATE OR REPLACE TABLE orders_clean AS SELECT * FROM read_csv_auto('data/orders_clean.csv');")
con.execute("CREATE OR REPLACE TABLE experiment_assignment AS SELECT * FROM read_csv_auto('data/experiment_assignment.csv');")
con.execute("CREATE OR REPLACE TABLE stores AS SELECT * FROM read_csv_auto('data/stores.csv');")
con.execute("CREATE OR REPLACE TABLE cost_rider AS SELECT * FROM read_csv_auto('data/cost_rider_by_hour.csv');")

# 2. Create helper views used by Q6, Q7, Q8, and Q12
con.execute("""
CREATE OR REPLACE VIEW delivered_post_enriched AS
SELECT
    o.*,
    r.rider_cost_per_order,
    s.night_enabled,
    (0.22 * (o.gmv - o.discount) + o.delivery_fee) - r.rider_cost_per_order - 7.0 AS cm1
FROM orders_clean o
LEFT JOIN cost_rider r ON o.hour_ist = r.hour
LEFT JOIN stores s ON o.store_id = s.store_id
WHERE o.status = 'DELIVERED' AND o.created_at_ist >= '2026-09-28';

CREATE OR REPLACE VIEW delivered_night_post AS
SELECT * FROM delivered_post_enriched WHERE is_night = TRUE;

CREATE OR REPLACE VIEW delivered_day_post AS
SELECT * FROM delivered_post_enriched WHERE is_night = FALSE;
""")

con.close()
print("Created zippto.duckdb successfully!")
