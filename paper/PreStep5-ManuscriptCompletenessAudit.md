# Pre-Step-5 Manuscript Completeness, Evidence Alignment, and Step-4 Paired-Analysis Audit

**Audit date:** 19 September 2026  
**Scope:** audit only; no manuscript, bibliography, benchmark, metric, parser, seed, threshold, scoring, or experimental artifact was modified.  
**Current manuscript audited:** `Release/paper/main.tex`  
**Active bibliography audited:** `Release/paper/references.bib`  
**Step-4 disposition:** **VALID**  
**Experiment-III decision:** **OPTION A**

## 1. Executive summary

The current manuscript is scientifically coherent, numerically aligned with the canonical Experiment-II analyses, and complete enough for the present workshop-level empirical-boundary contribution. No stale headline number, unsupported superiority claim, core/held-out pooling, or B3 deployability error was found. The paper already handles the most consequential negative evidence correctly: IR is not the strongest actionable-security method; F2/F3 and CAD evidence are limited; Gemma is materially weaker and less reliable; zero-candidate recovery is 0%; failures remain terminal; hidden-lineage reconstruction F1 is 0; and the evidence seal has a documented content-addressing limitation.

The main omission is the valid Step-4 common-pair interpretation. The aggregate held-out table reports B3 at 43.2% and B1 at 38.6%, but both methods have exactly 96 actionable successes and identical paired outcomes in every scenario; their aggregate ordering comes from different terminal/defined populations. This context is scientifically necessary because the unpaired percentages can otherwise suggest an oracle advantage that the common-pair analysis does not show. In the core, B3 likewise never exceeds B1 on a common paired scenario population; B1's nine-success advantage is localized equally to S1, S3, and S5.

Step 4 also strengthens the positive interpretation of source isolation. Only 3 of the 33 additional paired B1 successes over IR in the core arise from S1 direct contamination. B1 exceeds IR in the complex core conditions S2, S3, S4, and S6, as well as S5, and the B1-over-IR ordering repeats in held-out S1-S5. This is evidence of **benchmark- and probe-bounded source-isolation sufficiency beyond direct cases**, not evidence that descendants or latent carriers were decontaminated.

The paper is not excessively defensive overall. Fourteen of the 24 targeted negative constructions are necessary scientific definitions or guardrails. Seven can be rewritten affirmatively, one exclusion list can move to Limitations, and two repeated caveats can be deleted. The most useful positive-framing change is to replace the prohibition-led B1 paragraph with the supported scenario result and then state its boundary.

Eight scientifically important existing findings are absent or insufficiently explicit. One integrated manuscript change is P0: add the common-pair B1/B3 result together with the unequal-failure/denominator explanation. Five changes are P1: add the B1-vs-IR scenario decomposition; state IR's minimality advantage over B3 but not B1; concretize accepted/verified versus behavioral recovery; add the byte-for-byte held-out rebuild result; and reframe the B1 paragraph affirmatively. The remaining omissions are suitable for an appendix or optional polish.

## 2. Evidence and audit method

The audit read `Release/paper/main.tex` from beginning to end and reconciled it against the current active bibliography, Step-11 through Step-15 audit records, all three canonical Experiment-II analyses, the Step-4 report and four CSVs, the frozen metric/statistics contracts, and the experimental closure records. The authentic historical run directories required by the task are present locally.

The principal numerical sources were:

- Core Qwen: `runs/experiment-II-v02/core-qwen/step7-primary-qwen-20260909-v3/analysis/frozen_analysis.v2.json`
- Gemma robustness: `runs/experiment-II-v02/robustness-gemma/step8-gemma-ir-20260911-v1/analysis/frozen_analysis.json`
- Held-out Qwen: `runs/experiment-II-v02/heldout/step9-heldout-qwen-20260913-v1/analysis/frozen_analysis.json`
- Closure interpretation: `benchmark/v02/ExperimentalPhaseClosure.md` and `benchmark/v02/PublicationStrengthAudit.md`
- Step 4: `paper/Step4ScenarioMechanismAudit.md` and `paper/analysis/step4_*.csv`

