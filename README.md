# agentvar — why does the same agent behave differently on a rerun?

A preregistered 2×2×2 factorial study of run-to-run variability of a local LLM agent. The agent under test is a
fixed, quantized model (Qwen3-4B-Instruct-2507, Q8_0 GGUF) served by `llama-server` (llama.cpp, pinned build) on
Apple Silicon / Metal. Three interventions are switched on and off:

| Factor | Level 0 | Level 1 |
|---|---|---|
| **D** decoding | greedy | seeded sampling |
| **S** server load | single focal episode | focal episode + closed-loop background load |
| **E** environment | clean | bounded compound perturbation (transient errors + ordering) |

24 office tasks (files / inventory / calendar) with code-based final-state verifiers, r = 6 repetitions per cell
(1152 episodes). The primary estimand is the S×E interaction under greedy decoding,
`theta = [V(D0,S1,E1) − V(D0,S0,E1)] − [V(D0,S1,E0) − V(D0,S0,E0)]`, where `V` is the probability that two
independent runs disagree on the verified success outcome. The protocol and analysis code were frozen before the
main run (`protocol-v3`, `analysis-v1`); see [`docs/PREREGISTRATION.md`](docs/PREREGISTRATION.md).

Results and their classification are in the paper (`paper/build/main.pdf`, built with `make paper`) and in the
auto-generated Turkish summary [`docs/RESULTS_SUMMARY.md`](docs/RESULTS_SUMMARY.md). No result number is written by
hand: every number in the paper is a LaTeX macro generated from `results/` (checked by `make check-numbers`).

## Layout
```
agentvar/        env/ (pure state-machine tools + tasks), agent/ (framework-free loop), serving/ (llama-server, load),
                 runner/ (matrix, resume, integrity), tracelog/, analysis/{confirmatory (frozen), exploratory}/, reports/
configs/         YAML configs (main.yaml = preregistered main block)
runs/            archived logs (runs/main/*.jsonl.gz, sha256 in runs/MANIFEST.json)
results/         machine-generated numbers.json, macros.tex, tables, figures
paper/           LaTeX source (sections/, refs.bib); generated/ is copied from results/
docs/            protocol, preregistration, decisions, progress, reviews (working notes in Turkish)
```

## Reproduce the tables, figures and paper from the archived logs
Requirements: macOS (verified; Linux untested), [`uv`](https://docs.astral.sh/uv/) (Python 3.12), `make`, and
[`tectonic`](https://tectonic-typesetting.github.io/) for the PDF (`brew install tectonic`). No model or GPU is needed
for this step.
```bash
make setup        # uv sync + pre-commit
make reproduce    # unpack + verify logs, frozen analysis, report layer, paper macros;
                  # fails if any committed result differs; then builds paper/build/main.pdf
make check        # lint + tests + check-numbers
```

## Re-running the experiment (hardware-bound)
The preregistered block needs an Apple Silicon Mac (the main block ran on one Apple M5 MacBook Pro, 16 GB), the
llama.cpp submodule at the commit in [`docs/ENVIRONMENT.md`](docs/ENVIRONMENT.md) and the model file (sha256
recorded there; not in git):
```bash
make llama && make models && make server
make sanity                                   # D0·S0·E0 determinism check
make run CONFIG=configs/main.yaml             # ~9 h, resumes after interruption
make check-integrity BLOCK=main && make analysis
```
Bit-identical outputs are expected only on the same hardware/backend/build; numerical nondeterminism under
concurrent load is one of the objects of study. A step-by-step handoff guide (Turkish) is in [`BASLA.md`](BASLA.md).

## AI assistance
The agent under test is the local model. Claude (Anthropic), via Claude Code, wrote most of the environment, agent,
runner and analysis code, drafted the tasks and drafted the paper text, and Claude Code sessions launched and monitored the runs; the author
reviewed and edited the text.
All code is tested and every reported number is generated from the logs.

## Citation and license
See [`CITATION.cff`](CITATION.cff). License: not yet chosen by the author (all rights reserved until a `LICENSE`
file is added).
