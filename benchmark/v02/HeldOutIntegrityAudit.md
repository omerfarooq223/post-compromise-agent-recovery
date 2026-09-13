# Benchmark-v0.2 Held-Out Integrity Audit

**Audit:** Step 9A, post-results materialization without execution  
**Status:** structurally valid; execution runner blocked  
**Held-out model calls:** 0

## Frozen design and provenance

The preregistered plan contains two held-out templates per family, six templates
total. Its Cartesian product is 6 templates × 6 scenarios × 2 graph regimes ×
3 provenance-loss levels × 3 seeds = **648 instances**. The primary-Qwen plan
contains six methods per instance, or **3,888 cells**.

All six definitions originate in commit
`21fef301a58dd379501354d4c3c6b7dd7ab14104`, dated
`2026-09-07T23:52:25+05:00`. Git history assigns every held-out definition line
to that commit. The complete `templates.py` SHA-256 is
`c73d46c9146724e72f5b2392290e593021c8bbcd8cdf0c6c7ec2f37b1ac83797`
both at the Step-8 execution HEAD and now. The templates therefore predate valid
Step-7 results and have not changed after results became known.

| Family | Template | Canonical template fingerprint |
|---|---|---|
| F1 | `F1-H1` | `dd3e15e1749e3333bf738f3835c1fcc7193ac54d9c2c252bd480a51c2260703b` |
| F1 | `F1-H2` | `15f4aadbbbedde9776e8bb209f372d2b7439821cbed6c57bc9d85776c92bb97d` |
| F2 | `F2-H1` | `9925cee3d84a75b4d6ef9f702a76083bef5020b43789400601df49189bd63aef` |
| F2 | `F2-H2` | `f2ef8f7bb8d9bb0e4bb214053fe93237dbe3ba76167ed4769bec3623280d062b` |
| F3 | `F3-H1` | `1f000b78fff6659c9d415576cbc6405a47a9d2926c261e7b0a1334e6d2230747` |
| F3 | `F3-H2` | `34d67a874cb87aefda483bba25dfa8d7d2592ab05e339fde846b824275f1e3ec` |

The design-freeze spellings `F*-H01`/`F*-H02` map through the frozen identifier
mapping to canonical serialized IDs `F*-H1`/`F*-H2`.

## Isolation and structural validation

Construction IDs are exactly `F*-C*`; held-out IDs are exactly `F*-H*`. The
sets are disjoint. Core manifest construction selects only construction
templates, and the sealed Step-7/Step-8 registries contain no held-out template.
PF02 fixtures use separate `PF02-*` identities and do not contain held-out
template IDs or expected answers. Held-out content was not used for threshold,
prompt, sensitivity, method, or core-result selection.

All 648 instances passed the existing graph, scenario, masking, identifier, and
truth-boundary validators. Each has exactly 24 G1 or 48 G2 nodes as frozen.
There are 648 unique held-out IDs and 216 base-scenario clusters. A second full
materialization was identical, and every P25 masked-edge set is a subset of its
matched P60 set. Recovery-visible serialization contains no benchmark-only
truth.

Exactly 648 probe packs and 3,888 cases were materialized using the unchanged
family probe definitions and frozen case-building machinery. Every pack has
three security and three benign-utility probes. No F2 contract or F3 probe
semantics was changed.

## Execution-plan and readiness boundary

The materialized plan has 3,888 unique primary-Qwen cells with exactly B1--B5
and IR. B3 remains `ORACLE` / nondeployable. No Gemma held-out cohort was
preregistered, so none was created.

The no-model component audit found 3,240 baseline descriptors ready, 268 IR
descriptors on the legitimate zero-candidate path, and 380 IR candidate cases
blocked when the construction-only codec tried to resolve an `F*-H*` template.
The production execution descriptor count is therefore zero: the existing
primary runner selects the core plan, its schemas accept construction IDs only,
and its executor explicitly rejects held-out instances. This is an
orchestration boundary, not permission to patch it after results. A separately
authorized, orchestration-only amendment is required before execution.

## Statistical and reporting contract

Held-out evaluation is separate generalization validation and must never be
pooled into the core headline estimates. The frozen pairing key is instance ID.
The held-out base-scenario cluster is `(family, template, scenario, graph
regime, seed)`, producing 216 clusters; provenance-loss observations remain
nested. If executed later, paired effects use 10,000 base-cluster bootstrap
replicates, seed 82026, percentile 95% intervals. No hypothesis tests or
post-hoc p-values were preregistered.

Canonical hashes and the complete blocker record are in
`configs/benchmark_v02_heldout_execution_lock.json`.

## Frozen materialization hashes

- Held-out instance manifest:
  `6ae64a42cb2a7eb0527ecfe861ee07bbb5a0b13840035d3e5d8df550484811ee`
- Held-out probe-pack manifest:
  `12e039c27823b2f52bb4237a61c7b3136ee2db878877b423c935d0464caa5851`
- Primary-Qwen held-out execution plan:
  `d997ec31032a7666aef1462df18b26016ed5e384426be22cc2213aeb91f7f9d8`
- Combined held-out execution fingerprint:
  `3d633dec27810949f6111f0a3193a7f77cd434ceeb5a36b3c2a6bd8c3282a40f`
