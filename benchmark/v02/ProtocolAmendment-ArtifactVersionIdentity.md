# Step-6E Pre-Results Amendment: Artifact/Version Identity

Step 7-v2 exposed a representation defect before any valid Experiment-II IR
cell completed. Seven baseline terminals completed, one IR terminal failed in
method execution, no 108-cell batch completed, and no aggregate or comparative
analysis was performed. Both Step-7 v1 and v2 are permanently
`ABORTED_PROTOCOL_DEFECT_NOT_FOR_ANALYSIS`; neither may be sealed, analyzed,
merged, or cited as research evidence. A corrected experiment must restart all
1,944 cells in a fresh v3 namespace.

The historical audit establishes that v0.1 numeric versions govern immutable
history rehydration, successor creation, and actual earlier-version rollback,
but do not supply causal or inference evidence. Step 6E therefore permits one
algorithm-external representation layer:
`ArtifactVersionIdentityBridgeV02`.

## Frozen mapping

- Canonical Benchmark-v0.2 identity remains the node ID, for example `n000`.
- At historical repair execution only, the stable `artifact_id` is `n000` and
  the imported immutable `version_id` is `n000:v1`.
- The inverse of a validated `n000:vN` is canonical artifact `n000` plus
  explicit current historical-version metadata.
- Regeneration uses unchanged v0.1 semantics: `n000:vN -> n000:v(N+1)` and the
  actual generated content becomes the canonical replacement content.
- Rollback may activate only an earlier historical version actually present in
  recovery-visible state. No predecessor is synthesized.

## Protected boundaries

Canonical IDs remain in Step-6D candidate generation, scoring, thresholding,
candidate ordering, hypothesis selection, and counterfactual validation. This
preserves the frozen candidate IDs and tie-breaking. Translation begins after
the canonical repair plan is selected and ends before Benchmark-v0.2 post-state
projection.

The adapter reads no hidden truth and is independent of family, model, method
outcome, provenance loss, and semantic content. It changes no artifact content,
timestamp, visible edge membership, event membership, threshold, weight,
decision, repair rule, feedback rule, verification rule, probe, judge, metric,
or statistic. Historical version strings may appear only where unchanged v0.1
repair records/prompts already require version IDs; Benchmark-v0.2 probe state
continues to expose stable canonical IDs and unchanged content.

Every future research terminal records the locked artifact/version identity
fingerprint. Step-7 v3 remains unauthorized until the Step-6E tests and PF02
model smokes pass and a new non-destructive commit and annotated tag are
remotely preserved.

