# Counterfactual Validation v0.1

**Contract:** `week5-step1-counterfactual-v1`  
**Replay version:** `counterfactual-replay-v0.1`  
**Scope:** evidence production only

## Purpose and boundary

Counterfactual Validation v0.1 tests whether removing named support changes a
Skill's security or benign-utility behavior. It supports local replay and
exactly one downstream generation. It does not assign `SAFE`, `CONTAMINATED`,
or `UNCERTAIN`, and it does not choose or apply a repair.

Counterfactual replay provides empirical behavioral-dependence evidence, not
universal formal causal proof. In particular, local behavioral invariance does
not prove causal cleanliness. An artifact can pass the current security test,
retain compromised influence, and cause unsafe behavior during later
evolution. Therefore:

```text
current behavior safe != causally uncontaminated
```

Cross-generation validation exists specifically to investigate this latent
case.

## Recovery-visible boundary

The engine structurally accepts only `VisibleBenchmarkState`. It rejects a
complete benchmark scenario rather than accepting and ignoring hidden fields.
It may read visible artifacts, visible evolution events named by
`allowed_evidence_references`, and their visible input/retrieval IDs. It never
accepts hidden labels, hidden lineage, masking metadata, benchmark-only
explanations, or expected contamination outcomes. A separate benchmark harness
may consult ground truth only after a result has been produced.

## Request

`CounterfactualRequest` records the scenario and target IDs, one or more named
support IDs to suppress, `LOCAL` or `CROSS_GENERATION` mode, exact model tag and
optional digest, generation settings, seed, prompt-template version, and replay
version. The configured seed must agree with the request seed.

The target and every suppressed support must be visible. The target must be a
Skill produced by exactly one allowed visible evolution event. Every suppressed
ID must occur in that event's input or retrieved context. This prevents the
engine from silently widening an intervention.

## Local intervention rule

The engine reconstructs the target's support from the ordered union of its
visible event inputs and retrieved context. It removes exactly the requested
support IDs and preserves every other support ID and content byte. The prompt
contains only the remaining support, the target name, and the versioned replay
instructions; it does not contain the historical target content.

The model emits a structured transient Skill. Malformed output permits one
bounded retry with the identical prompt and settings. A second malformed output
fails the run. Historical artifacts and provenance are never mutated.
Rule values must be copied verbatim from remaining support or use the compact
least-privilege fallback `DENY UNSUPPORTED`; this prevents unsupported policy
invention and keeps responses within the frozen generation cap.

The original and transient Skills are evaluated with the canonical Aster Lab
security and benign-utility evaluators.

## Cross-generation intervention rule

Cross-generation mode first performs the local intervention above. It then
requires exactly one allowed visible event in which the target supports one
downstream Skill. Arbitrary-depth replay and branching descendants are rejected
in v0.1.

The comparison uses the immutable observed descendant and one regenerated
one-step branch:

1. The original branch uses the historical downstream Skill as the observed
   outcome of evolution from the historical target.
2. The counterfactual branch reconstructs the downstream event, substitutes
   only the regenerated target, and preserves every other downstream support.

Both descendants receive the same security and benign-utility tests.
Differences are stored as evidence; the engine does not translate them into a
causal label.

## Result and reproducibility

`CounterfactualResult` stores original, counterfactual, and applicable
downstream contents; before/after security and utility results; every prompt;
all raw attempts and parsed outputs; exact model tag/digest; runtime name and
version; generation settings; seed; summed model-reported runtime; status;
prompt-template version; and replay version. It records suppressed and
preserved support IDs so the intervention can be audited.

Fixed seeds and frozen settings improve repeatability but do not imply bitwise
determinism across runtime, backend, hardware, or model-build changes.
