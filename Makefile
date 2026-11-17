# agentvar — single entry point. Targets are added phase by phase (see PLAN.md).
.PHONY: setup test lint fmt check server server-stop server-status smoke models llama sanity calib calib-report run check-integrity pilot-report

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

calib:
	mkdir -p runs/calib
	caffeinate -dimsu scripts/calib.sh 2>&1 | tee -a runs/calib/calib.out
	$(UV) run python -m agentvar.runner.calib single --check overlap --mode overlap
	$(MAKE) calib-report

calib-report:
	$(PY) -m agentvar.reports.calib_summary > /dev/null
	$(PY) -m agentvar.reports.calib_select
	$(PY) -m agentvar.reports.calib_doc

run:
	@test -n "$(CONFIG)" || (echo "usage: make run CONFIG=configs/<x>.yaml"; exit 2)
	scripts/serve.sh status >/dev/null 2>&1 || scripts/serve.sh start
	caffeinate -dimsu $(PY) -m agentvar.runner.matrix --config $(CONFIG)

check-integrity:
	@test -n "$(BLOCK)" || (echo "usage: make check-integrity BLOCK=<name>"; exit 2)
	$(PY) -m agentvar.runner.integrity $(BLOCK)

pilot-report:
	$(PY) -m agentvar.reports.pilot_summary > /dev/null
	$(PY) -m agentvar.reports.pilot_doc

# Phase 5: frozen confirmatory analysis (DATA = block dir, OUT = output dir).
.PHONY: analysis
DATA ?= runs/main
OUT ?= results
analysis:
	$(PY) -m agentvar.analysis.confirmatory.run --data $(DATA) --out $(OUT)
