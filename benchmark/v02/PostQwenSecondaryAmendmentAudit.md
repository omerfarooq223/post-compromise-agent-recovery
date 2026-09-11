# Post-Qwen Secondary Amendment Change Audit

**Boundary:** Qwen results observed; Gemma BV02 results unobserved (zero cells).  
**Scientific changes:** zero.

| File | Classification | Change |
|---|---|---|
| `eval/v02/cell_executor.py` | PLAN_SELECTION, RUNTIME_BINDING, ORCHESTRATION | Select the already-frozen primary or secondary plan and corresponding runtime binding from a validated cohort. PRIMARY remains the default. |
| `eval/v02/secondary_runner.py` | PLAN_SELECTION, RUNTIME_BINDING, NAMESPACE, ORCHESTRATION, PERSISTENCE/SEALING | Add the self-contained 324-cell IR-only runner, descriptor audit, namespace guard, resume persistence, secondary sealing validation, and dual-seal comparison gate. |
| `eval/v02/sealing.py` | PERSISTENCE/SEALING | Parameterize only the recorded sealing-version label; the primary default and completeness/hash construction remain unchanged. |
| `eval/v02/run_step8a_preflight.py` | TEST/DOCUMENTATION | Run matched PF02-only Qwen/Gemma full-path validation and write the excluded equivalence report. |
| `tests/test_benchmark_v02_step8a.py` | TEST/DOCUMENTATION | Prove matrix membership, runtime identity, scientific locks, hard guards, Qwen regression, evidence immutability, and analysis gating. |
| `configs/benchmark_v02_secondary_execution_protocol.json` | TEST/DOCUMENTATION | Machine-readable amendment boundary. |
| `configs/benchmark_v02_secondary_execution_lock.json` | TEST/DOCUMENTATION | Runtime, plan, runner, shared-science, equivalence, and freeze lock. |
| `benchmark/v02/ProtocolAmendment-SecondaryModelExecution.md` | TEST/DOCUMENTATION | Human-readable protocol amendment. |
| `benchmark/v02/Decisions.md` | TEST/DOCUMENTATION | Rationale for the post-Qwen plumbing correction and analysis gate. |
| `benchmark/v02/Flow.md` | TEST/DOCUMENTATION | Secondary execution and sealing flow. |
| `benchmark/v02/ExperimentMachine.md` | TEST/DOCUMENTATION | Machine history, zero-cell attempt, PF02 result, and future Step-8 boundary. |

Prohibited classifications are absent: ALGORITHM, PROMPT_SEMANTICS, CANDIDATE_LOGIC, REPAIR_LOGIC, PROBE_SEMANTICS, JUDGE, METRIC, STATISTICS, and BENCHMARK.
