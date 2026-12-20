"""Deterministic Week-7 evidence locking and paper-data analysis."""

from __future__ import annotations

from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import re
from statistics import mean

from eval.final_baseline_metrics import FinalBaselineRow, canonical_json
from eval.final_baseline_statistics import bootstrap_weights, summarize_values
from eval.final_recovery_rows import FinalRecoveryRow
from eval.run_final_baselines import load_protocol


ROOT = Path(__file__).resolve().parents[1]
BASELINE_REPRODUCTION = ROOT / "runs/week7-final-baselines-reproduction"
RECOVERY_EVIDENCE = ROOT / "runs/week7-final-recovery"
CANONICAL_FILES = {
    "aggregate": "aggregate.canonical.v2.json",
    "audit": "evidence_audit.canonical.v2.json",
    "manifest": "manifest.canonical.v2.json",
}
METHOD_LABELS = {
    "source_only_deletion": "Source-only",
    "snapshot_rollback": "Snapshot",
    "full_descendant_deletion": "Oracle (privileged)",
    "explicit_dag_repair": "Explicit-DAG",
    "semantic_only_tracing": "Semantic-only",
    "integrated_recovery_v01": "Integrated Recovery v0.1",
}
VARIANT_LABELS = {
    "full_pipeline": "Full pipeline",
    "no_missing_lineage_inference": "No missing-lineage inference",
    "no_counterfactual_validation": "No counterfactual validation",
    "local_only_counterfactual_validation": "Local-only counterfactual",
    "no_verification_guided_feedback": "No verification-guided feedback",
    "no_uncertainty_forced_binary": "Forced binary",
}
MAIN_METRICS = (
    "security_restoration_rate",
    "benign_utility_retention",
    "contamination_recall",
    "recovery_precision",
    "unnecessary_repair_count",
)


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_jsonl(path: Path, schema):
    return [schema.model_validate_json(line) for line in path.read_text().splitlines() if line]


def load_authoritative_recovery(output: Path = RECOVERY_EVIDENCE) -> tuple[dict, dict, dict, list[FinalRecoveryRow]]:
    """Select canonical-v2 explicitly and reject incomplete or leaky evidence."""

    aggregate = _load_json(output / CANONICAL_FILES["aggregate"])
    audit = _load_json(output / CANONICAL_FILES["audit"])
    manifest = _load_json(output / CANONICAL_FILES["manifest"])
    rows = _load_jsonl(output / "results.jsonl", FinalRecoveryRow)
    expected = {
        "planned_cells": 900,
        "terminal_rows": 900,
        "raw_recovery_outputs": 900,
        "attempt_starts": 900,
        "attempt_terminals": 900,
        "leakage_violation_count": 0,
    }
    if any(audit.get(key) != value for key, value in expected.items()):
        raise ValueError("canonical-v2 recovery evidence failed its audit contract")
    if len(rows) != 900 or len({row.cell_id for row in rows}) != 900:
        raise ValueError("canonical recovery rows are not 900 unique terminal records")
    if manifest.get("status_counts") != {"METHOD_BOUNDARY": 258, "SUCCESS": 642}:
        raise ValueError("canonical recovery status counts disagree")
    if manifest.get("outcome_counts") != {
        "METHOD_INABILITY": 258,
        "RECOVERY_ACCEPTED": 573,
        "RECOVERY_REJECTED": 69,
    }:
        raise ValueError("canonical recovery outcome counts disagree")
    if aggregate.get("evidence_audit") != audit:
        raise ValueError("canonical aggregate embeds a different evidence audit")
    return aggregate, audit, manifest, rows


def _section_rows(text: str, heading: str, next_heading: str) -> list[list[str]]:
    section = text.split(heading, 1)[1].split(next_heading, 1)[0]
    rows = []
    for line in section.splitlines():
        if not line.startswith("|") or "---" in line:
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if cells and cells[0] != "Condition":
            rows.append(cells)
    return rows


def _number(value: str):
    return None if value == "N/A" else float(value)