The four core/held-out seal and analysis hashes reproduce exactly:

| Artifact | Verified SHA-256 |
|---|---|
| Core evidence seal | `2dfdeee274cc213f3fbf3aded991eb926c00c318300c19833a4b4881cd2694b4` |
| Core canonical analysis v2 | `33e100b8563463aad8196f864ede56cd7b4554e6b3c02a176d07aec1d891888f` |
| Held-out evidence seal | `77fe6484c4a7c993d1b7720650b42f6ec0d456bee00f8a53a8344b62b08f0306` |
| Held-out canonical analysis | `d5863bcf7b81b15f3493beb508c49141629545953a8710a7a36c16dfc20e56df` |

The full claim-by-claim matrix is in `paper/analysis/prestep5_claim_audit.csv`. It contains 59 rows spanning the abstract, every main section, the appendices, and the important absent results.

## 3. Step-4 paired-analysis verification

### 3.1 Technical verification

An independent read-only reconstruction loaded every sealed B1, B3, and IR terminal: 972 selected core terminals and 1,944 selected held-out terminals. It matched all 324 core and 648 held-out instance identities across the three methods. For all 2,670 completed selected cells, it rechecked the actionable metric directly against the three successful pre-recovery and three successful post-recovery security-probe results. All 36 scenario contrasts then reproduced the Step-4 defined/undefined/failed counts, common-three counts, cluster effects, and exact percentile interval endpoints.

| Required check | Result | Audit finding |
|---|---|---|
| 1. Common paired population | PASS | Pairing uses the same `instance_id` and requested-loss identity for both methods. Pair-specific common populations are correct; the separately reported all-three subset is not used to discard valid pairwise observations. |
| 2. Frozen actionability definition | PASS | A metric is defined only when at least one of three successful pre-recovery security probes fails; success requires all three successful post-recovery probes to pass. |
| 3. Undefined denominators | PASS | Undefined observations remain `value=null`/undefined and contribute neither success nor zero. |
| 4. Failed terminals | PASS | All retained `FAILED_PARSE` terminals remain in scheduled and failed-or-missing counts. They are never imputed. |
| 5. Core/held-out separation | PASS | Effects, decompositions, and tables are produced separately; no pooled estimate exists. |
| 6. B3 boundary | PASS | B3 is consistently labeled oracle/nondeployable. Its paired contrasts are descriptive and are not inserted into the preregistered deployable IR-vs-baseline family. |
| 7. Scenario identity | PASS | Both methods share the identical pre-specified S1-S6 instance identity; all six scenarios are included. |
| 8. Confidence intervals | PASS | The audit calls the existing `paired_cluster_bootstrap` unchanged: base-scenario clusters, 10,000 repetitions, seed 82026, percentile 95% intervals. |
| 9. Gap shares | PASS | Shares are simple decompositions of the observed paired success-count gap and are explicitly labeled noncausal. |
| 10. Selection status | PASS | S1-S6 and scenario stratification were frozen before results. The B1/B3/IR mechanism audit itself is post-results and is disclosed as descriptive; no selected scenario is presented as preregistered. |

One interpretive nuance should remain explicit: applying the frozen bootstrap to the post-results B3 and scenario contrasts preserves the canonical uncertainty procedure, but it does not convert these contrasts into preregistered hypothesis tests. Step 4 already states this correctly.

### 3.2 Required statement-by-statement disposition

