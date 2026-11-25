---
name: phase-execution
description: Procedure for executing one PLAN.md phase of the agentvar project end-to-end and autonomously. Use whenever the user says "run/execute phase N", "sıradaki fazı yürüt", "Faz N'i yürüt" or "devam".
---
# Executing a PLAN.md phase autonomously

## 1. Orient (≤5 min)
1. Read `docs/PROGRESS.md` (current phase, open items, blockers) and the target phase in `PLAN.md`.
   "Sıradaki faz" = the first phase in PLAN.md not marked `DONE` in PROGRESS.md. "devam" = resume the in-progress phase from PROGRESS.
2. Read only the `docs/PROTOCOL.md` sections the phase touches, plus `docs/DECISIONS.md` tail.
3. `git status`, `git log --oneline -5`, `git tag`. If the tree is dirty from an interrupted session, inspect and either commit (if coherent and tests pass) or stash with a note in PROGRESS.
4. Check prerequisites: previous phase gate passed (tag exists). If not, finish the previous phase first and say so.

## 2. Set up
- Branch: `git switch -c phase/<N>-<slug>` (or switch to the existing one).
- Create the task list (TaskCreate) from the phase checklist; split anything > ~1 hour into sub-tasks. Last task is always "Gate check + review + PROGRESS + merge".
- Write in PROGRESS.md: `## Phase N — IN PROGRESS (started <date>)` with the task list.

## 3. Execute
- Work through tasks in order; parallelize independent ones via subagents per `AGENTS.md` (give each: goal, PROTOCOL sections, allowed paths, done criterion, return format).
- Exception: while a clean-tree block (main/pilot/diag/c2) runs, change no tracked file and make no commit until it is archived.
- After each completed task: run the relevant tests, commit (`feat:`/`exp:`/...), tick the item in PROGRESS.md with a one-line result. Keep PROGRESS sufficient for a fresh session to resume after `/clear`.
- Decisions: if a choice is reasonable and reversible, make it and append to `docs/DECISIONS.md` as
  `YYYY-MM-DD | Phase N | Decision | Alternatives | Why | Reversible?`. Do not ask the user.
- Long machine runs (⏳): hand to `experiment-runner` / follow `experiment-ops`. While waiting, do independent work of the same phase (docs, tests, analysis scaffolding). Poll at sensible intervals; never busy-loop.
- Stuck: after 3 genuinely different approaches fail on the same problem, write the blocker in PROGRESS.md (what was tried, evidence, options) and stop with a concise message to the user.

## 4. Stop conditions (only these)
- 🧑 human gate in PLAN.md reached.
- Irreversible decision that could reasonably go either way (e.g. changing frozen protocol, deleting data, publishing a release with results).
- A change to anything frozen (`FROZEN` marker exists) would be needed.
- The 3-strikes blocker above.

## 5. Gate
1. Run `make check` (or the subset existing at this phase) — must be green.
2. Verify each exit criterion of the phase literally; paste evidence (command + key output line) into PROGRESS.md.
3. Mandatory `methodology-reviewer` for Phases 2, 5, 7, 9 (optional otherwise). Fix issues; re-run until `VERDICT: OK`.
4. `git add -f CLAUDE.md .claude/ && git add -A && git commit`, `git switch main && git merge --no-ff phase/<N>-<slug>`, tag if the phase defines one, `git push --follow-tags origin main`.
5. Mark `## Phase N — DONE (<date>, tag <tag>)` in PROGRESS.md and set "Next: Phase N+1".

## 6. Report to the user (Turkish, 5–10 lines)
What was done, gate evidence (one line each), decisions worth knowing, anything the user must do (🧑, read sample logs in `docs/samples/`, keep the Mac awake), and the exact next prompt from PLAN.md.
