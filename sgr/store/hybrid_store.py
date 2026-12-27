import sqlite3
from pathlib import Path
from typing import Any

import duckdb


class HybridFeatureStore:
    def __init__(
        self, duck_path="data/offline_store.duckdb", sql_path="data/online_store.db"
    ):
        self.duck_path = duck_path
        self.sql_path = sql_path

    def _load_sql(self, filename: str) -> str:
        return (Path(__file__).parent / "sql" / filename).read_text()

    def _get_cold_data(self, user_id: str) -> dict[str, Any]:
        """Fetch analytical history from DuckDB."""
        try:
            query = self._load_sql("get_analytics.sql")
            # read_only=True allows concurrent access
            with duckdb.connect(self.duck_path, read_only=True) as con:
                row = con.execute(query, [user_id]).fetchone()
                return {"user_ltv": row[0], "churn_probability": row[1]} if row else {}
        except (duckdb.Error, OSError) as e:
            print(f"⚠️ DuckDB Error: {e}")
            return {}

    def _get_hot_data(self, user_id: str) -> dict[str, Any]:
        """Fetch live session state from SQLite."""
        try:
            query = self._load_sql("get_session.sql")
            with sqlite3.connect(self.sql_path) as con:
                cursor = con.cursor()
                row = cursor.execute(query, (user_id,)).fetchone()
                if row:
                    return {
                        "current_cart_value": row[0],
                        "cart_profit_margin": row[1],
                        "inventory_status": row[2],
                    }
                return {}
        except (sqlite3.Error, OSError) as e:
            print(f"⚠️ SQLite Error: {e}")
            return {}

    def get_user_context(self, user_id: str) -> dict[str, Any]:
        """Merge hot and cold data; return {} when the user has no live session.

        The pricing policy needs the cart value and margin from the hot store,
        so a user without a session has no pricing context.
        """
        hot = self._get_hot_data(user_id)
        if not hot:
            return {}
        cold = self._get_cold_data(user_id)
        return {"user_id": user_id, **cold, **hot}
