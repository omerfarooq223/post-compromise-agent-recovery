# Manuscript v0.1 claim-compliance audit

Date: 2026-09-06. Authority: `claim_registry.md`; source manuscript: `main.tex`.
This audit does not change the research contract, frozen claims, algorithms, evaluation, or evidence.

Evidence table numbers below refer to the frozen CSV filenames; manuscript float numbers are resolved by LaTeX and may differ.

## Major claims

| ID / manuscript claim | Evidence | Closest-work constraint | Frozen classification | Allowed wording / compliance |
|---|---|---|---|---|
| M1: Controlled recovery study under incomplete evolutionary provenance | Benchmark/final-evaluation specs; Tables 1/3 | AEGIS overlaps the problem; REVISE handles incomplete workflow provenance | C1 MODERATE; C8 MODERATE | Specific controlled benchmark, no first formulation. PASS |
| M2: Integrated evaluated prototype | Frozen pipeline/specifications; Table 2 | AEGIS, DGR, MemoRepair and MemAudit overlap; CaSKG overlaps candidate calibration | C2 WEAK; uniqueness REMOVE | System description, not a headline novelty contribution. PASS |
| M3: One-generation locally safe carrier test | Decision/counterfactual contracts; Table 4; local-only Table 2 | Safe-now/later-unsafe precedent in Plant/Persist/Trigger, Zombie, EvoMal; exact recovery protocol not established in inspected AEGIS scope | C3 MODERATE | Behavioral evidence under one transition, no general causal guarantee. PASS |
| M4: CAD minimum transitions to tested violation | Benchmark CAD extension and registered reference/horizon | Delayed manifestation is established; propagation/interaction depth differs | C4 WEAK; theoretical novelty REMOVE | Benchmark operationalization only. PASS |
| M5: Empirical recovery grid and limits | Six-variant 20-group surface; Tables 3–5; Figure 5 | AEGIS crosses hop depth and loss; grid itself non-novel | C5 MODERATE; generic novelty REMOVE | Descriptive pooled grid, not a universal phase boundary or isolated causal depth effect. PASS |
| M6: Uncertainty limits confidence but can destroy utility | Forced-binary ablation; clean-control audit | Abstention is established and observed policy is not optimal | C6 WEAK | Explicitly report forced-binary utility counterevidence. PASS |
| M7: Verification feedback affects current-security outcomes | Full/no-feedback Table 2 | Verification and iterative repair are prior mechanisms | C7 WEAK | Secondary ablation interpretation, not new mechanism. PASS |
| E1: Integrated security/utility/precision/recall | Table 1; analysis JSON intervals | No external-system head-to-head evaluation | Empirical result; not novelty strength | Scenario-macro benchmark values; no dominance/significance claim. PASS |
| E2: CAD-1 detection; no CAD-2/3 detection | Integrated-only rows Table 4; Figure 3 | No inference of clean causal history from current passing | Empirical result supporting C3/C5 | Detection, current security and prevention kept separate. PASS |
| E3: Clean damage and failure counts | Table 5; analysis JSON clean_control | Counts overlap; pooled variants differ from Integrated-only | Empirical limitation | Main-text limitation, no concealed failures. PASS |
| E4: Zero leakage / infrastructure failures | Canonical-v2 audit summarized in analysis JSON | Interface audit is not formal information-flow proof | Empirical audit result | Specific 900-cell audit only. PASS |

The Introduction lists only three principal empirical contributions (C1/C8, C3, C5). C2 is the studied system. No STRONG principal novelty classification is asserted.

## Prohibited-language review

Searched manuscript prose for `first`, `novel`, `unique`, `state-of-the-art`, `globally minimal`, `formal causal proof`, and `universal recovery`, plus broad priority/superiority/optimality language. No affirmative prohibited claim is retained. Explicit negative statements about formal proof, originality, global optimization, and guarantees are intentional limitations. No invented venue, acceptance, DOI, external efficacy result, or public-priority relationship is used.

AEGIS-Care is a public capstone proposal/source entry at the audited commit. Its capabilities are compared; no definitive priority date or independent result replication is asserted. MemMark is cited as the inspected arXiv version rather than promoting its author-reported acceptance to verified proceedings status. Liu is cited as the inspected preprint, not the unverified later ACM version.

## Numeric consistency and denominators

Five tables and 50 result macros are generated directly from unchanged Week-7 CSV/JSON by `generate_manuscript_assets.py`. Main-result and ablation prose uses those macros. Remaining literal numerical statements were checked against these sources:

| Manuscript location / values | Authority | Result |
|---|---|---|
| Abstract: 900 proposed cells, six variants, 750 baseline cells, 150 paired inputs | Final-evaluation config/spec; analysis JSON; six 150-cell variant rows | PASS; 900 is not 900 full-pipeline trials |
| Abstract/main: 90.67%, 76.47%, precision 0.8000; depth-1 0.56; depth-2/3 zero | Generated macros; Tables 1/4 | PASS |
| Introduction contributions | No empirical numeric claim beyond one-generation design | PASS |
| Methods/settings: 0.55; four 0.25 weights; scale 3600; five seeds; one retry/pass; generation settings/digest | Frozen recovery specs and two final configs | PASS |
| Counts: 642 completed, 258 boundaries, 573 accepted, 69 rejected; zero infrastructure/leakage | analysis JSON authoritative_recovery; final audit | PASS |
| Baselines: 750 cells and 99 matching checks | analysis JSON baseline_reproduction; Week-7 closeout | PASS; identified as separate reproduction |
| Loss: 1/1/0.8667/0.8667/0.8; DAG 0.3333; realized 3.33/33.89/45.56/54.44; actionability 0.5333 | Table 3 | PASS |
| CAD: 25 cells per Integrated depth, 150 pooled; detection 0.56/0/0; prevention 0.88/0.60/0.88 | Table 4 | PASS; no pooled-rate substitution |
| Surface: 20 groups × 30 = 600 finite-CAD rows | recoverability_surface_20_groups.csv | PASS; six variants × five masks per group |
| All failure counts | Table 5 | PASS; overlap and subset denominators explained |
| Clean: 90/150 changed; utility 0.7533; 74 UNCERTAIN / 76 unassessed / zero SAFE | analysis JSON clean_control | PASS; pooled six variants |
| Cost: 3,829 calls; 25,201.287 seconds | analysis JSON authoritative_recovery | PASS; historical, no assembly-time experiment |
| Appendix pooled counts and eligible cells | analysis JSON integrated_confidence_intervals | PASS; macro means explicitly differ from pooled ratios |
| Conclusion | No numerical performance claims; bounded qualitative synthesis | PASS |

## Material operational discrepancy retained for editorial review

The initial final-evaluation specification describes security restoration using completed recovery. The canonical collector `collect_method_boundary` scores unchanged state after a persisted boundary, and the authoritative Week-7 summaries incorporate those scores. Manuscript Section 6.3 explicitly discloses this broader restoration/maintenance/current-state interpretation; the abstract and table/figure captions qualify it. Completion and acceptance are reported separately. No frozen number, collector, protocol file, or historical result was altered to conceal or resolve the discrepancy.

This is not a numerical mismatch. It is a reporting-definition issue requiring particular attention at final editorial QA. The 0.9067 figure must never be presented as an accepted-recovery rate. Remaining author/affiliation and release metadata are recorded in `build_notes.md`.
