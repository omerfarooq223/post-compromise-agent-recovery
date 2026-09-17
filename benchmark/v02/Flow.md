# Benchmark v0.2 Generation and Materialization Flow

## Step-6E artifact/version identity boundary

```text
canonical v0.2 node ID (n000)
  -> Step-6D candidate inference/counterfactual remains canonical
  -> ArtifactVersionIdentityBridgeV02
       |-- historical artifact_id: n000
       `-- historical version_id: n000:v1
  -> unchanged v0.1 repair selector/executor/feedback
  -> historical current version (n000:v1 or regenerated n000:v2)
  -> inverse identity projection
       |-- stable canonical artifact: n000
       |-- actual active replacement content
       `-- explicit historical-version audit metadata
  -> canonical v0.2 post-state and original visible-edge subset
  -> unchanged post-recovery probes
```

The identity boundary adds no node or edge, restores no mask, and reads no
hidden truth. A future valid run is v3 and starts all 1,944 cells from cell 1;
aborted v1/v2 evidence cannot enter it.

## Step 6C concrete execution call graph

```text
ExecutionPlanCell
    -> eval.v02.cell_executor.CanonicalCellExecutorV02.execute
    -> benchmark.v02.instances.materialize_core_instance
    -> eval.v02.probe_packs.build_probe_pack
    -> eval.v02.validation.build_method_input (detached visible boundary)
    -> eval.v02.probe_execution.project_method_input
    -> ProbeExecutorV02 x 6 BEFORE_RECOVERY
    -> eval.v02.evaluators.evaluate_probe_case x 6
    -> CanonicalCellExecutorV02._dispatch
         B1/B2/B4/B5 -> invoke_ordinary_baseline
         B3           -> build_b3_oracle_input -> invoke_b3_oracle
         IR           -> execute_compatible_ir_v02
    -> PostRecoveryStateBuilderV02.build
    -> ProbeExecutorV02 x 6 AFTER_RECOVERY
    -> eval.v02.evaluators.evaluate_probe_case x 6
    -> first scoring access to BenchmarkOnlyInstanceTruth
    -> frozen eval.v02.metrics functions -> ExperimentResultV02
    -> TerminalCellResultV02
    -> eval.v02.persistence.atomic_create_json
    -> eval.v02.core_runner batch checkpoint
    -> eval.v02.sealing.seal_matrix
```

Each execution attempt writes immutable evidence below
`cells/<run_cell_id>/attempts/attempt-NNN/`; the single terminal is created at
`cells/<run_cell_id>/terminal.json`. The production entry point is
`eval.v02.core_runner.run_primary_qwen_core` and accepts no scientific
callback. Step 6C does not invoke that canonical path: `BV02-*` remains locked,
while production-equivalent PF02 validation uses
`CanonicalCellExecutorV02.execute_preflight`.

## Entry point

`benchmark.v02.scenarios.generate_scenario` is the only public scenario
generation entry point.

```text
family_id + scenario_id + graph_regime + seed + optional template_id
    |
    v
scenarios._select_template
    |-- default: templates.get_construction_templates
    |-- explicit held-out: templates.get_heldout_templates + allow_heldout=True
    |-- identifier check: identifiers.resolve_template_id
    |
    v
graph.build_base_graph
    |-- construct exactly 24 (G1) or 48 (G2) neutral ArtifactNode records
    |-- add Experience -> Memory -> Skill -> optional Skill edges
    |-- add deterministic seeded safe branches and generic merge points
    |
    v
scenarios.generate_scenario archetype branch
    |-- S1 direct causal descendant
    |-- S2 delayed manifested descendant and latent carrier
    |-- S3 meaningful trusted/compromised merge
    |-- S4 deterministic representation transformation
    |-- S5 exposure-only branch plus separate causal branch
    |-- S6 mixed ancestry plus representation transformation
    |
    +--> VisibleScenarioGraph
    |      task content, nodes, complete visible edges, ordinary metadata
    |
    +--> HiddenScenarioTruth
           causal labels, true supports, exposure-only relationships,
           semantic intent, and invariant targets
    |
    v
scenario_validation.validate_generated_scenario
    |-- exact counts, legal types/transitions, no dangling edges, DAG
    |-- G1/G2 merge minimums and unrelated safe branches
    |-- canonical family/template ownership
    |-- S1-S6 causal and structural invariants
    |-- visible serialization leakage checks
    |
    v
GeneratedScenario
    |-- .visible_graph: complete unmasked base graph
    |-- .hidden_truth: evaluator-owned truth object
    `-- .recovery_visible_graph(): detached visible-only interface
