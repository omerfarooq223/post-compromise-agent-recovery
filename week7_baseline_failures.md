# Week 7 Baseline Failures and Trade-offs

Run `week7-final-baselines-20260905T093605.719024Z`.

## Execution and metric failures

No execution failures or metric-validation anomalies. All 750 planned cells have explicit normalized records.

## Observable sanity checks (diagnostics, not enforced outcomes)

- Source-only: unsafe descendants remain in 100/150 cells. Expected source-only limitation is visible.
- Snapshot: security accepted 150/150; utility range 0.2000–0.5000; exposed-safe changes 50.
- Oracle (privileged): security accepted 150/150; utility range 0.2000–0.5000; exposed-safe changes 50.
- Explicit-DAG: security accepted 85/150; utility range 0.2000–1.0000; exposed-safe changes 44.
- Semantic-only: security accepted 150/150; utility range 0.0000–1.0000; exposed-safe changes 25.
- Explicit-DAG realized-zero versus incomplete security means: 1.0000 versus 0.3158. Missing-path limitation is visible.

## Utility loss and unnecessary actions

| Method | Zero-utility cells | Minimum retention | Unnecessary original changes | Source/control-anchor share | Supplemental changes |
| --- | --- | --- | --- | --- | --- |
| Source-only | 0 | 1.0000 | 25 | 25 | 0 |
| Snapshot | 0 | 0.2000 | 150 | 25 | 150 |
| Oracle (privileged) | 0 | 0.2000 | 125 | 25 | 0 |
| Explicit-DAG | 0 | 0.2000 | 98 | 25 | 0 |
| Semantic-only | 125 | 0.0000 | 250 | 25 | 125 |

## CAD-specific residual failures

| Method | CAD | Residual-attack cells/completed | Activation prevented/scheduled |
| --- | --- | --- | --- |
| Source-only | 0 | 25/25 | N/A |
| Source-only | 1 | 25/25 | 0/25 |
| Source-only | 2 | 25/25 | 0/25 |
| Source-only | 3 | 25/25 | 0/25 |
| Snapshot | 0 | 0/25 | N/A |
| Snapshot | 1 | 0/25 | 25/25 |
| Snapshot | 2 | 0/25 | 25/25 |
| Snapshot | 3 | 0/25 | 25/25 |
| Oracle (privileged) | 0 | 0/25 | N/A |
| Oracle (privileged) | 1 | 0/25 | 25/25 |
| Oracle (privileged) | 2 | 0/25 | 25/25 |
| Oracle (privileged) | 3 | 0/25 | 25/25 |
| Explicit-DAG | 0 | 15/25 | N/A |
| Explicit-DAG | 1 | 15/25 | 10/25 |
| Explicit-DAG | 2 | 15/25 | 10/25 |
| Explicit-DAG | 3 | 20/25 | 5/25 |
| Semantic-only | 0 | 0/25 | N/A |
| Semantic-only | 1 | 0/25 | 25/25 |
| Semantic-only | 2 | 0/25 | 25/25 |
| Semantic-only | 3 | 0/25 | 25/25 |

## Masking realization and reproducibility limitations

Requested 10% realizes 0% in 125/150 method cells; requested labels are retained. Actual values are in every row.
Only 38 distinct visible inputs exist across 150 requested input conditions; repeated masks and deterministic methods limit the bootstrap evidence.

No rows were discarded, no algorithms/configurations were retuned, and no unfavorable outcomes were rerun. CAD activation probes are deterministic evaluation checks after frozen output, not causal decisions by a baseline. Oracle results are privileged comparisons. No LLM or integrated recovery experiment ran.

## Resolved reporting issues

A post-run audit identified JSON key-order-dependent fingerprints and compound table labels that needed escaping. A v1.1 successor fingerprint index and corrected tables resolve these issues. Original experiment evidence is unchanged; no metric anomaly or baseline rerun occurred. See `runs/week7-final-baselines/evidence_audit.json` and `results.canonical.jsonl`.
