.DEFAULT_GOAL := help
.PHONY: help setup data agent format lint types scan test check

help: ## List the targets
	@awk 'BEGIN {FS = ":.*## "} /^[a-z0-9_-]+:.*## / {printf "  %-8s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

setup: ## Create the environment from uv.lock
	uv sync --locked

data: ## Write the two demo databases
	uv run --locked python -m scripts.setup_data

agent: ## Run the pricing agent (needs a vLLM server on port 8000)
	uv run --locked python -m sgr.agent

format: ## Fix the style with Ruff
	uv run --locked ruff check --fix .
	uv run --locked ruff format .

lint: ## Check the style with Ruff
	uv run --locked ruff check .
	uv run --locked ruff format --check .

types: ## Check the types with Pyrefly
	uv run --locked pyrefly check

scan: ## Scan for secrets, unsafe code and vulnerable packages
	SKYLOS_NO_TELEMETRY=1 uv run --locked skylos . -a --gate --no-upload --no-clipboard --format concise

test: ## Run the tests, without a model
	uv run --locked pytest -q

check: lint types scan test ## Run all checks
