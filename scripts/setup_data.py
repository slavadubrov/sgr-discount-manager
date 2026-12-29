"""Write the two demo databases with ten synthetic customers, user_100 to user_109."""

import random
import sqlite3
from contextlib import closing

import duckdb

from sgr.config.constants import DATA_DIR, OFFLINE_STORE_PATH, ONLINE_STORE_PATH
from sgr.store.hybrid_store import load_sql

# The agent's example customer has the values of the article. The others are random.
EXAMPLE_USER = "user_102"
EXAMPLE_HISTORY = (EXAMPLE_USER, 1500.0, 0.8, 21)
EXAMPLE_SESSION = (EXAMPLE_USER, 200.0, 0.2, "Normal")


def random_history(user_id: str, rng: random.Random) -> tuple:
    """Lifetime value, churn probability and days between two orders."""
    return user_id, round(rng.uniform(50, 5000), 2), round(rng.random(), 2), rng.randint(5, 60)


def random_session(user_id: str, rng: random.Random) -> tuple:
    """Cart value, margin (5% to 40%) and stock level."""
    stock = rng.choice(["High", "Normal", "Low", "Critical"])
    return user_id, round(rng.uniform(20, 800), 2), round(rng.uniform(0.05, 0.40), 2), stock


def create_demo_data() -> None:
    rng = random.Random(42)  # The same customers on every computer.
    others = [f"user_{i}" for i in range(100, 110) if f"user_{i}" != EXAMPLE_USER]
    history = [EXAMPLE_HISTORY, *(random_history(user, rng) for user in others)]
    sessions = [EXAMPLE_SESSION, *(random_session(user, rng) for user in others)]
    DATA_DIR.mkdir(exist_ok=True)

    with duckdb.connect(str(OFFLINE_STORE_PATH)) as con:
        con.execute(load_sql("setup_duckdb.sql"))
        con.executemany(load_sql("insert_analytics.sql"), history)
    print(f"🧊 {OFFLINE_STORE_PATH.name}: history of {len(history)} customers")

    with closing(sqlite3.connect(ONLINE_STORE_PATH)) as con:
        con.executescript(load_sql("setup_sqlite.sql"))
        con.executemany(load_sql("insert_session.sql"), sessions)
        con.commit()
    print(f"🔥 {ONLINE_STORE_PATH.name}: live sessions of {len(sessions)} customers")


if __name__ == "__main__":
    create_demo_data()
