# Manuscript v0.1 build and editorial handoff

## Source and build

The manuscript is publication-neutral LaTeX (`article`, A4, 11 pt, two columns). No conference template, author identity, affiliation, funding acknowledgment, or submission destination is invented.

From the repository root, using the project Python environment:

```sh
source .venv/bin/activate
python paper/generate_manuscript_assets.py
cd paper
tectonic main.tex
```

Tectonic automatically runs the bibliography and resolves references. Alternatively, a standard TeX installation can use:

```sh
cd paper
pdflatex main.tex
bibtex main
pdflatex main.tex
pdflatex main.tex
```

The generator reads only frozen CSV/JSON summaries and writes `generated/metrics.tex` and `generated/tables.tex`. It does not invoke recovery, benchmark generation, analysis resampling, a model, or experiments. Existing figure PNGs are used directly. Compilation requires no files under `runs/`, private evidence paths, external application accounts, or live model service. A first Tectonic build may fetch standard TeX packages.

## Assembly scope

- Selected title: **Post-Compromise Recovery of Self-Evolving Agent State Under Incomplete Provenance: A Controlled Empirical Study**. Two alternatives are preserved in comments and the outline.
- Abstract: 182 whitespace-delimited words after numeric macro expansion; hyphenated terms count as one word.
- Three principal empirical contributions; recovery architecture remains the studied system.
- Five generated tables, five unchanged scientific result figures, one vector architecture overview, and 24 verified references.
- Local baseline policies are not representations of external systems. The bibliography does not invent acceptance or proceedings metadata.
- Historical baseline rows are a separately verified reproduction. Proposed evidence uses the canonical-v2 lock.
- `AGENTS.md`, research contract, claim registry, historical closeouts, algorithms, configurations, all final source tables/figures, and project dependencies remain unchanged.
- No Ollama, new experiments, product development, branch, commit, upload, or submission.

## Editorial items before submission

1. Confirm author order, affiliations, contact details, acknowledgments/funding, and any institutional disclosure. The author block is deliberately empty; no identity has been fabricated.
2. Pay particular attention to the operational metric clarification in Section 6.3: the final collector includes unchanged passing states at method boundaries, whereas the initial protocol described completed recovery. The draft discloses this difference and separates acceptance/completion. No result or historical protocol was rewritten.
3. Confirm the intended public evidence/release location before inserting a data/code availability URL. The paper is self-contained for compilation but does not claim raw runs are already publicly archived.
4. Final editorial QA should review flow, citation attribution, and the narrowed contribution framing. AEGIS capability overlap is substantial; no definitive priority relationship or independently reproduced external efficacy is asserted.

No new experiment is needed to write the current bounded claims. The manuscript is an editorial draft, not a submitted preprint.

## Build and QA record

Assembly completed 2026-09-07 against the 2026-09-06 evidence/claim freeze. The manuscript date denotes that freeze.

- Compiler: official standalone Tectonic 0.17.0, temporary installation outside the repository; standard TeX bundle v33. TeX, BibTeX and cross-reference reruns completed.
- Final build: 17 pages, 18 bibliography entries; no missing citations/references, bibliography warnings, or overfull boxes. Four minor underfull-box warnings remain at source paragraphs ending near lines 53, 63, and 101 (badness 1215, 1194, 1436, 1048); visual review found no clipping or overlap.
- All 17 pages visually inspected; affected figure pages rechecked after replacing PDF inclusions with the unchanged PNG exports. The PDF figure exports lost some ticks/legends in rendering; PNGs retain those details. Frozen originals were not changed. The 720 × 432 figure resolution is adequate for this editorial draft; vector-export quality remains a possible final publication-polish item.
- Table inputs, figure captions, bibliography keys, macro expansion, exact model digest/settings, outcome counts, pooled/macro denominators, and source assets checked. Five tables and 50 macros regenerate identically. Abstract is 182 words after macro expansion.
- Project Python 3.11.16: `python -m pytest` — 688 passed. `git diff --check` — PASS. No new dependency or experimental changes.

## Step 4 final QA and package record

Final editorial QA completed 2026-09-07. The research decisions remain `PROCEED WITH NARROWED CLAIMS`, `SUBMIT CURRENT PAPER`, and `HIGH` novelty risk. The current-security definition now explicitly states that 90.67% is neither a completed-recovery rate nor a causal-contamination identification rate. Completed, boundary, accepted, rejected, and infrastructure outcomes are distinguished in the experimental setup. The prose SAFE rule was corrected to match the frozen implementation; no implementation or result changed.

EvoUndo v1 was added as verified adjacent work. All 18 bibliography URLs were rechecked: 16 arXiv pages and the pinned AEGIS repository responded; the Preprints.org download blocked the automated request but remains verified from the previously inspected local full text and literature audit. Citation keys and bibliography entries match one-to-one, with no unused entry.

