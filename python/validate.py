"""Data-quality and model consistency checks for the Product Analytics lakehouse."""
from __future__ import annotations

import sys
from pathlib import Path

import duckdb

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import DB_PATH, MODEL_TABLES, POWERBI_DIR

EXPECTED = {
    "raw__accounts": 120,
    "raw__users": 400,
    "raw__deals": 6443,
    "raw__product_events": 61747,
    "bronze__geography": 8,
    "silver__geography": 7,
    "gold__dim_accounts": 120,
    "gold__dim_users": 400,
    "gold__dim_geography": 7,
    "gold__fact_deals": 6443,
}


def main() -> None:
    con = duckdb.connect(str(DB_PATH), read_only=True)
    checks: list[str] = []
    try:
        for table, expected in EXPECTED.items():
            actual = con.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
            assert actual == expected, f"{table}: {actual} rows, expected {expected}"
            checks.append(f"{table:32} {actual:>6} rows")

        events = con.execute("SELECT COUNT(*) FROM gold__fact_product_events").fetchone()[0]
        assert 60000 < events < 61747, events
        checks.append(f"test events filtered: {61747 - events:,} removed")

        null_event_dates = con.execute(
            "SELECT COUNT(*) FROM gold__fact_product_events WHERE EventDate IS NULL"
        ).fetchone()[0]
        assert null_event_dates == 0
        checks.append("every product event has an EventDate")

        dupes = con.execute(
            "SELECT COUNT(*) FROM (SELECT CountryCode, COUNT(*) n FROM gold__dim_geography GROUP BY 1 HAVING n > 1)"
        ).fetchone()[0]
        assert dupes == 0
        checks.append("geography dimension is unique")

        uki = con.execute(
            "SELECT Market FROM gold__dim_geography WHERE CountryCode = 'UK'"
        ).fetchone()[0]
        assert uki == "UKI"
        checks.append("UK market filled with UKI")

        stages = con.execute("SELECT DISTINCT LOWER(Status) FROM gold__fact_deals").fetchall()
        assert {s[0] for s in stages} <= {"open", "won", "lost"}
        checks.append("deal statuses normalised")

        event_names = {r[0] for r in con.execute("SELECT DISTINCT EventName FROM gold__fact_product_events").fetchall()}
        assert "user_login" not in event_names and "ViewDashboard" not in event_names
        checks.append("event names normalised")

        for friendly in MODEL_TABLES:
            assert (POWERBI_DIR / f"{friendly}.csv").exists(), friendly
    finally:
        con.close()

    print("Validation OK")
    for line in checks:
        print("  - " + line)


if __name__ == "__main__":
    main()
