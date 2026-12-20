# Regenerate Experiment II Figures and Tables

Use Python 3.11 with Matplotlib in the project virtual environment. From the
repository root, run:

```sh
python -m release.reproducibility.verify_release
python -m release.reproducibility.generate_step12_assets
```

The presentation generator reads the three Experiment II analyses and their
distribution hashes from the [release inventory](evidence/manifest.json).
It writes figures and LaTeX tables under `build/step12/`. It uses the public
Gemma projection, which retains the analysis data and replaces an author-local
path.

The [historical Experiment I analysis and tables](experiment1-historical/) are distributed separately.
The Experiment I figure generator is `eval/generate_experiment1_figures.py` and uses
ReportLab and the macOS `sips` utility. Its output goes to `build/week7/figures/`.

See the [root reproducibility guide](../../REPRODUCIBILITY.md) for the published
snapshot and the scope of the offline verification.
