# Step 13 Full Manuscript Number Audit

All result values were independently read from the SHA-256-validated canonical analyses, not from chat summaries. Percentages are `100 * ratio_of_sums`, rounded to one decimal in prose/tables unless explicitly shown to two decimals; paired effects and percentile intervals are rounded to one percentage point.

| Manuscript location | Value shown | Canonical source / exact value | Result |
|---|---:|---|---|
| Abstract; core results | IR actionable 37.5% | Core `overall_by_method.IR.actionable_security_recovery`: 0.375 | match |
| Abstract; core results | benign 97.7%; unnecessary 0.20% | Core IR: 0.9770580297; 0.0020291816 | match |
| Core table | B1/B2/B3/B4/B5 actionable 74.2/45.5/62.5/65.3/60.6% | Core `overall_by_method.{B1,B2,B3,B4,B5}`: .741935/.454545/.625/.652632/.606061 | match |
| Core effects | -35.5 [-46.2,-24.7], -9.1 [-24.2,7.1], -28.0 [-39.8,-15.1], -24.2 [-35.4,-12.1] pp | Core `paired_ir_minus_deployable_baseline` frozen effects/CIs | match |
| Provenance | P0/P25/P60 67.7/37.5/9.1% | Core IR `stratified.provenance_loss_requested.{0,25,60}`: .677419/.375/.090909 | match |
| Candidate boundary | visible 65.5%; zero 0% | Core IR `VISIBLE_EXPLICIT`: .654545; `ZERO_CANDIDATE`: 0 | match |
| Core strata/failures | F1 55.0%; F2 8.3%; G1/G2 51.3/28.1%; S6 16.7%; 70 parse failures | Core stratified IR fields; `terminal_status_counts.FAILED_PARSE`: 70 | match; F3 is undefined |
| Gemma robustness | actionable 2.27%; benign 98.54%; unnecessary 0.16%; accepted 48.02% | Gemma `overall`: .0227272727/.9854368932/.00156617/.4801762 | match; two-decimal rounding used consistently |
| Gemma failures | 66 method; 31 parse | Gemma `terminal_status_counts`: 66, 31 | match |
| Held-out results | IR actionable 21.3%; benign 100%; unnecessary 0.27%; accepted 56.7% | Held-out IR: .2131782946/1.0/.0027098885/.5673400673 | match |
| Held-out provenance/candidates | P0/P25/P60 40.0/24.7/2.2%; candidate 40.4%; zero 0% | Held-out IR stratified fields: .4/.2470588/.0215054/.4044118/0 | match |
| Held-out effects | -16.5 [-21.7,-11.6], +24.0 [+15.7,+32.4], -16.3 [-21.4,-11.5], -20.1 [-26.5,-14.2] pp | Held-out frozen paired effects B1/B2/B4/B5 | match |
| Held-out failures | 503; 144 pre; 359 post | Held-out closure accounting/failure limitation | match |
| Protocol scale | 324 core instances; 1,944 core cells; 324 Gemma cells; 648 held-out instances; 3,888 held-out cells; 6,156 research cells | Frozen execution/closure plans | match; cells are not independent instances |
| Protocol/statistics | 24/48 nodes; loss 0/25/60%; seeds 11/22/33; threshold .55; four .25 weights; five repetitions 42--46; bootstrap 10,000, seed 82026; clusters 108/216 | Frozen design, method lock, statistics plan | match |

No mismatch or silent denominator substitution was found. Undefined core/held-out F3 actionable strata and the empty core inferred-candidate stratum remain displayed as `---`, never 0%. `current-state restoration` is not used as the completed-recovery endpoint.
