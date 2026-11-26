"""Shared paths for the NordicFlow product analytics pipeline."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

SOURCE_DIR = ROOT / "data" / "source"
SOURCE_DB = SOURCE_DIR / "product_analytics_light.db"
GEOGRAPHY_XLSX = SOURCE_DIR / "geography.xlsx"

PROCESSED_DIR = ROOT / "data" / "processed"
DB_PATH = PROCESSED_DIR / "product_analytics.duckdb"
POWERBI_DIR = PROCESSED_DIR / "powerbi"

SQL_DIR = ROOT / "sql"
REFERENCE_DIR = ROOT / "reference"

# Friendly Power BI table name -> physical gold-layer table in DuckDB.
MODEL_TABLES = {
    "dim_date": "dim_date",
    "dim_geography": "gold__dim_geography",
    "dim_accounts": "gold__dim_accounts",
    "dim_users": "gold__dim_users",
    "fact_deals": "gold__fact_deals",
    "fact_product_events": "gold__fact_product_events",
    "fact_product_events_daily": "gold__fact_product_events_daily",
    "fact_advanced_activation": "gold__fact_advanced_activation",
}
