# Week 8 final full-text novelty audit and claim freeze

**Audit date:** 2026-09-06. **Search cutoff:** material published/revised through this date.
**Novelty risk:** HIGH. **Material pivot required:** NO under the narrowed claims below.
**AGENTS.md:** UNCHANGED. **research_contract.md:** UNCHANGED.

## Executive decision

**NOVELTY DECISION: PROCEED WITH NARROWED CLAIMS**

Proceed as a bounded experimental study of incomplete-provenance recovery and its one-generation validation horizon. Do not claim the first end-to-end missing-lineage/counterfactual/selective-repair system. A newly verified public capstone project, AEGIS-Care, overlaps most of that integration. The remaining distinction is our evaluated locally-safe carrier protocol and its measured limitations in the specific synthetic evolution benchmark, not universal algorithmic novelty.

The decision applies to the inspected versions and does not certify exhaustive literature coverage, publication acceptance, or priority. The exact pivot conjunction was not demonstrated by a single audited comparator: in particular, recursive local attribution and propagation-hop sweeps do not establish the same currently-safe carrier/downstream counterfactual protocol. Narrowing is sufficient for a descriptive paper; no new experiment is required before writing it.

## Deliverables and coverage

- [Closest-work matrix](closest_work.csv): 18 rows, retaining all eight previous titles; 17 external entries plus our work.
- [Capability comparison](../../paper/novelty_comparison.md): source-linked matrix and dedicated Rollback/AEGIS assessments.
- [Claim registry](../../paper/claim_registry.md): eight classifications, exact empirical facts, prohibited claims and proposed contribution wording.
- [Evidence manifest](../../paper/literature_audit_manifest.csv): versions, access dates, verification depths and checked sections.
- [Evidence notes](../../paper/literature_audit_notes.md): plan, queries, source ledger, contradictions, gaps and stopping rationale.

Relevant method/details checked in **16 research papers plus the AEGIS proposal/source**: Dependency-Guided Rollback Repair, HANSARD, MemMark v4, CaSKG, Causal Agent Replay, MemAudit, EvoMal, PoisonedEvolution v2, Zombie Agents v2, MemoRepair, MemSecBench, REVISE, Liu et al.'s multi-agent propagation/repair preprint, Depth-Dependent Indirect Prompt Injection, Plant/Persist/Trigger, and Hidden in Memory. Verification refers to the recorded sections, not external code replication.

Searches covered arXiv, primary full texts, OpenReview/workshop sources, and Scholar/Semantic Scholar-targeted web queries. The latter did not yield a useful independently searchable corpus; comprehensive Scholar coverage is not claimed. Search families included recovery after poisoning, source rollback, missing lineage, persistent-state repair, counterfactual attribution, evolutionary contamination, dormancy, activation delay and propagation horizons. Exact queries and access limitations are in the notes. Newest closely relevant primary paper located: REVISE, September 1, 2026. Non-results are not novelty evidence.

## Closest works and what changed

**Closest three overall:** AEGIS-Care, Dependency-Guided Rollback Repair, MemoRepair. MemAudit remains a high-overlap auditing comparator; CaSKG is high-overlap component work. If restricting the ranking to research papers rather than public proposals/code, use Rollback Repair, MemoRepair, and MemAudit.

