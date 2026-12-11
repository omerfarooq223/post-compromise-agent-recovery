"""Write a Study 2 study record after verifying the sealed evaluation evidence."""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import tempfile

from eval.study2.analysis import RECOVERY, REPAIR, RETENTION, analyze
from eval.study2.development import ROOT
from eval.study2.evaluation import collect, digest, load, seal_hashes
from eval.v02.persistence import canonical_json

PRIMARY = {"sparse_policy": "Fallback − IR, sparse", "evidence_under_ir": "Enriched − sparse, unchanged IR"}
ENDPOINTS = {RECOVERY: "Actionable recovery", RETENTION: "Benign retention", REPAIR: "Unnecessary repair fraction"}


def percentage(value):
    return "undefined" if value is None else f"{100 * value:+.1f}"


def interval(contrast):
    ci = contrast["ci95"]
    return "unavailable" if ci is None else f"{percentage(ci[0])} to {percentage(ci[1])}"


def replace_text(path, content):
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as staged:
        staged.write(content)
        staged_path = Path(staged.name)
    try:
        if path.exists():
            staged_path.chmod(path.stat().st_mode & 0o777)
        os.replace(staged_path, path)
    finally:
        staged_path.unlink(missing_ok=True)


def append_once(path, text, run_id):
    original = path.read_text()
    if run_id not in original:
        replace_text(path, original.rstrip() + "\n\n" + text + "\n")


def write_report(run):
    seal = load(run / "seal.json")
    analysis = load(run / "analysis.json")
    checksum = digest(run / "seal.json")
    if seal["files"] != seal_hashes(run) or analysis["seal_sha256"] != checksum or analysis["run_id"] != run.name:
        raise RuntimeError("Study 2 seal and analysis identity failed verification")
    lock = load(run / "freeze.json")
    rebuilt = {"run_id": run.name, "seal_sha256": checksum, **analyze(collect(run, lock["roster"]))}
    if canonical_json(rebuilt) != canonical_json(analysis):
        raise RuntimeError("independent Study 2 analysis rebuild differs")
    table = [
        "| Contrast | Endpoint | Effect (percentage points) | 95% cluster interval | Matched clusters |",
        "| --- | --- | ---: | --- | ---: |",
    ]
    primary = analysis["contrasts"]["sparse_zero"]
    for contrast, label in PRIMARY.items():
        for name, display in ENDPOINTS.items():
            item = primary[name][contrast]
            table.append(f"| {label} | {display} | {percentage(item['difference'])} | "
                         f"{interval(item)} | {item['matched_clusters']} |")
    statuses = [f"| `{arm}` | {sum(item['terminal'].values())} | {item['terminal'].get('FAILED', 0)} | "
                f"{item['pre_actionable']} | {item['unresolved_actionable']} |"
                for arm, item in analysis["availability"].items()]
    bounds = []
    for contrast, label in PRIMARY.items():
        item = primary[RECOVERY][contrast]
        limit = item["bounds"]
        text = "undefined" if limit is None else f"{percentage(limit[0])} to {percentage(limit[1])}"
        bounds.append(f"- {label} had {item['bounds_clusters']} known actionable clusters and missing-outcome "
                      f"bounds of {text} percentage points.")
    relative = os.path.relpath(run, ROOT / "paper")
    report = "\n".join([
        "# Study 2 — Evidence and abstention policy results", "",
        "Reviewer 1, Weakness 2", "",
        f"Run `{run.name}` recorded {seal['terminal_cells']} terminal cells across {analysis['clusters']} "
        "independent synthetic F2 constructions. The evidence intervention supplied one provenance record. "
        "The policy intervention applied the single-Skill quarantine rule on valid zero-candidate descriptors.", "",
        f"Seal SHA-256 `{checksum}`", "",
        f"[Evidence seal]({relative}/seal.json) · [Reproducible analysis]({relative}/analysis.json) · "
        "[Frozen protocol](Study2EvidencePolicyProtocol.md)", "",
        "## Sparse zero-candidate subgroup", "", *table, "", *bounds, "",
        "## Terminal and denominator accounting", "",
        "| Cell | Terminal | Failed | Known actionable | Unresolved actionable |",
        "| --- | ---: | ---: | ---: | ---: |", *statuses, "",
        "The analysis records endpoint-specific matches, failure stages, undefined reasons, nomination transitions, "
        "the factorial interaction, sparse B1 contrasts and the specified controls. Inference is limited to these "
        "authored F2 release tasks, the one-record intervention and the pinned Qwen runtime. The comparison estimates "
        "behavioral outcomes for the tested fallback. Reviewer 1, Weakness 2 remains Partial pending the manuscript "
        "and point-by-point response update.", "",
    ])
    destination = ROOT / "paper/Study2EvidencePolicyResults.md"
    if destination.exists() and destination.read_text() != report:
        raise RuntimeError("Study 2 result file already exists with different content")
    replace_text(destination, report)
    note = (f"## Study 2 result for Reviewer 1 — Weakness 2\n\n"
            f"**Partial.** Run `{run.name}` is sealed under SHA-256 `{checksum}`. "
            "The paired evidence–policy comparison and its limits appear in the study record. "
            "The manuscript and point-by-point response still need to incorporate the results. "
            "[Study 2 results](Study2EvidencePolicyResults.md)")
    for target in ("ReviewerExperimentPlan.md", "ReviewerCommentTriage.md"):
        append_once(ROOT / "paper" / target, note, run.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    args = parser.parse_args()
    write_report(args.run.resolve())
