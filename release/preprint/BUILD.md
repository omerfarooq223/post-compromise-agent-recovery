# Build the final manuscript

This package is the canonical Step-14 manuscript source with its required
bibliography, vector figures, and generated table fragments.

## Required toolchain

Use a LaTeX installation containing `IEEEtran`, `graphicx`, `booktabs`,
`microtype`, and `hyperref`. The release-preparation machine had no LaTeX
compiler, so no final PDF is distributed from this package.

## Build command

```sh
latexmk -pdf -interaction=nonstopmode main.tex
```

Fallback:

```sh
pdflatex main.tex
bibtex main
pdflatex main.tex
pdflatex main.tex
```

The expected output is `main.pdf`. Inspect the build log for undefined
references/citations, missing figures, and overflow warnings before submission.
