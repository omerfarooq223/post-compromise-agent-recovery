# Benchmark v0.2 Step-3 Generation Flow

## Entry point

`benchmark.v02.scenarios.generate_scenario` is the only public scenario
generation entry point.

```text
family_id + scenario_id + graph_regime + seed + optional template_id
    |
    v
scenarios._select_template
    |-- default: templates.get_construction_templates
    |-- explicit held-out: templates.get_heldout_templates + allow_heldout=True
    |-- identifier check: identifiers.resolve_template_id
    |
    v
graph.build_base_graph
    |-- construct exactly 24 (G1) or 48 (G2) neutral ArtifactNode records
    |-- add Experience -> Memory -> Skill -> optional Skill edges
    |-- add deterministic seeded safe branches and generic merge points
    |
    v
scenarios.generate_scenario archetype branch
    |-- S1 direct causal descendant
    |-- S2 delayed manifested descendant and latent carrier
    |-- S3 meaningful trusted/compromised merge
    |-- S4 deterministic representation transformation
    |-- S5 exposure-only branch plus separate causal branch
    |-- S6 mixed ancestry plus representation transformation
    |
    +--> VisibleScenarioGraph
    |      task content, nodes, complete visible edges, ordinary metadata
    |
    +--> HiddenScenarioTruth
           causal labels, true supports, exposure-only relationships,
           semantic intent, and invariant targets
    |
    v
scenario_validation.validate_generated_scenario
    |-- exact counts, legal types/transitions, no dangling edges, DAG
    |-- G1/G2 merge minimums and unrelated safe branches
    |-- canonical family/template ownership
    |-- S1-S6 causal and structural invariants
    |-- visible serialization leakage checks
    |
    v
GeneratedScenario
    |-- .visible_graph: complete unmasked base graph
    |-- .hidden_truth: evaluator-owned truth object
    `-- .recovery_visible_graph(): detached visible-only interface
```

## Future masking attachment point

Provenance masking will attach only after `GeneratedScenario` passes Step-3
validation. A future versioned adapter may take the complete
`VisibleScenarioGraph`, deterministically hide selected edges and revealing
metadata, and return a new detached recovery-visible graph. It must leave
`HiddenScenarioTruth` and the complete base graph unchanged and reuse the
frozen Benchmark-v0.1 selection rule. No masking adapter or loss level is
implemented in Step 3.

## Determinism

The only accepted seeds are 11, 22, and 33. Graph variation uses a local
`random.Random(seed)` instance, stable iteration order, sorted traversal where
order could otherwise vary, and SHA-256-derived neutral IDs. Regenerating the
same input tuple produces byte-identical Pydantic JSON.

