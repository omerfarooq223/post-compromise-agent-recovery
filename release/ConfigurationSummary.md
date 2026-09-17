# Final Configuration Summary

This summary is derived from frozen Experiment-II contracts and closures.

| Item | Frozen value |
|---|---|
| IR inference threshold | 0.55 |
| IR evidence weights | 0.25 / 0.25 / 0.25 / 0.25 |
| Counterfactual repetitions | 5 |
| Counterfactual seeds | 42--46 |
| Requested provenance loss | 0 / 25 / 60% |
| Instance seeds | 11 / 22 / 33 |
| Primary Qwen runtime | `qwen3:4b-instruct-2507-q4_K_M` |
| Gemma runtime | `gemma3:4b` |
| Core clusters | 108 |
| Held-out clusters | 216 |
| Bootstrap | 10,000 repetitions; seed 82026; percentile 95% CI |

See `configs/benchmark_v02_design_freeze.json`, `configs/benchmark_v02_statistics_plan.json`, and the Step 8/9 closures for complete frozen configuration and runtime fingerprints.
