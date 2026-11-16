---
name: paper-provenance
description: Rules and tooling for the English LaTeX paper - number-to-macro pipeline, check-numbers script, citation hygiene, claim strength matching the result classification, AI-assistance disclosure. Use in Phase 9 and whenever paper/ is edited.
---
# Paper and number provenance

## Layout
```
paper/main.tex            # \input{generated/macros} early; \input sections
paper/sections/*.tex      # abstract, intro, related, method, results, discussion, limitations, conclusion, appendix
paper/generated/          # copied by `make paper` from results/ (macros.tex, tables/*.tex, figs/*.pdf) — never hand-edited
paper/refs.bib            # verified entries only
```
`make paper` = copy results → generated, `latexmk -pdf -outdir=build main.tex`. If a school template arrives, swap the class, keep sections.

## check-numbers (`scripts/check_numbers.py`, run in `make check`)
- Scan `paper/sections/*.tex` for numeric literals (regex for digits with optional . , %).
- Whitelist: years (19xx/20xx), section/figure/table refs, protocol constants listed in `scripts/number_whitelist.yaml` (e.g. 24 tasks, 8 cells, 0.7, 0.95, 12, 10%, 2), citation keys.
- Any other literal → fail with file:line. Results must appear only via macros.
- Also verify every `\newcommand` macro used in sections exists in `generated/macros.tex` and that `macros.tex` matches `results/numbers.json` (regenerate and diff).

## Claim language by classification
| Classification | Allowed phrasing |
|---|---|
| informative effect | "Under load, outcome disagreement changed by \thetaPoint{} (95% CI ...) when the environment was perturbed" + scope limiters |
| precise bound | "For the tested system, the interaction lies within ±\deltaValue{}; we can rule out effects larger than ..." |
| inconclusive | "Our data are compatible with both negligible and practically important interactions"; no "no effect" |
Never: "first", "novel" (unless with precise scope), "proves", causal claims about first divergent actions.

## AI assistance (Method subsection, mandatory)
State plainly: the agent under test is the local model; Claude (Anthropic) was used via Claude Code to write environment/agent/runner/analysis code, draft tasks, and draft text; all code was tested, logs were manually inspected weekly by the author, every reported number is generated from logs, and the author reviewed/edited all text. Follow the school's AI policy if stricter.
