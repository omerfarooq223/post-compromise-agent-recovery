# Benchmark v0.2 Decisions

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

## Step 3: Why provenance masking was deferred

Step 3 generates a complete base graph, and hidden `true_support_ids` match that
complete graph. At that stage it deliberately did not import or invoke
`benchmark.masking`: masking needed to create a detached view while retaining
the complete truth. Step 4 therefore adds masking after scenario validation,
without placing it inside the generator or changing Benchmark-v0.1 behavior.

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

## Step 4: Frozen masking reuse

`benchmark.v02.masking.apply_provenance_mask_v02` calls the existing
`benchmark.masking.select_hidden_edge_ids_v01` and
`realized_masking_percent` functions directly. The adapter supplies only the
complete edge sequence, stable base `graph_id`, frozen seed, and requested
percentage. It cannot inspect causal labels and introduces no ranking,
rounding, or scenario-aware selection rule.

## Requested versus realized loss

The v0.2 API accepts only 0, 25, and 60. Counts retain the v0.1 exact
round-half-up rule, while realized loss is `100 * masked / true`. Graphs have
20/21 edges in G1 or 40/41 in G2 depending on required archetype merges, so
requested and realized percentages are stored separately in
`ProvenanceMaskTruth` rather than silently equated.

## Nested masks

P25 is a subset of P60 for the same base scenario. The frozen algorithm already
implies this: both levels rank the same edges using the same loss-independent
`graph_id` and seed, then take different-length prefixes. Nothing was changed
to force nesting.

## Canonical instance identity

IDs use
`BV02-{canonical_template_id}-{scenario_id}-{graph_regime}-P{loss}-SEED{seed}`,
for example `BV02-F1-C1-S3-G2-P60-SEED22`. The template ID contains the family,
avoiding a redundant `F1-F1-C1` segment. Alias spellings are rejected and never
serialized.

## Construction-template assignment

The core matrix must remain 324 rather than expanding by four templates. For
each family, Step 4 linearizes scenario, regime, and seed in frozen order and
selects `(scenario_index * 6 + regime_index * 3 + seed_index) mod 4`.
Provenance loss does not affect assignment, so P0/P25/P60 share one base
scenario. Each construction template receives nine of the 36 base combinations
per family, or 27 manifest entries after loss levels. The policy is fixed
before results and cannot adapt to performance.

## Held-out exclusion

The canonical manifest uses construction templates only and marks every entry
`heldout=false`. Held-out materialization is a separate explicit single-case
API for structural testing, preventing reserved templates from entering the
core matrix or ordinary development by accident.

## Mask-truth boundary

`MaskedBenchmarkInstance.recovery_input()` returns only ordinary nodes and
surviving edges. Complete true provenance, masked identities, requested and
realized loss, and causal truth stay in `BenchmarkOnlyInstanceTruth`. Mask
identities are evaluation answers; exposing them would turn missing-lineage
reconstruction into a lookup.
