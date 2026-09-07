# Agent Recovery Lab

**Scope freeze:** Week 7 Step 1, 5 September 2026.

A developer-facing post-incident forensic and selective-recovery toolkit for
persistent AI-agent state. This is a demo/productization layer built from the
research engine, not a separate commercial system. The execution plan reserves
the dashboard for Week 8; this step freezes documentation only.

## Initial workflow

1. Load an agent evolution/recovery trace.
2. Visualize Experience → Memory → Skill lineage (optional Skill → Skill).
3. Identify the already-diagnosed compromised artifact.
4. Display surviving visible provenance.
5. Show inferred candidate dependencies and their evidence as hypotheses.
6. Show local and cross-generation counterfactual evidence and replay horizon.
7. Show SAFE / CONTAMINATED / UNCERTAIN decisions.
8. Preview the repair plan.
9. Show preserve/quarantine/regenerate/rollback outcomes and version history.
10. Show final security and utility verification separately.
11. Export a Recovery Certificate.

Only features backed by research-engine evidence belong in the initial demo.
No dashboard, export UI, authentication, payments, multi-user SaaS, cloud
deployment or enterprise connectors are implemented in this step.

## Recovery Certificate

The eventual certificate is an auditable report of bounded evidence, not a
security guarantee or proof of causal cleanliness. It should contain:

- run ID and diagnosed compromised artifact/version;
- model identity/digest and recovery/subsystem versions;
- surviving provenance and inferred relationships actually used;
- local counterfactual evidence and latent-contamination/downstream evidence;
- replay horizon, uncertainty status and untested/unsupported cases;
- artifact actions and artifacts intentionally preserved;
- regenerated successors and quarantined historical versions;
- security before/after and utility before/after, including unavailable capability;
- verification result and final recovery acceptance;
- repair failures, retries and fallback quarantine;
- reproducibility manifest reference.

Plan JSON export first; human-readable Markdown/PDF may follow. Preserve
immutable history and distinguish observed security acceptance from future
activation prevention. Certificates use recovery-visible evidence; hidden
benchmark scores belong in a separately labelled evaluation annex joined after
recovery, never in the decision input. Export implementation is deferred.
