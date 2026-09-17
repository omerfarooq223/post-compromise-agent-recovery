# Step 14 Refinement Plan

## Format constraints

- Canonical template: `IEEEtran` journal class, two-column journal layout, IEEE bibliography style, standard `\appendix` mechanism.
- No target venue/FYP page limit or compiled page count is documented. The template and title are therefore retained.
- `LATEX_COMPILER_UNAVAILABLE`; refinement will use static validation only.

## Diagnosed presentation issues and actions

| Area | Issue | Refinement action |
|---|---|---|
| Abstract/introduction | Accurate but dense; core trade-off appears late | Compress the study inventory and foreground the security--preservation finding |
| Threat model/methods | Method descriptions were uneven and the hidden-truth boundary could be more prominent | Give each baseline comparable information/repair scope and explicitly isolate B3 |
| Benchmark/protocol | Inventory prose repeated Table 1 | Move inventory detail to the table; explain why the dimensions and denominator rules matter |
| Results | Cross-model evidence preceded held-out evidence; core trade-off figure was not introduced in prose | Order core, provenance/candidates, held-out, cross-model, failures and link each presentation asset in narrative |
| Discussion/limitations | Findings and limitations were compressed into dense paragraphs | Use conceptual paragraphs and grouped validity limits without removing any Step-13 caveat |
| Appendix/reproducibility | Appendix title was generic | Name the stratified appendix and make reproducibility information useful rather than hash-heavy |

## Boundary

Only presentation, transitions, terminology, and structural ordering will change. Frozen metrics, numerical values, statistics, figures/table data, evidence strength, citations, and novelty boundaries will not change. The Step-13 open issue (no TeX compiler) remains unresolved.
