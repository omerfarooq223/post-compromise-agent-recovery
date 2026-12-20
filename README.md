# Post-Compromise Recovery of Persistent Agent State

This repository accompanies *Post-Compromise Recovery of Persistent Agent State under Incomplete Provenance: A Controlled Empirical Study*. It examines how much safe functionality can be recovered after a compromised source has been identified and some lineage records are missing.

## Study scope

Experiment I is historical Benchmark-v0.1 evidence. Experiment II provides the main comparison and reports its 6,156 cells in three separate cohorts: 1,944 primary-Qwen core cells, 324 Gemma IR robustness cells, and 3,888 Qwen held-out cells. Source isolation leads Integrated Recovery (IR) on actionable recovery in the primary core comparison. The paper reports security, benign retention, and repair cost separately.

Studies 1–5 are separate, completed evaluations. They examine IR parameter sensitivity, the effects of visible evidence and abstention policy, larger runtimes, wider LongMemEval-derived archives, and follow-up disclosure and recall after ordinary archive activity. Their designs and limitations are documented in the [release study index](https://github.com/omerfarooq223/post-compromise-agent-recovery/blob/v1.0.0/release/reproducibility/StudyEvidence.md). Experimentation for this manuscript is closed.

## Find the source and evidence

- The paper cites the [v1.0.0 reproducibility snapshot](https://github.com/omerfarooq223/post-compromise-agent-recovery/tree/v1.0.0). See the [release manifest](docs/ReleaseManifest.md) and [reproducibility guide](REPRODUCIBILITY.md) for verification and access details.
- Browse the [benchmark configurations](configs/), [evaluation code](eval/), and [regression tests](tests/). The [run inventory](release/reproducibility/evidence/manifest.json) lists the released analyses, evidence seals, and source run IDs.
- [AGENTS.md](AGENTS.md) gives current repository instructions. The [research contract](research_contract.md) records the original scope and amendments. The completed follow-ups use separately frozen protocols.

The release licenses project-owned code under [MIT](LICENSE). The manuscript, third-party materials, and protected data remain outside that grant.