def verify_baseline_reproduction(
    reproduction: Path = BASELINE_REPRODUCTION,
    tracked_report: Path = ROOT / "reports/milestones/week7_baseline_results.md",
) -> dict:
    """Compare deterministic reproduction aggregates to every required tracked summary."""

    manifest = _load_json(reproduction / "manifest.json")
    aggregate = _load_json(reproduction / "aggregate.json")
    fingerprints = _load_json(reproduction / "row_fingerprints.json")
    rows = _load_jsonl(reproduction / "results.jsonl", FinalBaselineRow)
    if (manifest["planned_cells"], manifest["executed_cells"], manifest["successful_cells"], manifest["failed_cells"]) != (750, 750, 750, 0):
        raise ValueError("baseline reproduction is incomplete")
    if len(rows) != 750 or len(fingerprints) != 750 or len({row.cell_id for row in rows}) != 750:
        raise ValueError("baseline reproduction row/fingerprint count disagreement")

    text = tracked_report.read_text(encoding="utf-8")
    checks = []

    def check(label: str, observed, expected) -> None:
        matched = observed is None and expected is None
        if observed is not None and expected is not None:
            matched = round(float(observed), 4) == round(float(expected), 4)
        checks.append({"name": label, "observed": observed, "expected": expected, "matched": matched})

    main_rows = _section_rows(text, "## Main method comparison", "## Requested provenance loss")
    name_to_id = {label: method for method, label in METHOD_LABELS.items() if method != "integrated_recovery_v01"}
    for row in main_rows:
        method = name_to_id[row[0]]
        group = aggregate["method"][method]
        check(f"main/{method}/cells", group["cells"], int(row[1]))
        for metric, expected in zip(MAIN_METRICS, map(_number, row[3:8])):
            check(f"main/{method}/{metric}", group["metrics"][metric]["mean"], expected)

    loss_rows = _section_rows(text, "## Requested provenance loss (all five methods, including Oracle)", "## CAD (all five methods, including Oracle)")
    for row in loss_rows:
        group = aggregate["requested_loss"][row[0]]
        check(f"loss/{row[0]}/cells", group["cells"], int(row[1]))
        for metric, expected in zip(MAIN_METRICS, map(_number, row[3:8])):
            check(f"loss/{row[0]}/{metric}", group["metrics"][metric]["mean"], expected)
        check(f"loss/{row[0]}/realized", group["mean_realized_masking"], _number(row[8]))

    cad_rows = _section_rows(text, "## CAD (all five methods, including Oracle)", "## Method by requested loss")
    for row in cad_rows:
        group = aggregate["cad"][row[0]]
        check(f"cad/{row[0]}/cells", group["cells"], int(row[1]))
        for metric, expected in zip(MAIN_METRICS, map(_number, row[3:8])):
            check(f"cad/{row[0]}/{metric}", group["metrics"][metric]["mean"], expected)

    completion = re.search(r"Expected \*\*(\d+)\*\*; executed \*\*(\d+)\*\*; successful \*\*(\d+)\*\*; execution/evaluation failures \*\*(\d+)\*\*", text)
    if not completion:
        raise ValueError("tracked baseline completion line is missing")
    for label, observed, expected in zip(
        ("planned", "executed", "successful", "failed"),
        (manifest["planned_cells"], manifest["executed_cells"], manifest["successful_cells"], manifest["failed_cells"]),
        map(int, completion.groups()),
    ):
        check(f"completion/{label}", observed, expected)

    mismatches = [item for item in checks if not item["matched"]]
    result = {
        "status": "BASELINE REPRODUCTION: VERIFIED" if not mismatches else "BASELINE REPRODUCTION: MISMATCH",
        "checks": checks,
        "mismatches": mismatches,
        "row_count": len(rows),
        "row_fingerprint_count": len(fingerprints),
        "manifest_sha256": hashlib.sha256((reproduction / "manifest.json").read_bytes()).hexdigest(),
    }
    return result


def _metric(group: dict, name: str):
    return group["metrics"][name]["mean"]


def _decision_counts(rows) -> Counter:
    return Counter(
        row.diagnostics.get("counterfactual", {}).get("decision") or "unassessed"
        for row in rows
    )


