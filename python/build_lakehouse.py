"""Build the raw -> bronze -> silver -> gold DuckDB lakehouse.

Usage:
    python python/build_lakehouse.py

The source DuckDB file is copied to data/processed/ on every run so the build is
idempotent. The geography CSV arrives as an Excel file and is registered as a
temporary view before the bronze script runs, exactly as in Module 2.
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

import duckdb
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from config import DB_PATH, GEOGRAPHY_XLSX, MODEL_TABLES, POWERBI_DIR, PROCESSED_DIR, SOURCE_DB, SQL_DIR

LAYERS = [
    ("bronze", SQL_DIR / "bronze/01_bronze.sql"),
    ("silver", SQL_DIR / "silver/02_silver.sql"),
    ("gold", SQL_DIR / "gold/03_gold.sql"),
]


def build_dim_date(con: duckdb.DuckDBPyConnection) -> None:
    """Python twin of the Power BI dim_date DAX script (3y back, 1y forward)."""
    from datetime import date

    today = date.today()
    start = date(today.year - 2, today.month, today.day)
    end = date(today.year + 1, today.month, today.day)
    con.execute(f"""
        CREATE OR REPLACE TABLE dim_date AS
        WITH days AS (
            SELECT CAST(d AS DATE) AS Date FROM generate_series(DATE '{start}', DATE '{end}', INTERVAL 1 DAY) t(d)
        )
        SELECT
            Date,
            Year(Date) AS Year,
            'Q' || CAST(Quarter(Date) AS VARCHAR) AS Quarter,
            Month(Date) AS MonthNumber,
            strftime(Date, '%b') AS MonthShort,
            strftime(Date, '%Y-%m') AS YearMonth,
            Year(Date) * 100 + Month(Date) AS YearMonthKey,
            Day(Date) AS DayOfMonth,
            CASE WHEN DayOfWeek(Date) = 0 THEN 7 ELSE DayOfWeek(Date) END AS WeekdayNumber,
            strftime(Date, '%a') AS WeekdayShort,
            (DayOfWeek(Date) IN (0, 6)) AS IsWeekend,
            Date - CAST(CASE WHEN DayOfWeek(Date) = 0 THEN 7 ELSE DayOfWeek(Date) END - 1 AS INTEGER) * INTERVAL 1 DAY AS WeekStartMonday,
            Date + CAST(7 - CASE WHEN DayOfWeek(Date) = 0 THEN 7 ELSE DayOfWeek(Date) END AS INTEGER) * INTERVAL 1 DAY AS WeekEndSunday,
            strftime(Date, '%Y') || '-W' || lpad(CAST(Week(Date) AS VARCHAR), 2, '0') AS ISOYearWeek
        FROM days ORDER BY Date;
    """)


def main() -> None:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    POWERBI_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(SOURCE_DB, DB_PATH)

    geo = pd.read_excel(GEOGRAPHY_XLSX)
    con = duckdb.connect(str(DB_PATH))
    con.register("geo_source", geo)
    try:
        for layer, script in LAYERS:
            con.execute(script.read_text(encoding="utf-8"))
            count = con.execute(f"SELECT COUNT(*) FROM information_schema.tables WHERE table_name LIKE '{layer}__%'").fetchone()[0]
            print(f"{layer:7} layer: {count} tables created")
        build_dim_date(con)
        con.execute("CHECKPOINT")
    finally:
        con.close()

    # Export the gold model tables for Power BI and for the frontend.
    con = duckdb.connect(str(DB_PATH), read_only=True)
    for friendly, physical in MODEL_TABLES.items():
        df = con.execute(f'SELECT * FROM "{physical}"').fetchdf()
        df.to_csv(POWERBI_DIR / f"{friendly}.csv", index=False)
        print(f"exported {friendly:32} {len(df):>6} rows")
    con.close()
    print(f"\nLakehouse ready: {DB_PATH}")


if __name__ == "__main__":
    main()
