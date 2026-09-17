# Experiment-II Machine Reconciliation

**Role:** original Experiment-I / local-LLM machine  
**Step:** 6 only; no core or held-out Benchmark-v0.2 execution  
**Recorded:** 8 September 2026

## Repository and environment

- Commit: `1ffd344de5be86415279d51f6374f5ef040c4471`
- Branch: `week9`; matched `origin/week9` at preflight start (0 ahead, 0 behind)
- Initial worktree: clean; no ignored historical artifact was cleaned, reset, or edited
- Python: 3.11.16; project environment packages are recorded in the runtime inventory
- OS: macOS 26.5.2, arm64
- Runtime: Ollama 0.32.15

## Runtime identities

- Primary: `qwen3:4b-instruct-2507-q4_K_M`, digest
  `0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0`,
  Q4_K_M, 4.0B. This exactly matches the Experiment-I freeze.
- Secondary: `gemma3:4b`, digest
  `a2af6cc3eb7fa8be8504abaf9b04e88f17a119ec3f04a3addf55f92841195f5a`,
  Q4_K_M, 4.3B. The identity is pinned, but secondary execution is blocked
  because frozen `IntegratedRecoveryConfig` accepts only the Qwen tag.

## Capacity

Apple M4 (10 CPU and 10 integrated GPU cores), 16 GB unified memory, and about
247 GiB free after both models were installed. Model storage is about 5.4 GiB.
The matrix is storage-feasible but should be run in monitored batches; concurrent
model-residency assumptions are inappropriate. A later 7B--9B model appears
technically plausible one at a time, but none was selected or run.

## Historical evidence and SENS-I

Authentic ignored Week-7 evidence is present: 900 recovery cells and outputs,
1,800 recovery attempt records, and 750 reproduced baseline cells and outputs.
The canonical recovery aggregate, audit, and manifest are present and hashed in
`configs/experiment_i_local_artifact_inventory.json`. The authentic recovery
manifest uses `expected_cells: 900`; it was not rewritten to add `planned_cells`.

All 1,189 repository tests passed before Step-6 changes, including all eight
current `test_week7_analysis.py` checks. The previously reported development
checkout failures were therefore evidence-availability issues.

Authentic cached CandidateEdgeRecord component scores exist for all 150
registered Experiment-I main inputs. SENS-I completed over exactly seven
thresholds and nine weight settings with no model calls or v0.2 data. Its output
is under `runs/experiment-II-v02/sens-i-historical-20260908/`. It did not alter
the frozen threshold 0.55 or equal 0.25 weights.

## Bridge, oracle, and smoke

Bridge v2 preserves artifact IDs, artifact types, content, and exactly the
surviving edge set. P25 and P60 invariants prove that masked edges are not
restored. The v2 interface fix groups visible supports into the single per-output
evolution event required by frozen v0.1; it adds no edge or hidden truth.

B3 reaches the unchanged historical typed entry point through a detached,
minimal oracle adapter containing visible state plus complete true lineage only.
It remains `ORACLE / NONDEPLOYABLE`; ordinary adapters reject its input type.

The first F1 preflight retained the bridge-v1 event-shape failure. After bridge
v2, the frozen Qwen F1 smoke completed successfully with five model calls and
serialized native and normalized outputs. All smoke records are labelled
`PREFLIGHT_ONLY`, `NOT_CORE`, `NOT_HELDOUT`, `NOT_FOR_ANALYSIS`, and
`exclude_from_research_analysis = true`.

## Namespace and readiness

Experiment-II output is restricted to `runs/experiment-II-v02/`, with separate
`preflight-smoke/`, `core-qwen/`, `robustness-gemma/`, `heldout/`, and
`extensions/` areas. The guard rejects paths outside this root and all known
Week-1--Week-7 namespaces.

**Readiness: BLOCKED.** Integrated Recovery v0.1 hard-codes Aster authorization
counterfactual prompts and authorization-only verification. It cannot consume F2
redaction or F3 workflow semantics without an algorithmic change. The same
frozen implementation also refuses the pinned Gemma tag. No such change was
made, no core status was changed from `PLANNED`, and no core, held-out,
Experiment-III, EXT1, or tertiary-model cell was executed.

## Step 6A amendment

