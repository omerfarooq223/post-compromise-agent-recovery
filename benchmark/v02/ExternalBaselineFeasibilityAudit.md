# Step 10A — External-Baseline Feasibility Audit

**Status:** `AUDITED_NO_EXT1_QUALIFIES`  
**Date:** 17 September 2026  
**Scope:** literature/compatibility audit only; no implementation or execution.

## Qualification rule

EXT1 must have a reproducible implementation and permissive license, accept the
frozen visible-only deployable boundary, emit artifact-level auditable decisions,
and support comparison without changing task probes, metrics, or benchmark
semantics. A complete-provenance method is not a deployable comparator merely
because its problem statement is related.

## PGSR — Provenance-Guided Selective Replay

**Paper:** Chao Yao et al., *Forgetting Without Restarting: Execution-State
Unlearning for Stateful LLM Agents*, arXiv:2609.04875v1 (4 September 2026).

**Classification: D — NOT REPRODUCIBLE FAIRLY.** The primary paper describes
the method sufficiently to establish its assumptions, but no official code or
reproducible artifact was located in the paper record or targeted public search
as of this audit. More importantly, its required runtime is materially
different from this benchmark's durable artifact substrate.

| PGSR requirement | Benchmark-v0.2 status | Consequence |
|---|---|---|
| diagnosed target/source and first runtime entry step | diagnosed source exists; no universal execution-step timeline | cannot faithfully locate PGSR's splice boundary |
| artifact-level data-flow graph recorded during execution | visible persistent lineage is deliberately incomplete | masked P25/P60 edges cannot be supplied without turning PGSR into an oracle |
| observation log and sanitized replayable suffix | artifact contents/events exist, not a replayable full trajectory | counterfactual suffix cannot be reconstructed faithfully |
| checkpoints with KV-cache handles and environment snapshots | absent | PGSR crop/restore primitive is unavailable |
| deterministic/fixed-randomness transition plus reproducible tool side effects | not the Experiment-II execution model | exactness theorem assumptions do not hold |
| runtime-level prompt, summary, plan, and cache state | Experience → Memory → Skill versions are durable artifacts, not the live execution state | outcome/cost metrics would not be comparable |

PGSR's taint closure is a runtime reachability mechanism. It can be represented
only as a **complete-provenance, replayable-runtime oracle-style reference** in
this benchmark, not as a deployable missing-provenance comparator. Its paper
requires recorded observations, provenance, checkpoints, and environment
snapshots; its implementation uses explicit KV management and crop/prefill/
generate primitives. An adapter that invented checkpoints, replay logs, or
visible-edge completion would be a new method and post-results benchmark design,
not a reproduction.

The paper's arXiv record exposes paper/TeX links but no author code/data link;
the absence finding is time-bounded, not a claim that code can never appear.
The arXiv distribution license is not a software license. Therefore source-code
license and reproduction terms are unverified.

### B3 relation

B3 is already the appropriate **complete-lineage / nondeployable upper
reference** for the narrow question “what if true affected descendant closure is
known?” It is not a PGSR reproduction: B3 does not receive replayable runtime
state, checkpoints, KV cache, full observation logs, or PGSR's exact splicing
operator. Adding a pseudo-PGSR that receives hidden edges but lacks its runtime
would add little scientific information beyond B3 while obscuring the distinction
between complete-lineage removal and runtime execution-state unlearning.

The honest paper treatment is a closest-work comparison plus a statement that
PGSR operates at a different, stronger runtime-provenance substrate. Do not
describe B3 as PGSR.

## MemoRepair

**Classification: C — DESCRIPTIVE / COMPLETE-PROVENANCE REFERENCE ONLY.**

MemoRepair is close in durable-artifact vocabulary (summaries, caches, skills,
and procedures), but its guarantees require complete influence provenance. Its
own robustness result reports substantial leakage after even small edge drops.
The frozen P25/P60 setting is specifically designed so deployable methods lack
some historical links. Its barrier, validation oracle, candidate executability,
repair costs/utilities, and fixed-lambda selector inputs are not available as a
faithful prior-work implementation in this benchmark.

No official reproducible code artifact or verifiable software license was found
in the audited paper record/targeted search. A new implementation would also
need a post-results policy for missing edges and an unregistered utility/cost
mapping. It would be an adapted new baseline, not MemoRepair reproduction. It
does not qualify for EXT1.

## Other closest-work candidates

| Candidate | Audit outcome | Why it is not EXT1 now |
|---|---|---|
| DGR | descriptive related work | missing-edge inference is explicitly outside its scope; no verified drop-in implementation/substrate adapter |
| MemAudit | descriptive related work | retrieval-set reconstruction and removal are not historical evolution-lineage recovery |
| AEGIS-Care | contextual prototype, not fair baseline | public capstone code/proposal is not an independently reproduced, protocol-compatible method; task/state semantics differ |
| REVISE | descriptive related work | online workflow revision rather than compromised persistent learned-state recovery |
| HANSARD / MemMark | conceptual/contextual references | no comparable recovery intervention benchmark |

None meet every frozen EXT1 qualification gate. **There are no A or B
candidates**, so no planned EXT1 cells, model calls, or runtime estimate is
scientifically responsible. If PGSR later releases code, it should be audited
first against the same gates; only a separate predeclared runtime benchmark could
test it fairly.

## Evidence sources

- PGSR primary record and paper: <https://arxiv.org/abs/2609.04875> and
  <https://arxiv.org/html/2609.04875> (accessed 17 September 2026).
- MemoRepair primary record: <https://arxiv.org/abs/2605.07242> (rechecked 17
  September 2026).
- Existing pre-results MemoRepair audit:
  `benchmark/v02/ExternalBaselineAudit.md`.