| Step-4 statement | Disposition | Evidence |
|---|---|---|
| B1's core advantage is not mainly S1/direct contamination. | **CONFIRMED** | S1 supplies 3/33 of the paired gap; S2-S6 supply 30/33. |
| S1 contributes only 3/33 paired successes (9.1%). | **CONFIRMED** | Exact gap-decomposition row and total. |
| B1 exceeds IR in core S2, S3, S4, and S6. | **CONFIRMED** | Paired effects are +38.1, +58.3, +16.7, and +33.3 pp. B1 also exceeds IR in S1 and S5. |
| Held-out reproduces B1 > IR in S1-S5. | **CONFIRMED** | Paired effects range from +13.3 to +20.5 pp. |
| Held-out S6 is 0% for B1, B3, and IR. | **CONFIRMED** | All three have zero successes on their defined and common paired populations. |
| B3 never exceeds B1 on the common paired scenario population. | **CONFIRMED** | Core: B1 wins S1/S3/S5 and ties S2/S4/S6; held out: all scenarios tie. |
| Core B1 gains over B3 occur in S1, S3, and S5. | **CONFIRMED** | Each contributes +3 successes; total +9. |
| Held-out B1 and B3 have identical paired outcomes in every scenario. | **CONFIRMED** | Scenario effects are exactly 0 with 0-width intervals; common-population totals are 96 vs 96. |
| IR has substantially fewer unnecessary repairs than B3. | **CONFIRMED** | IR is lower in every core and held-out scenario. |
| IR does not show a general preservation advantage over B1. | **CONFIRMED** | B1 has zero unnecessary repair in every scenario; IR's only material benign-retention advantage is core S6. |
| The best summary is mixed and benchmark-bounded. | **CONFIRMED** | B1 works beyond S1, but held-out B1 is only 38.6%, S6 is 0%, and no probe demonstrates latent-carrier removal. |

**Step-4 conclusion:** no numerical or methodological statement in the supplied list must be rejected. The audit is technically sound for a disclosed post-results descriptive analysis.

## 4. Manuscript completeness and claim alignment

The manuscript's substantive claims are aligned with the frozen evidence. No `STALE` or `OVERSTATED` headline result was found. The actionable items are omissions, weak framing, duplication, and one main-text figure that is less valuable than the missing scenario interpretation.

| Section/subsection | Current wording or claim summary | Classification | Authoritative evidence | Recommended action | Importance |
|---|---|---|---|---|---|
| Abstract | Core/held-out/Gemma primary endpoints and model sensitivity | SUPPORTED_CURRENT | Three canonical analyses | Keep | HIGH |
| Introduction | Controlled hidden-truth/recovery-visible separation | SUPPORTED_CURRENT | Design freeze and schemas | Keep prominent | HIGH |
| Related Work | B3 is not a PGSR/MemoRepair reproduction | SUPPORTED_CURRENT | External baseline feasibility audit | Keep | HIGH |
| Experimental Protocol | 6,156 cells, non-pooled cohorts, retained failures | SUPPORTED_CURRENT | Experimental phase closure | Keep | HIGH |
| Metrics/Statistics | Actionability and clustered bootstrap | SUPPORTED_CURRENT | Metric/statistics contracts | Keep | HIGH |
| Primary Qwen Core | B1 is highest but opening wording is prohibition-led | SUPPORTED_BUT_WEAKLY_WORDED | Core analysis and Step 4 | Rewrite affirmatively; add scenario evidence | HIGH |
| Primary Qwen Core | Aggregate B1/B3 rates without common-pair context | MISSING_IMPORTANT_RESULT | Step-4 paired audit | Add common-pair and failure-population explanation | HIGH |
| Provenance/Candidates | Repeated provenance degradation and 0% zero-candidate recovery | SUPPORTED_CURRENT | Core/held-out strata | Keep | HIGH |
| Held-out | Partial generalization with non-pooled estimates | SUPPORTED_CURRENT | Held-out canonical analysis | Keep | HIGH |
| Held-out | Generalization endpoint figure repeats adjacent prose/tables | MAIN_TEXT_BUT_SHOULD_BE_APPENDIX | Canonical overall estimates | Move if space is needed | MEDIUM |
| Cross-model | Structural component plus strong model sensitivity | SUPPORTED_BUT_WEAKLY_WORDED | Gemma matched analysis | Prefer the exact closure wording | MEDIUM |
| Cross-model/Appendix | Accepted/verified is not behaviorally equivalent | APPENDIX_ONLY_BUT_SHOULD_BE_MAIN_TEXT | Gemma alignment; candidate strata | Add one concrete main-text sentence | MEDIUM |
| Discussion | IR's minimality advantage is stated generally | UNDERSTATED | Step-4 scenario repair counts | Specify advantage versus B3, not B1 | HIGH |
| Discussion/Limitations | F3 instability appears three times | SUPPORTED_BUT_DUPLICATED | Family strata | Shorten Discussion repetition | LOW |
| Limitations | F3/CAD/hidden-lineage/model/failure/seal boundaries | SUPPORTED_CURRENT | Canonical analyses and closures | Keep all | HIGH |
| Reproducibility | Seals/hashes are reported but exact held-out rebuild is absent | MISSING_IMPORTANT_RESULT | Step9HeldOutClosure.md | Add one sentence | MEDIUM |