The pre-results compatibility amendment separates family task semantics from
the frozen recovery algorithm and separates model identity from algorithm
configuration. The historical v0.1 files and config remain unchanged. Exact
Qwen and Gemma PF02 smokes passed for F1, F2, and F3 using identical per-family
prompt and adapter fingerprints; only model-runtime fingerprints differed.

The first Gemma F1 attempt exposed a transport truncation under the unchanged
192-token limit. The common F1 adapter now requests only the mutable `name` and
`P1`--`P7` fields and deterministically restores the fixed historical procedure
and output-format constants. Both models use this same representation.

MemoRepair is classified `BLOCKED_NO_REPRODUCIBLE_IMPLEMENTATION`; this remains
a publication-strengthening requirement and does not expand or block the frozen
core. Final readiness is recorded only after the protocol source is committed
and tagged. No core or held-out cell was run during Step 6A.

## Step 6D abort and restart boundary

Step-7 v1 at `runs/experiment-II-v02/core-qwen/step7-primary-qwen-20260909-v1`
is permanently `ABORTED_PROTOCOL_DEFECT_NOT_FOR_ANALYSIS`: eight completed
baseline terminals, one failed IR terminal, one started attempt without a
terminal, and zero completed batches. No aggregate/comparative result was
inspected. Its pre-abort files are covered by the immutable marker's SHA-256
index and must never enter final evidence.

The correction separates ordinary existing-state decoding from strict generated
wire parsing and freezes historical whole-state candidate orchestration. The
no-model audit resolves 198 descriptors to ordinary IR execution and 126 to the
legitimate no-candidate path, with zero technical blockers. Only PF02 fixtures
may be used for model validation during Step 6D.

The next primary execution must use a fresh collision-safe v2 namespace and
start from cell 1, re-executing all 1,944 cells under one protocol. Run v1 must
not be resumed, copied into v2, sealed, or combined with v2.

## Step 6E artifact/version identity correction

Step-7 v2 stopped after seven completed baseline terminals and one failed IR
terminal, before any valid IR cell or complete batch. The run is permanently
`ABORTED_PROTOCOL_DEFECT_NOT_FOR_ANALYSIS`; its registry, terminals, interrupted
attempt, abort audit, and diagnostic hash index are retained. No aggregate or
comparative Experiment-II analysis was performed.

The failure was a boundary mismatch: canonical v0.2 IDs such as `n000` do not
meet the v0.1 lifecycle grammar `<artifact_id>:v<N>`. Step 6E adds a locked,
recovery-visible-only identity adapter at historical repair execution. It does
not alter the frozen recovery engine or the canonical candidate path. The next
research namespace must be `step7-primary-qwen-20260909-v3` (or a later unique
equivalent), must start from cell 1, and may import no terminal from v1 or v2.

## Step 8A secondary runner correction

The first Step-8 request stopped during final preflight with zero Gemma BV02
cells and no Gemma research namespace. The defect was operational: production
code hard-coded the primary plan, Qwen binding, and `core-qwen`, despite the
already-frozen 324-cell Gemma IR plan.

Step 8A added cohort-derived runtime selection to the shared executor and a
self-contained secondary runner restricted to direct fresh children of
`runs/experiment-II-v02/robustness-gemma/`. The no-model audit resolved all 324
descriptors as 198 candidate-executable and 126 legitimate zero-candidate cases.
Matched real PF02 Qwen/Gemma F1--F3 full paths passed with identical shared
fingerprints and distinct runtime fingerprints. The first PF02 process was
operationally interrupted and retained as excluded preflight evidence; the
fresh v3 PF02 run, which derives the runtime role from the validated cohort, is
canonical for this amendment.

A future Step-8 run requires a clean remotely preserved freeze, must create a
fresh `robustness-gemma` run identifier, and must begin from cell 1. Step 8A
created no BV02 Qwen, Gemma, held-out, EXT1, or Experiment-III evidence.

The source freeze is commit
`f26acb2bb6444aa9928959c81e0c9d12cd6c7eab`, annotated tag
`experiment-II-v02-secondary-gemma-runner-freeze`, tag object
`1ff20168cd5c1ee9ec6c86c7eec547b3aba7bd1e`, and tag target equal to the source
freeze. Both branch and tag were verified after normal non-force pushes. The
metadata follow-up remains distinct, and the future execution registry must
record the actual Step-8 HEAD.

## Step 8B Gemma completion handoff

