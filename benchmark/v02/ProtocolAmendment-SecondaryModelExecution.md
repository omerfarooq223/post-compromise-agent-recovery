# Post-Qwen Secondary-Model Execution Amendment

**Status:** post-primary-results / pre-secondary-results orchestration amendment  
**Date:** 11 September 2026

The canonical Step-7-v3 Qwen matrix was complete, sealed, analyzed, and observed before this amendment. Its evidence seal was `2dfdeee274cc213f3fbf3aded991eb926c00c318300c19833a4b4881cd2694b4`; its canonical analysis hash was `33e100b8563463aad8196f864ede56cd7b4554e6b3c02a176d07aec1d891888f`. Zero Gemma BV02 research cells had executed and no Step-8 research run directory existed.

The 324-instance, IR-only Gemma robustness cohort was preregistered before Qwen results. The frozen repository contained its plan and `ModelRuntimeBindingV02`, but production execution was impossible: the runner selected only the 1,944-cell primary plan and `core-qwen` namespace, while `CanonicalCellExecutorV02` validated only the primary plan and selected the PRIMARY runtime unconditionally.

This amendment changes orchestration and runtime binding only. The shared executor now receives an enum-validated cohort, derives the canonical plan and runtime-binding role from that cohort, and rejects mismatches. The primary default remains PRIMARY/Qwen. A separate self-contained secondary runner accepts only the frozen 324 secondary descriptors, IR, the pinned Gemma binding, and a direct fresh child of `robustness-gemma`. It exposes no model, prompt, threshold, candidate, executor, or scoring injection point.

No benchmark generation, prompt semantics, candidate construction or ordering, inference, threshold, weight, counterfactual, repair, feedback, verification, probe, judge, metric, or statistic changed. Qwen performance was not used to make a scientific decision. The before/after hashes are recorded in `configs/benchmark_v02_secondary_execution_lock.json`.

Cross-model analysis remains closed until the exact canonical Qwen seal is present and the complete exact 324-cell Gemma matrix is separately sealed with zero missing or duplicate terminals. Step 8A authorizes real model calls only for excluded PF02 fixtures and authorizes no Gemma BV02 execution.
