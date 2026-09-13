# Protocol Amendment — Held-Out Execution Compatibility

**Date:** 13 September 2026

**Timing:** post-Qwen-core and post-Gemma-robustness results

**Scope:** execution compatibility only

The canonical Qwen core and Gemma robustness results were already known before
this amendment. The six held-out templates were defined and frozen before those
results, and Step 9A made zero held-out model calls. Their content, instance
dimensions, probes, methods, runtime, metrics, and separate generalization
analysis contract remain immutable.

Step 9A identified a representation gap: evaluation schemas, canonical template
resolution, the shared executor's instance selector, and the production runner
accepted construction identities only. This amendment permits only explicit
cohort discrimination, strict cohort-scoped template validation, exact lookup
of the already-frozen held-out templates, and a separately namespaced runner,
seal, and analysis gate.

`PRIMARY` accepts only `F*-C*`, `PRIMARY_HELDOUT` accepts only `F*-H*`, and
`SECONDARY_ROBUSTNESS` accepts only `F*-C*`. PF02 remains a separate synthetic
namespace marked `PREFLIGHT_ONLY`, `NOT_HELDOUT`, and `NOT_FOR_ANALYSIS`.
Mixed or unknown identities fail closed. `PRIMARY_HELDOUT` reuses the exact
primary Qwen runtime; Gemma is rejected.

The codec resolves a held-out template by exact template ID and family against
the frozen held-out registry. It never maps H to C and uses neither hidden truth
nor observed results. All six methods, candidate generation and ordering, the
0.55 threshold, four 0.25 weights, five counterfactual repetitions with seeds
42–46, repair/feedback/verification rules, probes, judges, metrics, and
statistics are unchanged. Ordinary methods remain recovery-visible only; B3
alone receives complete lineage through `OracleMethodInputV02`.

Production execution is restricted to a direct fresh child of
`runs/experiment-II-v02/heldout/`, with the frozen 3,888-cell Step 9A plan,
create-only terminals, immutable attempts, explicit resume, and deterministic
36 × 108 operational batches. Held-out evidence seals independently and
analysis is blocked until all 3,888 canonical terminals are accounted for with
zero missing or duplicates. Core-versus-held-out comparison additionally
requires the exact canonical Qwen seal and remains non-pooled.

Step 9B authorizes no BV02 held-out execution. Real model calls, if used for
validation, are restricted to excluded PF02 fixtures. EXT1, Experiment III,
paper changes, and scientific redesign remain prohibited.
