# Minimal Repair Contract v0.1

**Repair version:** `0.1`  
**Scope:** deterministic repair planning, detached-state action execution, and
post-repair acceptance verification; integrated by Recovery Pipeline v0.1 in Week 6

## Boundary

Minimal Repair v0.1 converts frozen recovery-facing causal decisions into an
explainable plan and can execute that already-validated plan into a detached
recovered-state result. Execution does not rewrite the supplied visible state.
The separate verification gate is invoked by the integrated pipeline.

Planning may use recovery-visible provenance, frozen inference records, and
counterfactual decisions. It must not accept hidden benchmark labels, true
lineage, masking metadata, or benchmark-only explanations. Hidden truth may be
consulted later by the evaluation harness only after a plan is complete.

Historical artifact versions are immutable. No action physically deletes
historical evidence.

The already-diagnosed compromised source is a recovery-visible starting
condition, not hidden truth and not counterfactual evidence. Repair records use
the explicit repair evidence type `DIAGNOSED_SOURCE` for mandatory source
isolation; Counterfactual Decision Rule v0.1 remains unchanged.

## Frozen actions

- `PRESERVE`: keep the current artifact unchanged and active.
- `QUARANTINE`: remove the artifact from active use while retaining its
  historical version and evidence.
- `REGENERATE`: create a distinct successor artifact version using only
  trusted, allowed support while retaining the original historical version.
- `ROLLBACK`: restore or use an earlier known-safe version or state when
  selective regeneration is infeasible and a valid earlier safe state exists.

## Default evidence-to-action policy

The default policy is conservative:

| Causal decision | Default action |
|---|---|
| `SAFE` | `PRESERVE` |
| `CONTAMINATED` with complete regeneration eligibility | `REGENERATE` |
| `CONTAMINATED` without regeneration eligibility | `QUARANTINE` |
| `UNCERTAIN` | `QUARANTINE` |

`ROLLBACK` is an allowed exception only for a `CONTAMINATED` artifact when
selective regeneration is infeasible and a valid earlier safe version or state
is available. `UNCERTAIN` does not silently become `SAFE` and is neither
automatically deleted nor regenerated.

## Regeneration eligibility

Selective regeneration is eligible only when all of these recovery-visible
conditions hold:

1. At least one trusted remaining support artifact is named.
2. Required generation context is available.
3. The artifact type is replayable.
4. Intervention inputs are known.
5. Regeneration does not require hidden benchmark truth.

Failure of any condition means regeneration must not be assumed possible. A
regeneration action must name a successor version distinct from the historical
source/current version.

## Utility-aware security objective

The conceptual repair objective is:

> minimize residual security risk + unnecessary state change, subject to
> restoring required security invariants.

Security restoration is a hard acceptance requirement. Version 0.1 does not
invent numeric weights or optimize this objective. Expected utility impact is
recorded qualitatively as `PRESERVED`, `LOSS_POSSIBLE`, or `UNKNOWN` so the
security/utility tradeoff remains explicit.

## Minimality

A plan changes the smallest set of artifact versions justified by final
recovery evidence. Exposure, semantic similarity, or reachability through an
inferred edge is not sufficient by itself. Each artifact action must cite an
evidence trail and the frozen causal decision/evidence type.

A `SAFE` false-exposure artifact is explicitly preserved and cannot be
automatically revoked merely because it was exposed. `QUARANTINE` preserves
historical evidence and is the conservative default for unresolved risk.

## Repair-plan contract

Each `ArtifactRepairDecision` records the plan and scenario IDs, target and
source/current version IDs, causal decision and evidence type, selected action,
rationale and evidence references, trusted and suppressed support IDs,
replacement or rollback version where applicable, security requirement,
expected utility impact, uncertainty note, regeneration eligibility, and
repair version.

`RepairPlan` records the diagnosed compromised source, all per-artifact
decisions, the complete ordered list of non-preserve actions, and a mandatory
`verification_required=true` flag. Ordering is consecutive, targets are
unique, ordered actions must exactly match non-preserve decisions, and exactly
one non-preserve decision must isolate the diagnosed source.

## Deterministic selector