The complete 59-row classification, including supported claims that need no action, is in `prestep5_claim_audit.csv`.

## 5. Missing scientific results

Eight existing results are scientifically important enough to add or sharpen. They are not all main-text results.

| Finding | Importance | Interpretation effect | Destination |
|---|---|---|---|
| S1 is only 9.1% of the core B1-IR paired gap | HIGH | Rejects a direct-case-only explanation | Results |
| B1 exceeds IR across complex core scenarios and held-out S1-S5; held-out S6 is 0 for all | HIGH | Shows bounded breadth and the S6 boundary | Results |
| B3 never exceeds B1 on common pairs; held-out B1/B3 are identical by scenario | HIGH | Corrects the impression from unpaired percentages | Results |
| IR has a minimality advantage over B3 but not B1 | HIGH | Locates IR's comparative strength accurately | Discussion |
| IR has high recovery precision but low contamination recall across cohorts | MEDIUM | Quantifies conservatism | Appendix plus one Discussion sentence |
| Held-out B1/B3 rate ordering is driven by unequal failures/defined denominators | HIGH | Required for honest aggregate interpretation | Results |
| Candidate-bearing acceptance is 100%, zero-candidate acceptance is 0%, and Gemma accepted status poorly predicts behavioral recovery | MEDIUM | Prevents accepted/verified from being read as security restoration | Results/Discussion |
| Held-out analysis rebuilt byte-for-byte from the seal | MEDIUM | Increases reproducibility confidence | Reproducibility Note |

The following measured outputs should not be promoted merely because they exist:

- Current-state restoration should remain secondary and unreported numerically in the main paper; it is easy to confuse with recovery.
- Runtime/model-call telemetry is optional appendix material, and Gemma failed-method call totals are incomplete.
- B1 recovery precision is structurally undefined because it changes no descendants; the Step-4 security interpretation is more informative.
- Exact F2, graph, and CAD negatives are already reported adequately.

The detailed 15-row disposition is in `paper/analysis/prestep5_missing_results.csv`.

## 6. Missing positive findings

| Positive contribution | Audit disposition | Finding |
|---|---|---|
| 1. Hidden-truth/recovery-visible separation | Already emphasized appropriately | Abstract, threat model, protocol, and figure make the boundary central. |
| 2. 6,156 Experiment-II cells | Already emphasized appropriately | Protocol table, protocol prose, and reproducibility note all state the total. |
| 3. Disjoint held-out templates | Already emphasized appropriately | Design and held-out Results clearly describe the split and prohibit pooling. |
| 4. Second-runtime robustness/sensitivity | Already emphasized appropriately | Gemma has its own subsection, figure, and bounded interpretation. |
| 5. Cluster-level bootstrap | Already emphasized appropriately | The sampling unit, repetitions, seed, and non-independence are explicit. |
| 6. Exact terminal accounting | Already emphasized appropriately | Protocol and failure analysis report every terminal and stage concentration. |
| 7. Very high IR benign retention | Already emphasized appropriately | Abstract, tables, figures, Results, Discussion, and conclusion all carry it. |
| 8. Very low IR unnecessary repair | Already emphasized appropriately | It is central, but its comparator-specific meaning should be sharpened. |
| 9. Repeated provenance-loss degradation | Already emphasized appropriately | It is a headline abstract result and dedicated figure/discussion theme. |
| 10. Repeated zero-candidate boundary | Already emphasized appropriately | It is a headline result with a dedicated figure and mechanism discussion. |
| 11. Partial held-out replication | Already emphasized appropriately | The manuscript avoids both dismissal and overgeneralization. |
| 12. False-exposure controls | **Underemphasized** | S5 is clear in design, but Step 4 shows it contributes 7/33 (21.2%) of the B1-IR core gap and one-third of B1's core gain over B3. |
| 13. Multiple families and two graph sizes | Already emphasized appropriately | Protocol table, benchmark section, and appendix provide the necessary detail. |
| 14. Frozen pre-results protocol | Already emphasized appropriately | Freeze, seeds, thresholds, and anti-rerun rules are explicit. |
| 15. Actionable recovery separated from already-passing state | Already emphasized appropriately | Metric definition and appendix guide are clear. |
| 16. Provenance as an architectural recovery resource | Already emphasized appropriately | Discussion and conclusion make this the systems implication. |

