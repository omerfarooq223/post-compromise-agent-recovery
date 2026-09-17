# Step 10A — Experiment III Feasibility Audit

**Status:** `RESERVED_NOT_RECOMMENDED_FOR_CURRENT_PUBLICATION_DECISION`  
**Scope:** design-value assessment only; no design is selected or implemented.

Experiment III is justified only if it supplies independent external-validity
information, uses the frozen recovery algorithm (0.55 threshold and four 0.25
weights), and has task semantics defined independently of Experiment-II results.
It must not be a way to improve F2/F3 after observing results or merely add
synthetic cell count.

| Candidate | Question answered | Value | Complexity / indicative size | Main risks | Verdict |
|---|---|---|---|---|---|
| Fourth independently sourced task family | Do the bounded recovery findings transfer to new semantics? | medium | 3–4 weeks; 72–144 cells; 2–8 model hours | still synthetic if authored around observed failures; family actionability may repeat F3 issue | viable only with independent authoring/blinding |
| Realistic persistent-agent workload | Does recovery work on a meaningful agent-state substrate? | high | 5–8 weeks; 72–216 cells; 6–24 model hours plus framework work | state observability and deterministic judgment may be incompatible; high integration cost | best scientific option, but not justified without a predeclared workload |
| External agent-framework integration | Does the method transfer to a real framework? | medium-high | 6–10 weeks; likely 48–144 cells; runtime highly uncertain | framework semantics may require a compatibility layer that changes the method; replay/judging instability | do not select without a feasibility preflight |
| Real/semi-real provenance trace dataset | Can incomplete provenance recovery be evaluated on naturally captured lineage? | high | 4–8 weeks; cells/runtime depend on data | no established dataset with required diagnosed compromise, persistent artifacts, and valid behavioral probes | promising research direction, unavailable now |
| Compact independently authored suite | Does performance persist outside the original templates? | low-medium | 2–3 weeks; 48–96 cells; 1–6 model hours | may be more synthetic evidence and vulnerable to post-results design bias | not enough on its own |

## F3 decision

F3 is not a defect to repair within Experiment II. Its limited/model-sensitive
actionability is a valid negative boundary of the frozen study. A future
workflow family can be useful only when independently specified before
inspection of its outcomes, with its actionability conditions verified as a
design property rather than tuned against the known F3 result.

## Best possible Experiment III option

If a future separate authorization is obtained, the highest-value candidate is a
small **independently sourced realistic persistent-agent workload** with a
pre-registered compatibility boundary and stronger content-addressed sealing.
It should be treated as a new external-validity experiment, not a continuation
or repair of Experiment II. No candidate is mature enough now to recommend
execution before writing the current paper.

## Decision

Do not start Experiment III for the present FYP/publication decision. Its only
defensible role would be to answer a concrete external-validity question that
the frozen evidence cannot answer; a hastily authored synthetic extension would
not do so. This leaves the explicit limitation that the current results are
controlled-benchmark evidence.