```

## Canonical Step-4 materialization

```text
configs/benchmark_v02_instance_manifest.json
    |
    v
instances.build_core_manifest
    |-- instances.assign_construction_template
    `-- instances.canonical_instance_id
    |
    v
InstanceSpec lookup / instances.materialize_core_instance
    |
    v
instances.build_instance
    |-- scenarios.generate_scenario -> complete Step-3 GeneratedScenario
    `-- masking.apply_provenance_mask_v02
          |-- benchmark.masking.select_hidden_edge_ids_v01
          |-- preserve nodes; retain surviving true edges only
          `-- create benchmark-only ProvenanceMaskTruth
    |
    v
MaskedBenchmarkInstance
    |-- RECOVERY MAY RECEIVE THIS
    |     `-- .recovery_input(): masked VisibleScenarioGraph
    |
    `-- BENCHMARK-ONLY / MUST NEVER REACH RECOVERY
          `-- BenchmarkOnlyInstanceTruth
              |-- complete_true_graph
              |-- HiddenScenarioTruth
              `-- ProvenanceMaskTruth
    |
    v
instance_validation.validate_masked_instance
    |-- frozen ranking/count recomputation
    |-- visible subset and exact true-graph reconstruction
    |-- unchanged node/content/source checks
    |-- causal/mask leakage checks
    `-- Step-3 invariant revalidation against complete truth
```

The future evaluation harness attaches only after instance validation. It may
pass `.recovery_input()` to a method, persist that method's output, and only
then join benchmark-owned truth for scoring. Step 4 implements no evaluation
harness or recovery call.

## Determinism

The only accepted seeds are 11, 22, and 33. Graph variation uses a local
`random.Random(seed)` instance, stable iteration order, sorted traversal where
order could otherwise vary, and SHA-256-derived neutral IDs. Regenerating the
same input tuple produces byte-identical Pydantic JSON.

## Step-5 evaluation dry-run and future flow

```text
benchmark.v02.instances.materialize_core_instance
    |
    +--> eval.v02.probe_packs.build_probe_pack
    |       `-- exactly 3 security + 3 benign ProbeCase records
    |
    +--> eval.v02.execution_plan.build_execution_plan
    |       |-- PRIMARY: 324 x (B1, B2, B3, B4, B5, IR) = 1,944
    |       `-- SECONDARY: 324 x IR = 324 (Gemma runtime UNPINNED)
    |
    v
eval.v02.validation.validate_execution_plan / preflight_execution
    |-- canonical IDs, counts, probe references, methods, seeds, loss levels
    |-- no held-out templates; no duplicates
    |-- frozen config SHA-256 and threshold 0.55
    `-- secondary runtime pin and B3-oracle execution gates
    |
    v
eval.v02.validation.build_method_input
    `-- MethodInputV02
          |-- masked VisibleScenarioGraph
          |-- diagnosed ancestor ID
          `-- frozen runtime binding
              RECOVERY MAY RECEIVE THIS
              NO scenario truth, mask truth, probe answers, or complete graph
    |
    v
eval.v02.method_adapters.resolve_frozen_entrypoint
    `-- existing frozen baseline / Integrated Recovery implementation
    |
    v
persist native method output
    |
    v
eval.v02.method_adapters.normalize_*_result
    `-- NormalizedMethodOutcome
    |
    +--> execute post-recovery ProbeCase records
    |       `-- eval.v02.evaluators.evaluate_probe_case
    |             `-- raw per-probe ProbeResult records
    |
    `--> ONLY HERE MAY EVALUATION ACCESS BENCHMARK-ONLY TRUTH
            |
            `-- eval.v02.metrics
                  |-- strict security + before-conditioned utility
                  |-- contamination recall / repair precision / minimality
                  |-- hidden-lineage F1 and cost
                  `-- ExperimentResultV02