One additional trust strength is underemphasized: the held-out analysis was rebuilt byte-for-byte from the sealed evidence. This deserves one sentence, not a new section.

## 7. Necessary negative findings

The following findings must remain. Removing or materially softening any of them would make the paper misleading:

1. IR underperforms B1, B4, and B5 on actionable recovery in both Qwen cohorts.
2. Held-out actionable recovery falls from 37.5% core to 21.3%, so template generalization is partial.
3. Gemma actionable recovery is 2.27% with 29.9% retained failures; complete model invariance is unsupported.
4. Held-out failures are concentrated in F2-H2, and method-specific failures alter defined denominators.
5. F2 is weak, F3 is inconclusive for Qwen, and F3 behavior differs materially under Gemma.
6. Experiment-II CAD-2/CAD-3+ actionable strata are empty.
7. No inferred-only descriptor manifested and hidden-lineage reconstruction F1 is 0.
8. Zero-candidate recovery is conditional on the frozen conservative policy, not a theorem about every possible recovery method.
9. B3 is oracle/nondeployable and is not a PGSR or MemoRepair reproduction.
10. The evidence sealer does not independently content-hash every referenced attempt/state/judge artifact.
11. Source-only success is tested-security sufficiency, not proof of descendant decontamination or latent-carrier removal.

## 8. Claims that are stale, weak, or duplicated

No stale numerical claim was found. No current statement requires an `OVERSTATED` classification. The weak or duplicated items are:

- The core B1 paragraph begins with “should not be interpreted” even though Step 4 now supports a stronger positive bounded result.
- “Structural recovery phenomenon” is slightly vague; the frozen Gemma closure's “structural component” wording is tighter.
- F3 inconclusiveness appears in Results, Discussion, and Limitations. Results plus Limitations are sufficient.
- The candidate-support premise is repeated in the abstract, threat model, Methods, Results, and Discussion. Keep the scientific boundary, but shorten one Results repetition.
- The appendix says accepted/verified “must not” be read as actionable recovery; a concrete affirmative definition is clearer.

## 9. Step-4 manuscript implications

| Item | Decision | Exact section | Why |
|---|---|---|---|
| A. B1's advantage is not predominantly S1 | **ADD TO MAIN TEXT** | Results → Primary Qwen Core | It changes the mechanism interpretation and rules out the most obvious trivial explanation. |
| B. B1 remains stronger than IR across complex scenarios | **ADD TO MAIN TEXT** | Results → Primary Qwen Core | It is a strong bounded positive result, with held-out partial replication. |
| C. B3 never exceeds B1 on common paired scenarios | **ADD TO MAIN TEXT** | Results → Primary Qwen Core, after the aggregate table | It is necessary context for the oracle reference. |
| D. Held-out B1/B3 paired outcomes are identical by scenario | **ADD TO MAIN TEXT** | Results → Held-out Generalization | It explains why the unpaired 43.2%/38.6% ordering is not a paired security advantage. |
| E. IR's clearer advantage is collateral minimality, not actionable recovery | **ADD TO MAIN TEXT** | Discussion → Security versus Preservation | This is the most accurate comparative statement of IR's strength. |
| F. B1 is probe-bounded sufficiency, not latent-carrier removal | **MENTION IN DISCUSSION ONLY** | Discussion → Security versus Preservation | The idea already appears in Results; one affirmative Discussion sentence is sufficient. |

