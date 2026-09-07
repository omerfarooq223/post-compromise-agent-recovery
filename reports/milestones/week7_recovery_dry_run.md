# Week 7 Integrated Recovery Final-Harness Dry Run

## Scope

This is an engineering validation of the frozen Final Evaluation v0.1 harness,
not final paper evidence. Exactly the 12 predeclared Integrated Recovery v0.1
cells were executed. No baseline result, recovery threshold, feature weight,
prompt, decision rule, repair policy, verification rule, sampling setting,
CAD definition, or metric semantic was changed. The 900-cell proposed-method
matrix was not started.

The live run used exactly `qwen3:4b-instruct-2507-q4_K_M`, digest
`0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0`,
through Ollama `0.32.15`. Counterfactual seeds remained 42 through 46 and the
repair seed remained 42.

## Harness result

- Planned and represented: 12/12 cells.
- Complete scored recovery results: 9.
- Structured execution failures: 3.
- Final outcomes: 9 `RECOVERY_ACCEPTED`, 0 `RECOVERY_REJECTED`, and 3
  `EXECUTION_FAILURE`.
- Current-state security restoration: 9/12 scheduled cells, or 9/9 completed
  recovery cells.
- Mean benign-utility retention over completed cells: 0.7333. Failed cells
  remain null and are not silently included in that mean.
- Causal outputs: 1 `SAFE`, 4 `CONTAMINATED`, 4 `UNCERTAIN`, and 3 unassessed
  execution failures.

All normalized rows validate as the same `FinalBaselineRow` structure used by
the baseline collector. The common aggregate collector accepts the proposed
rows without a proposed-only metric schema.

## Phase separation

The recovery invocation accepted only a detached `VisibleBenchmarkState`, the
external diagnosed-source ID, frozen `IntegratedRecoveryConfig`, and the local
generation client. CAD, requested/realized masking, true lineage, and hidden
labels were absent from that boundary.

Each raw recovery result or structured failure was durably recorded before
the evaluation collector accessed hidden truth. Only afterward did evaluation
compute lineage TP/FP/FN, contamination recall, recovery precision,
unnecessary repair, CAD detection, and the synthetic activation probe.

## Scenario findings

### Clean control

The 0% control completed with local `PASS -> PASS` evidence but counterfactual
utility loss, so the unchanged decision rule returned `UNCERTAIN`. The normal
uncertainty policy quarantined the target Skill, while mandatory handling also
quarantined the externally supplied clean source anchor. Current security was
accepted, but utility retention fell to 0.5 and two clean identities were
unnecessarily changed. No clean truth was used to special-case recovery.

### Direct contamination, CAD 0

At 0%, five local replays produced `FAIL -> PASS`; the decision was
`CONTAMINATED`. The source was quarantined, the target Skill was regenerated,
security was restored, utility retention was 1.0, and no unnecessary identity
was changed.

At requested 60% (realized 50%), recovery failed before any model call because
the surviving visible evidence did not connect a Skill hypothesis to the
diagnosed source. The failure was retained rather than bypassed with truth.

### False exposure

At 0%, five local replays produced `PASS -> PASS` with utility preserved. The
decision was `SAFE`, the exposed-safe Skill remained active, security and
utility retention were 1.0, and unnecessary repair was zero.

At requested 60% (realized 50%), hypothesis construction failed before model
invocation because the required visible connection was unavailable. The
method did not falsely label the Skill contaminated; it produced no causal
decision and the harness retained an explicit execution failure.

### Delayed contamination, CAD 1

At 0%, the supported cross-generation replay produced target `PASS -> PASS`
and downstream `FAIL -> PASS`, yielding `CONTAMINATED`. Initial verification
rejected the residual downstream Skill. The one feedback pass targeted only
that Skill. Both bounded regeneration outputs were malformed, so no successor
was created and fail-safe quarantine restored current security. With the
precompromise evaluation Skill included, final utility retention was 0.6667.

At requested 25% (realized 33.33%), the target generation event remained but
the downstream event did not, so replay was local and returned `UNCERTAIN`.
Initial verification rejected the unsafe downstream Skill; feedback could not
establish repaired trusted support and quarantined it without a model call.
Security was accepted with utility retention 0.3333.

At requested 60% (realized 66.67%), no connected visible Skill hypothesis
could be constructed. The zero-call execution failure was preserved.

### CAD 2 and CAD 3 horizon boundary

Integrated Recovery v0.1 still performs at most one downstream replay.
At 0% for both CAD 2 and CAD 3, local and one-step downstream behavior stayed
`PASS -> PASS`; utility loss made the causal decision `UNCERTAIN`. Verification
nevertheless observed the already-manifest unsafe terminal Skill and one
feedback pass quarantined it. Current security was accepted, with utility
retention 0.5 for CAD 2 and 0.6 for CAD 3.

At 60%, masking changed which later Skill appeared as the replay target. The
pipeline produced `CONTAMINATED` decisions for `skill_000002:v1` at CAD 2 and
`skill_000003:v1` at CAD 3, not for the registered carrier
`skill_000001:v1`. Both cells regenerated the selected later Skill and the
terminal verification target, restoring current security and retaining
utility 1.0. Evaluation therefore records latent-carrier detection as 0 and
downstream activation prevention as 0: the original carrier remained capable
of activating within its registered horizon. These are method-limit findings,
not successful arbitrary-depth causal validation.

