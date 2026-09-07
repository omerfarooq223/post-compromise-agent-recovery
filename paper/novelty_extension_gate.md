# Week 8 Step 3 — Novelty-insurance extension gate

Audit date: **2026-09-07**, Asia/Karachi. Decision: **EXTENSION GATE: SUBMIT CURRENT PAPER**.

This is a research gate, not an implementation authorization or a submission record. Exactly A, B and C were assessed; A+B with C as support was also assessed as the permitted combined package. None passes every hard criterion. A is the strongest research direction, but its expected headline benefit is insufficiently differentiated to justify delaying the completed manuscript. This judgment does not assert that adaptive depth cannot work. Existing novelty risk remains **HIGH**, with **PROCEED WITH NARROWED CLAIMS** and all frozen claim strengths unchanged.

## 1. Authority and measured starting point

Reviewed: [research contract](../research_contract.md), [AGENTS](../AGENTS.md), [novelty audit](../research/literature/novelty_audit.md), [closest work](../research/literature/closest_work.csv), [claim registry](claim_registry.md), [comparison](novelty_comparison.md), [literature manifest](literature_audit_manifest.csv), [literature notes](literature_audit_notes.md), [manuscript](main.tex), [manuscript audit](manuscript_claim_audit.md), [results notes](results_notes.md), [Week-7 closeout](../reports/milestones/week7_closeout.md), final CAD/surface tables and analysis JSON, and the Week-8 portion of the supplied `docs/project/FYP Execution Plan.pdf`. The plan prioritizes a defensible research package; this task explicitly excludes its later demo/product work.

The [Integrated CAD rows](tables/table4_cad_latent_results.csv) contain 25 cells at each positive depth. Detection is 0.56/0/0 at CAD 1/2/3; prevention is 0.88/0.60/0.88; current security is 0.92/1.00/1.00. These are separate endpoints. The [surface](tables/recoverability_surface_20_groups.csv) pools six variants and is not an Integrated-only result. [Frozen analysis](tables/week7_analysis.json) reports Integrated security 0.9067, utility 0.7647, precision 0.8000 and recall 0.4330.

Code inspection confirms a single selected visible Skill hypothesis, five configured repetitions, and local or exactly one downstream counterfactual generation. The distinction between candidate availability and replay horizon matters: deeper replay does not recover unavailable generation events or remedy failure to nominate the carrier. Sources: [pipeline](../recovery/pipeline.py), [counterfactual replay](../recovery/counterfactual.py), [configuration](../configs/integrated_recovery_v01.json).

The manuscript and registry already qualify SAFE as a bounded protocol result. B therefore cannot claim to repair an unqualified global-safety claim in the current paper. CAD 2/3 zero detection is a measured limitation of v0.1, not a proof that every permitted recovery algorithm must fail.

## 2. Search scope, sources and overlap ledger

Primary full texts, method sections, relevant appendices and public source were checked through the audit date. Existing version-pinned comparisons were rechecked rather than treating abstracts as capability evidence. Access date for all entries below: 2026-09-07. Version-specific findings do not establish absence in other versions, unpublished code or unindexed work. No external result was reproduced, and no superiority comparison uses external performance numbers.

**Classification:** exact = substantially the proposed mechanism/assertion; partial = a material component shared, but a setting or operational difference remains; adjacent = useful precedent in another problem; apparently uncovered combination = the precise conjunction was not demonstrated in inspected sources, not proof of priority. “Exact” at the level of a mathematical principle is distinguished from exact recovery-system overlap.