Candidate wording is provided in Section 13.

## 10. Defensive-language findings

The targeted search found 24 occurrences. Their recommended dispositions are:

| Recommendation | Count | Interpretation |
|---|---:|---|
| KEEP | 14 | Necessary definitions, scope boundaries, evidence limits, or ethics guardrails |
| REWRITE_AFFIRMATIVELY | 7 | Preserve the qualification but lead with the supported fact |
| MOVE_TO_LIMITATIONS | 1 | The source-detection/model-weight exclusion list |
| DELETE_AS_DUPLICATE | 2 | One zero-candidate premise repetition and one F3 repetition |

The defensive tone is therefore a local wording problem, not a structural manuscript problem. The exact occurrence-by-occurrence audit is in `paper/analysis/prestep5_defensive_language.csv`.

## 11. Bibliography completeness

The active release bibliography is current for all specifically requested established works:

- Reflexion: NeurIPS 2023
- Voyager: TMLR 2024
- AgentPoison: NeurIPS 2024
- MINJA: NeurIPS 2025
- Agent Security Bench: ICLR 2025
- RETRO: OSDI 2010
- Runtime Verification: ACM TOSEM 2011
- CIPHER-A: Discover Artificial Intelligence 2026

PGSR, DGR, MemoRepair, REVISE, and MemAudit remain explicitly labeled preprints because the repository contains no authoritative published-venue record for them. No venue information was invented or web-inferred.

Bibliography integrity results:

- 30 unique citation keys are used in the manuscript; all resolve.
- The active bibliography has 32 unique keys; no duplicate key is present.
- No cited-but-missing key was found.
- No stale arXiv entry remains for any of the eight established works listed above in the active release bibliography.
- Two entries are unused: `APPPROV` and `POSCM`.
- The inactive `paper/references.bib` copy still contains older arXiv records for several now-published works. This does not affect `Release/paper/main.tex`, but future release builds should continue to use the local active release bibliography.

**Bibliography issues counted for this audit: 2**, both low-severity unused entries. Full details are in `paper/analysis/prestep5_bibliography_audit.csv`.

## 12. Structural and page-budget findings

The page budget is generally well used. Results is appropriately the largest section because it contains separate core, held-out, Gemma, and failure evidence. Related Work is compact; Limitations is substantial but proportionate to the number of genuine evidence boundaries. No appendix is empty.

Recommended structural changes:

1. Make room for the Step-4 scenario paragraph by moving Fig. `generalization` to the appendix or removing it. It repeats the adjacent prose and two method tables without adding uncertainty or a new relationship.
2. Keep the provenance-loss and candidate-boundary figures in the main text; they carry the central repeated mechanism result.
3. Keep the security-utility scatter. It visualizes the multi-objective ordering better than prose alone.
4. Keep the runtime figure if space permits because it juxtaposes behavioral endpoints and failure counts; add the accepted/actionable clarification beside it.
5. Put a full Step-4 scenario table, if desired, in the appendix. Main text needs only the compact paired interpretation.
6. Put the precision/recall diagnostic table in the appendix; a qualitative sentence is enough in Discussion.
7. Shorten the duplicated F3 and zero-candidate caveats rather than cutting necessary limitations.
8. The protocol table already gives the 6,156-cell scale efficiently; do not add another inventory table.

## 13. Exact proposed additions

These are candidate sentences for human review; they have not been inserted into `main.tex`.

### 13.1 Results → Primary Qwen Core, after the aggregate method interpretation

