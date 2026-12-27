import sqlite3
from contextlib import closing

import duckdb

from sgr.store import HybridFeatureStore


def test_sql_is_bundled_with_store(tmp_path, monkeypatch):
    hot, cold = str(tmp_path / "hot.db"), str(tmp_path / "cold.duckdb")
    with closing(sqlite3.connect(hot)) as con:
        con.execute(
            "CREATE TABLE active_sessions AS SELECT 'a' user_id, 10 current_cart_value,"
            " 0.1 cart_profit_margin, 'ok' inventory_status"
        )
    with duckdb.connect(cold) as con:
        con.execute(
            "CREATE TABLE user_analytics AS SELECT 'a' user_id, 50 user_ltv, 0.3 churn_probability"
        )
    monkeypatch.chdir(tmp_path)
    result = HybridFeatureStore(cold, hot).get_user_context("a")
    assert result["current_cart_value"] == 10
    assert result["user_ltv"] == 50
