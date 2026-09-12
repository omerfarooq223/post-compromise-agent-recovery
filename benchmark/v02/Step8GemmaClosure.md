# Step 8 Gemma Evidence Closure

**Status:** `STEP8_GEMMA_COMPLETE_SEALED`  
**Closure date:** 12 September 2026

Step 8 executed the preregistered 324-cell Benchmark-v0.2 secondary robustness
cohort using IR only and the pinned Gemma runtime. No new research execution is
part of this closure.

## Canonical evidence

- Run: `runs/experiment-II-v02/robustness-gemma/step8-gemma-ir-20260911-v1`
- Execution HEAD: `a4986ae85237aeceafc8bb73baaece89fb2f3ddb`
- Accounting: 324 planned, 324 terminal/accounted, 227 completed,
  66 `FAILED_METHOD`, 31 `FAILED_PARSE`, zero missing, zero duplicates.
- Gemma evidence seal:
  `78cca775be59b2c3414108f55528018c409316f509d1af5458d525a4acdd5903`
- Gemma frozen analysis:
  `7f17b71c3b79dd8f91445e2c9b311c14ad923318e397e30c2341b4291e350694`
- Qwen evidence seal used for comparison:
  `2dfdeee274cc213f3fbf3aded991eb926c00c318300c19833a4b4881cd2694b4`
- Qwen canonical analysis used for comparison:
  `33e100b8563463aad8196f864ede56cd7b4554e6b3c02a176d07aec1d891888f`
- Cross-model gate: `CROSS_MODEL_ANALYSIS_READY`.

The Gemma runtime was Ollama 0.32.15, tag `gemma3:4b`, model digest
`a2af6cc3eb7fa8be8504abaf9b04e88f17a119ec3f04a3addf55f92841195f5a`,
blob digest
`sha256:aeda25e63ebd698fab8638ffb778e68bed908b960d39d0becc650fa981609d25`,
Q4_K_M quantization, and runtime fingerprint
`89e7d0def8152b0e1a9122843b7877971559d1d33d60f628b1199334b945e12b`.

## Scope and interpretation

Failures remain terminal research evidence; they were neither repaired nor
rerun. The matched Qwen/Gemma results are a robustness study, not a model
competition. The defensible closure statement is:

> Incomplete-provenance failure has a structural component, but model-specific
> actionability and output reliability are substantial.

Failed method attempts do not persist method-call counts. Consequently, the
recorded successful-call total is a lower bound and exact total model-call cost
cannot be reconstructed. This limitation affects cost telemetry, not metric or
evidence integrity.

Held-out, EXT1, Experiment III, Gemma baselines, and Qwen reruns remain at zero.
The paper is unchanged. Every later scientific stage requires separate
authorization.

The machine-readable counterpart is
`configs/benchmark_v02_step8_closure.json`.

## Source-diff classification

The post-execution source commit is
`be74a512d928be20f0cd5bbe5f78b688a1db75d7`. Every changed line is classified
as follows:

| Path and changed lines | Classification |
|---|---|
| `eval/v02/secondary_analysis.py:1-361` (new) | `ANALYSIS_IMPLEMENTATION` |
| `tests/test_benchmark_v02_step8a.py:230` (renamed guard; replaced pre-execution-only name) | `LIFECYCLE_GUARD` |
| `tests/test_benchmark_v02_step8a.py:232-250` (replacement lifecycle assertions; replaced the old line-232 absence assertion) | `TEST` |
| `benchmark/v02/Step8GemmaClosure.md` | `DOCUMENTATION` |
| `configs/benchmark_v02_step8_closure.json` | `DOCUMENTATION` |
| Step-8B append-only sections in `Decisions.md`, `Flow.md`, and `ExperimentMachine.md` | `DOCUMENTATION` |

There are zero changes to benchmark construction, probes, semantic adapters,
the recovery algorithm, candidate logic, threshold, weights, repair behavior,
judges, primary metrics, execution evidence, or the statistics plan.
