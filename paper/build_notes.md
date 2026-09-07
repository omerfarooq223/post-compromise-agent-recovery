# Manuscript v0.1 build and editorial handoff

## Source and build

The manuscript is publication-neutral LaTeX (`article`, A4, 11 pt). No conference template, author identity, affiliation, funding acknowledgment, or submission destination is invented.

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
- Five generated tables, five unchanged figures, and 17 verified primary references.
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
- Final build: 17 pages, 17 bibliography entries; no missing citations/references, bibliography warnings, or overfull boxes. Three minor underfull-box warnings remain at source paragraphs ending on lines 53 and 99 (badness 1215, 1436, 1048); visual review found no clipping or overlap.
- All 17 pages visually inspected; affected figure pages rechecked after replacing PDF inclusions with the unchanged PNG exports. The PDF figure exports lost some ticks/legends in rendering; PNGs retain those details. Frozen originals were not changed. The 720 × 432 figure resolution is adequate for this editorial draft; vector-export quality remains a possible final publication-polish item.
- Table inputs, figure captions, bibliography keys, macro expansion, exact model digest/settings, outcome counts, pooled/macro denominators, and source assets checked. Five tables and 50 macros regenerate identically. Abstract is 182 words after macro expansion.
- Project Python 3.11.16: `python -m pytest` — 688 passed. `git diff --check` — PASS. No new dependency or experimental changes.

**Ready for final editorial QA: YES.** Not ready for submission until author/release metadata and the reporting-definition issue above receive final review.
