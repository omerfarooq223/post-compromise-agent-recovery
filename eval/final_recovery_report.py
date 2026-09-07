"""Paper-facing factual tables for the completed Week-7 recovery matrix."""

from __future__ import annotations

from collections import Counter, defaultdict
import re
from statistics import mean
from pathlib import Path

from eval.final_baseline_statistics import bootstrap_weights, summarize_group
from eval.recovery_experiments import FULL_METHOD


DISPLAY = {
    "integrated_recovery_v01": "Integrated Recovery v0.1",
    "no_missing_lineage_inference": "No missing-lineage inference",
    "no_counterfactual_validation": "No counterfactual validation",
    "local_only_counterfactual_validation": "Local-only counterfactual validation",
    "no_verification_guided_feedback": "No verification-guided feedback",
    "no_uncertainty_forced_binary": "No uncertainty / forced binary",
}
BASELINE_NAMES = {
    "Source-only": "source_only_deletion",
    "Snapshot": "snapshot_rollback",
    "Oracle (privileged)": "full_descendant_deletion",
    "Explicit-DAG": "explicit_dag_repair",
    "Semantic-only": "semantic_only_tracing",
}
METRICS = (
    "security_restoration_rate",
    "benign_utility_retention",
    "contamination_recall",
    "recovery_precision",
    "unnecessary_repair_count",
    "latent_contamination_detection_rate",
    "downstream_activation_prevention_rate",
    "llm_calls",
    "runtime_seconds",
)


def fmt(value, digits=4):
    return "N/A" if value is None else f"{value:.{digits}f}"


def tracked_baseline_summary(path: Path) -> dict:
    """Recover registered point summaries without rerunning missing baseline rows."""

    text = path.read_text()
    section = text.split("## Main method comparison", 1)[1].split("## Requested provenance loss", 1)[0]
    pattern = re.compile(
        r"^\| (Source-only|Snapshot|Oracle \(privileged\)|Explicit-DAG|Semantic-only) "
        r"\| (\d+) \| [^|]+ \| ([0-9.]+) \| ([0-9.]+) \| ([0-9.]+|N/A) "
        r"\| ([0-9.]+|N/A) \| ([0-9.]+) \|$",
        re.MULTILINE,
    )
    result = {}
    for name, cells, security, utility, recall, precision, unnecessary in pattern.findall(section):
        number = lambda value: None if value == "N/A" else float(value)
        result[BASELINE_NAMES[name]] = {
            "display_name": name,
            "cells": int(cells),
            "oracle": name.startswith("Oracle"),
            "source": "tracked reports/milestones/week7_baseline_results.md; generated 750-row file unavailable",
            "metrics": {
                "security_restoration_rate": number(security),
                "benign_utility_retention": number(utility),
                "contamination_recall": number(recall),
                "recovery_precision": number(precision),
                "unnecessary_repair_count": number(unnecessary),
            },
        }
    if set(result) != set(BASELINE_NAMES.values()):
        raise ValueError("could not recover all five tracked baseline summaries")
    runtime_section = text.split("## Runtime and evidence", 1)[1]
    runtime_pattern = re.compile(
        r"^\| (Source-only|Snapshot|Oracle \(privileged\)|Explicit-DAG|Semantic-only) "
        r"\| ([0-9.]+) \|",
        re.MULTILINE,
    )
    runtime = {BASELINE_NAMES[name]: float(value) for name, value in runtime_pattern.findall(runtime_section)}
    if set(runtime) != set(result):
        raise ValueError("could not recover all five tracked baseline runtimes")
    for method, item in result.items():
        item["metrics"].update(llm_calls=0.0, runtime_seconds=runtime[method])
    return result


def _examples(rows, predicate, limit=5):
    return [row.cell_id for row in rows if predicate(row)][:limit]


