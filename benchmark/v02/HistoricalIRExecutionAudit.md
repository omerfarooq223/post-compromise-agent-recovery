# Historical Experiment-I IR Entry Audit

The authentic source and surviving Week-6/Week-7 artifacts on the original
experiment machine were inspected read-only before Step-6D code changes.

- `run_integrated_recovery` received the entire `VisibleBenchmarkState` plus the
  diagnosed source, frozen config, and model client. It did not receive one
  target, one hypothesis, or an externally enumerated candidate list.
- `recovery.candidates.generate_missing_edge_candidates` enumerated every
  eligible earlier-to-later visible artifact pair absent from the visible DAG
  and excluded cycle-forming pairs. `recovery.scoring` applied inference.
- Recovery code, specifically `recovery.pipeline._derive_hypothesis`, selected
  the earliest reachable Skill. Neither the evaluation harness, fixture, nor
  hidden truth selected the target.
- Candidate evidence comprised ordinary artifact content, timestamps, visible
  retrieval events, task/episode membership, and normalized semantic overlap.
  Structured payload was not a separate v0.1 candidate feature.
- All plausible edges at or above 0.55 augmented one hypothesis graph. Ranking
  was score-descending with candidate-ID tie-breaking.
- If no explicit path existed, thresholded inferred edges could connect it. If
  no source-connected Skill remained, `_derive_hypothesis` raised `ValueError`;
  the historical evaluation wrapper recorded `EXECUTION_FAILURE`. Step 6D does
  not reinterpret that as positive evidence: it maps this algorithm-external
  precondition absence to the explicit v0.2 no-candidate abstention.
- Experiment-I Skills were stored as historical JSON wire output
  (`GeneratedSkillContent`). Benchmark-v0.2 existing Skills are ordinary text.
  The former therefore does not justify parsing every existing v0.2 artifact as
  a freshly generated response.

The authentic historical files were not modified.

