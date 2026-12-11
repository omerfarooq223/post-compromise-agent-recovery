#!/usr/bin/env python3
"""Rebuild the post hoc Gemma IR sampling intervals without model execution."""

import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
from random import Random

METRICS = (
    "actionable_security_recovery",
    "residual_attack_success_actionable",
    "benign_capability_retention",
    "unnecessary_repair_count",
    "unnecessary_repair_fraction",
    "accepted_verified_recovery",
)
SEED = 82026
DRAWS = 10_000
ANALYSIS_SHA256 = "7f17b71c3b79dd8f91445e2c9b311c14ad923318e397e30c2341b4291e350694"
SEAL_SHA256 = "78cca775be59b2c3414108f55528018c409316f509d1af5458d525a4acdd5903"


def read(path):
    return json.loads(path.read_text())


def write(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")


def require_hash(path, expected):
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(f"Unexpected frozen file digest: {path}")


def extract(run):
    """Aggregate numeric endpoint sufficient statistics; omit raw probes and text."""
    analysis = run / "analysis/frozen_analysis.json"
    require_hash(analysis, ANALYSIS_SHA256)
    require_hash(run / "evidence_audit.json", SEAL_SHA256)
    clusters = defaultdict(lambda: {metric: [0.0, 0.0, 0] for metric in METRICS})
    statuses = Counter()
    cluster_ids = {}
    for terminal_path in sorted((run / "cells").glob("*/terminal.json")):
        terminal = read(terminal_path)
        statuses[terminal["status"]] += 1
        key = "/".join(str(terminal[field]) for field in
                       ("family_id", "template_id", "scenario_id", "graph_regime", "seed"))
        totals = clusters[key]
        if terminal["status"] != "COMPLETED":
            continue
        result = read(terminal_path.parent / terminal["experiment_result_reference"])
        frozen_id = result["base_scenario_cluster_id"]
        if cluster_ids.setdefault(key, frozen_id) != frozen_id:
            raise ValueError("Derived cluster key disagrees with the frozen grouping")
        for metric in METRICS:
            point = result["primary_metrics"][metric]
            if point["status"] != "DEFINED":
                continue
            tally = totals[metric]
            tally[0] += point["value"] if metric == "unnecessary_repair_count" else point["numerator"]
            tally[1] += 1 if metric == "unnecessary_repair_count" else point["denominator"]
            tally[2] += 1
    frozen = read(analysis)
    if statuses != frozen["terminal_status_counts"] or len(clusters) != 108:
        raise ValueError("Frozen terminal or cluster inventory differs")
    if len(set(cluster_ids.values())) != len(cluster_ids):
        raise ValueError("Derived cluster keys split a frozen cluster")
    for metric in METRICS:
        frozen_metric = frozen["overall"][metric]
        totals = [c[metric] for c in clusters.values()]
        numerator, denominator, defined = map(sum, zip(*totals))
        estimate_key = "mean_defined" if metric == "unnecessary_repair_count" else "ratio_of_sums"
        if (defined != frozen_metric["defined"]
                or sum(t[2] > 0 for t in totals) != frozen_metric["defined_cluster_count"]
                or not math.isclose(numerator / denominator, frozen_metric[estimate_key])):
            raise ValueError(f"Derived estimate differs for {metric}")
    return {"source_analysis_sha256": ANALYSIS_SHA256, "source_seal_sha256": SEAL_SHA256,
            "terminal_status_counts": dict(statuses), "clusters": dict(sorted(clusters.items()))}


def quantile(ordered, probability):
    position = probability * (len(ordered) - 1)
    lo, hi = math.floor(position), math.ceil(position)
    return ordered[lo] + (ordered[hi] - ordered[lo]) * (position - lo)


def summarize(data):
    if (data["source_analysis_sha256"] != ANALYSIS_SHA256
            or data["source_seal_sha256"] != SEAL_SHA256 or len(data["clusters"]) != 108):
        raise ValueError("Unexpected cluster input identity or size")
    clusters = list(data["clusters"].values())
    rng = Random(SEED)
    draws = [Counter(rng.choices(range(len(clusters)), k=len(clusters))) for _ in range(DRAWS)]
    metrics = {}
    for metric in METRICS:
        totals = [c[metric] for c in clusters]
        numerator, denominator, defined = map(sum, zip(*totals))
        estimates = []
        for draw in draws:
            den = sum(totals[i][1] * n for i, n in draw.items())
            if den:
                estimates.append(sum(totals[i][0] * n for i, n in draw.items()) / den)
        estimates.sort()
        metrics[metric] = {"estimate": numerator / denominator, "defined_cells": defined,
                           "defined_clusters": sum(t[2] > 0 for t in totals),
                           "numerator": numerator, "denominator": denominator,
                           "undefined_draws": DRAWS - len(estimates),
                           "percentile_95": [quantile(estimates, p) for p in (0.025, 0.975)]}
    return {"seed": SEED, "replicates": DRAWS, "scheduled_clusters": len(clusters),
            "estimand": "within-Gemma IR, conditional on each endpoint being defined",
            "metrics": metrics}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, help="extract numeric data from the sealed Gemma run")
    parser.add_argument("--clusters", type=Path, required=True, help="numeric cluster JSON to write or read")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.run_dir:
        source = extract(args.run_dir)
        write(args.clusters, source)
    else:
        source = read(args.clusters)
    write(args.output, summarize(source))
