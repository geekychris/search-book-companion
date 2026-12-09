# Companion code for "Search, Discovery, and Answers".
# Run `make help` for the list of targets.

.DEFAULT_GOAL := help
SHELL := /bin/bash

help: ## List targets
	@grep -E '^[a-z][a-z0-9-]*:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  make %-18s %s\n", $$1, $$2}'

setup: ## Create .venv and install the Python examples and the sdabook engine (with Faiss)
	@command -v uv >/dev/null || { echo "uv not found: see https://docs.astral.sh/uv/ (or use: python3 -m venv .venv && .venv/bin/pip install -e '.[dev,faiss]')"; exit 1; }
	uv venv --quiet .venv
	uv pip install --quiet --python .venv/bin/python -e '.[dev,faiss]'
	@echo "Ready. Try: make test, or .venv/bin/sdabook search \"cold start A17\" --explain"

test: ## Run every Python example and the engine tests
	.venv/bin/pytest -q

search: ## Example search over the A17 corpus: make search Q="cold start A17"
	.venv/bin/sdabook search "$(or $(Q),cold start A17)" --explain

playground: ## Start the HiTorro playground natively (Java 21) on http://127.0.0.1:8080
	cd playground/hitorro && ./run.sh

playground-docker: ## Start the HiTorro playground in Docker on http://127.0.0.1:8080
	cd playground/hitorro && docker compose up --build

playground-stop: ## Stop the native HiTorro playground
	cd playground/hitorro && ./stop.sh

playground-tour: ## Check every command in the playground tour against a running playground
	cd playground/hitorro && ./tour-check.sh

gbdt: ## GBDT ranker: build, verify and benchmark CPU plus detected GPU (Metal on Apple Silicon, CUDA on NVIDIA)
	external/gbdt-ranker/run.sh

gbdt-quick: ## GBDT ranker, 100K and 1M items only
	external/gbdt-ranker/run.sh --quick

gbdt-cuda: ## GBDT ranker, CUDA backend (needs an NVIDIA GPU and the CUDA toolkit)
	external/gbdt-ranker/run.sh --cuda

aoee: ## AOEE graph cache: edge-list encodings and their sizes (chapter 10)
	external/aoee/run.sh

clean: ## Remove the venv and all downloaded or built sources
	rm -rf .venv playground/hitorro/.work external/.work .pytest_cache

.PHONY: help setup test search playground playground-docker playground-stop playground-tour gbdt gbdt-quick gbdt-cuda aoee clean
