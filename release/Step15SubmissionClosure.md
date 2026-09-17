# Step 15 Submission Closure

**Pre-commit status:** `STEP15_SUBMISSION_PACKAGE_COMPLETE`

## Deliverables

| Deliverable | Path / status |
|---|---|
| Canonical manuscript source | `paper/main.tex` |
| Final PDF | `FINAL_PDF_PENDING_EXTERNAL_LATEX_BUILD` |
| Paper source package | `release/paper/` |
| Preprint source package | `release/preprint/` |
| Source archive | `release/paper-source.tar.gz` |
| Reproducibility package | `release/reproducibility/` |
| Release configuration | `release/ConfigurationSummary.md` |
| Version index | `docs/ReleaseManifest.md` |
| Checksums | `release/SHA256SUMS` |

## Build instructions

On a LaTeX-capable machine, run `latexmk -pdf -interaction=nonstopmode main.tex`
inside `release/paper/` (or the documented fallback). Inspect the resulting PDF
and update the submission checklist before human submission. No fake PDF is
included in this release.

## Integrity and validation

- Canonical Qwen core, Gemma, and held-out seals/analysis hashes were reverified.
- Release package paths, manuscript inputs, bibliography keys, and figure/table
  references were statically validated.
- No research execution, scientific-code change, frozen-evidence change, metric
  change, statistical-plan change, or IR-settings change occurred.
- Full repository suite passed: 1,340 tests. Release validation results are
  recorded in `release/FinalQualityAudit-Step15.md`.

## Human-only final tasks

Build and visually inspect the PDF; approve author/institutional metadata;
choose a repository license if public release is intended; and submit/upload only
through separately authorized university or preprint workflows.
