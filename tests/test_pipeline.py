"""Tests for the NordicFlow product analytics lakehouse."""
from __future__ import annotations

import sys
from pathlib import Path

import duckdb
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))

import build_lakehouse  # noqa: E402
from config import DB_PATH  # noqa: E402


@pytest.fixture(scope="module")
def con():
    if not DB_PATH.exists():
        build_lakehouse.main()
    connection = duckdb.connect(str(DB_PATH), read_only=True)
    yield connection
    connection.close()


def test_layer_row_counts(con):
    expected = {
        "bronze__accounts": 120, "bronze__users": 400, "bronze__deals": 6443,
        "bronze__product_events": 61747, "bronze__geography": 8,
        "silver__geography": 7, "silver__accounts": 120, "silver__users": 400,
        "silver__deals": 6443, "gold__dim_accounts": 120, "gold__dim_users": 400,
        "gold__fact_deals": 6443, "gold__fact_advanced_activation": 120,
    }
    for table, n in expected.items():
        assert con.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0] == n, table


def test_silver_geography_quality(con):
    rows = con.execute("SELECT CountryCode, Market FROM silver__geography").fetchall()
    codes = [r[0] for r in rows]
    assert len(codes) == len(set(codes))
    assert "DE" in codes and "de" not in codes
    assert dict(rows)["UK"] == "UKI"


def test_test_events_removed_and_dates_filled(con):
    raw = con.execute("SELECT COUNT(*) FROM raw__product_events WHERE NOT is_test_event").fetchone()[0]
    gold = con.execute("SELECT COUNT(*) FROM gold__fact_product_events").fetchone()[0]
    assert gold == raw
    assert con.execute("SELECT COUNT(*) FROM gold__fact_product_events WHERE EventDate IS NULL").fetchone()[0] == 0


def test_event_names_normalised(con):
    names = {r[0] for r in con.execute("SELECT DISTINCT EventName FROM gold__fact_product_events").fetchall()}
    assert {"login", "view_dashboard", "create_deal", "enable_automation"} <= names
    assert not ({"user_login", "ViewDashboard", "Login"} & names)


def test_activation_table(con):
    row = con.execute("""
        SELECT COUNT(*), SUM(IsActivated::INT), SUM(IsActivatedDax::INT),
               AVG(TimeToValueDax)
        FROM gold__fact_advanced_activation
    """).fetchone()
    assert row[0] == 120
    assert 0 < row[1] < row[2] <= 120
    assert 0 < row[3] < 30