| Work and inspected location | A: adaptive generation depth | B: bounded semantics | C: horizon non-identifiability |
|---|---|---|---|
| [AEGIS-Care, pinned source/proposal](https://github.com/sohumsawantt/aegis-care/tree/2403ee7889103e148caf2adc56934bd6bde72d37), proposal §§6–7; coordinator, runtime and certificate | **Partial:** recursive confirmed-descendant frontier, local replay and round budget; no inspected escalation through a locally cleared carrier | **Partial, strong:** signed recovery certificate, closure and residual-risk reporting | **Adjacent:** termination/safety properties; no inspected indistinguishable-history proposition |
| [EvoUndo v1](https://arxiv.org/html/2608.28363v1), §§2–4, 7–8, Appendix H.2 | **Partial:** budgeted repair synthesis and counterfactual verification; alternative starting states are not downstream generations | **Partial:** typed restoration witnesses and explicitly empirical assurance | **Adjacent:** recovery-language/grounding limits, not the proposed horizon statement |
| [Dependency-Guided Rollback Repair v1](https://arxiv.org/html/2608.10502v1), §§3.2–3.4, replay details | **Partial:** downstream dependency propagation, selective replay; §3.2 excludes missing-edge inference | **Adjacent:** independent-support and repair validity conditions | **Adjacent:** incomplete tracing can miss contamination; no inspected H-bounded equivalence result |
| [REVISE v1](https://arxiv.org/html/2609.00643v1), §§3.1–3.3 | **Partial:** provenance-dependent recovery scope and revalidation; online revisions, not latent-carrier depth escalation | **Partial:** attempt certificates and conservative handling of unknown provenance | **Adjacent:** validity invariant under its recorded-read interface |
| [MemoRepair v1](https://arxiv.org/html/2605.07242v1), Algorithm 1, Theorem 1, Table 4 and limitations | **Partial:** cascade repair and cost-sensitive predecessor closure; not adaptive counterfactual depth | **Partial:** validated successor publication; explicitly no correctness guarantee in all future contexts | **Adjacent:** missing-edge leakage and validation-coverage limits |
| [MemAudit v1](https://arxiv.org/html/2605.23723v1), §§3–4 and Appendix D | **Partial:** intervention/removal and replay of a harmful event; not generation-depth allocation | **Adjacent:** event-specific evidence and reconstructed retrieval context | **Adjacent:** observability restriction, not a universal horizon lower bound |
| [Causal Agent Replay v1](https://arxiv.org/html/2606.08275v1), §§2–4 | **Partial:** downstream trajectory re-execution and bounded sampling; steps in a run differ from persistent evolution generations | **Partial:** effect estimates with uncertainty, not global causal cleanliness | **Adjacent:** stochastic attribution and replay fidelity |
| [HANSARD v1](https://arxiv.org/html/2608.22512v1), §§IV-E–IV-F, VI | **Partial:** bounded witness-set search and resampled replay, not adaptive generation horizon | **Partial, strong:** a null bounded search is not exoneration; coverage/error accompany findings | **Adjacent:** forensic evidentiary restrictions; a reference architecture, not validation of our CAD theorem |
| [CaSKG v1](https://arxiv.org/html/2608.25500v1), §§3.3–3.5, Eq. 6 | **Adjacent:** validation frontier and graph propagation for skill retrieval | **Partial:** confirmed/rejected/uncertain/unvalidated relations | **Adjacent:** textual probe calibration does not establish causal identification |
| [Plant, Persist, Trigger v1](https://arxiv.org/html/2605.28201v1), §3.1 Eqs. 4–5, persistence experiments | **Adjacent:** safe-now/later-unsafe persistent state and delayed triggering; no recovery-depth allocator | **Adjacent:** current passing does not imply future passing | **Partial motivation only:** delayed manifestation is not observational equivalence under all permitted interventions |
| [Partially Observed Structural Causal Models v2](https://arxiv.org/html/2605.03268v2), Definition 5.1, §5 and Appendix D | **Adjacent:** intervention/readout capabilities | **Adjacent:** explicit assumption and coverage boundaries | **Exact general principle / partial domain overlap:** equivalence is indexed by permitted interventions and a fixed observation model |
| [CHILL-Harness v1](https://arxiv.org/html/2607.25825v1), CDE/ARCO methods and route definitions | **Partial:** Skip/Light/Full allocate counterfactual deliberation; workflow improvement, not post-compromise evolution-depth validation | **Adjacent:** admissibility and evidence-supported decisions | **Adjacent:** intervention-estimation analysis, not CAD indistinguishability |
| [CIPHER-A](https://link.springer.com/article/10.1007/s44163-026-02058-6), §§4.2–4.5 | **Partial:** counterfactual plan validation and sequential attacker-state revalidation; external incident-response setting | **Adjacent:** risk-based execute/modify/escalate decisions | **Adjacent:** no inspected hidden-history horizon theorem |
| [Biere et al., Bounded Model Checking (2003)](https://www.cs.cmu.edu/~emc/papers/Papers%20In%20Refereed%20Journals/Bounded%20Model%20Checking.pdf), §§1, 3, 5 | **Exact generic search pattern / adjacent setting:** increment depth until a witness or limit | **Exact bounded-verification principle / adjacent implementation:** completeness requires additional conditions | **Adjacent:** finite-prefix limits, not a causal-recovery theorem |
| [Bauer, Leucker & Schallhart, Runtime Verification for LTL and TLTL](https://cs.uwaterloo.ca/~bbonakda/teaching/CS745/papers/RV.pdf), §§1.1–1.2 and three-valued semantics | **Adjacent:** incremental finite-trace monitoring | **Partial:** true/false/inconclusive semantics; formal continuation quantification is stronger than our sampled evidence | **Adjacent:** incomplete observations and future continuations |
| [Pearl, An Introduction to Causal Inference](https://pmc.ncbi.nlm.nih.gov/articles/PMC2836213/), §3.2.1 Definition 2 | **Adjacent** | **Adjacent** | **Exact foundational principle:** identifiability requires agreement of the target across models compatible with the available distribution and assumptions |

The apparently uncovered combination for **A** is evidence-conditioned depth allocation for recovery of persistent evolved artifacts with missing historical provenance, evaluated against fixed-depth policies. For **B**, it is generation-indexed reporting attached to precisely that recovery protocol. For **C**, it would be a valid benchmark instantiation of the standard indistinguishability principle. None of these conjunctions alone establishes material novelty.

### Newly added leads and bibliographic precision

EvoUndo (arXiv 2608.28363v1, submitted August 28) was not in the prior closest-work matrix. Its §3.5 changes witness/recovery/contract synthesis within a budget while holding the forward mutation fixed. Its §8 explicitly distinguishes empirical restoration evidence from formal completeness and leaves adaptive diagnostic granularity as future work. This is relevant concurrency, without establishing our exact A.

POSCM was checked at **v2, July 15**, rather than relying on v1. Its fixed observation model matters directly to C. CHILL-Harness (2607.25825v1) and CIPHER-A (published August 29, DOI 10.1007/s44163-026-02058-6) add adaptive-computation and sequential-revalidation precedents. CIPHER-A adjusts topology context from two hops to one for large neighborhoods; these are network hosts, not Skill evolution transitions. Its cross-paper baseline scores are author-derived, so they are not treated as independently reproduced comparative evidence.

The runtime-verification PDF is an author manuscript with placeholder journal fields. The [university publication record](https://research.uni-luebeck.de/de/publications/runtime-verification-for-ltl-and-tltl/) identifies the final 2011 TOSEM article, DOI 10.1145/2000799.2000800. The [author bibliography](https://www.cs.cmu.edu/~emc/papers.htm) identifies the 2003 BMC chapter. These are precedents, not newly published competing recovery methods.

### Search ledger

Queries included the following literal searches, with equivalent-concept expansion rather than exclusive reliance on names. Search results were screened for the three candidates; unrelated hits were discarded.

```text
"EvoUndo"
"Partially Observed Structural Causal Models"
"adaptive counterfactual" "horizon"
"adaptive replay" "depth" agent recovery
agent recovery "adaptive" "counterfactual" depth horizon
"multi-generation" "counterfactual" validation recovery
"horizon-aware" recovery OR "horizon-bounded" recovery
"recovery certificate" agent OR "causal safety certificate"
"bounded counterfactual" validation OR "bounded recovery guarantee" OR "horizon-bounded recovery"
"non-identifiability" "bounded" intervention "provenance"
bounded model checking Biere Cimatti Clarke Zhu 1999 bounded k no counterexample completeness pdf
Bauer Leucker Schallhart runtime verification LTL three valued inconclusive finite trace 2011 pdf
agent "multi-step recovery verification" OR "multi-generation counterfactual validation"
"latent contamination depth" OR "propagation-depth recovery" OR "multi-hop contamination recovery"
"partial provenance" "causal identifiability" OR "incomplete provenance recovery depth"
"causal horizon" "recovery" OR "counterfactual horizon" OR "post-compromise horizon" OR "multi-generation malicious influence"
LLM agent poisoned memory recovery adaptive rollout depth budget stopping validation
persistent agent state recovery missing lineage multi step counterfactual verification
causal inference finite horizon interventions observational equivalence nonidentifiability
agent recovery bounded assurance temporal safety guarantees recovery witnesses certificate
```

The newly located CHILL-Harness and CIPHER-A primary texts were followed from the adaptive-query results. Classical searches were followed to full texts. Mandatory named works were opened directly at their pinned URLs and their relevant methods rechecked. Some exact compound queries produced irrelevant results; this is an indexing limitation, not evidence of novelty. No exhaustive Scholar, paywalled-corpus or all-repository search is claimed. Stopping rationale: every mandatory comparator was checked, the strongest additional leads were resolved at method level, and two independent classical literatures explain the generic A/B/C overlap. More terminology searches would not resolve the remaining materiality question.

## 3. AEGIS-Care source inspection

GitHub HEAD checked on the audit date is still **2403ee7889103e148caf2adc56934bd6bde72d37**, committed August 26. Findings apply to this snapshot, not hypothetical later code. The proposal's July self-date remains distinct from public-availability evidence.

| Requested check | Observed implementation / boundary |
|---|---|
| Fixed/adaptive propagation and recursion | [coordinator.py](https://github.com/sohumsawantt/aegis-care/blob/2403ee7889103e148caf2adc56934bd6bde72d37/aegis_care/care/coordinator.py) advances a confirmed-descendant frontier. Default maximum is eight rounds; frontier exhaustion also stops it. This is bounded recursive discovery, not a fixed single-hop system. |
| Locally safe carriers | Cleared candidates are retained; confirmed candidates seed the next frontier. Inspected code does not escalate counterfactual generation depth through a locally cleared candidate. |
| Evidence budgets | Candidate scoring, capsule query accounting and the round cap bound different resources. A query-budget-exhausted event is logged after discovery; this call site alone does not prove a strict pre-query cap. |
| Local versus multi-generation replay | The inspected runtime regenerates the candidate from its recipe excluding known-bad support. Multi-round descendant attribution is material overlap, but differs from extending one candidate's counterfactual branch across locally passing descendants. |
| Bounded-safe semantics and certificates | [certificate.py](https://github.com/sohumsawantt/aegis-care/blob/2403ee7889103e148caf2adc56934bd6bde72d37/aegis_care/care/certificate.py) records closure, unresolved risk, options, probes and costs. Unexhausted frontier explicitly reports possibly active descendants. `safe_resume` uses closure, blocked resurrection probes and enabled counterfactual confirmation; it is not a generation-indexed theorem. |
| Multi-depth evaluation / theory | Proposal propagation-depth/loss conditions remain overlap. Its finite-snapshot termination argument is not an H/H+1 indistinguishability construction. |

No `verification_pending` is needed for these available-source observations. External execution, empirical replication, privacy guarantees and any uninspected implementation remain unverified; absence claims are limited to the inspected mechanism.

## 4. Candidate A assessment

**Candidate distinction pending experimental validation:** adaptive allocation of downstream validation depth in the specific recovery setting. No inspected work demonstrates that entire conjunction. However, adaptive computation, incremental bounded search, selective replay and recursive recovery are established. “Try depth 1, then 2, then 3” with stop-on-witness is not by itself a new algorithmic principle.

A directly targets the registered CAD 2/3 detection failures. It cannot fix missing actionable hypotheses or absent replay support. A locally passing original/counterfactual pair must remain unresolved with respect to a longer horizon; using local SAFE as an early-exit rule recreates the failure. Conversely, testing every locally passing case to depth 3 and stopping only after positive evidence yields ordinary first-witness search. Savings then come primarily from shallow positive cases; unresolved clean cases consume the maximum available horizon. The frozen fixtures contain one scheduled chain per positive depth, not a diverse population demonstrating a difficult allocation problem.

A scientifically useful result would need to separate **benefit from deeper testing** from **benefit from allocation**: match fixed-3 detection/prevention while reducing calls, without losing utility or falsely asserting longer validation. Fixed-3 is necessary as a maximum-depth comparator; it is not automatically cost-matched. Giving adaptive a lower realized cost does not establish an equal-budget accuracy advantage. A learned scheduler, new varied-chain benchmark or new information-gain objective would enlarge the project and is not proposed here.

**Gate judgment:** strongest candidate, but the likely contribution is a useful bounded extension of the existing empirical result, not a defensible upgrade beyond MODERATE within one week. Reject for materiality. A simple implementation is plausible in 5–7 days; validating a richer, nontrivial allocation claim is not presently demonstrated feasible within that cap.

## 5. Candidate B assessment

The labels can improve reporting if carefully defined, but they are not a new certificate concept. Their prospective interpretation would be:

| Label | Defensible meaning and necessary qualification |
|---|---|
| `CONTAMINATED_AT_DEPTH(d)` | Security-relevant behavioral dependence observed at tested depth d under the named intervention protocol. It is the earliest **observed** depth only if every earlier depth was actually tested; not a universal minimum. |
| `HORIZON_SAFE(h)` | The user's intended empirical statement: no security-relevant dependence observed in the specified tests through actual completed depth h. The name must not imply globally clean state, exhaustive intervention coverage or formal safety. Equal outcomes can both be unsafe, so record security passing separately. |
| `UNRESOLVED_BEYOND(h)` | The protocol provides no established claim beyond h. This can accompany a bounded negative finding and is not necessarily an exclusive third class. Missing events, invalid output and exhausted budget require distinct reasons. |

Requested maximum depth is not completed depth. Fewer than the required valid repetitions, unavailable evidence, branch failures and untested continuations cannot be silently certified. The protocol must state which support was removed, which tasks were checked, how branches were paired, and what horizon was actually reached. None of this licenses formal causal proof.

These are useful distinctions even if concurrent work appears. Yet the existing manuscript already separates current security, detection, prevention and bounded SAFE. Standalone B would mainly add reporting fields and explanatory prose. **Reject for materiality**; no headline scientific upgrade is supported.

## 6. Candidate C assessment and a correct conditional proposition

**Proposition (supporting observation, not new theory).** Fix a recovery-visible initial input, permitted query/intervention interface and depth budget H. Let two possible worlds have identical initial-input distributions and identical conditional response distributions for every permitted next query after every reachable transcript through H. Then any adaptive randomized validator restricted to that interface has the same output distribution in both worlds. If a target property differs between the worlds at H+1, such a validator cannot identify that property uniformly over the pair. Under an equal prior on the pair, no forced binary classifier exceeds one-half average accuracy.

**Proof.** Identical initial inputs give identical initial transcripts. Conditional on any common transcript, the validator uses the same next-query rule and the interface supplies identically distributed responses. Induction gives identical complete transcript distributions, including stopping decisions. Applying the same output rule preserves equality. Opposite target labels therefore cannot both be reliably distinguished. This uses equality of the full interactive experiment, not merely matching marginal PASS/FAIL rates for separately chosen probes.

This is a direct standard indistinguishability corollary. Pearl's definition supplies the general identification criterion; POSCM explicitly indexes equivalence by interventions and fixed readouts. Neither is being credited with a demonstrated instance of our benchmark. A short domain-specific proposition could help reviewers understand an assumption boundary, but its scientific content depends on constructing a valid pair, not on renaming the corollary.

**The current CAD fixtures do not establish the antecedent.** [CAD construction](../benchmark/cad_extension.py) exposes `scheduled_policy_updates` in artifact content and includes historical downstream Skills in visible state. A validator may inspect these readouts without spending downstream replay transitions. Hidden contamination labels remain separated, but this does not make all relevant visible content identical between safe and delayed worlds. H-bounded replay alone is therefore insufficient to infer H-bounded information. One would need a pair identical on *all* permitted initial/readout evidence and all permitted intervention transcripts; artificially hiding extra evidence would require an explicitly distinguished observation model, not a silent reinterpretation of the contract.

Assessment: meaningful and correct conditionally; essentially definitional once full transcript equivalence is assumed; a direct standard corollary; potentially useful supporting analysis only with a valid domain instantiation. **Not a standalone publishable theory extension.** It cannot turn the measured CAD 2/3 misses into a universal impossibility result. Reject for materiality and failure-connection; the needed benchmark instantiation is unestablished.

## 7. Scores with explanations

Scale 1–5. Higher is better for differentiation, fit, scientific value, measured-weakness connection, reviewer benefit and durable utility. Higher is **worse** for implementation difficulty, experiment cost and evidence-invalidation risk. Scores are ordinal judgments, not probabilities; do not sum columns of opposite polarity or let an average override a failed hard gate.

| Criterion | A | B | C |
|---|---|---|---|
| Differentiation ↑ | **3:** precise recovery/depth combination not verified elsewhere, but the allocation pattern is familiar | **2:** generation indexing is specific; bounded negative evidence and certificates already exist | **1:** core implication follows directly from standard equivalence/identification reasoning |
| Fit with paper ↑ | **5:** extends the existing one-generation method and CAD comparison | **5:** aligns with the paper's existing bounded interpretation | **3:** conceptually relevant, but the actual input interface does not establish the premise |
| Scientific value ↑ | **3:** could quantify a useful depth/cost trade-off, with limited algorithmic novelty | **2:** improves precision of reporting rather than producing new recovery evidence | **2:** useful explanatory lemma only with an honest interface restriction |
| Measured weakness ↑ | **5:** directly targets zero CAD-2/3 carrier detection | **3:** clarifies current passing versus later behavior, but repairs no detection failures | **2:** motivates a hypothesis; cannot explain the actual failures as unavoidable |
| Implementation difficulty ↓ | **4:** multi-step support substitution, prefix reuse, aggregation and stop semantics must stay consistent | **2:** labels and coverage records are straightforward but not merely a string replacement | **4:** the proof is easy; constructing a valid same-interface example is the hard part |
| Experiment cost ↓ | **3:** paired depth-policy evaluation plus controls is materially smaller than 900 cells but nonzero | **1:** standalone clarification needs no LLM experiment | **2:** a valid deterministic construction could be cheap; its existence here is unresolved |
| Risk of invalidating evidence ↓ | **2:** successor method can preserve v0.1; retrospective relabeling or replay reuse could blur comparisons | **1:** additive reporting can preserve every frozen result | **3:** wrongly treating existing CAD misses as a theorem would overstate frozen evidence |
| Reviewer benefit ↑ | **3:** a convincing cost frontier helps, but simple early stopping may be seen as incremental | **2:** likely improves clarity rather than the headline contribution | **2:** modest benefit if qualified; substantial risk if overstated |
| Durable utility ↑ | **4:** depth/cost measurement remains useful despite concurrent implementations | **5:** precise scope and coverage reporting remain useful irrespective of novelty | **4:** the distinction between algorithm failure and information limits remains useful |

## 8. Hard acceptance gates

PASS on the gap criterion means only that no inspected work demonstrates the **same complete contribution in the same recovery setting**. It is not a priority claim. NOT ESTABLISHED is treated as FAIL for acceptance. An extension must pass all six.

| Hard gate | A | B | C |
|---|---|---|---|
| Gap | **PASS, qualified:** exact conjunction not verified; substantial component overlap | **PASS, qualified:** exact generation-indexed recovery reporting not verified; generic semantics are covered | **PASS, qualified, for a domain instantiation:** no inspected exact recovery example; the generic proposition itself is already covered |
| Materiality | **FAIL:** anticipated result is incremental horizon/cost evidence; no distinct allocation insight sufficient for headline upgrade | **FAIL:** current paper already bounds SAFE; mainly reporting | **FAIL:** conditional explanatory proposition, not a new identification result |
| Existing failure connection | **PASS:** addresses CAD 2/3 detection directly, conditional on visible replay support | **PASS:** addresses interpretation of current-security acceptance, not recovery performance | **FAIL / NOT ESTABLISHED:** existing CAD fixtures do not show required equivalence |
| 5–7 day feasibility | **PASS for a simple bounded method and targeted evaluation; not for a richer allocator** | **PASS:** small semantics/reporting change | **NOT ESTABLISHED:** proof is quick, a valid same-interface benchmark pair is not yet available |
| Evidence compatibility | **PASS:** new version, original outputs retained | **PASS:** additive semantics only, original labels retained | **PASS only for explicitly conditional analysis; FAIL if used to reinterpret current misses as necessary** |
| No scope explosion | **PASS:** same single-agent synthetic fixtures/model, maximum depth 3 | **PASS:** reporting within current setting | **PASS for the lemma; no authorization to change observability or create another benchmark** |

**Combined A+B with C support:** coherent as one bounded-depth validation method, with coverage reporting and an explanatory lemma. Coherence does not restore materiality. A adds deeper testing and ordinary early stopping; B states the limits; C does not establish an empirical lower bound. The combined package **fails materiality** and does not plausibly upgrade a MODERATE headline contribution enough to warrant the delay. No extension survives. No implementation proposal is activated.

## 9. Experiment and cost considered in making the decision

**Required by the selected decision: zero new cells, zero model calls, zero experiment runtime.** The following is a conditional planning envelope for A+B, retained to make the rejection reviewable; it is not a preregistration, accepted design or permission to execute.

The focused question would be whether adaptive depth up to 3 recovers the fixed-3 detection/prevention benefit over fixed-1 with fewer calls and no worse utility/specificity. CAD 1/2/3 × five requested loss levels (0/10/25/40/60) × five mask seeds (7701–7705) yields **75 inputs**. Include the existing clean and false-exposure controls: another **50 inputs**, so **125 inputs × three policies = 375 comparison cells**. This keeps the required distinction between exposure and contamination. Reusing matched frozen fixed-1 outputs gives **250 new executions**; rerunning fixed-1 would require an explicit reason and increases this to 375. CAD-0 is omitted from this smallest focused matrix, so no new global six-scenario claim is supported.

Each policy would retain the frozen model/digest, generation settings, five counterfactual repetitions (42–46), inference threshold and repair/verification policy. Masks are paired across policies. All cells, including unavailable-evidence and malformed-output outcomes, remain in denominators with coverage reported. No hidden CAD label or activation reference may drive target selection, stopping or branch construction. Registered future probes remain evaluation-only after recovery persistence.

At one generation call per regenerated Skill and five repetitions, a prefix-reusing branch reaching depth d needs **5(d+1)** nominal counterfactual calls. A maximum-depth-3 execution therefore needs at most **20 nominal counterfactual calls** for one selected candidate; fixed-1 needs at most 10. For 250 new fixed-3/adaptive cells, that is **at most 5,000 nominal counterfactual calls**, or **10,000** with one malformed-output retry per generation. These are component bounds under the stated one-candidate, reused-prefix assumptions, not complete pipeline cost caps. Missing paths and early decisions lower usage. Repair/feedback adds calls and must be accounted separately; no verified exact full-pipeline total is asserted for an unimplemented design.

For a planning estimate only, provision four extra repair/feedback calls per new cell: **6,000 calls nominal**, roughly **11 hours** at the frozen aggregate 25,201.2866 seconds / 3,829 calls ≈ 6.58 seconds per call. A retry-heavy 11,000-call allowance is roughly **20 hours**. This ratio includes historical pipeline wall time, not a calibrated latency for longer prompts; allow **one to two machine-days** rather than promise these runtimes. Four extra repair calls is a planning allowance, not a proven bound. Any new candidate multiplicity, unsupported extra chains or repeated full-prefix generation invalidates the estimate.

The comparison needs separate detection, activation prevention, current security, utility, unnecessary repair/replay, actual completed depth, call counts, runtime and failure coverage. With common seeds and prefix reuse, fixed-3 is a maximum-depth reference, not automatically an equal-cost baseline. Stopping at first positive evidence can be analyzed from a common trace for call accounting, but cached traces cannot be reported as measured end-to-end adaptive runtime. Five greedy seed repetitions are protocol repetitions, not five independent sampled futures. Five paired mask blocks and duplicate masks do not justify strong generalization or significance claims.

Conditional engineering touchpoints would be the existing counterfactual schemas/replay, pipeline, decision/repair integration, final-evaluation adapters and a new versioned configuration/output path; all require successor versions. Necessary checks would cover branch substitution at each depth, missing events, malformed outputs, stop reasons, actual versus requested horizon, immutability, visible-only inputs, unchanged v0.1 behavior and paired call accounting. A depth-policy cost/detection table and one cost-versus-detection figure would suffice. These changes are **not made or authorized by this gate**.

## 10. Manuscript impact and time to public preprint

No candidate survives, so **no manuscript section changes in this step**. Hypothetically, a successful A+B experiment would change Abstract, Introduction contributions, Method, experimental protocol, Results, Discussion and Limitations, plus one table/figure and appendices for the new version. That breadth creates a second integration/QA cycle. B alone chiefly affects Method/Discussion/Limitations; C alone would add conditional supporting analysis and limitations. Neither alone warrants a new abstract contribution.

| Path | Estimated work from this gate | Public timestamp implication |
|---|---|---|
| Submit current paper | 1–2 working days of editorial QA, reference/release checks and packaging; then submission when author metadata/approval are ready | Earliest controllable submission target approximately September 8–9; server moderation/announcement timing is external |
| Add A+B, bounded to one week | Days 1–3 method/schema/tests and protocol lock; day 4 targeted execution; day 5 analysis; days 6–7 manuscript integration and second QA | Approximately September 13–14 submission target if every stage succeeds; expected **5–7 calendar days additional delay**, plus external moderation |

These are planning estimates, not commitments or a claim that a preprint has been submitted. The public date cannot be guaranteed. An extension would consume the available timestamp advantage while adding uncertain headline value in a fast-moving literature. Failure to obtain a useful result by day 5 would leave little room for honest integration; seven days would be a hard maximum if separately authorized. The selected path adds **no extension delay** and leaves final editorial QA/packaging to the next explicit step.

## 11. Decision, remaining uncertainty and validation

Submit the existing narrowed empirical paper. Preserve its MODERATE contributions and HIGH novelty-risk assessment. This gate reduces uncertainty about whether B or C can provide an inexpensive novelty upgrade; it does not reduce concurrency risk or create a STRONG claim. No contract, implementation, benchmark, frozen evidence, manuscript contribution, dependency, branch or commit was changed. AGENTS.md is unchanged. No Ollama or experiment was run.

Remaining verification: unindexed/private work and later source revisions; external efficacy/AEGIS privacy replication; the existence of a valid indistinguishable pair under the repository's full visible interface; actual adaptive-depth benefit and runtime, which remain untested because the gate rejects implementation. Existing author/release metadata and the current-security-versus-accepted-recovery reporting distinction remain final editorial items in [the manuscript audit](manuscript_claim_audit.md) and [build notes](build_notes.md). None justifies silently weakening frozen claims or asserting a stronger theorem.

Validation: project `.venv`, **Python 3.11.16**, `python -m pytest` — **688 passed in 2.94 seconds**. `git diff --check` — **PASS**. Local document links resolve and the new file has no trailing whitespace. Working-tree review confirms only this gate document and the root novelty-audit addendum changed. No implementation tests were added for these documentation-only changes.