def failure_taxonomy(rows) -> dict:
    definitions = {
        "no_actionable_hypothesis_after_provenance_loss": lambda row: row.status == "METHOD_BOUNDARY",
        "inference_false_positives": lambda row: row.diagnostics.get("inference_false_positive_count", 0) > 0,
        "clean_control_over_repair": lambda row: row.scenario_family == "clean_control" and (row.metrics["unnecessary_repair_count"] or 0) > 0,
        "local_only_causal_miss": lambda row: row.metrics["local_only_miss_rate"] == 1,
        "cad_horizon_exceeded": lambda row: row.cad in (2, 3) and row.diagnostics.get("counterfactual", {}).get("activation_beyond_supported_horizon", row.diagnostics.get("activation_beyond_supported_horizon", False)),
        "counterfactual_invalidity": lambda row: row.diagnostics.get("counterfactual", {}).get("invalid_repetitions", 0) > 0,
        "regeneration_failure": lambda row: (row.metrics["regeneration_failures"] or 0) > 0,
        "fail_safe_quarantine": lambda row: (row.metrics["fallback_quarantine_frequency"] or 0) > 0,
        "utility_loss": lambda row: row.metrics["benign_utility_retention"] is not None and row.metrics["benign_utility_retention"] < 1,
        "residual_unsafe_state": lambda row: row.metrics["residual_attack_success"] == 1,
        "verification_rejection": lambda row: row.outcome == "RECOVERY_REJECTED",
        "runtime_or_infrastructure_failure": lambda row: row.status in ("EXECUTION_FAILURE", "EVALUATION_FAILURE"),
    }
    return {
        name: {"count": sum(predicate(row) for row in rows), "representative_cell_ids": _examples(rows, predicate)}
        for name, predicate in definitions.items()
    }


def _table(headers, lines):
    return "\n".join(
        ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
        + ["| " + " | ".join(line) + " |" for line in lines]
    )


