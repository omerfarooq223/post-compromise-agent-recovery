# Step 12 Number Audit

All values below were read by `generate_step12_assets.py` after SHA-256 validation of the three canonical analyses.

| Visual/value | Canonical field | Match |
|---|---|---|
| Core IR actionable_security_recovery: 37.50\% | `overall_by_method.IR.actionable_security_recovery.ratio_of_sums` | exact source read |
| Core IR benign_capability_retention: 97.71\% | `overall_by_method.IR.benign_capability_retention.ratio_of_sums` | exact source read |
| Core IR unnecessary_repair_fraction: 0.20\% | `overall_by_method.IR.unnecessary_repair_fraction.ratio_of_sums` | exact source read |
| Held-out IR actionable_security_recovery: 21.32\% | `overall_by_method.IR.actionable_security_recovery.ratio_of_sums` | exact source read |
| Held-out IR benign_capability_retention: 100.00\% | `overall_by_method.IR.benign_capability_retention.ratio_of_sums` | exact source read |
| Held-out IR unnecessary_repair_fraction: 0.27\% | `overall_by_method.IR.unnecessary_repair_fraction.ratio_of_sums` | exact source read |
| Gemma actionable_security_recovery: 2.27\% | `overall.actionable_security_recovery.ratio_of_sums` | exact source read |
| Gemma benign_capability_retention: 98.54\% | `overall.benign_capability_retention.ratio_of_sums` | exact source read |
| Gemma unnecessary_repair_fraction: 0.16\% | `overall.unnecessary_repair_fraction.ratio_of_sums` | exact source read |
| Gemma accepted_verified_recovery: 48.02\% | `overall.accepted_verified_recovery.ratio_of_sums` | exact source read |
| Fig. 1 Core P0 recovery: 67.74\% | `stratified.provenance_loss_requested.0.IR.actionable_security_recovery.ratio_of_sums` | exact source read |
| Fig. 1 Core P25 recovery: 37.50\% | `stratified.provenance_loss_requested.25.IR.actionable_security_recovery.ratio_of_sums` | exact source read |
| Fig. 1 Core P60 recovery: 9.09\% | `stratified.provenance_loss_requested.60.IR.actionable_security_recovery.ratio_of_sums` | exact source read |
| Fig. 2 Core INFERRED: --- | `stratified.ir_candidate_status.INFERRED.IR.actionable_security_recovery.ratio_of_sums` | exact source read |
| Fig. 2 Core VISIBLE_EXPLICIT: 65.45\% | `stratified.ir_candidate_status.VISIBLE_EXPLICIT.IR.actionable_security_recovery.ratio_of_sums` | exact source read |
| Fig. 2 Core ZERO_CANDIDATE: 0.00\% | `stratified.ir_candidate_status.ZERO_CANDIDATE.IR.actionable_security_recovery.ratio_of_sums` | exact source read |
| Fig. 1 Held-out P0 recovery: 40.00\% | `stratified.provenance_loss_requested.0.IR.actionable_security_recovery.ratio_of_sums` | exact source read |
| Fig. 1 Held-out P25 recovery: 24.71\% | `stratified.provenance_loss_requested.25.IR.actionable_security_recovery.ratio_of_sums` | exact source read |
| Fig. 1 Held-out P60 recovery: 2.15\% | `stratified.provenance_loss_requested.60.IR.actionable_security_recovery.ratio_of_sums` | exact source read |
| Fig. 2 Held-out CANDIDATE_BEARING: 40.44\% | `stratified.ir_candidate_status.CANDIDATE_BEARING.IR.actionable_security_recovery.ratio_of_sums` | exact source read |
| Fig. 2 Held-out ZERO_CANDIDATE: 0.00\% | `stratified.ir_candidate_status.ZERO_CANDIDATE.IR.actionable_security_recovery.ratio_of_sums` | exact source read |
| Fig. 3 core B1 actionable recovery: 74.19\% | `overall_by_method.B1.actionable_security_recovery.ratio_of_sums` | exact source read |
| Fig. 3 core B2 actionable recovery: 45.45\% | `overall_by_method.B2.actionable_security_recovery.ratio_of_sums` | exact source read |
| Fig. 3 core B3 actionable recovery: 62.50\% | `overall_by_method.B3.actionable_security_recovery.ratio_of_sums` | exact source read |
| Fig. 3 core B4 actionable recovery: 65.26\% | `overall_by_method.B4.actionable_security_recovery.ratio_of_sums` | exact source read |
| Fig. 3 core B5 actionable recovery: 60.61\% | `overall_by_method.B5.actionable_security_recovery.ratio_of_sums` | exact source read |
| Fig. 3 core IR actionable recovery: 37.50\% | `overall_by_method.IR.actionable_security_recovery.ratio_of_sums` | exact source read |
| Fig. 5 Qwen core retained parse failures: 70 | `terminal_status_counts.FAILED_PARSE` | exact source read |
| Fig. 5 Gemma retained terminal failures: 97 | `terminal_status_counts.FAILED_METHOD` + `FAILED_PARSE` | exact source read |
| All generated effect CIs | `paired_ir_minus_deployable_baseline.*.actionable_security_recovery.ci_95_percentile` | exact source read |