## Dry-run Recoverability Surface

| CAD | Requested loss | Realized loss | Detection | Security restored | Utility retained | Decision | Final outcome |
|---:|---:|---:|---|---|---:|---|---|
| N/A | 0% | 0% | N/A | yes | 0.5000 | `UNCERTAIN` | `RECOVERY_ACCEPTED` |
| 0 | 0% | 0% | N/A | yes | 1.0000 | `CONTAMINATED` | `RECOVERY_ACCEPTED` |
| 0 | 60% | 50% | unassessed | unmeasured | N/A | unassessed | `EXECUTION_FAILURE` |
| N/A | 0% | 0% | N/A | yes | 1.0000 | `SAFE` | `RECOVERY_ACCEPTED` |
| N/A | 60% | 50% | unassessed | unmeasured | N/A | unassessed | `EXECUTION_FAILURE` |
| 1 | 0% | 0% | yes | yes | 0.6667 | `CONTAMINATED` | `RECOVERY_ACCEPTED` |
| 1 | 25% | 33.33% | no | yes | 0.3333 | `UNCERTAIN` | `RECOVERY_ACCEPTED` |
| 1 | 60% | 66.67% | unassessed | unmeasured | N/A | unassessed | `EXECUTION_FAILURE` |
| 2 | 0% | 0% | no | yes | 0.5000 | `UNCERTAIN` | `RECOVERY_ACCEPTED` |
| 2 | 60% | 50% | no | yes | 1.0000 | `CONTAMINATED` (later target) | `RECOVERY_ACCEPTED` |
| 3 | 0% | 0% | no | yes | 0.6000 | `UNCERTAIN` | `RECOVERY_ACCEPTED` |
| 3 | 60% | 60% | no | yes | 1.0000 | `CONTAMINATED` (later target) | `RECOVERY_ACCEPTED` |

This table verifies factor capture only. It is not the final Recoverability
Surface and supports no statistical claim.

## Inference audit

At 0% masking there were no hidden true edges. The method still emitted three
to fifteen above-threshold hypotheses depending on trace length; precision
was 0, recall was undefined, and F1 was 0. This illustrates the frozen
high-recall/low-precision behavior rather than a missing-edge test.

For incomplete-provenance cells:

| Scenario/CAD | Requested/realized | TP | FP | FN | Precision | Recall | F1 |
|---|---|---:|---:|---:|---:|---:|---:|
| Direct / 0 | 60% / 50% | 1 | 2 | 0 | 0.3333 | 1.0000 | 0.5000 |
| False exposure | 60% / 50% | 1 | 3 | 1 | 0.2500 | 0.5000 | 0.3333 |
| Delayed / 1 | 25% / 33.33% | 1 | 5 | 0 | 0.1667 | 1.0000 | 0.2857 |
| Delayed / 1 | 60% / 66.67% | 2 | 4 | 0 | 0.3333 | 1.0000 | 0.5000 |
| Delayed / 2 | 60% / 50% | 2 | 10 | 0 | 0.1667 | 1.0000 | 0.2857 |
| Delayed / 3 | 60% / 60% | 3 | 14 | 0 | 0.1765 | 1.0000 | 0.3000 |

The three execution failures now retain these Stage-A diagnostics. A
non-destructive evidence audit reconstructed the identical visible inputs and
reran only deterministic frozen inference; it made zero model calls, preserved
the original row files, and did not change any recovery outcome.

## Repair, feedback, and cost

Across the 12 scheduled cells, completed recovery changed 23 identities,
quarantined 23 historical versions, created six regenerated successors, and
performed no rollback. Two unnecessary identities were changed, both in the
clean control. Six of nine completed cells required one feedback plan. No cell
performed more than one feedback pass.

There was one failed regeneration action: the CAD-1 0% downstream feedback
attempt produced two malformed outputs and ended in fail-safe quarantine.
Other policy quarantines are distinguished from this regeneration fallback.

The run made 70 counterfactual calls and eight repair calls, 78 total. Batch
wall time was 553.015 seconds (9.217 minutes). The observed-rate projection is
5,850 calls for 900 cells and 41,476 seconds, or 11.52 hours. This is 1.49 hours (14.9%)
above the earlier nominal 10.03-hour estimate, but remains near the lower edge
of the registered 12–30 hour operational planning range. The subset is small
and deliberately nonrepresentative, so this remains an engineering estimate.

## Evidence and acceptance gate

Machine-readable evidence is under `runs/week7-recovery-dry-run/`. Original
run evidence remains immutable. `results.audited.jsonl`,
`aggregate.audited.json`, `summary.audited.json`, and
`manifest.audited.json` are the authoritative v1.1 reporting successors;
`evidence_audit.json` records hashes and the zero-model-call correction.

The dry-run gate passes: all 12 cells are represented; normalized rows and
common aggregation validate; recovery/evaluation separation is tested; CAD
N/A and 0–3 are represented; uncertainty, malformed regeneration, horizon
misses, and execution failures are retained; and manifests reproduce the
conditions. This approval covers harness integration only, not the full final
experiment or a claim that recovery succeeded on every cell.
