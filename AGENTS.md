# Repository Operating Guide

## Project Mission

This repository researches post-compromise causal recovery for self-evolving AI agents under incomplete provenance. The core evolutionary pipeline is **Experience → Memory → Skill**.

## Sources of Truth

Apply repository guidance in this order:

1. `research_contract.md` — authoritative research scope, research question, assumptions, claims, and non-claims.
2. `AGENTS.md` — engineering workflow and repository operating rules.
3. The current user/Codex task prompt — the requested implementation step within the boundaries above.
4. Existing schemas and tests — implemented technical contracts and expected behavior.

Never silently reinterpret, weaken, or expand `research_contract.md`. If a task appears to conflict with it, stop and report the conflict.

## Research Guardrails

- Put research validity before UI or product polish.
- Do not expand research or engineering scope without explicit instruction.
- Do not implement future-week components prematurely.
- Preserve strict separation between hidden benchmark ground truth and recovery-visible provenance.
- Do not equate exposure with causal contamination.
- Describe counterfactual evidence as behavioral-dependence evidence, not universal formal causal proof.

## Engineering Rules

- Use Python 3.11 and the project `.venv`.
- Activate `.venv`, then run tests with `python -m pytest`.
- Keep implementations minimal, inspectable, deterministic, and reproducible.
- Prefer explicit, simple designs over unnecessary abstractions.
- Reuse existing Pydantic schemas instead of duplicating data models.
- Preserve immutable, versioned historical artifacts; create successor versions instead of rewriting history.
- Do not introduce dependencies unless the current task genuinely requires them.
- Do not add frontend or product work unless explicitly requested.

## Repository Map

- `agent/` — artifact schemas, lifecycle behavior, and explicitly requested agent-evolution components.
- `provenance/` — lineage and evolution-event contracts; provenance logic belongs here when requested.
- `benchmark/` — controlled synthetic benchmarks and separation of hidden truth from visible state.
- `attacks/` — controlled synthetic malicious or defective scenarios only.
- `recovery/` — post-compromise recovery methods when their implementation step is authorized.
- `baselines/` — required comparison recovery strategies.
- `eval/` — evaluation schemas, metrics, manifests, and analysis support.
- `configs/` — versioned, reproducible experiment configuration.
- `tests/` — deterministic automated validation of implemented contracts and behavior.
- `paper/` — research writing and paper-supporting material.
- `runs/` — generated experiment outputs and run records; keep only `.gitkeep` under version control by default.
- `dashboard/` — reserved frontend area; leave empty unless frontend work is explicitly requested.

## Validation Before Finishing Any Task

- Run `python -m pytest` in the project `.venv`.
- Inspect `git diff` and the working-tree status.
- Check for accidental scope creep and unintended files or dependencies.
- Report files changed, test results, assumptions, and unresolved issues.
- Do not proceed beyond the explicitly requested step.

## Git Policy

- Do not create commits unless explicitly asked.
- Do not create branches unless explicitly asked.
- Preserve the user's current one-commit-per-day workflow.

## Documentation Update Policy

`AGENTS.md` may be updated when repository structure, test commands, or stable engineering conventions genuinely change.

Do not modify research scope, claims, assumptions, or `research_contract.md` merely to match implementation. Any research-contract change requires explicit user instruction.
