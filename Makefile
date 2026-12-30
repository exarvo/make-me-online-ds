.DEFAULT_GOAL := help

UV ?= uv

.PHONY: help sync run format format-check lint typecheck test check build icons measure clean

help: ## Show available commands
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'

sync: ## Create or update the virtual environment
	$(UV) sync

run: ## Run the app from source (Windows)
	$(UV) run make-me-online

format: ## Format code with ruff
	$(UV) run ruff format

format-check: ## Check code formatting without modifying files
	$(UV) run ruff format --check

lint: ## Lint code with ruff
	$(UV) run ruff check

typecheck: ## Type-check code with ty
	$(UV) run ty check

test: ## Run the test suite with pytest
	$(UV) run pytest

check: format-check lint typecheck test ## Run format check, lint, type-check, and tests

build: ## Build dist/MakeMeOnline.exe with PyInstaller (Windows)
	$(UV) run pyinstaller MakeMeOnline.spec

icons: ## Regenerate tray and app icons
	$(UV) run python tools/render_icons.py

measure: ## Measure CPU and memory usage of the running app (Windows)
	$(UV) run python tools/measure.py

clean: ## Remove build artifacts and tool caches
	rm -rf build dist .pytest_cache .ruff_cache
