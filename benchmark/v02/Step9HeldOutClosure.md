# Step 9 Held-Out Evidence Closure

**Status:** `STEP9_HELDOUT_COMPLETE_SEALED`  
**Closure date:** 17 September 2026

Step 9 executed and independently sealed the complete preregistered primary-Qwen
held-out cohort. Step 9C performs no research execution. It rebuilds the
analysis from sealed evidence, verifies exact byte equality, records the bounded
generalization conclusion, and freezes the repository result state.

## Canonical evidence

- Run: `runs/experiment-II-v02/heldout/step9-heldout-qwen-20260913-v1`
- Execution HEAD: `708703a4e0bff2be6315277c5e7de008e2de1a67`
- Design: 648 held-out instances, 3,888 primary-Qwen method cells, 216
  base-scenario clusters, and 36 operational batches.
- Accounting: 3,888 planned and terminal/accounted, 3,385 completed, 503
  retained `FAILED_PARSE`, zero missing, and zero duplicate terminals.
- Wall-clock span: 343,139.186374 seconds (95.32 hours).
- Held-out evidence seal SHA-256:
  `77fe6484c4a7c993d1b7720650b42f6ec0d456bee00f8a53a8344b62b08f0306`
- Held-out canonical analysis SHA-256:
  `d5863bcf7b81b15f3493beb508c49141629545953a8710a7a36c16dfc20e56df`
- Rebuild result: byte-for-byte equal to the stored 1,041,034-byte canonical
  analysis artifact.

The pinned runtime was Ollama 0.32.15, tag
`qwen3:4b-instruct-2507-q4_K_M`, model digest
`0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0`,
and runtime fingerprint
`b20c1a60518ae90af7afbca9550e2955a921589991bca87be9d5b59b8b0d4ec5`.

## Scientific closure

Held-out IR achieved 21.3% actionable security recovery, 100% benign-capability
retention, approximately 0.27% unnecessary-repair fraction, and 56.7%
accepted/verified recovery. Actionable recovery decreased from 40.0% at P0 to
24.7% at P25 and 2.2% at P60. Candidate-bearing IR achieved 40.4% actionable
recovery, while the legitimate zero-candidate branch achieved 0%.

The result is **partial generalization**. High benign retention, very low
unnecessary repair, provenance-loss degradation, the zero-candidate failure
boundary, S6 difficulty, weak F2 recovery, and IR security underperformance
against stronger deployable baselines reproduced. G2 was not harder than G1;
F3 supplied no strong actionable-recovery conclusion; and superior overall IR
security recovery is unsupported. Core-versus-held-out results remain separate
and non-pooled: core IR actionable recovery was 37.5% versus 21.3% held out,
benign retention was 97.7% versus 100%, and unnecessary repair was about 0.20%
versus about 0.27%.

No result-driven change is permitted to F2, F3, any held-out template, probe,
parser, prompt, threshold, weight, candidate rule, recovery action, judge,
metric, or statistic. In particular, the weaker held-out security result ends
any claim of superior overall IR security recovery while preserving the strong
preservation/minimality finding and the concrete zero-candidate recoverability
boundary.

## Retained failure limitation

All 503 failures are F2-H2 JSON parse failures and remain research evidence:
144 occurred during pre-recovery probes and 359 during post-recovery probes.
They are a model/output-format robustness limitation of the held-out evaluation,
not grounds for changing F2 formatting, retry behavior, or output parsing after
results.

## Evidence-integrity limitation

The frozen sealer hashes the execution registry and indices of canonical
terminals, raw-probe references, and normalized outcomes. It does not
independently content-hash every referenced attempt, state, or judge artifact.
This is a `REPRODUCIBILITY / EVIDENCE-INTEGRITY LIMITATION`, not a scientific
outcome defect. Historical sealed evidence remains unchanged. A future
experiment may preregister stronger content-addressed sealing.

## Source-diff classification

The post-execution analysis commit is
`69dc1abc83a4744278c7bb6e2050df13eef6335a`. Every changed line between the
Step-9B execution freeze and that commit is classified as follows:

| Path and changed lines | Classification |
|---|---|
| `eval/v02/heldout_analysis.py:1-380,438` | `ANALYSIS_IMPLEMENTATION` |
| `eval/v02/heldout_analysis.py:381-435` | `SEALED_EVIDENCE_VALIDATION` |
| `tests/test_benchmark_v02_step9_analysis.py:1-55` | `TEST` |
| `tests/test_benchmark_v02_step9a.py:197-204` | `TEST` |
| `tests/test_benchmark_v02_step9b.py:213-218` | `TEST` |
| `benchmark/v02/Step9HeldOutClosure.md` | `DOCUMENTATION` |
| `configs/benchmark_v02_step9_closure.json` | `DOCUMENTATION` |
| Step-9C append-only sections in `Decisions.md`, `Flow.md`, and `ExperimentMachine.md` | `DOCUMENTATION` |
| `tests/test_benchmark_v02_step9c.py` | `TEST` |

There are zero changes to benchmark semantics, held-out templates, probes,
recovery methods, IR, candidate logic, threshold, weights, repair behavior,
semantic adapters, judges, metric definitions, execution results, or the
statistical plan.

Qwen core and Gemma evidence and analysis hashes remain exact. EXT1 and
Experiment III remain unexecuted, and the paper is unchanged. The
machine-readable counterpart is `configs/benchmark_v02_step9_closure.json`.
The Step-9 closure suite passed 46 tests, the explicit Experiment-I/Week-7
regression set passed 244 tests, and the full repository suite passed 1,340
tests.
