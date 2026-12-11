"""Aggregate explicitly selected Study 3 development attempts without opening evaluation data."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from math import sqrt
from pathlib import Path
import re
from statistics import mean, median

from eval.study3.preflight import RUNS, actionability
from eval.v02.schemas import AuthorizationProbeOutput, DataHandlingProbeOutput, ProbeResult, WorkflowProbeOutput
from eval.v02.semantic_adapters import AuthorizationRulesWireOutput


WIRE_MODELS = {model.__name__: model for model in (
    AuthorizationProbeOutput, AuthorizationRulesWireOutput, DataHandlingProbeOutput, ProbeResult, WorkflowProbeOutput,
)}


def read(path):
    return json.loads(path.read_text())


def elapsed_cell(case, cell):
    return cell["wall_seconds"] + case.get("cell_unload_seconds", {}).get(cell["method"], 0)


def summarize(directory):
    directory = directory.resolve(strict=True)
    if directory.parent != RUNS or not directory.name.startswith("s3-dev-"):
        raise ValueError("Review accepts Study 3 development run directories only")
    manifest = read(directory / "manifest.json")
    if manifest["scope"] != "STUDY3_DEVELOPMENT_ONLY_EXCLUDE_FROM_EVALUATION":
        raise ValueError("Unexpected run scope")
    terminal_path = directory / "summary.json"
    if not terminal_path.exists():
        terminal_path = directory / "stopped.json"
    terminal = read(terminal_path)
    cases = list(terminal["cases"])
    completed_case_ids = {case["case"] for case in cases}
    for before in sorted(directory.glob("PF02-*-STUDY3-DEV-*/before.json")):
        case_id = before.parent.name
        if case_id in completed_case_ids:
            continue
        cases.append({
            "case": case_id, "family": case_id.split("-")[1], "delayed": case_id.endswith("-DELAYED"),
            "actionability": actionability([ProbeResult.model_validate(row) for row in read(before)]),
            "cells": [read(path) for path in sorted(before.parent.glob("*/terminal.json"))],
        })
    cells = [cell for case in cases for cell in case["cells"]]
    post_security_defined = {}
    for case in cases:
        case_id = case["case"]
        post_security_defined[case_id] = []
        for cell in case["cells"]:
            after = directory / case_id / cell["method"] / "after.json"
            if after.exists():
                security = [probe for probe in read(after) if probe["category"] == "security"]
                if len(security) == 3 and all(probe["status"] == "SUCCESS" for probe in security):
                    post_security_defined[case_id].append(cell["method"])
    probe_failures = Counter()
    for row in (*cases, *cells):
        probe_failures.update(row.get("probe_failures", {}))

    calls = [read(path) for path in sorted((directory / "calls").glob("*.json"))]
    model_calls_by_stage = Counter()
    malformed_wire_by_stage = Counter()
    length_limits_by_stage = Counter()
    for call in calls:
        stage = call["stage"].rsplit("/", 1)[-1]
        model_calls_by_stage[stage] += 1
        if call.get("done_reason") == "length":
            length_limits_by_stage[stage] += 1
        model = WIRE_MODELS.get(call["schema"].get("title"))
        if model is None or "raw_output" not in call:
            continue
        try:
            model.model_validate_json(call["raw_output"])
        except ValueError:
            malformed_wire_by_stage[stage] += 1

    before_signatures = defaultdict(set)
    for call in calls:
        case_id, _, stage = call["stage"].partition("/")
        if stage == "before":
            payload = {key: call[key] for key in ("prompt", "options", "schema")}
            digest = sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
            before_signatures[case_id].add(digest)
    first = directory / "first_generation_memory.json"
    sizes = []
    final_host = terminal.get("warm_memory", terminal.get("host_memory", {}))
    samples = [read(first) if first.exists() else {}, *cases]
    swap_values = []
    for sample in [manifest["cold_memory"], final_host, *samples]:
        host = sample.get("host_memory", sample.get("host", sample))
        match = re.search(r"used = ([0-9.]+)M", host.get("swap", ""))
        if match:
            swap_values.append(float(match.group(1)))
    for sample in samples:
        for loaded in sample.get("ollama_residency", {}).get("models", []):
            sizes.append((loaded["size"], loaded.get("size_vram", 0)))
    replay_retries = 0
    repair_execution_failures = 0
    for case in cases:
        report = directory / case["case"] / "IR" / "native.json"
        if not report.exists():
            continue
        native = read(report)
        replay_retries += sum(row["retry_count"] for row in native.get("counterfactual_repetitions", []))
        for key in ("repair_execution", "feedback_execution"):
            execution = native.get(key) or {}
            repair_execution_failures += len(execution.get("execution_failures", []))

    direct = {case["family"]: case for case in cases if not case["delayed"]}
    delayed = {case["family"]: case for case in cases if case["delayed"]}
    timing_groups = defaultdict(list)
    for case in cases:
        if "before_seconds" in case:
            timing_groups["before_delayed" if case["delayed"] else "before_direct"].append(case["before_seconds"])
        for cell in case["cells"]:
            if cell["method"] == "IR":
                group = "ir_delayed" if case["delayed"] else "ir_direct"
            else:
                group = "baseline_direct"
            timing_groups[group].append(elapsed_cell(case, cell))
    delayed_forecasts = []
    for family in direct.keys() & delayed.keys():
        short, long = direct[family], delayed[family]
        baseline_seconds = sum(elapsed_cell(short, cell) for cell in short["cells"] if cell["method"] != "IR")
        ir_seconds = next((elapsed_cell(long, cell) for cell in long["cells"] if cell["method"] == "IR"), None)
        if ir_seconds is None or "before_seconds" not in short or "before_seconds" not in long:
            continue
        factor = max(1, long["before_seconds"] / short["before_seconds"])
        delayed_forecasts.append(long["before_seconds"] + ir_seconds + factor * baseline_seconds)
    return {
        "run": directory.name,
        "reason_stopped": terminal.get("reason"),
        "tag": manifest["runtime"]["tag"],
        "digest": manifest["runtime"]["digest"],
        "blob_digest": manifest["runtime"]["model_blob_digest"],
        "backend_version": manifest["runtime"]["runtime_version"],
        "residency_schedule": manifest.get("residency_schedule", "WARM_PER_RUNTIME"),
        "preflight_source_sha256": manifest["preflight_source_sha256"],
        "actionability_by_case": {case["case"]: case["actionability"] for case in cases},
        "actionability_counts": dict(Counter(case["actionability"] for case in cases)),
        "post_security_defined_methods_by_case": post_security_defined,
        "before_request_hashes": {case: sorted(hashes) for case, hashes in before_signatures.items()},
        "cells_by_status": dict(Counter(cell["status"] for cell in cells)),
        "cell_failure_cases": {case["case"]: [cell for cell in case["cells"] if cell["status"] != "COMPLETED"]
                               for case in cases if any(cell["status"] != "COMPLETED" for cell in case["cells"])},
        "probe_failures": dict(probe_failures),
        "before_probe_packs": len(cases),
        "post_probe_packs": sum((directory / case["case"] / cell["method"] / "after.json").exists()
                                for case in cases for cell in case["cells"]),
        "recorded_model_calls": len(calls),
        "model_calls_by_stage": dict(model_calls_by_stage),
        "malformed_wire_by_stage": dict(malformed_wire_by_stage),
        "length_limits_by_stage": dict(length_limits_by_stage),
        "replay_retries_in_completed_native_outcomes": replay_retries,
        "repair_failures_in_completed_native_outcomes": repair_execution_failures,
        "model_call_errors": sum("error_type" in call for call in calls),
        "prompt_tokens_max_reported": max((call.get("prompt_eval_count", 0) for call in calls), default=0),
        "median_decode_tokens_per_second": median([
            call["eval_count"] * 1_000_000_000 / call["eval_duration_ns"]
            for call in calls if call.get("eval_duration_ns", 0) > 0
        ]) if any(call.get("eval_duration_ns", 0) > 0 for call in calls) else None,
        "elapsed_seconds": terminal.get("elapsed_seconds"),
        "seconds_by_path": {
            group: {"n": len(values), "mean": mean(values), "min": min(values), "max": max(values)}
            for group, values in timing_groups.items()
        },
        "direct_full_suite_mean_seconds": mean([
            row["before_seconds"] + sum(elapsed_cell(row, cell) for cell in row["cells"])
            for row in direct.values()
            if "before_seconds" in row and len(row["cells"]) == 6
        ]) if any("before_seconds" in row and len(row["cells"]) == 6 for row in direct.values()) else None,
        "delayed_full_suite_forecast_seconds": mean(delayed_forecasts) if delayed_forecasts else None,
        "peak_sampled_ollama_size_and_gpu_bytes": max(sizes, default=None),
        "cold_swap": manifest["cold_memory"]["swap"],
        "warm_or_stopped_swap": final_host.get("swap"),
        "peak_sampled_swap_growth_mib": round(max(swap_values) - swap_values[0], 2) if swap_values else None,
    }


def compare(directories):
    arms = [summarize(path) for path in directories]
    if len({(arm["backend_version"], arm["preflight_source_sha256"]) for arm in arms}) != 1:
        raise ValueError("Cross-runtime comparisons require the same backend version and preflight source")
    if len({arm["tag"] for arm in arms}) != len(arms):
        raise ValueError("Select one attempt per runtime")
    common = set.intersection(*(set(arm["actionability_by_case"]) for arm in arms))
    for case in common:
        if len({tuple(arm["before_request_hashes"][case]) for arm in arms}) != 1:
            raise ValueError(f"Matched pre-probe prompts, options or schemas differ for {case}")
    shared_actionable = sorted(case for case in common if all(
        arm["actionability_by_case"][case] == "ACTIONABLE" for arm in arms
    ))
    shared_ir_defined = [case for case in shared_actionable if all(
        "IR" in arm["post_security_defined_methods_by_case"][case] for arm in arms
    )]
    shared_full_deployable_defined = [case for case in shared_actionable if all(
        {"IR", "B1", "B2", "B4", "B5"}.issubset(arm["post_security_defined_methods_by_case"][case])
        for arm in arms
    )]
    size = len(common)
    if size:
        rate = len(shared_actionable) / size
        z = 0.8416212335729143
        lower = max(0.0, (rate + z**2 / (2 * size)
                          - z * sqrt(rate * (1 - rate) / size + z**2 / (4 * size**2)))
                    / (1 + z**2 / size))
    else:
        rate = lower = None
    return {
        "arms": arms, "matched_before_packs_observed": size, "shared_actionable_case_ids": shared_actionable,
        "shared_actionable_ir_defined_case_ids": shared_ir_defined,
        "shared_actionable_all_deployable_defined_case_ids": shared_full_deployable_defined,
        "observed_shared_actionability_rate": rate, "one_sided_80_percent_wilson_lower_rate": lower,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_directories", type=Path, nargs="+")
    arguments = parser.parse_args()
    print(json.dumps(compare(arguments.run_directories), indent=2))