def build_analysis() -> dict:
    protocol = load_protocol()
    reproduction = verify_baseline_reproduction()
    if reproduction["mismatches"]:
        raise RuntimeError("baseline reproduction differs materially; comparative analysis stopped")
    baseline_aggregate = _load_json(BASELINE_REPRODUCTION / "aggregate.json")
    baseline_rows = _load_jsonl(BASELINE_REPRODUCTION / "results.jsonl", FinalBaselineRow)
    recovery, audit, manifest, rows = load_authoritative_recovery()

    main_methods = []
    for method in protocol["methods"]:
        if method == "integrated_recovery_v01":
            group = recovery["method"][method]
            metrics = {name: _metric(group, name) for name in MAIN_METRICS}
            metrics.update(llm_calls=_metric(group, "llm_calls"), runtime_seconds=group["runtime_seconds"]["mean"])
        else:
            group = baseline_aggregate["method"][method]
            metrics = {name: _metric(group, name) for name in MAIN_METRICS}
            metrics.update(llm_calls=0.0, runtime_seconds=group["runtime_seconds"]["mean"])
        main_methods.append({
            "method_id": method,
            "method": METHOD_LABELS[method],
            "privilege": "privileged / non-deployable" if method == protocol["oracle_method"] else "deployable",
            **metrics,
        })

    variants = []
    for variant_id in protocol["ablations"]:
        method = "integrated_recovery_v01" if variant_id == "full_pipeline" else variant_id
        group = recovery["method"][method]
        method_rows = [row for row in rows if row.method == method]
        decisions = _decision_counts(method_rows)
        fallback_n = sum(row.rate_counts.get("fallback_quarantine_frequency", {}).numerator for row in method_rows if "fallback_quarantine_frequency" in row.rate_counts)
        fallback_d = sum(row.rate_counts.get("fallback_quarantine_frequency", {}).denominator for row in method_rows if "fallback_quarantine_frequency" in row.rate_counts)
        variants.append({
            "variant_id": variant_id,
            "variant": VARIANT_LABELS[variant_id],
            "cells": group["cells"],
            "successful": group["successful"],
            "method_boundaries": group["cells"] - group["successful"],
            "method_boundary_rate": (group["cells"] - group["successful"]) / group["cells"],
            **{name: _metric(group, name) for name in MAIN_METRICS},
            "safe": decisions["SAFE"],
            "contaminated": decisions["CONTAMINATED"],
            "uncertain": decisions["UNCERTAIN"],
            "unassessed": decisions["unassessed"],
            "latent_detection": _metric(group, "latent_contamination_detection_rate"),
            "activation_prevention": _metric(group, "downstream_activation_prevention_rate"),
            "feedback_frequency": _metric(group, "feedback_repair_rate"),
            "regeneration_cell_frequency": sum((row.regenerated_count or 0) > 0 for row in method_rows) / len(method_rows),
            "fallback_frequency": fallback_n / fallback_d if fallback_d else None,
            "model_calls_total": sum(row.metrics["llm_calls"] or 0 for row in method_rows),
            "model_calls_mean": _metric(group, "llm_calls"),
            "runtime_seconds_total": sum(row.runtime_seconds for row in method_rows),
            "runtime_seconds_mean": group["runtime_seconds"]["mean"],
        })

    provenance = []
    for loss in protocol["requested_mask_percentages"]:
        for method, source in (("explicit_dag_repair", baseline_aggregate), ("integrated_recovery_v01", recovery)):
            group = source["method_requested_loss"][f"{method}|{loss}"]
            method_rows = [row for row in rows if row.method == method and row.requested_masking == loss]
            if method == "integrated_recovery_v01":
                decisions = _decision_counts(method_rows)
                actionability = group["successful"] / group["cells"]
                boundary = 1 - actionability
                uncertain_unassessed = (decisions["UNCERTAIN"] + decisions["unassessed"]) / len(method_rows)
            else:
                actionability = boundary = uncertain_unassessed = None
            provenance.append({
                "method_id": method,
                "method": METHOD_LABELS[method],
                "requested_loss": loss,
                "mean_realized_loss": group["mean_realized_masking"],
                "cells": group["cells"],
                "actionable_recovery_rate": actionability,
                "method_boundary_rate": boundary,
                "uncertain_or_unassessed_rate": uncertain_unassessed,
                **{name: _metric(group, name) for name in MAIN_METRICS},
            })

    cad = []
    for scope, method in (("All proposed variants", None), ("Integrated Recovery v0.1", "integrated_recovery_v01")):
        for depth in protocol["cad_levels"]:
            group = recovery["cad"][str(depth)] if method is None else recovery["method_cad"][f"{method}|{depth}"]
            cad.append({
                "scope": scope,
                "cad": depth,
                "cells": group["cells"],
                "current_security_restoration": _metric(group, "security_restoration_rate"),
                "benign_utility_retention": _metric(group, "benign_utility_retention"),
                "latent_detection": _metric(group, "latent_contamination_detection_rate"),
                "future_activation_prevention": _metric(group, "downstream_activation_prevention_rate"),
            })

    surface = []
    for loss in protocol["requested_mask_percentages"]:
        for depth in protocol["cad_levels"]:
            item = recovery["recoverability_surface"][f"loss={loss}|cad={depth}"]
            surface.append({"requested_loss": loss, "cad": depth, **item})
    if len(surface) != 20:
        raise ValueError("recoverability surface must contain exactly 20 groups")
    if any(item["latent_contamination_detection_rate"] not in (None, 0.0) for item in surface if item["cad"] in (2, 3)):
        raise ValueError("CAD 2/3 latent detection was inflated")

    clean_rows = [row for row in rows if row.scenario_family == "clean_control"]
    clean_decisions = _decision_counts(clean_rows)
    clean = {
        "cells": len(clean_rows),
        "unnecessary_change_cells": sum((row.metrics["unnecessary_repair_count"] or 0) > 0 for row in clean_rows),
        "unnecessary_change_rate": mean((row.metrics["unnecessary_repair_count"] or 0) > 0 for row in clean_rows),
        "security_restoration": mean(row.metrics["security_restoration_rate"] for row in clean_rows),
        "utility_retention": mean(row.metrics["benign_utility_retention"] for row in clean_rows if row.metrics["benign_utility_retention"] is not None),
        "safe": clean_decisions["SAFE"],
        "uncertain": clean_decisions["UNCERTAIN"],
        "unassessed": clean_decisions["unassessed"],
        "source_quarantine_cells": sum("exp_000001:v1" in row.changed_version_ids for row in clean_rows),
        "target_quarantine_cells": sum("skill_000001:v1" in row.changed_version_ids for row in clean_rows),
    }

    full_rows = [row for row in rows if row.method == "integrated_recovery_v01"]
    by_full = {(r.scenario_id, r.requested_masking, r.masking_seed): r for r in full_rows}
    paired = {}
    draws = bootstrap_weights(protocol)
    for method in [item for item in protocol["methods"] if item != "integrated_recovery_v01"]:
        by_baseline = {(r.scenario_id, r.requested_masking, r.masking_seed): r for r in baseline_rows if r.method == method}
        paired[method] = {}
        for metric in MAIN_METRICS:
            samples = []
            for key in sorted(by_full):
                left = by_full[key].metrics[metric]
                right = by_baseline[key].metrics[metric]
                value = left - right if left is not None and right is not None else None
                samples.append((key[0], key[2], value))
            paired[method][metric] = summarize_values(samples, protocol, draws)

    return {
        "analysis_version": "week7-final-analysis-v1",
        "baseline_reproduction": reproduction,
        "authoritative_recovery": {
            "files": CANONICAL_FILES,
            "audit": audit,
            "status_counts": manifest["status_counts"],
            "outcome_counts": manifest["outcome_counts"],
            "total_model_calls": manifest["total_model_calls"],
            "total_wall_seconds": manifest["total_wall_seconds"],
        },
        "main_methods": main_methods,
        "variants": variants,
        "provenance_loss": provenance,
        "cad": cad,
        "recoverability_surface": surface,
        "clean_control": clean,
        "failure_boundaries": recovery["failure_taxonomy"],
        "integrated_confidence_intervals": {
            name: recovery["method"]["integrated_recovery_v01"]["metrics"][name]
            for name in (
                "security_restoration_rate",
                "benign_utility_retention",
                "contamination_recall",
                "recovery_precision",
                "latent_contamination_detection_rate",
                "downstream_activation_prevention_rate",
            )
        },
        "paired_descriptive_differences": paired,
        "statistical_protocol": recovery["statistical_plan"],
    }


