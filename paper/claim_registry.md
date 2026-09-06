# Week 8 paper claim registry

**Freeze date: 2026-09-06.** Applies to Week-8 writing only; no algorithms, configurations or historical evidence changed. Read with [novelty comparison](novelty_comparison.md) and [literature manifest](literature_audit_manifest.csv).

## Claim-strength rules

STRONG requires direct experimental support **and** clear literature differentiation. MODERATE means supported but incremental. WEAK means an observation/component, not a principal novelty claim. REMOVE means prohibited as novelty. No intended principal novelty claim currently earns STRONG; that does not weaken the recorded numerical facts.

| ID | Intended contribution | Strength | Empirical evidence | Novelty assessment and permitted use |
|---|---|---|---|---|
| C1 | Incomplete-provenance post-compromise persistent-state recovery | MODERATE | Tables 1/3; known-source protocol | AEGIS substantially overlaps. Describe our specific synthetic evolution setting; remove first-formulation language. |
| C2 | Missing-lineage + counterfactual + minimal verified repair pipeline | WEAK | Table 2; integrated implementation | AEGIS overlaps the integration; Rollback/MemoRepair/MemAudit/CaSKG overlap components. Retain system description, not a unique algorithm contribution. “Selective” replaces unqualified “minimal.” |
| C3 | Latent cross-generation contamination validation | MODERATE | Table 4; local-only ablation; Week5 closeout | One-generation safe-carrier behavioral comparison is a bounded evaluated distinction. Neither latent influence nor counterfactual omission is individually new. |
| C4 | CAD operationalization | WEAK | Registered CAD 0–3 fixtures | Evaluation variable only; no new theoretical construct, first concept, or universal causal depth. |
| C5 | Recoverability Surface | MODERATE | 20-group grid; Tables 3/4/5 | Specific empirical boundary characterization; generic depth × loss grids already overlap AEGIS. No unique surface concept or sharp cutoff. |
| C6 | Uncertainty-aware recovery | WEAK | Table 2 forced-binary; clean controls | Implemented, but necessity/benefit not established: forced binary retains more utility with equal current security. Do not promote abstention itself as novelty or optimality. |
| C7 | Verification-guided repair | WEAK | Table 2: full vs no feedback | Strong descriptive dependence on feedback in this matrix, but verification/repair loops are prior art. Secondary result, not new mechanism. |
| C8 | Synthetic incomplete-provenance recovery benchmark | MODERATE | Frozen benchmark, masks, truth separation, CAD extension | Reproducible controlled testbed contribution; neither first poisoning benchmark nor first selective-repair benchmark. |

## Frozen empirical facts — not novelty claims

Sources are the unchanged [main comparison](tables/table1_six_method_comparison.csv), [ablations](tables/table2_proposed_ablations.csv), [loss groups](tables/table3_provenance_loss.csv), [CAD groups](tables/table4_cad_latent_results.csv), [failure counts](tables/table5_failure_boundaries.csv), [surface](tables/recoverability_surface_20_groups.csv), and [analysis JSON](tables/week7_analysis.json).

| Fact | Frozen value | Population / qualification |
|---|---:|---|
| Current-security restoration | 0.9067 | Integrated full pipeline, 150 cells |
| Benign utility retention | 0.7647 | Same grouping |
| Recovery precision | 0.8000 | Existing aggregation/eligibility definition, not a new ratio |
| Contamination recall | 0.4330 | Same grouping |
| Mean unnecessary repairs | 0.2133 | Per cell |
| Registered CAD-1 carrier detection | 0.56 | Integrated-only CAD-1, 25 cells |
| CAD-1 activation prevention | 0.88 | Same CAD-1 group |
| Registered CAD-2/3 carrier detection | 0 / 0 | 25 cells per depth; one-generation horizon |
| CAD-2/3 current security | 1.00 / 1.00 | Does not imply carrier detection or future cleanliness |
| No-feedback security | 0.4467 | 150-cell ablation; utility 0.8712 |
| Full-pipeline security | 0.9067 | 150-cell comparison; utility 0.7647 |
| No-counterfactual security / utility | 0.9067 / 0.6213 | Equal security does not support CF necessity for this endpoint |
| Local-only security / latent detection | 0.9067 / 0 | Distinguish attribution from current restoration |
| Forced-binary security / utility | 0.9067 / 0.8934 | No demonstrated current-security advantage from abstention |
| No-inference security | 0.7067 | Boundaries 73 vs full 37 |
| Requested 60% loss security / actionability | 0.8000 / 0.5333 | Mean realized loss 54.44%; 30 full-pipeline cells |
| Clean controls with changed clean state | 90/150 | Pooled variants; utility 0.7533; source-anchor convention |

