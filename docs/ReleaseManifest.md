# Release Manifest

## Final release state

The final release commit/tag are filled in by the Step-15 closure. The canonical manuscript is `paper/main.tex`; release packages are provided in `release/`.

## Immutable checkpoints

| Checkpoint | Tag | Target at release preparation |
|---|---|---|
| Experiment-II pre-results protocol | `experiment-II-v02-pre-results-freeze` | repository tag |
| Qwen core results | `experiment-II-v02-ir-canonical-execution-freeze` | repository tag |
| Gemma robustness results | `experiment-II-v02-gemma-results-freeze` | repository tag |
| Held-out results | `experiment-II-v02-heldout-results-freeze` | repository tag |
| Experimental phase complete | `experiment-II-v02-experimental-phase-complete` | repository tag |
| Step 12 presentation | `manuscript-step12-presentation-freeze` | `4b0d8b3` |
| Step 13 evidence audit | `manuscript-step13-evidence-audit-freeze` | `0bc434a` |
| Step 14 refinement | `manuscript-step14-refinement-freeze` | `cd88d33` |
| Step 15 final release | `v1.0.0-final-release` | created by Step 15 |

## Release contents

- `release/paper/`: self-contained LaTeX source package.
- The former `release/preprint/` directory duplicated `release/paper/` byte for byte. The old path remains in the historical release.
- `release/reproducibility/`: pointers, hashes, configuration, and regeneration instructions without duplicating large evidence artifacts.
- `release/SHA256SUMS`: historical checksums for the Step 15 package. Verify them against the corresponding historical artifact versions. The [reproducibility snapshot](../release/reproducibility/StudyEvidence.md) has a separate inventory for the current research evidence.
