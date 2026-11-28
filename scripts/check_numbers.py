"""check-numbers (paper-provenance skill): every result number in the paper must come from a generated macro.

Checks
1. ``paper/sections/*.tex``: after removing comments, macro names, ``\\ref``/``\\cite``/``\\label``/``\\input``/
   ``\\includegraphics`` arguments and math-mode subscripts that are identifiers, no numeric literal remains except
   those whitelisted in ``scripts/number_whitelist.yaml`` (design constants, identifiers) or years.
2. Every generated-looking macro (``cells…``, ``theta…``, ``explo…`` …) used in the sections exists in
   ``results/macros.tex``, ``results/paper/macros_extra.tex`` or ``paper/preamble_macros.tex``.
3. ``results/macros.tex`` is exactly what the frozen ``write_macros`` produces from ``results/numbers.json``.
4. ``paper/generated/`` copies (if present) are byte-identical to their ``results/`` sources.
Exit 1 with ``file:line: message`` on any violation.
"""

from __future__ import annotations

import filecmp
import json
import pathlib
import re
import sys
import tempfile

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]
NUM = re.compile(r"(?<![A-Za-z0-9_\\])[-+]?\d+(?:[.,_]\d+)*")
STRIP_ARG = re.compile(
    r"\\(?:ref|eqref|cref|Cref|autoref|cite|citep|citet|label|input|include|includegraphics|url|href|"
    r"begin|end|hypersetup|usepackage|documentclass|bibliography|bibliographystyle|setlength|vspace|hspace)"
    r"\*?(?:\[[^\]]*\])?\{[^}]*\}"
)
MACRO = re.compile(r"\\([A-Za-z]+)")
DIMEN = re.compile(
    r"\d+(?:\.\d+)?(?:pt|em|ex|cm|mm|in)(?![A-Za-z])|\d+(?:\.\d+)?\s*\\(?:linewidth|textwidth|columnwidth)"
)


def load_whitelist() -> tuple[set[str], list[re.Pattern]]:
    w = yaml.safe_load((ROOT / "scripts" / "number_whitelist.yaml").read_text())
    lits: set[str] = set()
    for k, v in w.items():
        if k != "regex_ignored":
            lits |= {str(x) for x in v}
    return lits, [re.compile(p) for p in w.get("regex_ignored", [])]


def defined_macros(paths: list[pathlib.Path]) -> set[str]:
    out: set[str] = set()
    for p in paths:
        if p.exists():
            out |= set(
                re.findall(r"\\(?:newcommand|renewcommand|DeclareMathOperator)\*?\{?\\([A-Za-z]+)", p.read_text())
            )
    return out


def clean_line(line: str) -> str:
    line = re.sub(r"(?<!\\)%.*$", "", line)
    line = STRIP_ARG.sub(" ", line)
    line = DIMEN.sub(" ", line)
    line = MACRO.sub(" ", line)
    return line


def check_sections(errors: list[str]) -> None:
    lits, rx = load_whitelist()
    gen = [ROOT / "results" / "macros.tex", ROOT / "results" / "paper" / "macros_extra.tex"]
    own = [ROOT / "paper" / "preamble_macros.tex", ROOT / "paper" / "main.tex"]
    known = defined_macros(gen + own)
    gen_prefix = re.compile(
        r"^(?:(?:cells|contrast|theta|divergence|load|meta|n|holm|sensitivity|explo|conc|panel|prov)(?=[A-Z])"
        r"|classification$|claims[A-Z])"
    )
    for f in sorted((ROOT / "paper" / "sections").glob("*.tex")):
        for i, line in enumerate(f.read_text().splitlines(), 1):
            code = re.sub(r"(?<!\\)%.*$", "", line)
            for m in MACRO.findall(code):
                if gen_prefix.match(m) and m not in known:
                    errors.append(f"{f.relative_to(ROOT)}:{i}: unknown macro \\{m} (not generated, not whitelisted)")
            for tok in NUM.findall(clean_line(line)):
                t = tok.lstrip("+-")
                if t in lits or any(r.match(t) for r in rx):
                    continue
                errors.append(f"{f.relative_to(ROOT)}:{i}: numeric literal {tok!r} not from a macro")


def check_macros_match(errors: list[str]) -> None:
    from agentvar.analysis.confirmatory.report_tables import write_macros

    n = json.loads((ROOT / "results" / "numbers.json").read_text())
    with tempfile.TemporaryDirectory() as td:
        p = pathlib.Path(td) / "macros.tex"
        write_macros(n, p)
        if p.read_text() != (ROOT / "results" / "macros.tex").read_text():
            errors.append("results/macros.tex: does not match write_macros(results/numbers.json)")


def check_generated_copies(errors: list[str]) -> None:
    g = ROOT / "paper" / "generated"
    if not g.exists():
        return
    for p in sorted(g.rglob("*")):
        if p.is_dir():
            continue
        rel = p.relative_to(g)
        src = ROOT / "results" / rel
        if not src.exists():
            src = ROOT / "results" / "paper" / rel
        if not src.exists() or not filecmp.cmp(p, src, shallow=False):
            errors.append(f"paper/generated/{rel}: stale or without source in results/")


def main() -> int:
    errors: list[str] = []
    check_macros_match(errors)
    if (ROOT / "paper" / "sections").exists():
        check_sections(errors)
    check_generated_copies(errors)
    for e in errors:
        print(e)
    print(f"check-numbers: {'OK' if not errors else f'{len(errors)} problem(s)'}")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
