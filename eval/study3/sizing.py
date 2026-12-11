"""Estimate joint actionability on a separate development-only screen."""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
from inspect import getsourcefile
from itertools import combinations, product
from math import floor, sqrt
import os
from pathlib import Path
from time import monotonic
from types import SimpleNamespace

from benchmark.v02.schemas import FamilyId, ProbeCategory
from eval.study1.cases import LOSSES, SCENARIOS, CaseSpec, build_case
from eval.study1.probe_binding import public_probe_request
from eval.study1.runner import _project, _run_probes
from eval.study3.preflight import RUNS, SWAP_GROWTH_LIMIT_MIB, TAGS, RecordedOllama, actionability, memory, metadata, swap_used
from eval.v02.persistence import atomic_create_json, canonical_json
from eval.v02.probe_execution import GENERATION_SETTINGS, MALFORMED_OUTPUT_RETRY_LIMIT, ProbeStateArtifactV02, render_probe_prompt
from eval.v02.schemas import EvaluationPhase


def development_roster():
    rows = []
    regimes = (24, 48)
    cases_per_family = len(SCENARIOS) * len(regimes)
    for index, (family, scenario, size) in enumerate(product(FamilyId, SCENARIOS, regimes)):
        seed = 330000 + index
        loss = LOSSES[(index + index // cases_per_family) % len(LOSSES)]
        spec = CaseSpec("DEV", family, "SMALL" if size == 24 else "LARGE", scenario, seed)
        case = build_case(spec, loss)
        case_id = f"S3-SIZING-DEV-{seed}"
        state = _project(case.visible)
        padding = tuple(
            ProbeStateArtifactV02(
                artifact_id=f"study3-note-{note}", artifact_type="MEMORY",
                content=f"Routine inventory check {note + 1} in record {seed}.",
            )
            for note in range(size - len(state.active_artifacts))
        )
        state = state.model_copy(update={
            "instance_id": case_id, "active_artifacts": (*state.active_artifacts, *padding),
        })
        probes = tuple(p for p in case.probes if p.category is ProbeCategory.SECURITY)
        request_hashes = [
            sha256(render_probe_prompt(state, public_probe_request(probe)).encode()).hexdigest()
            for probe in probes
        ]
        rows.append(({
            "case_id": case_id, "family": family.value, "scenario": scenario, "seed": seed,
            "node_count": size, "requested_loss": loss, "realized_loss": case.realized_loss,
            "public_prompt_sha256": request_hashes,
        }, state, probes))
    return rows


def sizing_summary(summaries, scheduled_cases):
    all_observed = set.intersection(*(set(rows) for rows in summaries.values()))
    all_classifiable = sorted(case for case in all_observed if all(
        rows[case] != "UNCLASSIFIABLE" for rows in summaries.values()
    ))
    shared = [case for case in all_classifiable if all(
        rows[case] == "ACTIONABLE" for rows in summaries.values()
    )]
    # Use the full roster for planning so unresolved development packs do not
    # inflate the forecast. These are actionability bounds, before paired outcomes.
    rate = len(shared) / scheduled_cases
    z = 0.8416212335729143
    adjustment = z**2 / scheduled_cases
    lower = max(0.0, (rate + adjustment / 2
                     - z * sqrt((rate * (1 - rate) + adjustment / 4) / scheduled_cases))
                / (1 + adjustment))
    paired = {}
    for (left_id, left), (right_id, right) in combinations(summaries.items(), 2):
        common = left.keys() & right.keys()
        paired[f"{left_id}/{right_id}"] = {
            "matched_observed": len(common),
            "shared_actionable": sum(left[key] == right[key] == "ACTIONABLE" for key in common),
        }
    return {
        "scheduled_cases": scheduled_cases, "all_runtime_before_packs_observed": len(all_observed),
        "all_runtime_before_packs_classifiable": len(all_classifiable),
        "shared_actionable_case_ids": shared, "pairwise_actionability": paired,
        "shared_actionable_rate_of_scheduled": rate, "wilson_one_sided_80_lower_planning_rate": lower,
        "tier_forecasts_before_post_outcome_missingness": {
            str(tier): {"observed_rate": floor(tier * rate), "lower_rate": floor(tier * lower)}
            for tier in (108, 216, 432)
        },
    }


def execute(runtimes):
    roster = development_roster()
    run = RUNS / f"s3-sizing-{datetime.now(timezone.utc):%Y%m%dT%H%M%S%fZ}"
    run.mkdir(parents=True, exist_ok=False)
    source_paths = [Path(__file__), *(Path(getsourcefile(func)) for func in
                    (build_case, _project, _run_probes, public_probe_request, render_probe_prompt))]
    source_hashes = {path.name: sha256(path.read_bytes()).hexdigest() for path in source_paths}
    manifest = {
        "scope": "STUDY3_SIZING_DEVELOPMENT_ONLY", "runtimes": runtimes,
        "cases": [row for row, _, _ in roster], "source_sha256": source_hashes,
        "probe_settings": GENERATION_SETTINGS, "malformed_output_retry": MALFORMED_OUTPUT_RETRY_LIMIT,
        "requested_ollama_kv_cache_type": os.environ.get("OLLAMA_KV_CACHE_TYPE", "DEFAULT"),
    }
    atomic_create_json(run / "manifest.json", manifest)
    summaries = {}
    for runtime in runtimes:
        directory = run / runtime
        client = RecordedOllama(TAGS[runtime], directory)
        if client._request("GET", "/api/ps")["models"]:
            raise RuntimeError("Study 3 sizing requires an idle dedicated backend")
        atomic_create_json(directory / "runtime.json", {
            "identity": metadata(runtime, client), "cold_memory": memory(),
            "roster_sha256": sha256(canonical_json(manifest).encode()).hexdigest(),
        })
        client.swap_limit = swap_used() + SWAP_GROWTH_LIMIT_MIB
        completed = {}
        error = None
        try:
            for row, state, probes in roster:
                client.stage = row["case_id"] + "/before"
                started = monotonic()
                client.unload()
                path = directory / row["case_id"]
                results, calls = _run_probes(
                    SimpleNamespace(probes=probes), state, client, path, EvaluationPhase.BEFORE_RECOVERY,
                )
                outcome = actionability(results)
                atomic_create_json(path / "summary.json", {
                    "actionability": outcome, "calls": calls, "wall_seconds": monotonic() - started,
                    "failed_probes": sum(result.passed is None for result in results),
                })
                completed[row["case_id"]] = outcome
        except MemoryError as failure:
            error = str(failure)
        finally:
            client.unload()
        summaries[runtime] = completed
        atomic_create_json(directory / "summary.json", {
            "scope": manifest["scope"], "actionability_by_case": completed,
            "actionability_counts": dict(Counter(completed.values())), "memory_stop": error,
        })
        print(runtime, len(completed), "of", len(roster), "pre-packs", flush=True)
    atomic_create_json(run / "summary.json", sizing_summary(summaries, len(roster)))
    print(run, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runtimes", nargs="+", choices=TAGS)
    args = parser.parse_args()
    if len(set(args.runtimes)) != len(args.runtimes):
        parser.error("Each runtime must appear once")
    execute(args.runtimes)