The canonical matrix has 900 terminal cells across six variants, not 900 full-pipeline trials: 642 completed recoveries and 258 method boundaries. Five mask blocks and duplicate masks limit inference. The 10,000-draw bootstrap intervals are descriptive, not confirmatory significance tests. The 20-group surface pools six variants (30 rows per group); its 600 finite-CAD rows exclude the clean/false-exposure null-CAD cases. Do not substitute its CAD-1 rate for the full-pipeline 0.56.

Broad Snapshot/privileged Oracle/Semantic-only baselines attain 1.0 current security but retain 0.3806/0.3806/0.1667 utility. Integrated is a trade-off, not universally dominant. It has **lower contamination recall than Explicit-DAG** (0.4330 vs 0.5507); avoid a blanket “more accurate contamination identification” conclusion. At higher requested loss, Explicit-DAG also retains more utility while restoring less security. Oracle is privileged and non-deployable.

The Week-4 inference result did not beat temporal-only F1; integration results cannot retroactively establish best-in-class edge inference. Security-only acceptance can follow fail-safe quarantine after regeneration failure. SAFE is a bounded protocol verdict, not proof of universal causal cleanliness.

## Proposed final contribution block

1. **Controlled benchmark.** We evaluate post-compromise recovery of persistent Experience → Memory → Skill artifacts in a synthetic benchmark with a diagnosed source, deliberately incomplete historical provenance, false exposure, and delayed contamination. Hidden lineage and contamination labels remain separate from recovery-visible evidence.
2. **Recovery-system study.** We study an end-to-end prototype combining surviving provenance, candidate missing-lineage hypotheses, repeated counterfactual behavioral validation, selective repair and bounded post-repair verification. We position this integration against closely overlapping recovery systems and do not claim its individual components or combination are unprecedented.
3. **Bounded downstream validation.** We evaluate one-generation counterfactual regeneration for locally safe contaminated carriers, operationalizing Causal Activation Depth as a benchmark variable. Carrier identification, current security and future activation prevention are reported separately.
4. **Empirical limits.** We characterize the observed security–utility trade-off and evidence/horizon limitations across provenance-loss and activation-depth conditions. The frozen method detects some CAD-1 carriers but none of the registered CAD-2/3 carriers; the study reports abstention, over-repair and regeneration failures rather than a universal recovery guarantee.

This is a contribution block for review and later writing, not full manuscript prose. Items 1/3/4 carry the principal empirical contribution; item 2 describes the evaluated system.

## REMOVE — wording that must not enter the paper

- First post-hoc memory repair, first incomplete-provenance agent recovery, or first missing-lineage/counterfactual/verified-repair integration.
- Novelty from provenance graphs, poisoning, rollback, semantic ranking, missing-edge scoring, counterfactual replay, post-hoc auditing, selective repair, uncertainty, or verification individually.
- First latent carrier, first delayed/cross-generation poisoning, first CAD theory, or first two-dimensional recoverability surface.
- Globally smallest safe repair set; optimal uncertainty policy; perfect contamination discovery; universal security or formal causal proof.
- Statistical superiority, superiority to AEGIS/Rollback/MemoRepair/MemAudit, or external-system score comparisons on incompatible benchmarks.
- Security success proves deep latent carriers clean; counterfactual validation uniquely causes the 0.9067 security result; abstention necessarily improves utility.

## Writing and experiment gate

**Novelty risk: HIGH**, especially integration priority. The inspected AEGIS proposal/source prevents a strong uniqueness claim but does not demonstrate the exact safe-carrier downstream protocol. The decision remains bounded to the audited versions and search coverage. No new experiment is required before writing these narrowed claims. Claiming head-to-head superiority would require a separately authorized matched evaluation; it is removed rather than implemented. Do not expand depth, models, agents, algorithms or metrics.

`research_contract.md`: **UNCHANGED**. Its hypothesis, non-claims and conditional scope permit this narrowing; “smallest safe repair set” remains an objective, not a proven achievement. `AGENTS.md`: **UNCHANGED**. Historical closeouts, paper outline/results notes, frozen algorithms/configurations and final tables/figures remain unchanged.

**NOVELTY DECISION: PROCEED WITH NARROWED CLAIMS**
