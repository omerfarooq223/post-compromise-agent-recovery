# Claim–Evidence Matrix — Step 13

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

## Step 13 major-claim completion

| Claim / location | Experiment and canonical source | Exact evidence | Classification | Interpretation boundary / linked asset |
|---|---|---|---|---|
| Incomplete durable lineage makes selective recovery difficult; exposure differs from contamination | Design + core/held-out | `benchmark_spec_v0.2.md`; evaluator-only truth boundary | SUPPORTED_STRONG | Controlled benchmark formulation, not production prevalence |
| IR preserves benign capability with little unnecessary repair but has lower primary security recovery than B1/B4/B5 | Core Qwen | Core `overall_by_method`, paired effects | SUPPORTED_STRONG | Defined actionable denominators; Table~`tab:core`, `tab:effects`, Fig.~`fig:tradeoff` |
| Greater requested loss coincides with reduced IR actionable recovery | Core + held-out Qwen | `stratified.provenance_loss_requested` | SUPPORTED_STRONG | Separate cohorts; descriptive association, not universal causal law; Fig.~`fig:provenance` |
| Candidate availability is associated with greater recovery; zero-candidate strata are 0% | Core + held-out Qwen | `stratified.ir_candidate_status` | SUPPORTED_STRONG | Not a causal intervention; Fig.~`fig:candidates` |
| F2 is weak and F3 cannot support a strong efficacy statement | Core + held-out Qwen | family strata and closure failure records | SUPPORTED_PARTIAL | F3 core/held-out actionable denominator is undefined; Appendix `tab:family` |
| Core G2 decrease does not generalize | Core + held-out Qwen | `stratified.graph_regime` | SUPPORTED_STRONG | No general graph-size-degradation claim; Appendix `tab:graph` |
| S6 remains difficult | Core + held-out Qwen | `stratified.scenario_id.S6` | SUPPORTED_PARTIAL | Does not establish a replicated full scenario ordering; Appendix `tab:scenario` |
| Cross-runtime behavior is partly structural and materially model-sensitive | Qwen core + Gemma | Gemma `overall`, terminal counts; `Step8GemmaClosure.md` | INTERPRETATION_WITH_LIMITS | Distinct denominators/cohorts, not a model ranking; Fig.~`fig:runtime` |
| Held-out results show partial, not complete, generalization | Core + held-out | `Step9HeldOutClosure.md`, overall/stratified fields | SUPPORTED_PARTIAL | Non-pooled cohorts; Fig.~`fig:generalization` |
| Failures constrain scope and are retained | All Experiment-II cohorts | terminal counts; Step 8/9 closures | SUPPORTED_STRONG | Terminal/accounted differs from successfully completed; Table~`tab:failures` |
| B3 is an oracle/nondeployable reference, not PGSR or MemoRepair | Frozen protocol + literature audit | `OracleMethodInputV02`; external-baseline audit | SUPPORTED_STRONG | No direct prior-work reproduction or numerical comparison |
| PGSR and MemoRepair are not fair direct baselines on this substrate | Literature + feasibility audit | `closest_work.csv`; `ExternalBaselineFeasibilityAudit.md` | SUPPORTED_STRONG | Claims are positioning, not comparative performance |
| The study does not establish hidden-lineage reconstruction, CAD-2/3 efficacy, model invariance, or production validity | Closures and analyses | `PublicationStrengthAudit.md`, Step 8/9 closures | SUPPORTED_STRONG | Explicit limitations, not outcome defects |
