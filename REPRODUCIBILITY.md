# Reproducibility Guide

## What this release supports

The manuscript is based on sealed Experiment-II evidence: 1,944 primary-Qwen core cells, 324 Gemma IR robustness cells, and 3,888 Qwen held-out cells. Canonical frozen analyses and expected SHA-256 values are indexed in `release/reproducibility/EvidenceManifest.md`.

Ordinary reviewers do **not** need to rerun models or all 6,156 cells to verify the manuscript. Figure/table generation reads the sealed canonical analyses and validates their hashes first.

## Environment

Use Python 3.11 and the project virtual environment for repository tests. The presentation generator requires Python with Matplotlib and uses a noninteractive backend. The original model runtimes were Qwen `qwen3:4b-instruct-2507-q4_K_M` and Gemma `gemma3:4b`; weights are external runtime artifacts and are not redistributed here.

## Verify frozen evidence and regenerate presentation assets

From repository root:

```sh
MPLBACKEND=Agg MPLCONFIGDIR=/tmp python3 paper/figures/scripts/generate_step12_assets.py
python -m pytest tests/test_benchmark_v02_step9c.py -q
```

The generator creates five PDF/SVG figures in `paper/figures/step12/` and eight LaTeX fragments in `paper/generated/step12/`. It aborts if a canonical analysis hash differs from its frozen expected value.

## Build the manuscript

No LaTeX compiler was available on the release-preparation machine. On a LaTeX-capable machine, unpack `release/paper/` and run:

```sh
latexmk -pdf -interaction=nonstopmode main.tex
```

If `latexmk` is unavailable, run `pdflatex main.tex`, `bibtex main`, then `pdflatex main.tex` twice. The package contains all source inputs, figures, tables, bibliography, and a build guide; it excludes research logs.

## Deterministic analysis versus research execution

Deterministic readers, hash verification, and figure/table generation are safe release checks. Re-running Qwen, Gemma, EXT1, or Experiment III is neither required nor authorized for manuscript reproduction. Consult frozen protocols and closures in `benchmark/v02/` before any separately authorized future study.

## Manuscript follow-up evidence

The [manuscript reproducibility snapshot](release/reproducibility/StudyEvidence.md)
links the offline verifier, evidence manifest and supplemental Gemma analysis
for Experiment II and Studies 1–5.
