"""Settings of the demo."""

from pathlib import Path

# The vLLM server. Change the address here if it runs on another host.
DEFAULT_API_BASE_URL = "http://localhost:8000/v1"
DEFAULT_API_KEY = "EMPTY"  # A local vLLM server has no authentication.
DEFAULT_TEMPERATURE = 0.1  # Less variation between runs, but not repeatable.
MAX_COMPLETION_TOKENS = 1024  # Stops a model that repeats spaces or line breaks.

# The two databases that `python -m scripts.setup_data` writes.
DATA_DIR = Path(__file__).resolve().parents[2] / "data"
ONLINE_STORE_PATH = DATA_DIR / "online_store.db"
OFFLINE_STORE_PATH = DATA_DIR / "offline_store.duckdb"
SQL_DIR = Path(__file__).resolve().parents[1] / "store" / "sql"

# Rules for the model. They are only in the prompt: `approve_discount` does not check them.
HIGH_CHURN_THRESHOLD = 0.7
LOW_CHURN_THRESHOLD = 0.3

# Used when DuckDB has no history for the customer.
DEFAULT_CHURN_PROBABILITY = 0.5
