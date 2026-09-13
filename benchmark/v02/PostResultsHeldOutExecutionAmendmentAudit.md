# Post-Results Held-Out Execution Amendment Audit

**Date:** 13 September 2026

**Result:** zero scientific-semantic changes

| File | Allowed classification | Change boundary |
|---|---|---|
| `eval/v02/schemas.py` | COHORT_SCHEMA, TEMPLATE_ID_VALIDATION | Add the frozen held-out cohort and fail-closed C/H identity correlation while retaining existing serialization. |
| `eval/v02/probe_packs.py` | TEMPLATE_RESOLUTION | Select the frozen construction or held-out registry; probe definitions and case builders are unchanged. |
| `eval/v02/validation.py` | COHORT_SCHEMA, TEMPLATE_ID_VALIDATION | Validate visible method input against the matching frozen instance manifest; hidden-truth rules are unchanged. |
| `eval/v02/ir_canonical_execution.py` | TEMPLATE_RESOLUTION | Resolve exact F*-H* identities from the held-out registry without translation. |
| `eval/v02/cell_executor.py` | PLAN_SELECTION, ORCHESTRATION | Select the frozen cohort plan/instance/runtime while reusing the same execution stages and method dispatch. |
| `eval/v02/heldout_execution.py` | TEMPLATE_RESOLUTION, PLAN_SELECTION, ORCHESTRATION, NAMESPACE | Load hash-locked Step 9A artifacts and perform no-model readiness audits. |
| `eval/v02/heldout_runner.py` | PLAN_SELECTION, ORCHESTRATION, NAMESPACE, PERSISTENCE, SEALING, ANALYSIS_GATE | Separate Qwen held-out runner, resume, seal, and non-pooling gates. |
| `configs/benchmark_v02_heldout_execution_protocol.json` | DOCUMENTATION | Machine-readable amendment boundary. |
| `configs/benchmark_v02_heldout_template_resolution_lock.json` | TEMPLATE_RESOLUTION, DOCUMENTATION | Exact six-template resolution lock. |
| `configs/benchmark_v02_heldout_runner_lock.json` | PLAN_SELECTION, NAMESPACE, PERSISTENCE, SEALING, DOCUMENTATION | Combined compatibility fingerprint and readiness lock. |
| `tests/test_benchmark_v02_step9b.py` | TEST | Cohort isolation, exact resolution, no-model audits, regression, evidence, namespace, seal, and analysis gates. |
| `benchmark/v02/ProtocolAmendment-HeldOutExecution.md` | DOCUMENTATION | Human-readable post-results declaration. |
| `benchmark/v02/Decisions.md` | DOCUMENTATION | Rationale appended without rewriting prior decisions. |
| `benchmark/v02/Flow.md` | DOCUMENTATION | Held-out execution flow appended. |
| `benchmark/v02/ExperimentMachine.md` | DOCUMENTATION | Step 9A blocker, Step 9B correction, and future-run requirements appended. |

No changed file or line is classified as TEMPLATE_SEMANTICS,
BENCHMARK_SEMANTICS, ALGORITHM, PROMPT_SEMANTICS, CANDIDATE_LOGIC,
REPAIR_LOGIC, PROBE_SEMANTICS, JUDGE, METRIC, or STATISTICS.

The six template fingerprints, three Step 9A materialized artifact hashes,
Step 9A held-out execution fingerprint, shared cell-executor fingerprint,
primary Qwen runtime fingerprint, algorithm/candidate/identity fingerprints,
Qwen seal, and Gemma seal remain unchanged.
