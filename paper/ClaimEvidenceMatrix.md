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

## Step 12 visual and table traceability

| Visual or table | Claim/data displayed | Canonical artifact/field | Boundary retained | Manuscript location |
|---|---|---|---|---|
| Table 1 | Protocol scope, cohort sizes, and separation | Frozen v0.2 plans; `benchmark_v02_execution_plan.json` | Core, Gemma, and held-out are not pooled | Protocol |
| Table 2 | Method information and B3 role | `benchmark_spec_v0.2.md`, frozen method definitions | B3 is oracle/nondeployable | Methods/Results |
| Table 3 / Fig. 3 | Core Qwen endpoint trade-off | Core `overall_by_method` | Ratio-of-sums; no significance/ranking claim | Core results |
| Table 4 | Paired IR-minus-baseline effects and 95% CIs | Core `paired_ir_minus_deployable_baseline` | B3 excluded; 108-cluster paired bootstrap | Core results |
| Fig. 1 | IR recovery over requested provenance loss | Core/held-out `stratified.provenance_loss_requested` | Separate defined denominators; no pooling | Provenance boundary |
| Fig. 2 | Candidate-bearing/visible versus zero-candidate recovery | Core/held-out `stratified.ir_candidate_status` | Stratified association, not causal intervention | Candidate boundary |
| Fig. 4 | Core versus held-out IR endpoints | Core/held-out overall IR fields | Separate templates/cohorts; no pooled estimate | Held-out generalization |
| Fig. 5 / Table 5 | Runtime endpoints and retained failures | Gemma `overall`, terminal counts; core failure fields | Distinct runtime cohorts/denominators; not a competition | Robustness/failures |
| Appendix Tables | Family, scenario, and graph strata | Core/held-out/Gemma stratified fields | Dashes are undefined denominators, not zeros; no pooling | Appendix |
