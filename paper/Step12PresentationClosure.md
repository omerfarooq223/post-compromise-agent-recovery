# Step 12B Presentation Freeze Closure

**Status:** `STEP12_PRESENTATION_COMPLETE`  
**Scope:** manuscript presentation and reproducibility only; no scientific execution occurred.

## Frozen input verification

| Cohort | Seal SHA-256 | Canonical analysis SHA-256 |
|---|---|---|
| Qwen core | `2dfdeee274cc213f3fbf3aded991eb926c00c318300c19833a4b4881cd2694b4` | `33e100b8563463aad8196f864ede56cd7b4554e6b3c02a176d07aec1d891888f` |
| Gemma IR | `78cca775be59b2c3414108f55528018c409316f509d1af5458d525a4acdd5903` | `7f17b71c3b79dd8f91445e2c9b311c14ad923318e397e30c2341b4291e350694` |
| Held-out Qwen | `77fe6484c4a7c993d1b7720650b42f6ec0d456bee00f8a53a8344b62b08f0306` | `d5863bcf7b81b15f3493beb508c49141629545953a8710a7a36c16dfc20e56df` |

The generator validates the three canonical analysis hashes before writing any asset. No seal, analysis, benchmark, method, metric, or statistical artifact was modified.

## Figure inventory

| File | Label / section | Evidence and metrics | Cohort | Formats / generator | Intended interpretation |
|---|---|---|---|---|---|
| `figure_1_provenance_loss` | `fig:provenance`, provenance boundary | Requested-loss stratified actionable recovery | Core and held-out Qwen, separate | PDF, SVG; `make_figures` | Descriptive degradation over requested loss; no pooling. |
| `figure_2_candidate_boundary` | `fig:candidates`, provenance boundary | Candidate-bearing/visible and zero-candidate actionable recovery | Core and held-out Qwen, separate | PDF, SVG; `make_figures` | Boundary association, not causal intervention. |
| `figure_3_core_tradeoff` | `fig:tradeoff`, core results | Actionable recovery and benign retention | Core Qwen | PDF, SVG; `make_figures` | Endpoint trade-off without ranking; B3 is oracle/nondeployable. |
| `figure_4_partial_generalization` | `fig:generalization`, held-out generalization | Actionable recovery, benign retention, unnecessary repair | Core and held-out Qwen, separate | PDF, SVG; `make_figures` | Partial generalization without pooled inference. |
| `figure_5_runtime_robustness` | `fig:runtime`, cross-model robustness | IR endpoints and retained terminal failures | Core Qwen IR and Gemma IR, separate | PDF, SVG; `make_figures` | Runtime robustness diagnostic, not model ranking. |

No PGSR or MemoRepair bars appear because neither was executed.

## Generated-table inventory

### Main text

| Fragment / label | Evidence and metrics | Caveats | B3 / undefined |
|---|---|---|---|
| `table_1_protocol.tex`, `tab:protocol` | Frozen protocol dimensions and cohort sizes | Core, Gemma, held-out separate | B3: no; undefined: no |
| `table_2_methods.tex`, `tab:methods` | Frozen method input/repair roles | B3 is descriptive oracle/nondeployable | B3: yes; undefined: no |
| `table_3_core_results.tex`, `tab:core` | Core method endpoints including residual attack | Defined actionable denominators | B3: yes, explicitly oracle; undefined: no |
| `table_4_core_effects.tex`, `tab:effects` | Paired IR-minus-deployable actionable effects and frozen 95% CIs | 108 base-scenario cluster bootstrap; B3 excluded | B3: excluded; undefined: no |
| `table_5_failures.tex`, `tab:failures` | Retained method/parse failures and concentration | Failures remain visible, not silently excluded | B3: no; undefined: no |

### Appendix

| Fragment / label | Evidence and metrics | Caveats | B3 / undefined |
|---|---|---|---|
| `appendix_family_results.tex`, `tab:family` | IR family actionable recovery | Cohort/model denominators differ; dash means no actionable denominator | B3: no; undefined: yes |
| `appendix_scenario_results.tex`, `tab:scenario` | IR scenario actionable recovery | Core and held-out remain separate | B3: no; undefined: no |
| `appendix_graph_results.tex`, `tab:graph` | IR graph-regime actionable recovery | Records the core/held-out graph reversal; no pooling | B3: no; undefined: no |

## Validation and closure audit

- Generator exited successfully after canonical-hash validation. Expected output inventory is exactly five PDF figures, five SVG figures, and eight `.tex` fragments.
- PDF/SVG writer metadata and generated identifiers make vector-file bytes unstable across regenerations; all eight generated table fragments were byte-identical, and figure reproducibility was verified through validated source data, unchanged plotting code, expected inventory, and visual-data audit rather than vector-binary identity.
- `NumberAudit-Step12.md`, `VisualAudit-Step12.md`, and `ClaimEvidenceMatrix.md` were rechecked against the canonical fields.
- Static LaTeX validation passed: brace/environment consistency, generated inputs, graphics paths, unique/resolved labels, bibliography keys, and obvious generated-table structure.
- `LATEX_COMPILER_UNAVAILABLE`: `latexmk`, `pdflatex`, `xelatex`, and `lualatex` are absent; none was installed.
- Evidence-preservation checks passed. `git diff --check` passed.

## Scope accounting

| Item | Count |
|---|---:|
| Research executions during Step 12/12B | 0 |
| Scientific code changes | 0 |
| Frozen evidence changes | 0 |
| Figures | 5 |
| Vector figure formats per figure | PDF and SVG |
| Generated table fragments | 8 |

The next authorized action is Step 13 claim/citation/evidence audit. This closure does not begin it.
