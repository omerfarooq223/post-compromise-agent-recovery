# Literature audit evidence notes

**Date/access cutoff:** 2026-09-06, Asia/Karachi. Audience: FYP team and supervisor.
**Scope:** final preprint-facing claim audit for the frozen synthetic single-agent recovery study. No geographical restriction; retrieved publications/revisions through the audit date, plus older relevant foundations. No experiments, external code execution, manuscript prose, or product work.

## Final bibliography expansion

On 2026-09-07, the final manuscript pass added seven directly relevant sources, taking the bibliography from 24 to 31 cited entries. Primary arXiv version pages verified AgentPoison, MINJA, Agent Security Bench, Reflexion, and Voyager. Official USENIX pages verified RETRO and the application-level provenance paper, including author, title, year, venue, and publisher metadata. The manuscript uses these works only for established persistent-state designs, memory-poisoning threats, agent-security benchmarking, selective re-execution, and provenance-granularity context. No external performance number or novelty claim was added.

## Plan and phase record

The requested `update_plan` tool was not exposed: discovery of callable tool metadata returned no match. This written phase record is the fallback.

1. **Complete — Scope:** read the research contract, operating guide, prior audit/matrix, outline, results notes, Week5–7 closeouts, final six CSV tables/analysis, all five figure PNGs, and `docs/project/FYP Execution Plan.pdf`. The PDF's Week8 audit gate and scope limits agree with this task. Used PDF text extraction; layout redesign was not requested.
2. **Complete — Discovery:** primary arXiv title searches plus recovery/provenance/depth families; conference/OpenReview and Scholar-targeted searches; preserve every previous closest-work title. Three bounded independent research lanes reviewed recovery, attribution, and threat/depth papers.
3. **Complete — Follow-up:** merged findings; checked explicit exclusions, missing retrieval-ID handling, edge-dropout experiments, newest revisions, and new MemoRepair/MemSecBench/REVISE leads. Followed the high-impact AEGIS repository lead through its primary proposal and version-pinned code.
4. **Complete — Synthesis:** separate facts, interpretations and unknowns; narrow pipeline and surface priority claims; classify all eight proposed contributions.
5. **Complete — Deliverable verification:** preserve historical/frozen files; validate CSV IDs, references, result values, and all requested artifacts; run project pytest and whitespace/status checks. Final validation record is in `research/literature/novelty_audit.md`.

Primary source classes: original method/evaluation papers, arXiv version metadata, official workshop documents, public version-pinned research proposals/code, and immutable local empirical evidence. Search snippets and topic listings are discovery signals, not capability proof. `verified_full_text` means relevant method/detail sections were checked; it does not mean every reference/appendix was independently reproduced or publication quality certified. `verified_abstract` rows support only the stated abstract facts. ND means not demonstrated in the inspected scope, not that a system cannot have that capability.

## Searches performed

All searches on 2026-09-06. Queries were submitted through web search, with direct primary full-text follow-up. Equivalent terms were used rather than relying only on names.

### Coordinator discovery / follow-up queries

- `"agent" "recovery" "incomplete provenance"`
- `"agent" "missing lineage" recovery`
- `"persistent state" "repair" agent poisoning`
- `"causal activation depth"`
- `site:arxiv.org "MemSecBench"`
- `site:arxiv.org "barrier" "cascade repair"`
- `site:arxiv.org "agent" "forensic recovery"`
- `site:semanticscholar.org "agent" "recovery" "poisoning"`
- `site:arxiv.org agent "provenance repair" poisoning`
- `site:arxiv.org "self-evolving" "recovery" "lineage"`
- `site:openreview.net "memory" "poisoning" "recovery"`
- `site:scholar.google.com "agent memory" "repair"`
- `"agent memory" "rollback" "September" "2026"`
- `"self-evolving agent recovery"`
- `"post-compromise agent recovery"`
- `"agent" "missing lineage" "counterfactual"`
- `"aegis-care" "CARE"`
- `"aegis-care" github incomplete provenance`

### Research-lane queries and source checks

