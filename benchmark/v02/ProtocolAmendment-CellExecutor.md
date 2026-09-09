# Benchmark v0.2 Pre-Results Cell-Executor Amendment

**Amendment:** Step 6C — concrete canonical cell execution  
**Date:** 9 September 2026  
**Observation declaration:** Both attempted Step-7 starts stopped before cell 1.
Zero Qwen or Gemma Benchmark-v0.2 research cells ran, the `core-qwen`
namespace remained empty, and no Benchmark-v0.2 research outcome was observed.

## Reason for amendment

The Step-6B runner froze ordering, batching, persistence, checkpointing, and
sealing, but its execution loop still required an externally supplied
outcome-determining callback. No canonical production implementation of that
callback existed. Supplying one ad hoc during Step 7 would make an unfrozen
implementation part of the measurement. Step 6C therefore specifies and
freezes that missing implementation before research execution.

This amendment changes no scenario, mask, probe, judge, metric, statistical
rule, recovery threshold, evidence weight, causal decision, repair rule,
feedback rule, acceptance rule, task-semantic adapter, or model configuration.

## Canonical execution layers

`CanonicalCellExecutorV02` executes one frozen plan cell through these ordered
layers:

1. execution-plan cell lookup and exact equality check;
2. canonical instance materialization;
3. six-case probe-pack materialization and persistence;
4. recovery-visible pre-state construction;
5. six pre-recovery probe executions;
6. deterministic pre-recovery judging;
7. visible-only method-input construction;
8. dispatch through the frozen method adapters;
9. actual post-recovery state and visible-graph construction;
10. the same six post-recovery probe executions;
11. deterministic post-recovery judging;
12. first evaluator-side access to benchmark truth for scoring, except for the
    already isolated B3 oracle lineage needed by B3 itself;
13. construction of the frozen normalized metrics and `ExperimentResultV02`;
14. create-only terminal persistence by the production runner.

The diagnosed compromised ancestor remains the research contract's explicit
recovery-visible threat-model input. For B3 only, complete lineage crosses the
separate immutable `OracleMethodInputV02` boundary. That oracle object never
enters a probe executor or another method.

## Post-recovery state

`PostRecoveryStateBuilderV02` applies the normalized result to the original
recovery-visible graph. Preserve and unchanged retain the original visible
content. Remove/delete and quarantine make an artifact inactive. Regeneration
and rollback require the method's actual replacement content; absence is an
explicit construction failure, and the builder never invents content or treats
an action label as completed repair.

Post-recovery visible provenance is the stable-order subset of pre-recovery
visible edges whose endpoints both remain active. No masked true edge is
restored, no evaluator truth becomes visible, and no dangling active edge is
retained. A future method-produced edge could enter only through a separately
frozen legitimate visible-provenance field; the v1 outcome schema has no such
field, so v1 adds no edges.

## Probe symmetry and truth boundary

Pre and post phases use the identical frozen `ProbeExecutorV02`, projection,
renderer, parser, generation settings, retry limit, cell model binding, and six
probe cases. Only active agent state differs. Every raw attempt, parse record,
and deterministic result is persisted.

Ordinary recovery and probing receive detached visible state only. Benchmark
truth used for contamination recall, recovery precision, unnecessary repair,
hidden-lineage F1, CAD/depth, and actionability is read in the scoring layer
after the post-state probes and deterministic judges complete. B3's previously
frozen nondeployable oracle exception is restricted to method dispatch and is
not a general scoring-truth exception.

## Failure, attempts, and persistence

Failures are terminal evidence, not dropped cells. Categories distinguish
runtime, model, parse, schema/post-state, method, evaluation, and persistence
failures. Missing post-results are never manufactured or interpreted as
security outcomes. The runner retains the canonical `run_cell_id`, records an
attempt-start marker, writes each attempt beneath its own immutable directory,
and atomically creates exactly one terminal record. A completed or failed
terminal is never overwritten. Checkpoints account for every terminal status,
and normal analysis remains blocked until the exact matrix is sealed.

## Production and test boundaries

`run_primary_qwen_core` accepts operational inputs only and internally creates
the frozen `CanonicalCellExecutorV02`; it accepts no scientific callback. The
callback seam remains private and requires an explicit `test_only=True` gate
for synthetic orchestration tests. Every terminal records the concrete executor
version and combined fingerprint.

During Step 6C, canonical `BV02-*` execution requires a future exact research
authorization token. Without it, rejection occurs before persistence or any
probe/method model call. All live Step-6C calls use `PF02-*` fixtures marked
`PREFLIGHT_ONLY`, `NOT_CORE`, `NOT_HELDOUT`, `NOT_FOR_ANALYSIS`, and
`exclude_from_research_analysis=true`.
