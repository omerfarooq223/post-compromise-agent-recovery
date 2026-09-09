# Historical Experiment-I Artifact/Version Identity Audit

Step 7-v2 stopped at
`E2-PRIMARY-BV02-F1-C1-S1-G1-P0-SEED11-IR` before any valid
Benchmark-v0.2 IR cell completed. The failure occurred when the unchanged v0.1
repair executor passed canonical node IDs such as `n000` to
`ArtifactLifecycle.from_artifacts`, whose historical grammar is
`<artifact_id>:v<positive integer>`. No aggregate or comparative Experiment-II
result was inspected. Step-7 v1 and v2 are excluded diagnostic runs.

This audit inspected the authentic Experiment-I implementation, schemas,
fixtures, tests, frozen hashes, and the 900 surviving Week-7 recovery cells on
the original experiment machine. No historical source or evidence was changed.

## Historical contract

- `Experience`, `Memory`, and `Skill` store both a stable `artifact_id` and an
  immutable `version_id`, plus `created_at`. There is no separate persisted
  integer field or mutable current-version marker. The current version is the
  latest consecutive member of an artifact's lifecycle history.
- `ArtifactLifecycle._parsed_version` is the exact validator. It requires the
  regular expression `re.escape(artifact_id) + r":v([1-9]\d*)"`.
- Rehydration groups snapshots by `artifact_id`, sorts by the parsed positive
  number, requires the complete consecutive sequence from v1, and rejects type
  changes. Initial artifacts created by the lifecycle always begin at v1.
- `artifact_id` identifies one evolving artifact across versions.
  `version_id` identifies one immutable snapshot. Provenance edges, evolution
  events, recovery-visible membership, repair targets, active/quarantined
  partitions, and verification records refer to `version_id`.
- Graph traversal and counterfactual selection treat version IDs as opaque node
  keys. Candidate inference uses content, `created_at`, visible retrieval
  evidence, and task/episode membership. The numeric suffix is not parsed as a
  feature and does not enter the weighted score or threshold.
- Candidate tie-breaking hashes the complete opaque parent/child version IDs.
  Benchmark-v0.2 must therefore retain canonical IDs throughout the already
  frozen Step-6D candidate path; translating before inference could change a
  tie and is prohibited.
- Repair selection parses the numeric suffix only when allocating a successor.
  A target must be the latest visible version and regeneration proposes vN+1.
  `ArtifactLifecycle.create_new_version` then creates that exact successor from
  the latest immutable snapshot.
- Rollback never creates a predecessor. It can activate only a distinct earlier
  safe version already present in the visible state. Snapshot baseline B2 is
  different: it uses `created_at` as a global cutoff and does not parse version
  numbers.
- Verification evaluates active immutable versions. Feedback parses version
  numbers only to allocate the next successor for an active residual target.
- Historical fixtures enter with v1 artifacts. Authentic Week-7 evidence
  contains v2 successors from regeneration (201 cells recorded one regeneration
  and 16 recorded two); all 900 cells recorded zero rollback actions. Thus v2
  is an observed successor identity, while rollback remains supported and
  tested but was not selected in the final historical matrix.

## Scientific conclusion

The positive version number has real bookkeeping and state-transition meaning,
but it is not latent causal evidence and is not an inference, ranking, temporal,
counterfactual, or task-semantic feature. Benchmark-v0.2 exposes one immutable
snapshot per canonical node and no earlier version of that same canonical
artifact. It is therefore loss-preserving to import each recovery-visible node
as the first detached historical version:

`canonical n000 -> historical artifact_id n000 -> historical version_id n000:v1`.

This mapping uses recovery-visible identity only. Regeneration retains `n000`
and advances to `n000:v2`. An inverse projection maps both historical snapshots
to stable canonical artifact `n000`, records the active historical version, and
uses the active replacement's actual content. A rollback can occur only if an
earlier version is genuinely present; the bridge never fabricates `v0` or a
clean predecessor.

The mapping is scientifically neutral only at the repair boundary. Canonical
IDs remain unchanged for Benchmark-v0.2 manifests, graphs, candidate inference,
counterfactual evidence, probes, metrics, hidden truth, and result indexing.

