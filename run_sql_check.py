import re
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
SQL_FILE = ROOT / "sql" / "12_business_questions.sql"

con = duckdb.connect(":memory:")

# Load raw & cleaned tables directly from CSVs (works from a fresh clone)
con.execute(f"CREATE VIEW orders_raw AS SELECT * FROM read_csv_auto('{DATA / 'orders.csv'}');")
con.execute(f"CREATE VIEW orders_clean AS SELECT * FROM read_csv_auto('{DATA / 'orders_clean.csv'}');")
con.execute(f"CREATE VIEW experiment_assignment AS SELECT * FROM read_csv_auto('{DATA / 'experiment_assignment.csv'}');")
con.execute(f"CREATE VIEW stores AS SELECT * FROM read_csv_auto('{DATA / 'stores.csv'}');")
con.execute(f"CREATE VIEW cost_rider AS SELECT * FROM read_csv_auto('{DATA / 'cost_rider_by_hour.csv'}');")

# Create views used by Q6, Q7, Q8, and Q12
con.execute("""
CREATE VIEW delivered_post_enriched AS
SELECT
    o.*,
    r.rider_cost_per_order,
    s.night_enabled,
    (0.22 * (o.gmv - o.discount) + o.delivery_fee) - r.rider_cost_per_order - 7.0 AS cm1
FROM orders_clean o
LEFT JOIN cost_rider r ON o.hour_ist = r.hour
LEFT JOIN stores s ON o.store_id = s.store_id
WHERE o.status = 'DELIVERED' AND o.created_at_ist >= '2026-09-28';

CREATE VIEW delivered_night_post AS
SELECT * FROM delivered_post_enriched WHERE is_night = TRUE;

CREATE VIEW delivered_day_post AS
SELECT * FROM delivered_post_enriched WHERE is_night = FALSE;
""")

# Split by '-- Q<num>' markers so semicolons inside comments never shift numbering
sql_text = SQL_FILE.read_text(encoding="utf-8")
parts = re.split(r"(?=^--\s*Q\d+\b)", sql_text, flags=re.MULTILINE)

for part in parts:
    part = part.strip()
    if not part or not part.startswith("-- Q"):
        continue
    header = part.splitlines()[0].strip()
    # Keep only SQL statements (drop comment-only lines)
    stmt = "\n".join(line for line in part.splitlines() if not line.strip().startswith("--")).strip()
    if not stmt:
        continue
    print(f"\n=== {header} ===")
    print(con.execute(stmt).df().to_string(index=False))

con.close()