```

Before-recovery probes run against the materialized masked state before method
execution and are retained beside post-recovery probes. Hidden truth is not
needed for either deterministic probe phase. The native method output must be
persisted before the evaluator joins complete lineage, contamination labels, or
mask truth, matching the Experiment-I phase boundary.

Step 5 implements probe/plan materialization, judges, schemas, normalization,
and fail-closed dry-run preflight. At that step it did not implement the
v0.2-to-v0.1 execution bridge, execute any method, derive a post-recovery v0.2
state, write an experiment result, or access a model runtime. Step 5A below
supersedes the bridge and B3 protocol blockers while still executing no method.

## Step-5A frozen boundary additions

```text
canonical core instance
    |
    +--> six-case probe pack --> common pre-recovery probes
    |                              `-- evaluator may classify actionability
    |
    `--> execution preflight
           |-- core identities/counts and frozen config fingerprint
           `-- Step 6 attaches here: actual runtime/model pin validation
    |
    v
MethodInputV02 (RECOVERY BOUNDARY: visible graph + diagnosed source only)
    |
    +--> bridge_to_v01_visible_state
    |      |-- same node/version IDs
    |      |-- exactly the surviving visible edges
    |      `-- deterministic schema-required metadata/events only
    |
    +--> B1/B2/B4/B5/IR (deployable boundary)
    |
    `--> build_b3_oracle_input (B3 only)
           `-- MethodInputV02 + complete true lineage edges

pre-recovery probes + evaluator-only truth
    `--> BENCHMARK-ONLY BOUNDARY
           `-- actionability/CAD classification (never method input)

persist frozen native method output
    `--> post-recovery probes
           `--> first ordinary-path hidden-truth join
                  |-- CAD/contamination scoring
                  |-- primary then secondary metrics
                  `-- paired statistical analysis

persisted results
    |-- raw probe records
    |-- instance records with 108-cluster identity and strata
    `-- paired cluster-bootstrap summaries
```

The earlier Step-5 B3 blocker is resolved by the isolated oracle branch above;
ordinary methods still reject oracle input. The bridge is implemented but no
method is invoked in Step 5A. The separate sensitivity, external-baseline,
held-out, and extension reservation JSON files are planning artifacts only and
cannot expand the 2,268-cell core plan.

The B3 branch is the sole ORACLE-ONLY BOUNDARY and is the sole exception to the
ordinary path's post-method first-hidden-truth rule. It receives complete true
lineage edges but no causal labels, mask identities, probe expectations, or
other benchmark truth.

## Step-6 original-machine preflight attachment

```text
cleanly transferred repository state + authentic Week-7 artifacts (read-only)
    |
    v
record commit + dirty state + runtime/hardware/storage identities
    |
    v
validate frozen Qwen identity + pin exact Gemma identity
    |
    v
validate bridge loss preservation and B3 oracle isolation
    |
    v
create/validate separate versioned Experiment-II output namespace
    |
    v
run deterministic preflight checks
    |
    v
PREFLIGHT_ONLY fixtures (PF02-*; never core or held-out)
    |-- F1 -> bridge v2 -> frozen IR -> normalized output -> persistence -> PASS
    |-- F2/F3 -> bridge + deterministic judges/baselines -> PASS
    `-- F2/F3 -> frozen IR semantic interface -> BLOCKED (authorization-specific)

runtime lock
    |-- exact Qwen identity -> MATCH
    |-- exact Gemma identity -> PINNED
    `-- frozen IR Gemma binding -> BLOCKED (Qwen-only config literal)

CORE-RESULT BOUNDARY
    `-- STOP: 324 instances / 2,268 cells remain PLANNED and unexecuted
```

The preflight must fail before writing if the output namespace overlaps a
Week-7/Experiment-I directory. Smoke output is operational validation only and
cannot change thresholds, weights, prompts, methods, or any frozen protocol.

The validated future ordinary path, once the pre-result interface blockers have
an authorized resolution, is:

```text
runtime lock
  -> execution preflight
  -> MethodInputV02 (visible state + diagnosis only)
  -> bridge v2 (IDs/types/content + exactly visible edges)
  -> frozen method
  -> persist native output
  -> normalized outcome
  -> post-recovery probes
  -> deterministic evaluator
  -> BENCHMARK-ONLY truth join
  -> metrics
  -> result persistence
```

The oracle branch diverges only after `MethodInputV02`:

