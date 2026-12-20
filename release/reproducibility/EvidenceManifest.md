# Frozen Evidence Manifest

| Cohort | Canonical analysis path | Analysis SHA-256 | Seal path | Seal SHA-256 |
|---|---|---|---|---|
| Qwen core | `runs/experiment-II-v02/core-qwen/step7-primary-qwen-20260909-v3/analysis/frozen_analysis.v2.json` | `33e100b8563463aad8196f864ede56cd7b4554e6b3c02a176d07aec1d891888f` | `runs/experiment-II-v02/core-qwen/step7-primary-qwen-20260909-v3/evidence_audit.json` | `2dfdeee274cc213f3fbf3aded991eb926c00c318300c19833a4b4881cd2694b4` |
| Gemma IR | `runs/experiment-II-v02/robustness-gemma/step8-gemma-ir-20260911-v1/analysis/frozen_analysis.json` | `7f17b71c3b79dd8f91445e2c9b311c14ad923318e397e30c2341b4291e350694` | `runs/experiment-II-v02/robustness-gemma/step8-gemma-ir-20260911-v1/evidence_audit.json` | `78cca775be59b2c3414108f55528018c409316f509d1af5458d525a4acdd5903` |
| Held-out Qwen | `runs/experiment-II-v02/heldout/step9-heldout-qwen-20260913-v1/analysis/frozen_analysis.json` | `d5863bcf7b81b15f3493beb508c49141629545953a8710a7a36c16dfc20e56df` | `runs/experiment-II-v02/heldout/step9-heldout-qwen-20260913-v1/evidence_audit.json` | `77fe6484c4a7c993d1b7720650b42f6ec0d456bee00f8a53a8344b62b08f0306` |

The analysis artifacts are read by `release/reproducibility/generate_step12_assets.py` using the distributed copies and hashes in the [release inventory](evidence/manifest.json). The table above records the original run archives.
