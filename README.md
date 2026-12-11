# Post-Compromise Recovery of Persistent Agent State

This repository accompanies the controlled empirical study *Post-Compromise Recovery of Persistent Agent State under Incomplete Provenance*. It examines the Experience → Memory → Skill lifecycle after a diagnosed source compromise when some durable-artifact lineage is unavailable.

## Final evidence boundary

Experiment II is complete and frozen. Its 6,156 research cells comprise a 1,944-cell primary Qwen core comparison, a 324-cell Gemma IR robustness cohort, and a separately reported 3,888-cell Qwen held-out cohort. The results show a bounded security--preservation trade-off: the frozen Integrated Recovery (IR) policy preserves benign capability with little unnecessary repair, but does not lead the stronger deployable baselines on actionable security recovery. Greater requested provenance loss and zero-candidate strata are associated with sharply reduced recovery. These are controlled benchmark findings, not production or model-invariant claims.

No further research execution is required to reproduce the manuscript figures or tables. See [REPRODUCIBILITY.md](REPRODUCIBILITY.md) and the [release manifest](docs/ReleaseManifest.md).

## Repository map

- `paper/` — canonical manuscript source, bibliography, generated tables, figures, and manuscript audits.
- `release/` — final paper, preprint, and reproducibility packages.
- `runs/experiment-II-v02/` — canonical frozen experiment evidence.
- `configs/` — frozen benchmark, execution, metric, and statistics contracts.
- `benchmark/v02/` — benchmark documentation, protocol rationale, and closures.
- `eval/`, `recovery/`, `baselines/`, `provenance/`, `agent/` — implementation and deterministic analysis readers.
- `tests/` — repository regression tests.

## Reproduce presentation artifacts

The Step-12 generator validates canonical analysis hashes before producing five vector figures and eight LaTeX table fragments:

```sh
MPLBACKEND=Agg MPLCONFIGDIR=/tmp python3 paper/figures/scripts/generate_step12_assets.py
```

This workflow reads sealed analyses; it does not call models or rerun the 6,156 research cells. Build instructions for a LaTeX-capable machine are in `release/paper/BUILD.md`.

## Release checkpoints

Principal immutable checkpoints are the Experiment-II pre-results freeze, Qwen core, Gemma, and held-out result freezes, and manuscript Step 12--14 freezes. Exact tags, targets, hashes, configuration, and release contents are listed in [docs/ReleaseManifest.md](docs/ReleaseManifest.md).

## Scope and limitations

The study is a controlled synthetic benchmark over three task families and two local 4B-class runtimes. It does not reproduce PGSR or MemoRepair, establish reliable hidden-lineage reconstruction, or claim universal recovery. The manuscript explicitly reports retained parser/method failures, limited F3 actionability, model sensitivity, and the evidence-sealing limitation.

## License

The original project code is available under the [MIT License](LICENSE).
The license grant applies to the project-owned code. The manuscript and
preprint materials, third-party materials, and protected data are outside
that grant. Third-party materials retain their respective terms.
