"""Customer data from two databases: the live session and the history."""

import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

import duckdb

from ..config.constants import OFFLINE_STORE_PATH, ONLINE_STORE_PATH, SQL_DIR


def load_sql(filename: str) -> str:
    return (SQL_DIR / filename).read_text()


class HybridFeatureStore:
    def __init__(
        self,
        duck_path: Path | str = OFFLINE_STORE_PATH,
        sql_path: Path | str = ONLINE_STORE_PATH,
    ) -> None:
        self.duck_path = duck_path
        self.sql_path = sql_path

    def _get_history(self, user_id: str) -> dict[str, Any]:
        """Lifetime value and churn probability from DuckDB, calculated once a day."""
        try:
            # read_only=True allows several readers at the same time.
            with duckdb.connect(str(self.duck_path), read_only=True) as con:
                row = con.execute(load_sql("get_analytics.sql"), [user_id]).fetchone()
        except duckdb.Error as error:
            print(f"⚠️ No history from DuckDB: {error}")
            return {}
        return {"user_ltv": row[0], "churn_probability": row[1]} if row else {}

    def _get_session(self, user_id: str) -> dict[str, Any]:
        """Cart value, margin and stock from SQLite, the state of this moment."""
        if not Path(self.sql_path).exists():  # connect() would create an empty file.
            raise FileNotFoundError(f"{self.sql_path} does not exist. Run `make data`.")
        with closing(sqlite3.connect(self.sql_path)) as con:
            row = con.execute(load_sql("get_session.sql"), (user_id,)).fetchone()
        if not row:
            return {}
        return {
            "current_cart_value": row[0],
            "cart_profit_margin": row[1],
            "inventory_status": row[2],
        }

    def get_user_context(self, user_id: str) -> dict[str, Any]:
        """Session and history in one dictionary, or {} if the user has no live session.

        The pricing policy needs the cart value and the margin, so a user without a session
        gets no discount. The history is optional.
        """
        session = self._get_session(user_id)
        if not session:
            return {}
        return {"user_id": user_id, **self._get_history(user_id), **session}
