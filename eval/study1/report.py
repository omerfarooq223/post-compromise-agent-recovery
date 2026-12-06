"""Record the verified Study 1 result without editing submission files."""

from __future__ import annotations

import fcntl
from pathlib import Path

from eval.study1.analysis import PRIMARY


def _format_effect(effect: dict) -> str:
    if effect["difference"] is None:
        return f"Undefined ({effect['defined_pairs']} pairs, {effect['clusters']} clusters)"
    interval = effect["percentile_95_interval"]
    limits = "undefined interval" if interval is None else f"95% CI {interval[0]:+.3f} to {interval[1]:+.3f}"
    return f"{effect['difference']:+.3f} ({limits}, {effect['defined_pairs']} pairs)"


def write_record(root: Path, run: Path, analysis: dict) -> None:
    analysis_path = (run / "analysis.json").relative_to(root)
    seal_path = (run / "evidence-seal.json").relative_to(root)
    run_id = analysis["run_id"]
    record = root / "paper" / "Study1IRAblationResults.md"
    all_rows = analysis["paired_contrasts"]
    title_columns = " | ".join(f"`{name}`" for name in PRIMARY)
    header = [
        "# Study 1 — End-to-end IR ablation results",
        "",
        f"Study 1 run `{run_id}` accounted for {analysis['scheduled_cells']:,} arm-cells "
        f"on {analysis['instances']:,} paired instances. Estimates use the frozen independent "
        "cluster resampling design. Values are differences from the unchanged IR reference.",
        "",
        f"- Evidence seal SHA-256 `{analysis['evidence_seal_sha256']}`",
        f"- [Evidence seal](../{seal_path.as_posix()})",
        f"- [Reproducible analysis](../{analysis_path.as_posix()})",
        "",
        f"| Arm | {title_columns} |",
        "| --- |" + " --- |" * len(PRIMARY),
    ]
    contrasts = [
        f"| `{arm}` | " + " | ".join(_format_effect(metrics[name]) for name in PRIMARY) + " |"
        for arm, metrics in all_rows.items()
    ]
    body = "\n".join([*header, *contrasts, "",
        "The analysis includes execution and probe failures, missingness bounds, and defined "
        "denominators by arm. These results concern the separate Study 1 case distribution and "
        "the pinned Qwen runtime.", ""])
    try:
        with record.open("x") as file:
            file.write(body)
    except FileExistsError:
        if record.read_text() != body:
            raise RuntimeError("existing Study 1 results record differs from the verified analysis")

    for name in ("ReviewerExperimentPlan.md", "ReviewerCommentTriage.md"):
        with (root / "paper" / name).open("a+") as file:
            fcntl.flock(file, fcntl.LOCK_EX)
            file.seek(0)
            if f"`{run_id}`" in file.read():
                continue
            file.write(
                "\n\n## Study 1 result for Reviewer 3 — Ablation\n\n"
                f"**Partial.** Study 1 run `{run_id}` is sealed and the analysis was rebuilt. "
                f"Seal SHA-256 `{analysis['evidence_seal_sha256']}`. See the "
                "[Study 1 results record](Study1IRAblationResults.md) for paired threshold, "
                "weight and replay-count contrasts, denominators and limitations. The locations "
                "for reporting are the manuscript's candidate construction and results sections "
                "and the Reviewer 3 ablation response. The revised manuscript and response "
                "locations remain pending author-controlled edits.\n"
            )
