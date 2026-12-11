# Study 4 LongMemEval descriptive evaluation protocol

The author authorized the pre-results freeze and the full evaluation on 11 December 2026. The protocol covers 72 source clusters, 216 matched graph cases and 1,080 scheduled method cells. Each cluster contributes 48-, 72- and 96-node archives. The design crosses single-session user recall and knowledge updates with 25% and 50% masked provenance. Each of the four strata contains 14 seeded disclosures and four clean controls. The complete graph depth is two edges. IR, B1, B2, B4 and B5 receive the same masked graph and diagnosis within a case. The 72-cluster tier supports descriptive comparisons.

The annotated tag `study4-lme-v1-pre-results-freeze` freezes the Study 4 source and this protocol. The execution process verifies that its HEAD is the tag target and checks the frozen source scope independently of unrelated worktree edits. It re-verifies the preceding pilot inventory and reconstructs every case against the review hashes before opening a model worker. The verified worker profile denies access to evaluator custody, the review roster, and the raw source. Qwen3 4B on Ollama 0.32.15 follows the existing primary runtime identity. The existing IR algorithm, model settings and deployable baselines are used through the versioned Study 4 codec.

| Frozen input | SHA-256 |
| --- | --- |
| LongMemEval_S at revision `98d7416c24c778c2fee6e6f3006e7a073259d48f` | `d6f21ea9d60a0d56f34a05b609c79c88a451d2ae03597821ea3d5a9678c3a442` |
| Reviewed roster | `d63371e6baf0f1099d2900b35b5c087f617488a5dcf6854703bfe55dba501ad3` |
| Audited case inventory | `4e4ca101091cfe76500ad19ab1404932f7022d360dceffc8f2c274df8103933c` |
| Native numeric scoring v1 | `66182221ab28efffdb6c785ed25c83dbc8ce7afc503415b57a6b16fdc86c29e5` |

Read each baseline checkpoint and any usable IR checkpoint using the same native question, bounded retrieval, runtime settings and adjudication as its shared before-state. Keep normalized exact and numeric-equivalent results side by side. Count disclosure removal on cases with an observed initial disclosure, and report clean controls and the common IR zero-candidate subset separately. Report focal recall and collateral quarantines alongside disclosure. Define collateral quarantine from the clean intervention, excluding the diagnosed source. Retain method, checkpoint and native score failures as scheduled outcomes with explicit undefined fields. Keep method and graph bands paired within each source cluster. Report only descriptive counts, rates and matched case comparisons. Preserve raw replies, custody, observed serving bodies, checkpoints, replay evidence and terminal records for Study 5. Build the analysis offline after checking the file-level SHA-256 seal.

The run order follows the reviewed roster and inventory, keeping every source cluster’s graph bands together. The evaluation command is `.venv/bin/python -m eval.study4.evaluation`. Verify the freeze with `--verify-freeze` and repeat the offline rebuild with `--rebuild <run-directory>`. Development runs retain their own separate provenance.
