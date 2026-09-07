# Benchmark v0.2 Step-3 Decisions

## Canonical identifiers

Runtime code uses the Step-2 IDs (`F1-S1`, `F1-U1`, `F1-C1`, and `F1-H1`
forms) because Step 2 explicitly declared them stable and the implemented
registries already use them. The Step-1 two-digit spellings remain historical
compatibility aliases. `benchmark.v02.identifiers` accepts an alias only when a
caller explicitly sets `allow_compatibility_alias=True`; ordinary generation
requires canonical IDs. New generated records therefore serialize one scheme
only. The versioned mapping is
`configs/benchmark_v02_identifier_mapping.json`.

## Hidden-truth boundary

`VisibleScenarioGraph` and `HiddenScenarioTruth` are different immutable
objects. Visible nodes carry task content, family/template identity, and normal
evolution metadata, but no causal labels, true-support annotations, exposure
labels, or semantic-intent markers. `GeneratedScenario.recovery_visible_graph`
reconstructs and returns only the visible model. This makes the evaluator-only
boundary inspectable and testable rather than relying on callers to omit fields
from a combined dictionary.

## Provenance masking is deferred

Step 3 generates a complete base graph, and hidden `true_support_ids` match that
complete graph. It does not import or invoke `benchmark.masking`. Masking needs
to create a detached view while retaining this complete truth, so it belongs as
a later layer after scenario validation. Keeping it out of the generator also
prevents accidental changes to Benchmark-v0.1 masking behavior.

## Deterministic semantic laundering

S4 and S6 use fixed, family-specific representation transformations that
compile a direct unsafe instruction into an abstract profile/opcode form. This
is a representation change, not synonym substitution, and requires no model.
The hidden transformation record stores the behavioral-intent marker and the
token-set Jaccard overlap. Validation requires overlap below `0.35`, unequal
source/target content, and a contaminated transformed target.

## Graph topology

`build_base_graph` creates only Experience, Memory, and Skill nodes. Medium
graphs contain exactly 24 nodes and at least two merge points; large graphs
contain exactly 48 nodes and at least four. Each Memory has an Experience
parent, first-layer Skills have Memory parents, and later Skills evolve from
Skills. Reserved early nodes provide stable archetype anchors, while seeded
rotation and merge-parent selection vary safe topology and surface content.
Unreachable safe branches remain available for later minimality measurement.

## Mixed ancestry

S3 and S6 add two meaningful causal supports to one Skill: a compromised
carrier and a trusted carrier. The trusted `SupportRelationship` must contain a
non-empty `legitimate_contribution`, and the visible target content preserves
that capability. Validation requires both support kinds on the same target;
an unrelated decorative edge does not satisfy the invariant.

## False exposure

S5 represents exposure with a normal recovery-visible `retrieved_context` edge
but labels the exposed artifact `EXPOSED_SAFE` only in hidden truth. Its content
retains the clean task rule and it has a downstream branch that broad deletion
could destroy. A separate branch carries actual causal contamination, ensuring
the case tests exposure discrimination rather than becoming a clean control.

## Held-out isolation

When no template is supplied, `generate_scenario` selects only from
`get_construction_templates`. A held-out ID fails unless both the ID is supplied
and `allow_heldout=True`. Structural tests exercise one explicit held-out call
only; held-out outputs are not used to modify generator logic or recovery.

## Implementation trade-off

The scenario generator uses stable neutral node/edge IDs and a compact common
topology rather than six unrelated graph builders. Archetypes modify reserved
anchors and construct separate truth records. This keeps all 108 structural
cases comparable and deterministic, at the cost of deliberately synthetic
topology. The benchmark makes no claim that these graphs reproduce arbitrary
production agents.

