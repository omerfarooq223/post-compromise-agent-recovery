# Step 13 Citation and Bibliography Audit

## In-text citation audit

Nine cited works were audited across four citation groups in `main.tex`. The frozen verified literature record is `research/literature/closest_work.csv`; no new web verification was required.

| Keys | Manuscript use | Audit result |
|---|---|---|
| `POISONEDEVOLUTION`, `EVOMAL`, `ZOMBIE`, `MEMSECBENCH` | Persistent memory/skill poisoning and delayed activation motivate the problem | supported by the verified threat/benchmark records; no recovery-efficacy claim attributed to them |
| `DGR`, `MEMAUDIT`, `REVISE` | Provenance-guided rollback, post-hoc auditing, and workflow revision are related systems | supported; wording remains broad and non-comparative |
| `MEMOREPAIR` | Complete-influence-provenance cascade repair and validated successor publication; no qualified reproducible comparison | supported by its verified record and the frozen external-baseline audit |
| `PGSR` | Execution-state unlearning with recorded runtime provenance, checkpoint/KV-cache restoration, and sanitized suffix replay; not reproduced here | supported by the verified primary-paper record; B3 explicitly remains distinct |

## Bibliography integrity

- All manuscript citation keys resolve to `references.bib`; no cited key is missing.
- No duplicate cited key, DOI, or arXiv identifier was found among the nine cited entries.
- The cited entries retain author, title, year, and arXiv URL metadata from the frozen literature audit.
- `references.bib` contains additional historical/background entries not cited by this reconstructed manuscript. They are not treated as evidence for any manuscript claim and need not be removed during this evidence audit.

## Positioning conclusions

PGSR was not executed, directly compared, or reproduced; its complete replay/provenance substrate is outside this benchmark's incomplete durable-artifact lineage setting. MemoRepair likewise was not reproduced or numerically compared. No citation supports an algorithmic-superiority, state-of-the-art, or direct-baseline claim.
