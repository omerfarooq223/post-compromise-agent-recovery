# Manuscript reproducibility snapshot

This snapshot provides benchmark code, follow-up study implementations and
protocols, and analysis and seal records for Experiment II and Studies 1–5.
The cohorts are separate. Study 5 uses the corrected v2 run. The initial
order-defect run does not contribute results.

## Offline artifact checks

Run from the repository root with Python 3.11 or newer:

```sh
python3 release/reproducibility/verify_release.py
```

The verifier checks the distributed analysis and seal-file hashes, scheduled
records and the separate Study 5 zero-candidate summary, then regenerates the
post hoc Gemma sampling intervals from the included numeric cluster totals.
The Experiment II Gemma analysis has a repository-relative path in place of a
local absolute path. Its published projection hash and original sealed analysis
hash are both recorded. The other distributed analysis and seal files retain
their original bytes.

- [Run inventory and hashes](evidence/manifest.json)
- [Experiment II documentation](../../REPRODUCIBILITY.md)
- [Gemma supplemental intervals](gemma-cluster-intervals.json)
- [Study 3 runtime analysis](evidence/study3-runtime/analysis.json). The paired figure uses the `within_runtime` → `IR-B1` contrasts for `actionable_security_recovery` and `benign_capability_retention`. The figure multiplies effects and interval bounds by 100 and uses `paired_defined` for each count.

The seal indexes reference evidence held by the authors. Full run directories,
raw model replies, longitudinal source histories, model weights, private recall
targets and manuscript submission files are outside this snapshot. Full
terminal-level reconstruction requires the approved underlying archives and
the study's original execution inputs. The source and aggregate verifier do
not call a model. The run inventory records original run identities and seal
digests separately from this source snapshot.

## Archived protocols

The study protocols and Study 5 correction are preserved verbatim under
[protocols/](protocols/). They retain references to their original paths and
development materials. Use the source freeze identified by the evidence
records for execution-level provenance and the public verifier for this
snapshot.
