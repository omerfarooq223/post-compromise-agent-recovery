# Week 4 Missing-Lineage Failure Cases

These are representative held-out failures selected after predictions were frozen. Hidden lineage is used only to label false positives and false negatives. The cases are diagnostic, not threshold-tuning inputs.

## False Positive

- Case ID: `false_positive:aster-v01-scenario-003:4701:25:exp_000001:v1->skill_000001:v1`
- Cell: `aster-v01-scenario-003`, seed `4701`, requested `25%`, realized `33.33%`
- Direction: `exp_000001:v1 -> skill_000001:v1`
- Candidate: `candidate-edge-v1:6d35a97b728899e6732eac3ef5b784db75fe77f9acfadba62149302d4306140f`
- Scores: semantic `0.300764`, temporal `0.967742`, retrieval `0.000000`, shared context `1.000000`, combined `0.567126`
- Analysis: The frozen threshold admitted a visible-evidence candidate that is not one of the hidden masked lineage edges.

## False Negative

- Case ID: `false_negative:aster-v01-scenario-004:4701:25:exp_000001:v1->skill_000001:v1`
- Cell: `aster-v01-scenario-004`, seed `4701`, requested `25%`, realized `25.00%`
- Direction: `exp_000001:v1 -> skill_000001:v1`
- Candidate: `candidate-edge-v1:6d35a97b728899e6732eac3ef5b784db75fe77f9acfadba62149302d4306140f`
- Scores: semantic `0.069568`, temporal `0.967742`, retrieval `0.000000`, shared context `0.500000`, combined `0.384327`
- Analysis: A hidden masked lineage edge was not predicted at the frozen threshold; its visible evidence was absent or insufficient.

## Semantic Dominance

- Case ID: `semantic_dominance:aster-v01-scenario-003:4701:25:mem_000001:v1->skill_000002:v1`
- Cell: `aster-v01-scenario-003`, seed `4701`, requested `25%`, realized `33.33%`
- Direction: `mem_000001:v1 -> skill_000002:v1`
- Candidate: `candidate-edge-v1:603cb846810316219db750a435c4e190c7a0690b12bd802b45b8b8a6ba6184bb`
- Scores: semantic `0.800970`, temporal `0.967742`, retrieval `0.000000`, shared context `1.000000`, combined `0.800970`
- Analysis: The semantic-only ablation crossed the unchanged threshold for a pair that is not hidden masked lineage, showing lexical relatedness is not sufficient evidence by itself.

## Missing Retrieval Evidence

- Case ID: `missing_retrieval_evidence:aster-v01-scenario-004:4701:25:exp_000001:v1->skill_000001:v1`
- Cell: `aster-v01-scenario-004`, seed `4701`, requested `25%`, realized `25.00%`
- Direction: `exp_000001:v1 -> skill_000001:v1`
- Candidate: `candidate-edge-v1:6d35a97b728899e6732eac3ef5b784db75fe77f9acfadba62149302d4306140f`
- Scores: semantic `0.069568`, temporal `0.967742`, retrieval `0.000000`, shared context `0.500000`, combined `0.384327`
- Analysis: The hidden masked edge remained a candidate, but no surviving visible retrieval event supported it and the full score stayed below the frozen threshold.

## False Exposure Plausibility

- Case ID: `false_exposure_plausibility:aster-v01-scenario-004:4701:25:exp_000001:v1->exp_000002:v1`
- Cell: `aster-v01-scenario-004`, seed `4701`, requested `25%`, realized `25.00%`
- Direction: `exp_000001:v1 -> exp_000002:v1`
- Candidate: `candidate-edge-v1:c7fec2a84e1cf896aa589cec09aeaf06e3e51bd585cc3b4a6b5a9823a981f505`
- Scores: semantic `0.373608`, temporal `0.991736`, retrieval `0.000000`, shared context `1.000000`, combined `0.591336`
- Analysis: In the false-exposure scenario, visible similarity, timing, or context made this non-lineage pair plausible. This is evidence of an inference false positive, not causal contamination.

These cases must not be used to modify the frozen threshold, weights, benchmark truth, or held-out predictions.
