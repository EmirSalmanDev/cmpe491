# agentvar — single entry point. Targets are added phase by phase (see PLAN.md).
.PHONY: setup test lint fmt check server server-stop server-status smoke models llama sanity

UV ?= uv
PY := $(UV) run python

setup:
	$(UV) sync
	$(UV) run pre-commit install

test:
	$(UV) run pytest -q

lint:
	$(UV) run ruff check .
	$(UV) run ruff format --check .

fmt:
	$(UV) run ruff check --fix .
	$(UV) run ruff format .

# Phase 0: lint + test. check-numbers / check-integrity join in later phases.
check: lint test

llama:
	cd third_party/llama.cpp && cmake -B build -DGGML_METAL=ON -DCMAKE_BUILD_TYPE=Release -DLLAMA_CURL=OFF && \
		cmake --build build -j 8 --target llama-server llama-cli

models:
	scripts/fetch_models.sh

server:
	scripts/serve.sh start

server-stop:
	scripts/serve.sh stop

server-status:
	scripts/serve.sh status

smoke:
	$(PY) scripts/smoke_server.py

sanity:
	$(PY) -m agentvar.runner.sanity