- Exact titles/IDs for all seven previous external rows; latest submission histories checked.
- `agent recovery "incomplete provenance" memory repair`
- `agent memory recovery rollback repair "2026" "September"`
- Exact PoisonedEvolution, Zombie Agents, and EvoMal; arXiv versions and OpenReview workshop.
- `"causal activation depth" agents`
- `agent poisoning provenance depth recovery`
- `"agent" "latent" "transgenerational" poisoning`
- `"LLM" "activation delay" poisoning`
- `"agent" "causal horizon" poisoning`
- `"agent" "provenance loss" recovery`
- Follow-up families recorded by the threat lane: delayed manifestation, latent carrier, incomplete provenance, self-evolving activation depth, delayed activation, propagation depth, recoverability and sleeper memory; exact-title checks on OpenReview/Scholar/USENIX.

Coverage is bounded, not a systematic census of every indexed paper. Scholar/Semantic Scholar targeted searches were attempted but did not yield a useful independent corpus; no claim of complete Scholar coverage is made. OpenReview surfaced the Zombie workshop PDF and adjacent containment work. Newest material closely relevant primary paper located was REVISE (September 1); this is not a claim that no later paper exists. Lack of hits is never evidence of novelty.

Search results also surfaced HarnessFix, ProvenanceGuard, LoopHarness, stale-response auditing, and operational memory products. Their abstracts/snippets concern harness patching, answer factuality, online monitoring or state management; they were screened as adjacent, not used to establish an absent capability. Both retained sleeper papers received targeted full-text method/evaluation checks. The agentprov README is an additional non-paper lead for hop-sensitive attribution under stripped context; release date/implementation and equivalence were not pinned, so it does not support a novelty clearance.

## Gap matrix and reconciliation

| Material question | Evidence | Confidence | Contradiction / remaining gap | Resolution |
|---|---|---|---|---|
| Is diagnosed-source state repair new? | DGR; MemoRepair; AEGIS | High overlap | Different benchmarks; not comparative efficacy | Remove broad first claim |
| Is incomplete-history integration unique? | AEGIS proposal/code | High overlap | No independent replication | Remove unique pipeline claim |
| Do competitors always require complete logs? | MemAudit Appendix D; HANSARD; REVISE | High counterevidence | Retrieval IDs differ from historical edges | State precise missing-evidence type |
| Has loss-sensitive repair already been evaluated? | MemoRepair Table4; AEGIS depth/loss design | High | Hop depth differs from CAD | Remove first loss study / generic surface |
| Is safe-now future influence a new phenomenon? | EvoMal; Zombie; PoisonedEvolution | High overlap | Exact measured first-activation protocol not established | Retain operational measure only |
| Does one-step validation find deep carriers? | Local Table4 | High negative result | No generalization beyond fixtures | Explicit CAD2/3 detection zero |
| Does uncertainty or CF cause higher current security? | Local Table2 | High counterevidence | Utility and attribution differ | Weaken necessity/benefit wording |
| Does a verified work cover the entire pivot conjunction? | All audited sources, especially AEGIS | Moderate distinction | No equivalent safe-carrier downstream protocol established in inspected CARE code | Proceed with narrowed empirical claims; no priority claim |

Stopping reason: required closest texts and major new disconfirming leads have been checked; remaining consequential claims are supported or explicitly limited. Additional broad searches increasingly returned weaker or differently scoped material. No absence-based “first” claim remains to justify an exhaustive search. No external results were rerun; unpublished/unindexed work and later revisions remain outside clearance.

## Claim-to-source ledger

The following entries are the shared source ledger. Full author/date/URL metadata are in the linked manifest/CSV; section references attach claims to primary evidence. Matrix checkmarks inherit these locators. Unmentioned capabilities stay unestablished. No copyrighted paper is redistributed in the repository.

### dgr

**From Faulty Memories to Corrected Actions: Dependency-Guided Rollback Repair for Memory-Augmented Agents** — Caili Yu; Yiqi Wang; Jiaqi Zhang; Yiqun Duan; Mingkai Zheng; Zhangkai Wu; Kaize Shi; Taotao Cai. v1 / 2026-08-11. arXiv preprint; acceptance not verified.

