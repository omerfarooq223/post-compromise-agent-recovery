# Reproducibility Guide

Use Python 3.11 or newer for the offline checks below. They use the distributed records and require no model weights or model execution.

## Verify the repository snapshot

Check out the manuscript's cited [v1.0.0 tag](https://github.com/omerfarooq223/post-compromise-agent-recovery/tree/v1.0.0). From that checkout's root, run:

```sh
python3 release/reproducibility/verify_release.py
```

The verifier checks the distributed Experiment II and Study 1–5 analysis and seal-file hashes, confirms reported cell and observation counts, and rebuilds the post hoc Gemma intervals from stored numeric cluster totals. Experiment II's Qwen core, Gemma IR robustness, and Qwen held-out results remain separate. The tag records both hashes for the Gemma aggregate, whose released copy replaces a local absolute path with a repository-relative path. [Tagged evidence index](https://github.com/omerfarooq223/post-compromise-agent-recovery/blob/v1.0.0/release/reproducibility/StudyEvidence.md)

## Scope of the release

The [run inventory](release/reproducibility/evidence/manifest.json) lists the distributed analyses, their source run IDs, and the corresponding seal records. The verifier works from those distributed records. The full run directories and raw model replies are held separately. For Experiment II, the original seals cover the canonical registries and indices. Individual referenced attempts, saved states, and judge outputs were outside the file-level hash coverage of those seals.

The [historical reproducibility guide](release/reproducibility/REPRODUCIBILITY.md) describes the earlier Step-12 presentation generator, which requires Matplotlib and the matching canonical analysis files.
