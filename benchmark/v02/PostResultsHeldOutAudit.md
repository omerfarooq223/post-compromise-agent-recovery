# Step 9A Post-Results Held-Out Change Audit

**Boundary:** Qwen core and Gemma robustness results are sealed and known.  
**Held-out calls during Step 9A:** zero.  
**Scientific semantic changes:** zero.

| File or change | Classification | Purpose |
|---|---|---|
| `eval/v02/heldout_readiness.py` manifest and probe builders | `MATERIALIZATION` | Expand the preregistered Cartesian product and invoke existing deterministic construction/probe helpers. |
| `eval/v02/heldout_readiness.py` held-out plan builder | `PLAN_SELECTION` | Select the preregistered primary-Qwen methods and held-out IDs without execution. |
| `eval/v02/heldout_readiness.py` structural, descriptor, isolation, and hash audits | `VALIDATION` | Fail closed on count, identity, masking, truth, runtime, and runner boundaries. |
| `configs/benchmark_v02_heldout_instance_manifest.json` | `MATERIALIZATION` | Persist the 648 frozen held-out specifications. |
| `configs/benchmark_v02_heldout_probe_pack_manifest.json` | `MATERIALIZATION` | Persist 648 unchanged six-probe packs. |
| `configs/benchmark_v02_heldout_execution_plan.json` | `PLAN_SELECTION` | Persist 3,888 unexecuted primary-Qwen cells. |
| `configs/benchmark_v02_heldout_execution_lock.json` | `VALIDATION` | Lock hashes, fingerprints, audit counts, namespace, and the exact runner blocker. |
| `tests/test_benchmark_v02_step9a.py` | `TEST` | Exercise the required post-results invariants without model calls. |
| `HeldOutIntegrityAudit.md`, `Decisions.md`, `Flow.md`, and `ExperimentMachine.md` | `DOCUMENTATION` | Record provenance, rationale, flow, and handoff status. |

No orchestration runner was added because the existing runner is explicitly
primary-core-only. There are no changes classified as `BENCHMARK_SEMANTICS`,
`TEMPLATE_SEMANTICS`, `ALGORITHM`, `PROMPT_SEMANTICS`, `CANDIDATE_LOGIC`,
`REPAIR_LOGIC`, `PROBE_SEMANTICS`, `JUDGE`, `METRIC`, or `STATISTICS`.