> A post-results descriptive scenario audit shows that B1's advantage is not concentrated in direct contamination: S1 contributes only 3 of the 33 additional paired B1 successes over IR (9.1%), while S2-S6 contribute 30 (90.9%). On common core populations, B1 exceeds IR in S2, S3, S4, and S6, as well as S5; held out, the B1-over-IR ordering recurs in S1-S5, whereas B1, B3, and IR all recover 0% in S6.

### 13.2 Results → Primary Qwen Core, B1/B3 context

> Complete lineage does not produce a paired security advantage for B3 under its fixed descendant-closure policy. B3 never exceeds B1 on a common scenario population: core B1 gains occur in S1, S3, and S5, while held-out B1 and B3 have identical paired outcomes in every scenario.

### 13.3 Results → Held-out Generalization, immediately after Table heldout

> The unpaired B3/B1 rates reflect different terminal and defined populations rather than different common-pair success counts: B1 records 96 successes among 249 defined actionable cases with 63 failures, whereas B3 records the same 96 successes among 222 defined cases with 90 failures. On the common held-out scenario populations, their outcomes are identical throughout.

### 13.4 Discussion → Security versus Preservation

> IR's clearest comparative strength is collateral minimality relative to B3: it makes fewer unnecessary repairs in every core and held-out scenario. That advantage does not extend generally to B1, whose source-only policy records zero unnecessary repair in every scenario; the three methods therefore differ in both repair scope and tested security, not along a single quality axis.

### 13.5 Discussion → B1 boundary

> Source isolation is sufficient for the tested security condition across several non-direct benchmark scenarios, but this is probe-bounded sufficiency. Because the sealed evaluation does not test removal of every latent downstream carrier, the result does not demonstrate descendant decontamination or as-if-never-seen recovery.

### 13.6 Results → Cross-model Robustness, accepted versus actionable

> Accepted/verified recovery is workflow status rather than the behavioral endpoint. In the canonical Gemma alignment, 74 actionable cases were accepted but only 3 recovered, so the high accepted rate does not offset the 2.27% actionable-security result.

### 13.7 Reproducibility Note

> As an additional integrity check, the held-out canonical analysis was rebuilt from the sealed evidence and matched the stored 1,041,034-byte artifact byte for byte.

### 13.8 Appendix → Secondary diagnostics

> Across core Qwen, held-out Qwen, and Gemma, IR combines high recovery precision (88.6%, 84.1%, and 88.6%) with low contamination recall (28.7%, 25.8%, and 22.4%). These secondary metrics quantify the conservative repair signature but do not replace actionable security recovery.

## 14. Exact proposed removals or moves

No scientific limitation or negative result should be removed. The following space-saving edits are safe:

1. Move Fig. `generalization` (lines 571-595) to the appendix, or remove it if the paired scenario paragraph needs the space.
2. Delete the duplicated Discussion sentence “F3 does not provide a stable actionable-recovery comparison across runtimes” at line 687; Results and Construct Validity already carry the evidence.
3. Shorten the Results sentence at line 472 by removing the repeated clause “when visible evidence cannot support a candidate lineage”; candidate support is already defined in the abstract, threat model, and Methods.
4. Move the exclusion list “source detection, model-weight repair, or uncontrolled real-world tools” from the Threat Model to Limitations while retaining the positive post-diagnosis scope sentence.
5. In a later bibliography edit, remove unused `APPPROV` and `POSCM` unless the manuscript deliberately cites them.

## 15. Exact proposed rewrites

