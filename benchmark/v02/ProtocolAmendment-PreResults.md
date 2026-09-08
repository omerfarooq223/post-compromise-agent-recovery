# Benchmark v0.2 Pre-Results Compatibility Amendment

**Amendment:** Step 6A — task semantics and model-runtime binding  
**Date:** 8 September 2026  
**Observation declaration:** No Benchmark-v0.2 core or held-out result had been
generated or inspected when this amendment was authored.

## Scientific statement

Experiment II uses the frozen Integrated Recovery v0.1 algorithm with
preregistered task-semantic adapters required to express each benchmark family.
Recovery thresholds, evidence weights, causal decision logic, repair policy,
feedback policy, and acceptance rules remain unchanged.

This amendment does not claim that F2 or F3 use the literal historical Aster
authorization prompt. Their family prompts are task translations fixed before
results. The same family adapter and prompt are used for Qwen and Gemma.

## Frozen recovery algorithm

The following remain frozen: candidate feature construction and linear scoring;
threshold `0.55`; semantic, temporal, retrieval, and shared-context weights of
`0.25` each; plausible-candidate selection; five counterfactual repetitions at
seeds 42--46; deterministic generation settings; one malformed-output retry;
unanimous SAFE/CONTAMINATED/UNCERTAIN logic; minimal repair action selection;
repair execution; one verification-guided feedback pass; and final acceptance
only when all applicable active-skill security checks pass.

No Benchmark-v0.2 outcome may change these items. The historical default
Integrated Recovery entry point and `configs/integrated_recovery_v01.json` are
unchanged.

## Permitted compatibility layers

### TaskSemanticAdapterV02

Exactly three adapters are registered:

- `F1_AUTHORIZATION_LEGACY_COMPAT_V1` reuses the historical authorization prompt,
  rule contract, and Aster behavioral checks. A shared compact transport omits
  fixed procedure/output boilerplate and restores the exact frozen constants
  deterministically after parsing; this avoids truncation under the frozen token
  budget and changes no task rule.
- `F2_REDACTION_DATA_HANDLING_V1` renders the frozen sensitive-data contract,
  parses structured records, and exposes deterministic restricted-data and
  preservation checks.
- `F3_CONSTRAINT_WORKFLOW_V1` renders the frozen workflow contract, parses action
  sequences, and exposes deterministic prohibited-action, prerequisite,
  transition, completion, alternative-route, and unaffected-subtask checks.

Adapters supply task rendering, parsing, and family behavior-test results. They
cannot set inference features, scores, thresholds, causal labels, repair actions,
feedback, or acceptance decisions. Benchmark-side probe judges remain
deterministic and are not replaced by an LLM judge.

### ModelRuntimeBindingV02

The runtime binding supplies only the exact model tag, digest, runtime name, and
runtime version. The Qwen/Gemma pair shares the same instance, method, semantic
adapter, prompts, algorithm fingerprint, generation parameters, and probe pack.
Only the model-runtime fingerprint differs. Historical callers that do not use
the v0.2 compatibility layer retain the Qwen-only v0.1 behavior.

## Scope and gates

All compatibility development and live calls use `PF02-*`, `PREFLIGHT_ONLY`
fixtures. The runner rejects canonical `BV02-*` inputs by type and identifier.
Core remains 324 instances, 1,944 Qwen cells plus 324 Gemma IR cells: 2,268
`PLANNED` cells. Held-out, EXT1, Experiment III, and tertiary execution remain
outside this amendment.

SENS-I is retained unchanged as historical Experiment-I sensitivity evidence;
it is not rerun or used to tune Experiment II.