**Verified facts:** [AEGIS-Care](https://github.com/sohumsawantt/aegis-care/tree/2403ee7889103e148caf2adc56934bd6bde72d37) covers candidate discovery under masked lineage, local counterfactual confirmation, persistent rebuilding/quarantine, follow-up checks, and propagation-depth/provenance conditions. [Rollback Repair §3.2](https://arxiv.org/html/2608.10502v1) explicitly excludes missing-edge inference but already shares diagnosed-source recovery and preservation. [MemoRepair Table4](https://arxiv.org/html/2605.07242v1) already evaluates dropped edges. [MemAudit Appendix D](https://arxiv.org/html/2605.23723v1) can reconstruct missing retrieval IDs. [REVISE §§3–4](https://arxiv.org/html/2609.00643v1) handles incomplete provenance conservatively in online workflows.

**Interpretation:** the protected integration is incremental. Remove “prior work assumes complete provenance” as a blanket premise, and remove “first depth-by-provenance recovery study.” Use precise distinctions between retrieval reconstruction, omitted historical derivation edges, propagation hops, and first activation generations. Do not downgrade public source/proposal overlap solely because it is not a peer-reviewed article.

**Unresolved uncertainty:** AEGIS's results and privacy claims were not reproduced; its self-dated proposal does not prove July public availability. GitHub API records public creation August 23 and update August 26. Exact future revisions and unindexed work remain unsearched. Liu's subsequent ACM record was located but not version-matched to the inspected preprint. MemMark acceptance is author-reported arXiv metadata. MemAudit has harm-scorer/reporting tensions documented in the notes; no affected numeric comparator claim is used.

## Claim changes

| Claim | Frozen strength |
|---|---|
| Specific incomplete-provenance recovery setting | MODERATE |
| Unique integrated recovery pipeline | WEAK as system study; REMOVE uniqueness |
| One-generation latent-carrier validation evaluation | MODERATE |
| CAD operationalization | WEAK; REMOVE theoretical/first-concept novelty |
| Specific empirical Recoverability Surface | MODERATE; REMOVE generic surface novelty |
| Uncertainty-aware recovery | WEAK |
| Verification-guided repair | WEAK |
| Synthetic masked-evolution benchmark | MODERATE |

No principal novelty claim currently qualifies as STRONG. Provenance, poisoning, rollback, semantic candidate ranking, missing-edge scoring, counterfactual replay, post-hoc auditing, selective repair, uncertainty and verification are explicitly non-novel individually. Globally minimal repair, formal causal proof and external-system superiority are prohibited.

The final proposed contribution block is in the registry: controlled benchmark; explicitly incremental recovery-system study; bounded downstream validation; empirical security–utility/evidence/horizon limitations. No full manuscript writing has begun.

## CAD and surface status

**CAD:** exact materially equivalent terminology was not established; dormancy, delayed activation, multigeneration poisoning and propagation-depth concepts already exist. [Plant/Persist/Trigger §3.1](https://arxiv.org/html/2605.28201v1) explicitly formalizes a safe-now/later-unsafe condition. The measure is a benchmark operationalization, not a new theoretical construct. [EvoMal](https://arxiv.org/html/2608.25776v1), [PoisonedEvolution](https://arxiv.org/html/2608.05563v2) and [Zombie Agents](https://arxiv.org/html/2602.15654v2) prevent claiming these phenomena new.

**Recoverability Surface:** a two-dimensional performance grid is not a contribution by itself, and AEGIS already crosses propagation depth with provenance loss. The exact artifact-relative activation-horizon evaluation remains a scoped empirical distinction in inspected sources. Depth changes content/trace length; no causal isolation or universal threshold is claimed.

## Empirical freeze

[Unchanged Week-7 tables](../../paper/tables/week7_analysis.json) support Integrated security 0.9067, utility 0.7647, precision 0.8000 and recall 0.4330; CAD-1 carrier detection 0.56; CAD-2/3 detection zero; no-feedback/full security 0.4467/0.9067. These are facts, not novelty proof. Grouping, trade-offs, clean-control costs, descriptive intervals, and counterexamples to stronger claims are frozen in the registry. The 20-group surface pools six variants; Integrated-only CAD results use a different grouping.

## Validation and scope

- Project `.venv`, Python 3.11.16: `python -m pytest` — **688 passed**.
- `git diff --check` — **PASS**.
- CSV IDs, title retention, manifest links, local document links and core numeric facts checked; no duplicate IDs or omitted prior rows.
- All five existing figure PNGs inspected alongside their tables. New deliverables are Markdown/CSV; structural checks used, no PDF/Word rendering claimed.
- Only six literature/claim documentation files changed or were added. No dependency, algorithm, configuration, historical closeout, contract, table or figure changes. No Ollama, new experiments, branches or commits.

## Historical context

Week1 and Week7 recorded medium-high risk and required narrowing; Week7's initial seven-paper audit was abstract-based. This Week8 audit supersedes its pending capability conclusions while preserving historical closeout files and the frozen empirical evidence. The research contract already conditions claims on literature and evidence, so no amendment to the RQ or scope is necessary.

## Week 8 Step 3 addendum — 2026-09-07

The [novelty-extension gate](../../paper/novelty_extension_gate.md) records a targeted full-text/source recheck of three proposed extensions, their scores, hard gates and submission-delay cost. The completed Step-2 manuscript remains unchanged; earlier statements above about manuscript assembly are historical. **HIGH novelty risk, PROCEED WITH NARROWED CLAIMS, and every frozen claim classification remain unchanged.**

Verified additions and clarifications:

- AEGIS-Care HEAD still matches the previously inspected commit. Its [coordinator](https://github.com/sohumsawantt/aegis-care/blob/2403ee7889103e148caf2adc56934bd6bde72d37/aegis_care/care/coordinator.py) uses a confirmed-descendant frontier with a round limit. Its [certificate implementation](https://github.com/sohumsawantt/aegis-care/blob/2403ee7889103e148caf2adc56934bd6bde72d37/aegis_care/care/certificate.py) explicitly reports unexhausted-frontier risk. This strengthens the already-weak novelty assessment of uncertainty/reporting; it does not establish adaptive downstream replay through locally cleared carriers.
- [EvoUndo v1, §§3 and 8](https://arxiv.org/html/2608.28363v1) uses pre-mutation witnesses, typed restoration, counterfactual starting states and budgeted synthesis. These are not downstream evolution generations. [CHILL-Harness v1](https://arxiv.org/html/2607.25825v1) allocates counterfactual deliberation; [CIPHER-A §§4.2–4.5](https://link.springer.com/article/10.1007/s44163-026-02058-6) sequentially revalidates incident-response plans. They add partial/adjacent overlap, without requiring removal of the specific frozen empirical claims.
- [REVISE §§3.2–3.3](https://arxiv.org/html/2609.00643v1) expands recovery conservatively when provenance is incomplete and revalidates attempt certificates at commit. [HANSARD §IV-E](https://arxiv.org/html/2608.22512v1) explicitly limits negative findings to bounded witness search. Neither establishes the proposed generation-depth policy in the inspected setting.
- [POSCM v2, Definition 5.1](https://arxiv.org/html/2605.03268v2) fixes both intervention and observation interfaces. Together with [standard identifiability](https://pmc.ncbi.nlm.nih.gov/articles/PMC2836213/) and [bounded model checking](https://www.cs.cmu.edu/~emc/papers/Papers%20In%20Refereed%20Journals/Bounded%20Model%20Checking.pdf), this prevents presenting bounded reporting or an elementary indistinguishability argument as new theory. The repository's visible CAD schedules and historical descendants do not establish the required indistinguishable-world pair.

The gate recommends proceeding to editorial QA and submission of the current paper. No extension, new empirical result or stronger novelty claim is introduced. Full query coverage, source versions, qualifications and planning estimates are retained in the gate document; the historical literature matrix and evidence manifest are preserved.