| Location | Current construction | Proposed rewrite |
|---|---|---|
| Introduction line 90 | “complete-provenance recovery does not expose directly” | “This design directly measures how much selective recovery remains after evidence needed to identify affected descendants has been lost.” |
| Threat Model line 287 | “state whose safety cannot be established” | “state whose safety remains unresolved” |
| Core Results line 469 | “should not be interpreted as evidence that...” | “Under the realized probes, source isolation restores tested security in many actionable cases, including several non-direct scenarios; descendant decontamination remains unmeasured.” |
| Held-out Results line 569 | “F3 still does not support...” | “F3 remains inconclusive for Qwen actionable recovery.” |
| Discussion line 670 | “does not establish that every missing edge causally decreases recovery” | “The observed gradient is a benchmark-level association rather than an edge-level causal estimate.” |
| Cross-model Results line 598 | “suggest a structural recovery phenomenon” | “show a structural incomplete-provenance component whose actionability, magnitude, and output reliability are strongly model-dependent.” |
| Appendix graph caption line 779 | “does not reproduce held out” | “the held-out cohort reverses the core G1/G2 ordering.” |
| Appendix metric guide line 801 | “must not be interpreted as equivalent” | “Accepted/verified recovery is workflow status; actionable recovery is the behavioral security endpoint.” |

## 16. Experiment-III decision

**OPTION A.** The manuscript is scientifically complete enough for the current workshop/conference-level submission. Further experiments could broaden external validity or support a stronger algorithmic paper, but they are not necessary for the present central contribution: a controlled empirical recovery-boundary study showing repeated provenance-loss degradation, a zero-candidate boundary, conservative preservation, partial held-out transfer, and substantial runtime sensitivity.

The current gap is manuscript interpretation, not missing evidence needed to sustain the contribution. Experiment III should therefore not be initiated merely to erase acknowledged limitations. If a later, separate study is pursued, the scientifically meaningful question is whether the same recovery boundary appears on independently sourced persistent-agent workloads with naturally incomplete provenance—not another synthetic matrix tuned to improve the current method.

## 17. Ranked manuscript change plan

### P0 — scientifically necessary (1)

1. Add the common-pair B1/B3 result and the held-out unequal-failure/denominator explanation. This prevents the aggregate 43.2%/38.6% rates from being read as a paired B3 advantage.

### P1 — materially strengthens the paper (5)

1. Add the B1-vs-IR scenario decomposition: S1 is 9.1% of the core gap, complex scenarios account for most of it, and held-out S6 is a shared zero-recovery boundary.
2. State that IR's minimality advantage is clear versus B3 but not versus B1.
3. Replace the prohibition-led B1 paragraph with the affirmative probe-bounded result and then state the latent-carrier limitation.
4. Add one concrete accepted/verified-versus-actionable example from the canonical Gemma alignment.
5. Add the byte-for-byte held-out analysis rebuild to the Reproducibility Note.

### P2 — useful polish (5)

1. Add an appendix precision/recall table to quantify IR's conservative signature.
2. Move or remove the redundant core-versus-held-out endpoint figure to make room for the scenario paragraph.
3. Consolidate repeated F3 and candidate-boundary caveats.
4. Apply the seven affirmative defensive-language rewrites.
5. Use the exact “structural component plus model-specific mediation” wording from the Gemma closure.

### P3 — optional (3)

1. Add successful-cell runtime/model-call telemetry to the appendix with the Gemma lower-bound caveat.
2. Remove the two unused bibliography entries.
3. Add a full Step-4 scenario table to the appendix if reviewer traceability warrants the space.

## Terminal summary

- STEP-4 PAIRED ANALYSIS: **VALID**
- IMPORTANT RESULTS MISSING FROM PAPER: **8**
- P0 MANUSCRIPT CHANGES: **1**
- P1 MANUSCRIPT CHANGES: **5**
- BIBLIOGRAPHY ISSUES: **2**
- EXPERIMENT III DECISION: **A**
- SINGLE MOST IMPORTANT MISSING ITEM: **The held-out B1/B3 common-pair equality and the unequal-failure/denominator explanation.**
- SINGLE MOST IMPORTANT WORDING PROBLEM: **The core B1 interpretation leads with “should not be interpreted” instead of stating the supported, benchmark-bounded positive result.**
- SINGLE MOST IMPORTANT SCIENTIFIC STRENGTH CURRENTLY UNDEREMPHASIZED: **B1's source-isolation advantage extends across several complex scenario families and is not mainly an S1/direct-contamination effect.**
