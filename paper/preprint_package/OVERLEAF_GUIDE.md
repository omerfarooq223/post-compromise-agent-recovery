# Overleaf upload guide

1. In Overleaf, choose **New Project → Upload Project** and upload `preprint_overleaf_package.zip`.
2. Confirm that `main.tex` is the root document. If needed, use **Menu → Main document → main.tex**.
3. Choose **Menu → Compiler → pdfLaTeX**, then recompile.
4. If old output appears, choose **Recompile from scratch** or clear cached files.
5. Confirm that the bibliography and all six figures appear, then compare the result with `preprint_final_qa.pdf`.

## Troubleshooting

### Missing package

Confirm that Overleaf supports the package. Remove an unnecessary exotic package or include a legitimately required local `.sty` file.

### Missing image

Confirm that the file is in the ZIP and that its relative path and capitalization match. Overleaf paths are case-sensitive.

### Bibliography issue

Confirm that `references.bib` is at the project root, check citation-key spelling, and run a full recompile.

### Font issue

Keep standard LaTeX fonts and avoid local system fonts with pdfLaTeX.

### Figure mismatch

Confirm the exact packaged figure, rebuild from scratch, and compare its checksum with the package manifest.