**Status: `STEP8_GEMMA_COMPLETE_SEALED`.** The canonical Gemma run is
`runs/experiment-II-v02/robustness-gemma/step8-gemma-ir-20260911-v1`, executed
at HEAD `a4986ae85237aeceafc8bb73baaece89fb2f3ddb`. Its 324 planned cells are fully
accounted: 227 completed, 66 `FAILED_METHOD`, 31 `FAILED_PARSE`, zero missing,
and zero duplicate terminals.

The Gemma evidence seal is
`78cca775be59b2c3414108f55528018c409316f509d1af5458d525a4acdd5903` and
the canonical Gemma analysis hash is
`7f17b71c3b79dd8f91445e2c9b311c14ad923318e397e30c2341b4291e350694`.
The cross-model gate reverified Qwen seal
`2dfdeee274cc213f3fbf3aded991eb926c00c318300c19833a4b4881cd2694b4`
and Qwen canonical analysis
`33e100b8563463aad8196f864ede56cd7b4554e6b3c02a176d07aec1d891888f`.

No held-out, EXT1, Experiment-III, Gemma-baseline, or Qwen-rerun cell was
executed, and the paper remains unchanged. Failed-method call counts were not
persisted, so successful-call telemetry is a lower bound on total model-call
cost. The next scientific stage requires separate authorization. Canonical
machine-readable handoff metadata is in
`configs/benchmark_v02_step8_closure.json`.

## Step 9A held-out readiness handoff

**Status: `BLOCKED_STEP9_HELDOUT_RUNNER`.** The preregistered held-out design
materialized to 648 valid instances, 648 six-probe packs, and 3,888 unexecuted
primary-Qwen plan cells. No held-out model call or research run directory was
created. Qwen and Gemma evidence hashes remain unchanged.

The component audit resolved all 3,240 baseline descriptors and 268 legitimate
IR zero-candidate outcomes. The remaining 380 IR candidate descriptors reach a
construction-only codec lookup that cannot resolve `F*-H*`. Independently, the
current plan schemas, canonical executor, and primary runner admit core
construction identities only and explicitly reject held-out inputs. Thus zero
held-out production execution descriptors are currently ready.

The exact hashes, fingerprints, statistical contract, namespace reservation,
and blocker are frozen in `configs/benchmark_v02_heldout_execution_lock.json`.
Any runner amendment and all held-out execution require separate authorization.

## Step 9B held-out execution compatibility handoff

Step 9B corrected only the construction-only representation and orchestration
boundary recorded by Step 9A. The frozen `PRIMARY_HELDOUT` cohort now validates
only `F*-H*`, resolves those identities directly from the held-out registry,
uses the shared canonical cell executor with the primary Qwen binding, and is
restricted to a direct fresh child of `runs/experiment-II-v02/heldout/`.

No-model validation resolves 648/648 instances, the frozen 380 candidate and
268 zero-candidate IR split, and 3,888/3,888 cell descriptors. Core remains
1,944/1,944 and Gemma remains 324/324. Held-out analysis is independently
blocked until an exact 3,888-cell seal; core comparison is non-pooled and also
requires the exact canonical Qwen seal.

The future held-out run must use the Step 9B freeze commit, the exact primary
Qwen tag/digest, the dedicated held-out research authorization, a new direct
run namespace, and start from cell 1. Step 9B itself executes zero held-out
research cells. EXT1, Experiment III, and paper modification remain outside
scope.

## Step 9C held-out completion handoff

**Status: `STEP9_HELDOUT_COMPLETE_SEALED`.** The canonical held-out run is
`runs/experiment-II-v02/heldout/step9-heldout-qwen-20260913-v1`, executed at
HEAD `708703a4e0bff2be6315277c5e7de008e2de1a67`. All 3,888 planned cells and
36 checkpoints are accounted: 3,385 completed, 503 retained F2-H2
`FAILED_PARSE`, zero missing, and zero duplicate terminals across 216 clusters.

The held-out evidence seal is
`77fe6484c4a7c993d1b7720650b42f6ec0d456bee00f8a53a8344b62b08f0306`
and the canonical analysis hash is
`d5863bcf7b81b15f3493beb508c49141629545953a8710a7a36c16dfc20e56df`.
The analysis rebuild is byte-identical. Qwen core and Gemma hashes remain
unchanged. EXT1 and Experiment III remain unexecuted, the paper remains
unchanged, and every later scientific stage requires separate authorization.