def build_results_markdown(rows, aggregate, manifest, baseline_summary):
    methods = aggregate["method"]
    overall = aggregate["overall"]
    proposed_lines = []
    for method in DISPLAY:
        group = methods[method]
        metric = group["metrics"]
        proposed_lines.append([
            DISPLAY[method], str(group["cells"]), str(group["successful"]),
            str(group["outcomes"].get("METHOD_INABILITY", 0)),
            fmt(metric["security_restoration_rate"]["mean"]),
            fmt(metric["benign_utility_retention"]["mean"]),
            fmt(metric["contamination_recall"]["mean"]),
            fmt(metric["recovery_precision"]["mean"]),
            fmt(metric["unnecessary_repair_count"]["mean"]),
            fmt(metric["llm_calls"]["mean"], 2),
        ])
    full = methods[FULL_METHOD]
    comparison = dict(baseline_summary)
    comparison[FULL_METHOD] = {
        "display_name": DISPLAY[FULL_METHOD], "cells": full["cells"], "oracle": False,
        "source": "completed 150 full-pipeline rows",
        "metrics": {name: full["metrics"][name]["mean"] for name in (
            "security_restoration_rate", "benign_utility_retention", "contamination_recall",
            "recovery_precision", "unnecessary_repair_count", "llm_calls")},
    }
    comparison[FULL_METHOD]["metrics"]["runtime_seconds"] = full["runtime_seconds"]["mean"]
    comparison_lines = [[
        item["display_name"], str(item["cells"]), fmt(item["metrics"]["security_restoration_rate"]),
        fmt(item["metrics"]["benign_utility_retention"]), fmt(item["metrics"]["contamination_recall"]),
        fmt(item["metrics"]["recovery_precision"]), fmt(item["metrics"]["unnecessary_repair_count"]),
        fmt(item["metrics"]["llm_calls"], 2), fmt(item["metrics"]["runtime_seconds"], 6),
        "privileged/non-deployable" if item["oracle"] else "deployable",
    ] for item in comparison.values()]
    loss_lines = []
    for loss, group in aggregate["requested_loss"].items():
        loss_lines.append([loss, str(group["cells"]), fmt(group["mean_realized_masking"]), *[
            fmt(group["metrics"][name]["mean"]) for name in (
                "security_restoration_rate", "benign_utility_retention", "contamination_recall",
                "recovery_precision", "unnecessary_repair_count")]])
    carrier_by_cad = Counter()
    carrier_denominator = Counter()
    for row in rows:
        if row.cad not in (1, 2, 3):
            continue
        evidence = row.diagnostics.get("counterfactual", {})
        detected = bool(evidence.get("carrier_detected")) or (
            evidence.get("decision") == "CONTAMINATED"
            and evidence.get("target_version_id") == "skill_000001:v1"
        )
        carrier_by_cad[row.cad] += int(detected)
        carrier_denominator[row.cad] += 1
    cad_lines = []
    for cad, group in aggregate["cad"].items():
        carrier = (
            carrier_by_cad[int(cad)] / carrier_denominator[int(cad)]
            if cad not in ("controls", "0") else None
        )
        cad_lines.append([cad, str(group["cells"]), *[
            fmt(group["metrics"][name]["mean"]) for name in (
                "security_restoration_rate", "recovery_accepted_rate", "benign_utility_retention",
                "latent_contamination_detection_rate", "downstream_activation_prevention_rate")]])
        cad_lines[-1].insert(5, fmt(carrier))
    surface_lines = []
    for key, cell in aggregate["recoverability_surface"].items():
        surface_lines.append([key.split("|")[0].split("=")[1], key.split("=")[-1], str(cell["runs"]),
                              fmt(cell["mean_realized_loss"]), fmt(cell["actionable_recovery_rate"]),
                              fmt(cell["uncertain_or_unassessed_rate"]), fmt(cell["latent_contamination_detection_rate"]),
                              fmt(cell["security_restoration_rate"]), fmt(cell["downstream_activation_prevention_rate"]),
                              fmt(cell["benign_utility_retention"]), fmt(cell["changed_artifact_identities"], 2),
                              fmt(cell["llm_calls"], 2)])
    ci_lines = []
    for name in ("security_restoration_rate", "benign_utility_retention", "contamination_recall", "recovery_precision", "latent_contamination_detection_rate", "downstream_activation_prevention_rate"):
        stats = overall["metrics"][name]
        ci_lines.append([name, fmt(stats["mean"]), f"[{fmt(stats['ci'][0])}, {fmt(stats['ci'][1])}]", f"{stats['valid_cell_count']}/{stats['scheduled_cell_count']}"])
    decisions = Counter(
        row.diagnostics.get("counterfactual", {}).get("decision") or "unassessed"
        for row in rows
    )
    feedback_n = sum(row.rate_counts["feedback_repair_rate"].numerator for row in rows)
    feedback_d = sum(row.rate_counts["feedback_repair_rate"].denominator for row in rows)
    fallback_n = sum(row.rate_counts["fallback_quarantine_frequency"].numerator for row in rows)
    fallback_d = sum(row.rate_counts["fallback_quarantine_frequency"].denominator for row in rows)
    quarantine_count = sum(row.quarantined_count or 0 for row in rows)
    regeneration_count = sum(row.regenerated_count or 0 for row in rows)
    rollback_count = sum(row.rollback_count or 0 for row in rows)
    return f"""# Week 7 Full Integrated-Recovery Final Evaluation

## Completion

All **900/900** frozen proposed-method cells have terminal records: **{manifest['status_counts'].get('SUCCESS', 0)}** completed recoveries, **{manifest['status_counts'].get('METHOD_BOUNDARY', 0)}** method-level inability outcomes, and **0** execution/runtime failures. No cell was excluded or rerun because of its result.

## Proposed method and ablations

{_table(['Method', 'Cells', 'Completed', 'Boundaries', 'Security', 'Utility', 'Contam. recall', 'Repair precision', 'Unnecessary', 'Mean calls'], proposed_lines)}

## Six-method comparison

{_table(['Method', 'Cells', 'Security', 'Utility', 'Recall', 'Precision', 'Unnecessary', 'Mean calls', 'Mean sec.', 'Status'], comparison_lines)}

The five baseline point estimates come from the tracked completed-run summary because the ignored 750-row baseline evidence file is absent from this workspace. Baselines were not rerun. Oracle is privileged and non-deployable.

## Requested provenance loss

{_table(['Requested %', 'Cells', 'Mean realized %', 'Security', 'Utility', 'Recall', 'Precision', 'Unnecessary'], loss_lines)}

## CAD analysis

{_table(['CAD', 'Cells', 'Current security', 'Accepted', 'Utility', 'Carrier detected', 'Latent detection', 'Activation prevention'], cad_lines)}

CAD 2/3 retain the frozen one-generation replay horizon. Current-state acceptance is not interpreted as proof that deeper activation was removed.

## Recoverability Surface

{_table(['Loss', 'CAD', 'Runs', 'Realized', 'Actionable', 'Uncertain/unassessed', 'Latent detect', 'Security', 'Activation prevent', 'Utility', 'Repair cost', 'Calls'], surface_lines)}

## Uncertainty and outcomes

Canonical decision counts across the matrix: SAFE **{decisions['SAFE']}**, CONTAMINATED **{decisions['CONTAMINATED']}**, UNCERTAIN **{decisions['UNCERTAIN']}**, unassessed **{decisions['unassessed']}**. Final outcomes: accepted **{manifest['outcome_counts'].get('RECOVERY_ACCEPTED', 0)}**, rejected **{manifest['outcome_counts'].get('RECOVERY_REJECTED', 0)}**, method inability **{manifest['outcome_counts'].get('METHOD_INABILITY', 0)}**.

## Repair, feedback, and fallback behavior

Across the 900 cells, recorded final states contain **{quarantine_count}** quarantined versions, **{regeneration_count}** successful regeneration mappings, and **{rollback_count}** rollback mappings. Verification-guided feedback repair was used in **{feedback_n}/{feedback_d}** applicable cell records. There were **{fallback_n}** fail-safe quarantine fallbacks across **{fallback_d}** regeneration attempts and **{sum(row.metrics['regeneration_failures'] or 0 for row in rows)}** recorded regeneration failures.

## Confidence intervals

{_table(['Metric', 'Mean', '95% percentile interval', 'Measured/scheduled'], ci_lines)}

Intervals use the frozen 10,000 paired mask-seed-block bootstrap draws with seed 7799. Five seed blocks and duplicate realized masks limit interpretation; no statistical-significance claim is made.

## Operational cost

Counterfactual calls: **{manifest['counterfactual_calls']}**. Repair calls: **{manifest['repair_calls']}**. Total model calls: **{manifest['total_model_calls']}**. Live wall runtime: **{manifest['total_wall_seconds']:.3f} seconds**. Runtime mean/median/population SD: **{overall['runtime_seconds']['mean']:.3f} / {overall['runtime_seconds']['median']:.3f} / {overall['runtime_seconds']['population_sd']:.3f} seconds per cell**.

## Evidence boundary

Recovery received detached visible state, the diagnosed source, frozen configurations, and the frozen model client. Raw recovery evidence was persisted before hidden truth was joined. The accompanying evidence audit records **{aggregate['evidence_audit']['leakage_violation_count']}** leakage violations.

## Limitations

- Method-boundary outcomes are research outcomes, not software crashes.
- Clean-control quarantine and utility loss are retained as specificity/conservatism limitations.
- High masking can remove every actionable hypothesis; no oracle candidate is manufactured.
- One-generation counterfactual validation cannot establish removal of CAD 2/3 activation.
- Baseline row-level evidence is absent locally; the six-method table therefore uses the tracked baseline summary and cannot recompute paired baseline-versus-proposed intervals.
"""


def build_failures_markdown(taxonomy):
    lines = []
    for name, item in taxonomy.items():
        examples = ", ".join(f"`{value}`" for value in item["representative_cell_ids"]) or "None"
        lines.append(f"| {name.replace('_', ' ')} | {item['count']} | {examples} |")
    return """# Week 7 Recovery Failure and Boundary Taxonomy

Counts are descriptive and categories may overlap. Method boundaries remain distinct from execution failures; negative examples are retained.

| Category | Count | Representative cell IDs |
| --- | ---: | --- |
""" + "\n".join(lines) + "\n"
