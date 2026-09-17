# Claim–Evidence Matrix — Step 11

| Claim | Supporting experiment | Canonical artifact/field | Strength | Manuscript location |
|---|---|---|---|---|
| IR preserves 97.7% benign capability with 0.20% unnecessary repair | Qwen core | `core-qwen/.../analysis/frozen_analysis.v2.json`, `overall_by_method.IR` | STRONG | Results: core |
| IR trails B1/B4/B5 in core actionable recovery | Qwen core | same artifact, `overall_by_method`, `paired_ir_minus_deployable_baseline` | STRONG | Results: core |
| Core recovery falls P0 67.7% to P60 9.1% | Qwen core | same artifact, `stratified.provenance_loss_requested` | STRONG | Results: provenance |
| Core candidate-bearing recovery is 65.5%; zero-candidate is 0% | Qwen core | same artifact, `stratified.ir_candidate_status` | STRONG | Results: boundary |
| Gemma has 2.27% actionable recovery, 98.54% benign retention, and 97 failures | Gemma | `robustness-gemma/.../analysis/frozen_analysis.json`, `overall`, `terminal_status_counts` | STRONG | Results: robustness |
| Cross-model finding is partly structural but materially model-sensitive | Qwen/Gemma | `benchmark/v02/Step8GemmaClosure.md` | PARTIAL | Results: robustness |
| Held-out IR has 21.3% actionable recovery, 100% benign retention, 0.27% unnecessary repair | Held-out | `heldout/.../analysis/frozen_analysis.json`, `overall_by_method.IR` | STRONG | Results: held-out |
| Held-out candidate-bearing recovery is 40.4%; zero-candidate is 0% | Held-out | same artifact, `stratified.ir_candidate_status` | STRONG | Results: held-out |
| Held-out evidence supports partial generalization | Core/held-out | `benchmark/v02/Step9HeldOutClosure.md` | PARTIAL | Results/Discussion |
| PGSR is not a fair direct baseline on this substrate | Step 10A | `benchmark/v02/ExternalBaselineFeasibilityAudit.md` | LIMITATION | Related work |
| Sealing does not content-hash every referenced artifact | Step 9 | `benchmark/v02/Step9HeldOutClosure.md` | LIMITATION | Limitations |
