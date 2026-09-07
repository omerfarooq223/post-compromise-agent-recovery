# Preprint manuscript

**Title:** Post-Compromise Recovery of Self-Evolving Agent State Under Incomplete Provenance: A Controlled Empirical Study

**Status:** Final QA build prepared for human review. It has not been submitted. The source uses a neutral A4 two-column `article` layout rather than a venue template.

## Build

From `paper/preprint_package/`:

```sh
tectonic main.tex
```

A standard TeX installation may instead run:

```sh
pdflatex main.tex
bibtex main
pdflatex main.tex
pdflatex main.tex
```

The package contains `main.tex`, `references.bib`, the concise Overleaf guide, two generated table/macro files under `generated/`, five referenced PNG result figures, and the vector architecture overview under `figures/`.

The tables and numeric macros were generated from frozen Week-7 summaries. The research repository retains the generator, frozen summaries, claim audit, and literature audit. The submission package intentionally excludes raw experiment records and internal notes. A public code/evidence archive is not asserted until the team confirms a stable release location.

Research decision: `PROCEED WITH NARROWED CLAIMS`. Extension gate: `SUBMIT CURRENT PAPER`. Novelty risk remains `HIGH`.

This controlled synthetic research prototype is not production-ready and does not provide a universal recovery or safety guarantee.

Final manuscript QA: 15 A4 pages and 31 verified, cited references. The clean source package builds independently with the local Tectonic toolchain and targets pdfLaTeX in Overleaf. The correct author spelling is **Hasaan Ahmad**.
