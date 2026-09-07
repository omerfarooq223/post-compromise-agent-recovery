# Benchmark v0.2 Statistical Analysis Plan

Status: pre-result frozen; no experiment has been run.

The unit retained on disk is the raw probe result. Instance-level results retain all twelve before/after probe references and their base-scenario cluster. Pooled summaries are invalid without both layers.

The base-scenario cluster is `(family, assigned construction template, scenario, graph regime, seed)`, excluding provenance-loss level, method, and model. This produces exactly 108 clusters. All primary uncertainty estimates resample these 108 clusters with replacement using 10,000 cluster-bootstrap replicates, seed `82026`, and percentile 95% intervals. The same sampled cluster indices are applied to every method and loss level, preserving paired comparisons.

Primary reporting shows raw, instance, and cluster levels separately, then stratifies by family, scenario, graph regime, requested and realized provenance loss, actionability class, and CAD (0, 1, 2, 3+, or not applicable). Empty CAD strata remain visibly empty and are not pooled. Results are never reported only as a grand mean.

IR-versus-baseline effects are paired cluster-level risk differences (or paired mean differences for count/fraction outcomes). B1, B2, B4, and B5 form the deployable comparison family. B3 is a nondeployable oracle reference and is reported descriptively outside that family. No null-hypothesis tests or p-values are planned, so multiplicity correction is not applicable. Any later addition of tests requires a pre-result amendment and Holm correction across the four deployable pairwise comparisons per endpoint.

Undefined denominators and execution/evaluation failures are retained as explicit records. They are not converted to zero or silently removed; scheduled, classifiable, defined, and failed denominators are reported together.
