import sqlite3
from contextlib import closing

import duckdb
import pytest

from sgr.store import HybridFeatureStore


@pytest.fixture
def session_db(tmp_path):
    path = tmp_path / "hot.db"
    with closing(sqlite3.connect(path)) as con:
        con.execute(
            "CREATE TABLE active_sessions AS SELECT 'a' user_id, 10 current_cart_value,"
            " 0.1 cart_profit_margin, 'ok' inventory_status"
        )
    return path


def test_merges_session_and_history_from_any_folder(tmp_path, monkeypatch, session_db):
    history_db = tmp_path / "cold.duckdb"
    with duckdb.connect(str(history_db)) as con:
        con.execute(
            "CREATE TABLE user_analytics AS SELECT 'a' user_id, 50 user_ltv, 0.3 churn_probability"
        )
    monkeypatch.chdir(tmp_path)

    context = HybridFeatureStore(history_db, session_db).get_user_context("a")

    assert context["current_cart_value"] == 10
    assert context["user_ltv"] == 50


def test_history_is_optional_and_the_session_is_not(tmp_path, session_db):
    store = HybridFeatureStore(tmp_path / "missing.duckdb", session_db)
    assert "churn_probability" not in store.get_user_context("a")
    assert store.get_user_context("unknown") == {}

    missing = tmp_path / "missing.db"
    with pytest.raises(FileNotFoundError, match="make data"):
        HybridFeatureStore(tmp_path / "missing.duckdb", missing).get_user_context("a")
    assert not missing.exists()