The final PDF is `preprint_final_qa.pdf` (17 A4 pages; SHA-256 `186f00874e2f74cc3ed50ab954f0c6154cb02322313d50211254b37eb8b7fa06`). All pages were rendered and inspected after the final edits. The source-only package contains nine files and compiles independently to 17 pages using the cached standard TeX bundle. Its per-file SHA-256 manifest is `preprint_package.sha256`. No absolute local path occurs in the paper source or package.

**PREPRINT QA: READY FOR HUMAN REVIEW.** It is not ready for submission until the unchecked author, disclosure, category, archive-location, co-author, and supervisor items in `preprint_submission_checklist.md` are resolved.

## Focused presentation-improvement pass

The manuscript was converted to a neutral A4 two-column `article` layout without adopting a conference class. Four wide scientific tables and the architecture/recoverability figures use two-column floats; smaller figures and the failure table remain readable without changing values. A deterministic vector architecture figure now separates benchmark truth, recovery-visible evidence, the implemented recovery stages, the one-generation validation boundary, and evaluation metrics.

Six sources already verified during the novelty-extension gate were integrated into a bounded-validation/evidence-limits subsection, increasing the bibliography from 18 to 24 entries. Citation resolution and one-to-one use checks pass. The independent source package includes the architecture PDF and compiles without files outside the package.

Final focused-pass build: 14 A4 pages; no missing citations/references, bibliography errors, overfull boxes, clipped floats, or overlapping content. Narrow-column prose and code-like identifiers produce harmless underfull-box warnings. Every page was rendered and visually inspected. The final PDF SHA-256 is `958959e2078df89257d64fc216cde4959d81feff581b6e60c236bd430a8aece2`; the package-manifest SHA-256 is `f814b76f31608bcbd41957736d3986be4db9f15a03db768be94ae5c857a39004`. Scientific source data, metrics, algorithms, configurations, conclusions, and the narrowed claim decision remain unchanged.

## Final manuscript-quality and packaging pass

Completed 2026-09-07 from the frozen Week-7 evidence. `AGENTS.md`, `research_contract.md`, algorithms, configurations, metrics, experiments, and scientific figure data remain unchanged.

- Author block: Muhammad Umar Farooq, Hasaan Ahmad, and Shaista Habib; shared Department of Artificial Intelligence, University of Management and Technology, Lahore, Pakistan affiliation; individual supplied email addresses. The spelling `Hasaan Ahmad` corrects the `Hasaan Ahnad` typo in the original QA prompt.
- Disclosure: an unnumbered `AI-Assistance Statement` appears between Ethics and the Conclusion and states that AI-based language tools improved clarity/readability while the authors retain responsibility.
- Bibliography: 24 to 31 entries. Seven cited additions cover persistent agent memory/skills, memory poisoning, agent-security benchmarking, dependency-guided selective re-execution, and provenance granularity. Primary arXiv or official USENIX records were used; no padding, fabricated venue, uncertain DOI, duplicate, unresolved citation, or unused entry remains.
- Related Work: added bounded context for persistent-state designs, established memory-poisoning attacks/benchmarks, systems recovery, and provenance-capture granularity. The three narrowed headline contributions and HIGH novelty-risk position are unchanged.
- Architecture source: corrected the optional Skill-to-Skill loop, removed a connector that crossed scenario labels, exposed the evaluation-only truth boundary, listed all four repair actions, and retained the exactly-one-generation limit and at-most-one feedback pass. The regenerated vector PDF was inspected directly at high zoom.
- Layout: retained neutral A4 11-point two-column `article`; removed an unnecessary float barrier, tightened bibliography leading, and balanced the fixed 31-entry final page. All five result figures, five tables, equations, title/author region, and all 15 pages were visually inspected. The wide table page is retained as a readable data page; no blank page, clipping, overlap, missing glyph, broken reference, or content outside margins was found. Underfull narrow-column warnings are visually harmless; there are no overfull boxes.
- Build: clean manuscript build PASS and clean source-package build PASS with Tectonic 0.17.0 and the cached standard TeX bundle. The source is configured for standard pdfLaTeX on Overleaf; a standalone local `pdflatex` binary was unavailable, so the final Overleaf-side pdfLaTeX recompile remains a human upload check.
- Validation: project Python 3.11.16, `python -m pytest` — 688 passed; `git diff --check` — PASS; ZIP integrity, package checksums, citation resolution, unused/duplicate-reference scans, absolute-path scan, claim-language review, and numeric audit — PASS.
- Outputs: `preprint_final_qa.pdf`, 15 A4 pages, SHA-256 `47ef131c04a6cfcca2518c346adb9c0e190de33655e54cc901424975b9482ac6`; `preprint_overleaf_package.zip`, SHA-256 `30331e5a551d8dab1139509579c577b2d715b492e162a2971cc17c47e591218c`. The package contains root `main.tex`, root `references.bib`, the Overleaf guide, two generated TeX files, five result PNGs, and one vector architecture PDF. It contains no raw evidence, cache files, build auxiliaries, absolute local paths, or Git metadata.

**CLAIM AUDIT: PASS. NUMERIC AUDIT: PASS. READY FOR HUMAN REVIEW / ARXIV SUBMISSION PREPARATION.** No upload, submission, or public release occurred.