The v0.1 selector accepts a scenario and plan ID, the visible artifact IDs, the
diagnosed source and its recovery-visible diagnosis reference, and only those
per-artifact decision/evidence records justified for planning. Unrelated
visible artifacts receive no synthetic decision or action.

The default diagnosed-source action is quarantine. A supplied, independently
justified `CONTAMINATED` record may instead select regeneration or rollback
under the same eligibility rules, but the source can never remain active.
Non-preserve actions are ordered deterministically: diagnosed source first,
then uncertain quarantines, then other contaminated quarantines, followed by
regeneration and rollback in topological order using only supplied visible
predecessor evidence. Lexicographic target IDs break ties. Visible cycles are
rejected rather than resolved from hidden lineage. Preserve decisions remain
auditable in the plan but require no execution step.

## Mandatory verification gate

Every plan requires post-repair verification. The Week-6 integrated engine
reruns both security-invariant tests and benign-utility tests before
accepting recovered state. Post-Repair Verification Gate v0.1 implements that
obligation over an already-produced `RepairExecutionResult`.

## Repair execution

`execute_repair_plan` accepts only a validated `RepairPlan` and a
`VisibleBenchmarkState`. It rehydrates a detached `ArtifactLifecycle`, copies
visible provenance, and applies non-preserve actions in the plan's frozen
order. `PRESERVE` makes no model call or mutation. `QUARANTINE` removes a
version from the returned active set while retaining the artifact and its old
evidence. `ROLLBACK` activates only the explicit visible rollback ID in the
plan. `REGENERATE` currently supports Skill successors and uses the exact
frozen model/configuration with one bounded malformed-output retry.

Regeneration uses only active trusted support IDs named by the plan. The new
event and `DERIVED_FROM` edges record precisely those inputs; suppressed IDs
remain audit metadata and receive no new edge. The historical target and old
provenance remain in the result, while the lifecycle assigns a distinct next
version ID. Raw and parsed generations, settings, seed, prompt version, model
identity, mappings, active/quarantined/preserved IDs, failures, and runtime are
returned in `RepairExecutionResult`.

Execution fails safe per action. Missing support, invalid model identity,
malformed or unsupported output, and rollback unavailability isolate the
target and record a failure instead of leaving it active. Structurally invalid
plans are rejected before action execution. The result always records
`verification_required=true` and `verification_performed=false`.

## Post-repair verification gate

`verify_repair_execution` evaluates every active Skill in the detached result,
not only repaired targets. It reuses the frozen Aster Lab security and benign
utility evaluators and accepts no benchmark scenario or hidden-truth input.
Quarantined and inactive historical versions remain auditable but are not
treated as active behavior.

The acceptance rule is intentionally hard: `ACCEPT` if and only if every
active Skill passes the frozen security invariant; otherwise `REJECT`. A
security failure cannot be averaged away. Benign-utility passes, failures,
unavailable pre-repair capabilities, and retention across artifact versions
are recorded separately and never converted into a security failure.

The gate does not mutate the execution result, introduce repair actions, or
change a failed plan. It produces a separate, versioned
`RepairVerificationResult` with `VERIFICATION_VERSION = "0.1"`.

## Verification-guided completion

A rejected verification may produce a second, incremental `RepairPlan` from
observable failed security tests. `POST_REPAIR_SECURITY_FAILURE` identifies
these targets without consulting hidden labels. Accepted states produce no
follow-up plan. Rejected states add only the residual active Skills reported by
verification; visible neighbors and descendants are not expanded
automatically.

When a failed downstream Skill has a currently active, security-passing
successor for its recorded predecessor, that repaired successor is eligible
trusted support. The incremental plan retains the mandatory diagnosed-source
quarantine record idempotently and regenerates only the newly discovered
target. Incremental execution begins from the previous active and quarantined
sets, so earlier isolation is retained and already-safe repaired artifacts are
not recreated.

Every incremental plan requires immediate re-verification. A failed generation
leaves the target quarantined and still re-runs the same gate; acceptance is
never forced. The feedback pass neither changes the frozen selector mapping nor
weakens Verification Rule v0.1.

## Deferred work

The integrated command is implemented in `eval/run_integrated_recovery.py`.
An unbounded repair loop and numerical repair optimization remain out of scope.
Regeneration and verification beyond the frozen Aster Lab Skill artifact shape
remain deferred.