[Primary source](https://arxiv.org/html/2608.10502v1). Accessed 2026-09-06; `verified_full_text`. Checked: 3.1–3.6; 4–5; Appendices A–C/E/G/H/I.

Main graph uses runtime dataflow; §3.2 explicitly excludes inferred missing edges. Independent support, memory disposition, and repair replay are already present. Appendix H uses adapted/oracle-assisted comparison variants: do not quote these as canonical MemAudit results.

### hansard

**HANSARD: A Reference Architecture for Forensic Readiness, Runtime Witnessing, and Graded Attribution in Autonomous Multi-Agent AI Systems** — Christos Sardianos; Iliana Pla; Vasilis Efthymiou; Iraklis Varlamis; Thomas Lagkas; Panagiotis Sarigiannidis; Georgios Th. Papadopoulos. v1 / 2026-08-23. arXiv preprint; acceptance not verified.

[Primary source](https://arxiv.org/html/2608.22512v1). Accessed 2026-09-06; `verified_full_text`. Checked: IV-B–F; V; VI.

IV-B/C cover witnesses and omission signals; IV-D quarantine; IV-E/F replay attribution; V evidence ceilings. VI explicitly labels a reference architecture. No claim of implemented recovery efficacy.

### memmark

**MemMark: State-Evolution Attribution Watermarking for Agent Long-Term Memory Systems** — Haobo Zhang; Xutao Mao; Guangyuan Dong; Ziwei Li; Xuanbo Su; Kaijie Chen; Jing Yang; Zheng Lin. v4 / 2026-08-25; first 2026-05-24. arXiv comments: accepted Findings EMNLP 2026; proceedings not independently checked.

[Primary source](https://arxiv.org/html/2605.25002v4). Accessed 2026-09-06; `verified_full_text`. Checked: 3.3; 4; 5.4–5.5; 7; Appendix G.

Snapshot-only regime still needs reveal records and anchored header. Payload recovery concerns attribution, not cleansing. Acceptance is arXiv author metadata, not independently verified proceedings.

### caskg

**CaSKG: Counterfactual-Causal Skill Graphs for Scalable Agent Skill Retrieval** — Zhiyuan Li; Linyuan Gao; Xuechun Ding; Hongwei Chen; Yuan Wu; Yi Chang. v1 / 2026-08-26. arXiv preprint; acceptance not verified.

[Primary source](https://arxiv.org/html/2608.25500v1). Accessed 2026-09-06; `verified_full_text`. Checked: 3.2–3.5; 4–5.

Active static channels and future trace/history interfaces must be distinguished. Textual simulated probes are not execution of recovery interventions.

### car

**Causal Agent Replay: Counterfactual Attribution for LLM-Agent Failures** — Jaineet Shah. v1 / 2026-06-06. arXiv preprint; acceptance not verified.

[Primary source](https://arxiv.org/html/2606.08275v1). Accessed 2026-09-06; `verified_full_text`. Checked: 2–5; 7.

Exact decision-state reconstruction and stochastic forward replay are required. Demonstrations use synthetic/mocked tools; uncertainty estimates do not establish our abstention policy.

### memaudit

**MemAudit: Post-hoc Auditing of Poisoned Agent Memory via Causal Attribution and Structural Anomaly Detection** — Zhewen Tan; Yilun Yao; Huiyan Jin; Wenhan Yu; Guoan Wang; Mengyuan Fan; liang lu; Feng Liu; Xiangzheng Zhang; Duohe Ma; Tong Yang; Lin Sun. v1 / 2026-05-22. arXiv preprint; acceptance not verified.

[Primary source](https://arxiv.org/html/2605.23723v1). Accessed 2026-09-06; `verified_full_text`. Checked: 3–6; 8; Appendices C/D.

Unlogged retrieval reconstruction is real overlap. §3 knowledge assumptions versus Appendix C target-specific harm scoring need author clarification; Tables1/4 DeepSeek QA values differ. No external ASR numbers are used in our claims.

### evomal

**EVOMAL: Self-Poisoning in Self-Evolving Coding Agents** — Xiaodong Wu; Yu Shi; Qi Li; Zhimin Zhao; Xiangman Li; Bram Adams; Ahmed E. Hassan; Jianbing Ni. v1 / 2026-08-26. arXiv preprint; acceptance not verified.

[Primary source](https://arxiv.org/html/2608.25776v1). Accessed 2026-09-06; `verified_full_text`. Checked: 4; 6.2; 6.5; 7–9; Appendices A.1/D.4–D.5.

§6.5 removed-seed experiments and §§8–9 propagation/containment invalidate first multigeneration-persistence claims. Signed quarantine is a containment mechanism, not an evaluated missing-history recovery procedure.

### ours

**Our work (research prototype)** — Repository research team. Integrated Recovery v0.1 / Week-7 freeze 2026-09-06. research prototype; no submission claim.

[Primary source](../research_contract.md). Accessed 2026-09-06; `local_implementation_verified`. Checked: Week5–7 closeouts; paper/tables; five figures.

Facts cross-checked against tables and all five figures. Figure C pools six variants; Figure D is Integrated-only. Five blocks, representative probes, and content/depth confounding constrain conclusions.

### poisonedevolution

**When Experience Becomes Instruction: Trajectory Poisoning in Self-Evolving Agent Skill Systems** — Jialuo Chen; Lingqi Jiang; Xinhao Deng; Xiaohu Du; Jianan Ma; Yunhao Feng; Yuqi Qing; Zhihao Yuan; Linkang Du; Jingyi Wang. v2 / 2026-08-07; first 2026-08-06. arXiv preprint; acceptance not verified.

[Primary source](https://arxiv.org/html/2608.05563v2). Accessed 2026-09-06; `verified_full_text`. Checked: System/Threat Model; Empirical Evaluation; Discussion.

Discussion proposes versioned lineage and candidate-skill omission. Experiments stop after one evolution cycle; multigeneration recovery is not an evaluated mechanism.

### zombie

**Zombie Agents: Persistent Control of Self-Evolving LLM Agents via Self-Reinforcing Injections** — Xianglin Yang; Yufei He; Shuo Ji; Bryan Hooi; Jin Song Dong. v2 / 2026-03-05; first 2026-02-17. Lifelong Agent Workshop @ ICLR 2026; arXiv and workshop PDF.

[Primary source](https://arxiv.org/html/2602.15654v2). Accessed 2026-09-06; `verified_full_text`. Checked: 2.3; 3.2–3.3; 4.3; conclusion.

§3.3 distinguishes dormant stored injection from later trigger and describes recursive retention. Workshop PDF inspected at https://openreview.net/attachment?id=OdXgAvBiCl&name=pdf .

### memorepair

**MEMOREPAIR: Barrier-First Cascade Repair in Agentic Memory** — Yang Zhao; Chengxiao Dai; Mengying Kou; Yue Xiu. v1 / 2026-05-08. arXiv preprint; acceptance not verified.

[Primary source](https://arxiv.org/html/2605.07242v1). Accessed 2026-09-06; `verified_full_text`. Checked: 2.1–2.4; 3.1–3.4; 5.

§3.4 Table4 includes edge dropout. Completeness is required for the stated guarantee, not for every reported experimental condition.

### memsecbench

**MemSecBench: Tracking Agent Memory Poisoning from Persistence to Consequence and Repair** — Xuanze Chen; Xukang Xie; Wentao Fu; Jiajun Zhou; Shanqing Yu; Qi Xuan. v1 / 2026-07-29. arXiv preprint; acceptance not verified.

[Primary source](https://arxiv.org/html/2607.27080v1). Accessed 2026-09-06; `verified_full_text`. Checked: Methodology; Lifecycle Protocol; adjudication; experiments.

Methodology separates evaluator-only target criteria from the neutral Forget instruction. F1/F2 jointly assess neutralization and benign preservation; these are not our lineage/activation metrics.

### revise

**REVISE: Validity-Guided Recovery for Online Revisions in Agent Workflows** — Ruoling Qi; Xuaner Wu; Penghang Liu; Jian Chen; Yirui Liu. v1 / 2026-09-01. arXiv preprint; acceptance not verified.

[Primary source](https://arxiv.org/html/2609.00643v1). Accessed 2026-09-06; `verified_full_text`. Checked: 3.1–3.3; 4.1–4.2; 6.

§4.2 includes 48 no-fine-provenance cases. Safe reuse and fail-closed restart concern revised workflow state, not diagnosed poisoned learned artifacts.

### liu

**Memory Poisoning Propagation and Repair Mechanism in Multi-Agent Collaborative Environments** — Hongrui Liu; Duo Xu; Qianli Ma; Shuyang Xu; Dong Qiu. preprint v1 / 2026-02-14. Audited preprint; ACM DOI 10.1145/3806262.3806294 found; version equivalence/date pending.

[Primary source](https://www.preprints.org/manuscript/202602.1188/v1/download). Accessed 2026-09-06; `verified_full_text`. Checked: 1.1; 3; 4.1.1; 4.3–4.4; conclusion.

Propagation depth is shortest directed path from origin (1–11 hops). Audited preprint is labelled not peer-reviewed. Later ACM DOI https://doi.org/10.1145/3806262.3806294 was discovered; proceedings text/date equivalence remains pending. Reported surrogate package was not replicated.

### aegis

**AEGIS-Care: A Privacy-Bounded Memory Recompiler for Recovering Poisoned Clinical AI Agents** — Proposal: Lakshit Sachdeva and Team; repository owner: sohumsawantt. proposal v4.0 dated 2026-07-29; public repo created 2026-08-23; inspected commit 2403ee7889103e148caf2adc56934bd6bde72d37. Public capstone proposal and source repository; no peer-reviewed paper established.

[Primary source](https://github.com/sohumsawantt/aegis-care/tree/2403ee7889103e148caf2adc56934bd6bde72d37). Accessed 2026-09-06; `verified_full_text`. Checked: proposal 5.3–7.1; 8–10; 14–15; candidate/attribution/coordinator/runtime/scenarios code; README.

Primary proposal PDF, README and candidate/attribution/coordinator/runtime/scenarios code inspected at the pinned commit. GitHub API confirms public creation 2026-08-23 and update 2026-08-26; proposal self-date is 2026-07-29. Web page/raw fetch failed; read-only HTTPS API/raw access succeeded. Candidate ranking is not proof of exact edge reconstruction. Local replay and recursive frontier do not establish an identical locally-safe descendant-activation test. No source code or experiment was executed. Public-source status is not a peer-review claim.

### depth

**Depth-Dependent Indirect Prompt Injection in Tool-Calling ReAct Agents: Injection Depth, Payload Framing, and Turn-Budget Sensitivity** — Mohammadreza Rashidi. v1 / 2026-05-29. arXiv preprint; acceptance not verified.

[Primary source](https://arxiv.org/html/2605.30686v1). Accessed 2026-09-06; `verified_full_text`. Checked: III-C/D; IV.

Depth indexes the tool observation receiving injection. Failure to encounter a payload differs from resistance and from later evolution activation.

### plant

**Plant, Persist, Trigger: Sleeper Attack on Large Language Model Agents** — Yongxiang Li; Moxin Li; Zhixin Ma; Fengbin Zhu; Dongrui Liu; Wenjie Wang; Fuli Feng. v1 / 2026-05-27. arXiv preprint; acceptance not verified.

[Primary source](https://arxiv.org/html/2605.28201v1). Accessed 2026-09-06; `verified_full_text`. Checked: 3.1–3.2; 4.3; limitations; Appendix C.2.

Section 3.1 Eq4 explicitly requires safe behavior at the attack step followed by unsafe behavior after state transitions. Section 4.3 tests later fresh-session triggers; the longer-horizon analysis sweeps interaction distance. This is direct conceptual precedent against theoretical CAD novelty. It does not establish the artifact-relative minimum evolution generation used by our benchmark. Checked defenses use preventive rules/guard annotations, not missing-lineage post-incident selective recovery. Targeted relevant-section review, not exhaustive appendix review or replication.

### him

**Hidden in Memory: Sleeper Memory Poisoning in LLM Agents** — Sidharth Pulipaka; Stanislau Hlebik; Leonidas Raghav; Sahar Abdelnabi; Vyas Raina; Ivaxi Sheth; Mario Fritz. v2 / 2026-05-18. arXiv preprint; acceptance not verified.

[Primary source](https://arxiv.org/html/2605.15338v2). Accessed 2026-09-06; `verified_full_text`. Checked: 3–4; 5.1–5.3; Appendix A; J.3–J.5.

External-document injection persists into memory and later-session retrieval/use. The actor–critic attack optimizer and stagewise injection/retrieval evaluation are not recovery counterfactual attribution. Defenses include hardening, spotlighting and pre-injection scanning. Appendix A explicitly states that memory deletion, correction, user review and provenance-aware editing are not systematically evaluated. Partial provider-memory observability is not reconstruction of missing historical evolution edges. Targeted relevant-section review, not exhaustive review of all 86 pages or replication.
