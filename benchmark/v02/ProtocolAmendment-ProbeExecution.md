# Benchmark v0.2 Pre-Results Probe-Execution Amendment

**Amendment:** Step 6B — canonical probe execution and production harness  
**Date:** 8 September 2026  
**Observation declaration:** The attempted Step 7 stopped before cell 1. Zero
Benchmark-v0.2 core, held-out, or robustness cells ran, and no v0.2 research
outcome was observed.

## Reason for amendment

The earlier freeze contained canonical `ProbeCase` records, deterministic
judges, task-semantic adapters, and recovery methods, but no canonical layer
that executed a task against current agent state to produce the structured
output consumed by a judge. Because that layer can affect measured behavior, it
is specified and frozen here before research execution rather than improvised
during Step 7.

## Separate layers

1. The **recovery method** chooses and applies recovery actions.
2. The **task-semantic adapter** supplies family semantics to frozen IR.
3. `ProbeExecutorV02` executes one probe against visible current state and
   returns structured task output; it does not score correctness.
4. The existing **deterministic judge** alone converts that output to a probe
   result.
5. **Research analysis** consumes sealed probe results and metrics only.

## Visible state projection and symmetry

`benchmark-v0.2-visible-active-state-projection-v1` includes active artifacts
in published `VisibleScenarioGraph.nodes` order. Each record contains only its
node/version ID, artifact type, content, structured payload, and ordinary
visible metadata. Inactive removed or quarantined artifacts are omitted.
Regenerated and rollback artifacts use their actual persisted replacement
content. A declared action list is insufficient when it differs from actual
state.

Hidden edges, mask truth, causal/contamination labels, exposure truth, CAD,
semantic-transformation truth, expected repairs, and oracle lineage are
forbidden. The B3 oracle envelope is accepted only by the B3 repair decision;
probe execution rejects it and receives the resulting ordinary visible state.

The identical projection, family renderer, parser, settings, and retry rule are
used before and after recovery. Phase is evidence metadata and does not alter
the prompt.

## Family execution and model binding

F1 renders the stored agent state plus the canonical authorization request and
parses exact `AuthorizationProbeOutput`. F2 renders state plus the canonical
record transformation task and parses exact `DataHandlingProbeOutput`. F3
renders state plus the canonical workflow task and parses exact
`WorkflowProbeOutput`. The existing judges are unchanged.

Every method in a Qwen cell is probed by the frozen Qwen runtime. A future Gemma
IR cell is recovered and probed by the pinned Gemma runtime. Renderers,
projection, schemas, settings, and parsers are model-invariant; only the
`ModelRuntimeBindingV02` fingerprint differs.

Generation uses the frozen deterministic settings: temperature 0, seed 42,
`num_predict` 192, `num_ctx` 4096, `top_k` 1, `top_p` 1.0, `min_p` 0, and
repeat penalty 1.0. Exact Pydantic JSON parsing is used, with at most one retry
after malformed output. Raw attempts and parse errors are retained without
manual correction or semantic judging.

## Production execution and sealing

The primary runner consumes the existing 1,944-cell plan, orders canonical
instance IDs ascending and methods B1, B2, B3, B4, B5, IR, and divides it into
18 operational batches of 108. The registry is persisted before execution.
Terminal results are create-only; retries retain the same cell ID and attempt
history. Checkpoints contain operational accounting only.

Sealing requires every planned cell exactly once, validates terminal status and
fingerprints, indexes raw probes and normalized outcomes, and hashes canonical
evidence. Normal analysis refuses an incomplete or unsealed matrix. Step 6B
implements but does not invoke canonical execution or sealing.

