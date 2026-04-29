.PHONY: help install dev run-worker docker-up docker-down docker-logs test test-integration test-all lint format clean

ifeq ($(OS),Windows_NT)
    PYTHON := python
else
    PYTHON := python3
endif

help: ## Show this help message
	@echo "Available commands:"
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}'

install: ## Install the package in editable mode
	$(PYTHON) -m pip install -e .

dev: ## Install with dev dependencies
	$(PYTHON) -m pip install -e ".[dev]"

run-worker: ## Start the Temporal Worker
	$(PYTHON) -m temporal_adk.worker

run-starter: ## Run the single-shot demo starter
	$(PYTHON) -m temporal_adk.starter

run-example-single: ## Run the single-shot example
	$(PYTHON) examples/single_shot.py

run-example-conversation: ## Run the conversational example
	$(PYTHON) examples/conversational.py

run-example-orchestration: ## Run the orchestration example
	$(PYTHON) examples/orchestration.py

docker-up: ## Start Temporal Server via Docker Compose
	docker-compose up -d

docker-down: ## Stop Temporal Server
	docker-compose down

docker-logs: ## Show Temporal Server logs
	docker-compose logs -f temporal

docker-worker: ## Build and start the worker container
	docker-compose up -d --build worker

test: ## Run unit tests
	pytest tests/unit -v

test-integration: ## Run integration tests (loads .env via conftest)
	$(PYTHON) -m pytest tests/integration -v

test-all: ## Run all tests
	$(PYTHON) -m pytest tests/ -v

lint: ## Check code with ruff
	ruff check src/

format: ## Format code with ruff
	ruff format src/

clean: ## Remove temporary files and cache
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
	rm -rf .pytest_cache .ruff_cache .mypy_cache build dist *.egg-info

# Shortcuts
w: run-worker ## Shortcut for run-worker
s: run-starter ## Shortcut for run-starter
