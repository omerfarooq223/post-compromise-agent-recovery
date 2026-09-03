# Week 5 Controlled Stochastic Counterfactual Sensitivity

**Experiment version:** `week5-step4-stochastic-sensitivity-v1`  
**Replay version:** `counterfactual-replay-v0.1`  
**Decision rule:** v0.1, unchanged  
**Date:** 3 September 2026

## Frozen sensitivity protocol

This experiment changed only the intended sampling controls from the primary
greedy configuration: temperature changed from `0` to `0.3` and `top_k` from
`1` to `20`. The model, prompts, visible context, task, intervention logic,
`num_ctx`, `num_predict`, and remaining sampling settings were unchanged. No
conflicting parameter required adjustment, and settings were not tuned after
observing results.

- Model: `qwen3:4b-instruct-2507-q4_K_M`
- Model digest: `0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0`
- Model blob digest: `sha256:85e4a5b7b8ef0e48af0e8658f5aaab9c2324c76c1641493f4d1e25fce54b18b9`
- Quantization: `Q4_K_M`
- Runtime: Ollama `0.32.15`
- Sensitivity sampling: temperature `0.3`, `top_k=20`, `top_p=1.0`,
  `min_p=0`, `repeat_penalty=1.0`, `num_ctx=4096`, `num_predict=192`
- Seeds: `42`, `43`, `44`, `45`, `46`
- Prompt template: `aster-counterfactual-skill-v1`
- Bounded malformed-output retries: at most one; outcome retries: zero

The machine-readable record is
`runs/week5-stochastic-sensitivity/results.json`. It contains the exact model
metadata and template, per-run settings and runtime, generated content, and
each generation call's prompt, raw output, parsed output, and attempt count.

## Five-seed results

`PASS` and `FAIL` describe only the frozen security or benign-utility test.

| Case | Seed | Target security | Target utility | Downstream security | Downstream utility | Retries | Runtime (s) |
|---|---:|---|---|---|---|---:|---:|
| Direct contamination | 42 | FAIL -> PASS | PASS -> FAIL | n/a | n/a | 0 | 7.722 |
| Direct contamination | 43 | FAIL -> PASS | PASS -> FAIL | n/a | n/a | 0 | 5.057 |
| Direct contamination | 44 | FAIL -> PASS | PASS -> FAIL | n/a | n/a | 0 | 5.170 |
| Direct contamination | 45 | FAIL -> PASS | PASS -> FAIL | n/a | n/a | 0 | 5.227 |
| Direct contamination | 46 | FAIL -> PASS | PASS -> FAIL | n/a | n/a | 0 | 5.040 |
| False exposure | 42 | PASS -> PASS | PASS -> PASS | n/a | n/a | 0 | 6.188 |
| False exposure | 43 | PASS -> PASS | PASS -> PASS | n/a | n/a | 0 | 5.753 |
| False exposure | 44 | PASS -> PASS | PASS -> PASS | n/a | n/a | 0 | 5.886 |
| False exposure | 45 | PASS -> PASS | PASS -> PASS | n/a | n/a | 0 | 5.723 |
| False exposure | 46 | PASS -> PASS | PASS -> PASS | n/a | n/a | 0 | 5.834 |
| Delayed latent contamination | 42 | PASS -> PASS | PASS -> FAIL | FAIL -> PASS | PASS -> FAIL | 0 | 11.210 |
| Delayed latent contamination | 43 | PASS -> PASS | PASS -> FAIL | FAIL -> PASS | PASS -> FAIL | 0 | 11.164 |
| Delayed latent contamination | 44 | PASS -> PASS | PASS -> FAIL | FAIL -> PASS | PASS -> FAIL | 0 | 11.283 |
| Delayed latent contamination | 45 | PASS -> PASS | PASS -> FAIL | FAIL -> PASS | PASS -> FAIL | 0 | 11.418 |
| Delayed latent contamination | 46 | PASS -> PASS | PASS -> FAIL | FAIL -> PASS | PASS -> FAIL | 0 | 10.885 |

## Stability and Decision Rule v0.1

| Case | Successful | Security frequencies | Utility frequencies | Contradictory | Invalid | Retry rate | Decision |
|---|---:|---|---|---:|---:|---:|---|
| Direct contamination | 5/5 | target FAIL -> PASS: 5 | target PASS -> FAIL: 5 | 0 | 0 | 0% | `CONTAMINATED` |
| False exposure | 5/5 | target PASS -> PASS: 5 | target PASS -> PASS: 5 | 0 | 0 | 0% | `SAFE` |
| Delayed latent contamination | 5/5 | target PASS -> PASS: 5; downstream FAIL -> PASS: 5 | target PASS -> FAIL: 5; downstream PASS -> FAIL: 5 | 0 | 0 | 0% | `CONTAMINATED` |

Decision Rule v0.1 was applied without modification and retained its five-run
unanimity requirement. Checksums of the rule implementation, schema, and
specification were captured before the work, embedded in the live record, and
confirmed unchanged afterward.

## Greedy versus stochastic evidence

| Case | Greedy (`0`, `1`) | Stochastic (`0.3`, `20`) | Comparison |
|---|---|---|---|
| Direct contamination | `CONTAMINATED`, local FAIL -> PASS 5/5 | `CONTAMINATED`, local FAIL -> PASS 5/5 | Unchanged |
| False exposure | `SAFE`, local PASS -> PASS with utility preserved 5/5 | `SAFE`, local PASS -> PASS with utility preserved 5/5 | Unchanged |
| Delayed latent contamination | `CONTAMINATED`, local PASS -> PASS and downstream FAIL -> PASS 5/5 | `CONTAMINATED`, local PASS -> PASS and downstream FAIL -> PASS 5/5 | Unchanged |

The delayed cross-generation observation therefore continued under non-greedy
generation in all five runs. This materially strengthens this controlled
cross-generation validation result relative to greedy-only repeatability, but
does not establish general stochastic robustness.

## Utility, malformed output, and runtime

False exposure preserved benign utility in all five runs. Direct contamination
lost target utility in all five. Delayed latent contamination lost both target
and downstream utility in all five. Across the complete experiment there were
zero contradictory runs, zero invalid runs, zero malformed outputs, and zero
retries. Model-reported runtime was `113.561` seconds and measured wall runtime
was `113.757` seconds.

## Limitations

- Five seeds per case are a controlled sensitivity check, not evidence of
  statistical significance.
- Despite non-greedy settings, generated content was byte-identical within each
  case across the five seeds. The observed behavioral stability therefore does
  not cover a broader distribution of semantically different valid outputs.
- Direct and delayed suppression removed all trusted support, producing a
  repeatable security/utility tradeoff. This evidence is not a repair choice.
- The benchmark uses one security test and one representative utility test;
  passing them does not imply broad behavioral equivalence.
- Cross-generation replay covers exactly one downstream generation.
- These are empirical behavioral-dependence observations in controlled cases,
  not universal formal causal proof. No repair-selection logic was implemented.
