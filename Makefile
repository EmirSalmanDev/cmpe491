# agentvar — single entry point. Targets are added phase by phase (see PLAN.md).
.PHONY: demo results-report setup test lint fmt check server server-stop server-status smoke models llama sanity calib calib-report run check-integrity pilot-report

# uv/cmake may live in ~/.local/bin (uv installer, `uv tool install cmake`) without being on PATH yet.
UV ?= $(shell command -v uv 2>/dev/null || echo $(HOME)/.local/bin/uv)
CMAKE ?= $(shell command -v cmake 2>/dev/null || echo $(HOME)/.local/bin/cmake)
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

# Protocol build = macOS/Metal. On Linux/WSL2 (demo only, NOT protocol-conformant): CUDA if nvcc exists, else CPU.
UNAME_S := $(shell uname -s)
ifeq ($(UNAME_S),Darwin)
LLAMA_BACKEND := -DGGML_METAL=ON
else
LLAMA_BACKEND := $(if $(shell command -v nvcc 2>/dev/null),-DGGML_CUDA=ON,-DGGML_METAL=OFF)
endif

llama:
	cd third_party/llama.cpp && $(CMAKE) -B build $(LLAMA_BACKEND) -DCMAKE_BUILD_TYPE=Release -DLLAMA_CURL=OFF && \
		$(CMAKE) --build build -j 8 --target llama-server llama-cli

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
	caffeinate -dimsu $(PY) -m agentvar.runner.matrix --config $(CONFIG) $(if $(NAME),--name $(NAME))

check-integrity:
	@test -n "$(BLOCK)" || (echo "usage: make check-integrity BLOCK=<name>"; exit 2)
	$(PY) -m agentvar.runner.integrity $(BLOCK)

# Archive a finished block: gzip JSONL + runs/MANIFEST.json (run check-integrity first).
.PHONY: archive
archive:
	@test -n "$(BLOCK)" || (echo "usage: make archive BLOCK=<name>"; exit 2)
	$(PY) scripts/archive_block.py $(BLOCK)

pilot-report:
	$(PY) -m agentvar.reports.pilot_summary > /dev/null
	$(PY) -m agentvar.reports.pilot_doc

# Phase 5: frozen confirmatory analysis (DATA = block dir, OUT = output dir).
.PHONY: analysis
DATA ?= runs/main
OUT ?= results
analysis:
	$(PY) -m agentvar.analysis.confirmatory.run --data $(DATA) --out $(OUT)

demo:
	scripts/serve.sh status >/dev/null 2>&1 || scripts/serve.sh start
	$(PY) -m agentvar.runner.matrix --config configs/demo.yaml
	$(PY) -m agentvar.runner.integrity demo || true
	$(PY) -m agentvar.reports.samples runs/demo/episodes.jsonl --out runs/demo/samples --limit 8

# Phase 7 report layer (not frozen): exploratory + figures + examples + Turkish summary from a results dir.
results-report:
	@test -n "$(DATA)" -a -n "$(OUT)" -a -n "$(SUMMARY)" || (echo "usage: make results-report DATA=runs/<b> OUT=results[/x] SUMMARY=docs/<f>.md [DEMO='banner']"; exit 2)
	$(PY) -m agentvar.analysis.exploratory.s_identity --data $(DATA) --out $(OUT) > /dev/null
	$(PY) -m agentvar.reports.figures --results $(OUT) $(if $(DEMO),--banner "$(DEMO)")
	$(PY) -m agentvar.reports.examples --data $(DATA) --results $(OUT) $(if $(DEMO),--banner "$(DEMO)")
	$(PY) -m agentvar.reports.results_doc --results $(OUT) --data $(DATA) --out $(SUMMARY) $(if $(DEMO),--demo "$(DEMO)")