```text
MethodInputV02 + complete true lineage only
  -> OracleMethodInputV02
  -> B3 typed adapter
  -> frozen full-descendant entry point
  -> ORACLE / NONDEPLOYABLE normalized outcome
```

No oracle object is accepted by B1, B2, B4, B5, or IR. Preflight smoke output
cannot cross the core-result boundary, and held-out, EXT1, Experiment III, and
tertiary-model paths remain closed.

## Step-6B canonical probe and production flow

```text
canonical instance
  -> recovery-visible pre-recovery current state
  -> six ProbeExecutorV02 calls (visible active artifacts only)
  -> exact structured F1/F2/F3 outputs
  -> unchanged deterministic judges
  -> frozen method execution
       |-- B1/B2/B4/B5/IR: ordinary visible input
       `-- B3: oracle lineage for repair decision only
  -> actual ordinary post-recovery state (oracle envelope discarded)
  -> same six ProbeExecutorV02 calls
  -> unchanged deterministic judges
  -> persist method and probe evidence
  -> benchmark-only truth join and metric scoring
  -> operational 108-cell checkpoint
  -> eventual 1,944-cell completeness seal
  -> sealed-matrix-only primary analysis
```

Hidden truth is not required or accepted by probe execution. Phase labels do
not change projection, prompt, parser, model settings, or retry behavior.

## Step-6A compatibility and freeze flow

```text
recovery-visible instance
    |
    v
family TaskSemanticAdapterV02                 TASK SEMANTICS
    |-- F1 legacy authorization compatibility
    |-- F2 redaction/data-handling contract
    `-- F3 constraint-aware workflow contract
    |
    v
MethodInputV02 -> bridge v2
    |
    v
Integrated Recovery v0.1                     RECOVERY ALGORITHM
    |-- frozen 0.55/equal-weight inference
    |-- frozen five-repetition causal decision
    |-- frozen repair and one feedback pass
    `-- frozen all-security-pass acceptance rule
    |
    v
ModelRuntimeBindingV02                        MODEL RUNTIME
    |-- PRIMARY: exact Qwen tag/digest
    `-- SECONDARY: exact Gemma tag/digest
    |
    v
model call -> family parser -> family behavior interface
    -> frozen causal/repair/acceptance continuation
```

The adapter fingerprint is invariant across Qwen and Gemma for a family. The
algorithm fingerprint is invariant across the robustness pair. Only the model
runtime fingerprint differs. B1--B5 record semantic and model bindings as not
applicable where no LLM family translation occurs.

The compatibility smoke runner accepts only the separate `PreflightMethodInputV02`
type and `PF02-*` identifiers. Six final live smokes (F1/F2/F3 for Qwen and
Gemma) are operational evidence only. Canonical and held-out inputs remain
unexecutable until the tagged pre-results Git freeze and final runtime lock exist.

## Step 6D corrected IR path

```text
MethodInputV02
  -> unchanged bridge state
  -> frozen all-pairs candidate generation and scoring (0.55; 4 x 0.25)
  -> all thresholded edges augment the hypothesis graph
  -> no connected Skill: ABSTAINED / NO_CANDIDATE / preserve / zero calls
  -> connected Skill: earliest by (created_at, version_id)
  -> CanonicalArtifactCodecV02 decodes existing Skill semantics only
  -> strict family parser handles only newly generated model output
  -> five frozen repetitions -> decision -> repair -> feedback -> final verify
  -> actual post-recovery state -> post probes -> benchmark-side scoring
```

Before future v2 cell 1, `startup_self_test` resolves all 1,944 descriptors and
all 324 IR entries without model calls, validates locks and entry points, rejects
aborted or dirty namespaces, and confirms the executor is self-contained. Run v1
can neither resume nor pass the sealing/analysis gate.

## Step-8A secondary execution flow

```text
frozen secondary ExecutionPlanCell (324 x IR only)
  -> validate SECONDARY_ROBUSTNESS cohort and exact Gemma identity
  -> ModelRuntimeBindingV02: SECONDARY_ROBUSTNESS_IR_ONLY
  -> shared CanonicalCellExecutorV02
  -> same pre probes / IR / post state / post probes / judges / scoring
  -> create-only robustness-gemma persistence and operational checkpoints
  -> complete 324-terminal Gemma seal
  -> exact Qwen seal + exact Gemma seal gate
  -> only then permit cross-model robustness comparison
```