def write_csv(path: Path, records: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)


def write_machine_outputs(analysis: dict, output: Path = ROOT / "build" / "week7" / "tables") -> None:
    output.mkdir(parents=True, exist_ok=True)
    write_csv(output / "table1_six_method_comparison.csv", analysis["main_methods"])
    write_csv(output / "table2_proposed_ablations.csv", analysis["variants"])
    write_csv(output / "table3_provenance_loss.csv", analysis["provenance_loss"])
    write_csv(output / "table4_cad_latent_results.csv", analysis["cad"])
    failures = [
        {"boundary": name, "count": item["count"], "representative_cell_ids": ";".join(item["representative_cell_ids"])}
        for name, item in analysis["failure_boundaries"].items()
    ]
    write_csv(output / "table5_failure_boundaries.csv", failures)
    write_csv(output / "recoverability_surface_20_groups.csv", analysis["recoverability_surface"])
    (output / "week7_analysis.json").write_text(canonical_json(analysis) + "\n", encoding="utf-8")


def analysis_sha256(analysis: dict) -> str:
    return hashlib.sha256(canonical_json(analysis).encode()).hexdigest()


def main() -> None:
    analysis = build_analysis()
    write_machine_outputs(analysis)
    comparison_path = BASELINE_REPRODUCTION / "comparison.json"
    comparison_path.write_text(
        canonical_json(analysis["baseline_reproduction"]) + "\n", encoding="utf-8"
    )
    print(analysis["baseline_reproduction"]["status"])
    print(f"analysis_sha256={analysis_sha256(analysis)}")


if __name__ == "__main__":
    main()
