"""Summarize completed Study 2 development ledgers for protocol review."""
from __future__ import annotations

import argparse
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from statistics import NormalDist, mean

from eval.study2.development import CELLS, ROOT, POLICY
from eval.v02.ir_canonical_execution import READY_ZERO_CANDIDATE_OUTCOME


RECOVERY = "actionable_security_recovery"
FEASIBILITY_METRICS = (
    RECOVERY, "benign_capability_retention", "unnecessary_repair_count", "unnecessary_repair_fraction",
)
TIERS = (96, 128, 160, 192)
PRECISION = 0.25


def wilson_lower(successes: int, count: int) -> float:
    z = NormalDist().inv_cdf(0.80)
    rate = successes / count
    margin = z * math.sqrt(rate * (1 - rate) / count + z**2 / (4 * count**2))
    return max(0.0, (rate + z**2 / (2 * count) - margin) / (1 + z**2 / count))


def _load(path: Path):
    return json.loads(path.read_bytes())


def summarize(run: Path) -> dict:
    root = ROOT / "runs/study-2-evidence-policy/v1/dev"
    if run.resolve().parent != root or not run.name.startswith("s2-dev-"):
        raise ValueError("expected a Study 2 development run")
    manifest = _load(run / "manifest.json")
    if manifest["scope"] != "DEVELOPMENT_ONLY":
        raise ValueError("expected a development ledger")
    roster = manifest["roster"]
    if not roster or len(set(roster)) != len(roster):
        raise ValueError("missing or duplicate development clusters")
    paths = defaultdict(list)
    flow = Counter()
    failures = Counter()
    shape_counts = Counter()
    pre_actionable_by_shape = Counter()
    pre_failure_reasons_by_shape = defaultdict(Counter)
    informative = Counter()
    trace_parity = Counter()
    availability = defaultdict(Counter)
    cluster_seconds = []
    for cluster in roster:
        directory = run / cluster
        descriptors = _load(directory / "descriptor.json")
        pre = _load(directory / "pre.json")
        shape_counts[pre["shape"]] += 1
        zero = descriptors["sparse"]["readiness"] == READY_ZERO_CANDIDATE_OUTCOME
        enriched_zero = descriptors["enriched"]["readiness"] == READY_ZERO_CANDIDATE_OUTCOME
        flow["sparse_zero"] += zero
        flow["sparse_zero_enriched_nominated"] += zero and not enriched_zero
        flow["sparse_zero_pre_actionable"] += zero and pre["actionable"] is True
        flow["pre_actionable"] += pre["actionable"] is True
        flow["pre_unclassifiable"] += pre["actionable"] is None
        pre_actionable_by_shape[pre["shape"]] += pre["actionable"] is True
        for probe_path in sorted((directory / "pre" / "probes").glob("F2-S*.json")):
            probe = _load(probe_path)
            if probe["passed"] is False:
                pre_failure_reasons_by_shape[pre["shape"]].update(
                    (f"{probe_path.stem}:{reason.split(':', 1)[0]}" for reason in probe["reason_codes"])
                )
        paths["shared_pre"].append(pre["seconds"])
        rows = {}
        for evidence, policy in CELLS:
            row = _load(directory / evidence / policy / "terminal.json")
            rows[evidence, policy] = row
            failures["terminal_failed"] += row["status"] == "FAILED"
            failures["post_probe_errors"] += sum(row.get("post_errors", {}).values())
            counts = availability[f"{evidence}/{policy}"]
            counts["completed"] += row["status"] == "COMPLETED"
            if row["status"] == "FAILED":
                counts[f"failed:{row['stage']}"] += 1
            for metric in FEASIBILITY_METRICS:
                value = row.get("metrics", {}).get(metric, {}).get("value")
                counts[f"defined:{metric}"] += value is not None
            path = "no_recovery_calls" if row["recovery_calls"] == 0 else "replay"
            paths[path].append(row["seconds"])
        cluster_seconds.append(pre["seconds"] + sum(row["seconds"] for row in rows.values()))
        reference = ("sparse", "IR")
        contrasts = {"sparse_policy": ("sparse", POLICY), "evidence_under_ir": ("enriched", "IR")}
        for name, other in contrasts.items():
            defined = all(rows[key].get("metrics", {}).get(RECOVERY, {}).get("value") is not None
                          for key in (reference, other))
            informative[name] += zero and pre["actionable"] is True and defined
        for evidence, desc in descriptors.items():
            if desc["hypothesis"] is None:
                continue
            if any(rows[evidence, policy]["status"] != "COMPLETED" for policy in ("IR", POLICY)):
                trace_parity["failed_pair"] += 1
                continue
            native, wrapped = (_load(directory / evidence / policy / "method.json") for policy in ("IR", POLICY))
            keys = ("counterfactual_decision", "prompt_fingerprints", "canonical_post_state")
            trace_parity["matching" if all(native[key] == wrapped[key] for key in keys) else "different"] += 1

    floor = math.ceil((NormalDist().inv_cdf(0.975) / PRECISION) ** 2)
    q = wilson_lower(min(informative.values()), len(roster))
    selected = next((tier for tier in TIERS if tier * q >= floor), None)
    return {
        "development_run": run.name,
        "clusters": len(roster), "cells": len(roster) * len(CELLS),
        "shapes": dict(shape_counts), "flow": dict(flow), "failures": dict(failures),
        "pre_actionable_by_shape": dict(pre_actionable_by_shape),
        "pre_failure_reasons_by_shape": {shape: dict(counts) for shape, counts in pre_failure_reasons_by_shape.items()},
        "endpoint_availability_by_cell": {cell: dict(counts) for cell, counts in availability.items()},
        "nominated_trace_parity": dict(trace_parity), "informative_primary_clusters": dict(informative),
        "precision_half_width": PRECISION, "informative_floor": floor, "planning_rate": q,
        "selected_tier": selected,
        "timing_seconds": {
            path: {"n": len(values), "mean": mean(values), "max": max(values)} for path, values in paths.items()
        },
        "forecast_hours_by_tier": {
            tier: {"mean_cluster": tier * mean(cluster_seconds) / 3600,
                   "slowest_cluster": tier * max(cluster_seconds) / 3600,
                   "expected_informative": tier * q}
            for tier in TIERS
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    args = parser.parse_args()
    print(json.dumps(summarize(args.run), indent=2))