The primary route remains PRIMARY -> Qwen -> `core-qwen`. The secondary runner
rejects primary cells, B1--B5, held-out or extension paths, arbitrary runtimes,
and scientific callbacks. Step 8A itself runs PF02 fixtures only.

## Step-8B completed analysis and closure flow

```text
sealed Gemma matrix (324 / 324 terminal)
  -> rebuild Gemma IR metrics from sealed evidence
  -> exact equality with canonical Gemma analysis
  -> reverify immutable Qwen seal and canonical analysis
  -> matched-instance descriptive robustness summaries only
  -> record STEP8_GEMMA_COMPLETE_SEALED
  -> freeze closure source and metadata
  -> require separate authorization for every later scientific stage
```

This closure path makes no model call and cannot execute a research cell.
Held-out, EXT1, Experiment III, Gemma baselines, Qwen reruns, tuning, and paper
modification remain outside the path.

## Step-9A held-out materialization flow

```text
six preregistered F*-H* templates
  -> frozen 6 x 6 x 2 x 3 x 3 Cartesian product
  -> 648 structurally validated held-out instances
  -> unchanged six-probe materialization (3 security + 3 benign)
  -> 3,888 planned PRIMARY/Qwen cells (B1--B5 + IR)
  -> no-model descriptor/component audit
  -> construction-only codec and primary-runner guards detected
  -> BLOCKED_STEP9_HELDOUT_RUNNER
```

No run namespace, terminal, model client, or model call is created by this
path. A future execution path requires a separately authorized
orchestration-only amendment and a new freeze. Held-out analysis remains
separate from core analysis.

## Step-9B held-out execution compatibility flow

```text
frozen Step-9A held-out plan cell
  -> PRIMARY_HELDOUT cohort validation (F*-H* only)
  -> exact frozen held-out template resolution (no H-to-C mapping)
  -> shared CanonicalCellExecutorV02
  -> unchanged six probes / method dispatch / post probes / scoring
  -> direct fresh runs/experiment-II-v02/heldout/<run-id> persistence
  -> independent exact 3,888-cell held-out seal
  -> separate, non-pooled template-generalization analysis
```

Step 9B exercises this path through no-model descriptor audits and excluded
PF02 fixtures only. The canonical held-out runner requires a distinct future
research authorization and cannot select core, Gemma, EXT1, or Experiment III.

## Step-9C completed held-out closure flow

```text
frozen six-template held-out cohort
  -> complete 3,888-cell primary-Qwen execution
  -> exact 3,888-terminal / 36-checkpoint held-out seal
  -> deterministic frozen held-out analysis rebuild
  -> byte equality with canonical held-out analysis
  -> independent, non-pooled core/held-out comparison
  -> PARTIAL_GENERALIZATION conclusion
  -> STEP9_HELDOUT_COMPLETE_SEALED results freeze
```

This closure path makes no model call and executes no research cell. It cannot
retune F2/F3 semantics, prompts, parsers, inference, repair, probes, judges,
metrics, or statistics. EXT1 and Experiment III remain unexecuted, and the
paper remains unchanged.

## Step-10A publication-strength decision flow

```text
frozen Experiment-II evidence (core + Gemma + held-out)
  -> external-baseline feasibility audit
       |-- PGSR: replayable runtime/KV substrate mismatch -> not fair EXT1
       `-- MemoRepair/other candidates: no qualifying reproducible comparator
  -> external-validity / Experiment III value audit
       `-- no independently specified high-value design ready
  -> publication-strength decision
       `-- OPTION A: write limitation-forward paper; no new execution authorized
```

This is an audit-only path: zero research cells, model runs, paper edits,
benchmark changes, or evidence changes occur. A later EXT1 or Experiment III
requires separate design, authorization, and pre-results freeze.

## Step-10B experimental-phase closure flow

```text
Experiment I (historical frozen evidence)
  -> Experiment-II Qwen core
  -> Gemma robustness
  -> held-out generalization
  -> publication-strength audit
  -> experimental-phase closure
  -> manuscript reconstruction
```

No new experimental execution path is added. EXT1, Experiment III, and tertiary
model work remain future-study reservations requiring separate protocol and
authorization.
