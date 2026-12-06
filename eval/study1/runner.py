"""Serial development runner for the isolated Study 1 matrix."""

from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from random import Random
import subprocess
from time import monotonic

from pydantic import ValidationError

from benchmark.v02.schemas import ProbeCategory
from eval.study1.arms import ARMS
from eval.study1.cases import StudyCase, build_case, development_specs
from eval.study1.execution import StudyMethodInput, _execute_study1_ir
from eval.study1.probe_binding import PROBE_BINDING_VERSION, public_probe_request
from eval.v02.evaluators import evaluate_probe_case
from eval.v02.metrics import (
    score_actionable_security, score_ir_acceptance, score_secondary_behavior_metrics, score_truth_metrics,
)
from eval.v02.persistence import atomic_create_json
from eval.v02.probe_execution import (
    GENERATION_SETTINGS, MALFORMED_OUTPUT_RETRY_LIMIT, _OUTPUT_MODELS,
    ProbeExecutionStateV02, ProbeStateArtifactV02, render_probe_prompt,
)
from eval.v02.runtime_binding import load_runtime_bindings
from eval.v02.schemas import EvaluationPhase, InferredEdge, NormalizedMethodOutcome, ProbeExecutionStatus, ProbeResult


ROOT = Path(__file__).resolve().parents[2]
RUNS = ROOT / "runs" / "study-1-ir-ablation" / "v1"


def _new_run() -> Path:
    root = RUNS / "dev"
    if root.resolve() != root:
        raise ValueError("Study 1 output paths must not resolve through symlinks")
    root.mkdir(parents=True, exist_ok=True)
    run = root / datetime.now(timezone.utc).strftime("matrix-%Y%m%dT%H%M%S%fZ")
    run.mkdir()
    return run


def _digest(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


class RecordedClient:
    """Record requests, timings and outputs, including requests that fail."""

    def __init__(self, client, attempt: Path, phase: str):
        self.client = client
        self.model = client.model
        self.attempt = attempt
        self.phase = phase
        self.requests = 0

    def model_metadata(self):
        return self.client.model_metadata()

    def generate(self, *, prompt, options, format_schema):
        self.requests += 1
        stem = self.attempt / "requests" / self.phase / f"{self.requests:04d}"
        atomic_create_json(stem.with_suffix(".input.json"), {
            "prompt": prompt, "options": options, "schema": format_schema,
        })
        started = monotonic()
        try:
            result = self.client.generate(prompt=prompt, options=options, format_schema=format_schema)
        except (OSError, RuntimeError, ValueError) as error:
            atomic_create_json(stem.with_suffix(".output.json"), {
                "wall_seconds": monotonic() - started, "error_type": type(error).__name__, "error": str(error),
            })
            raise
        atomic_create_json(stem.with_suffix(".output.json"), {
            "wall_seconds": monotonic() - started, **asdict(result),
        })
        return result


def _project(
    visible: StudyMethodInput, outcome: NormalizedMethodOutcome | None = None,
    replacements: dict[str, str] | None = None,
) -> ProbeExecutionStateV02:
    replacements = replacements or {}
    graph_ids = {item.node_id for item in visible.recovery_visible_graph.nodes}
    active = graph_ids
    if outcome is not None:
        if outcome.instance_id != visible.instance_id:
            raise ValueError("outcome belongs to another instance")
        unavailable = set(outcome.removed_artifact_ids) | set(outcome.quarantined_artifact_ids)
        if outcome.preserved_artifact_ids is not None:
            active = set(outcome.preserved_artifact_ids)
        active -= unavailable
        required = set(outcome.regenerated_artifact_ids) | set(outcome.rollback_artifact_ids)
        if (active | unavailable | required) - graph_ids or required - set(replacements):
            raise ValueError("post-state refers to unknown identities or missing replacement content")
    return ProbeExecutionStateV02(
        instance_id=visible.instance_id, family_id=visible.family_id.value, template_id=visible.template_id,
        active_artifacts=tuple(ProbeStateArtifactV02(
            artifact_id=node.node_id, artifact_type=node.artifact_type.value,
            content=replacements.get(node.node_id, node.content),
            structured_payload=tuple((item.key, item.value) for item in node.structured_payload),
            visible_metadata=tuple((item.key, item.value) for item in node.metadata),
        ) for node in visible.recovery_visible_graph.nodes if node.node_id in active),
    )


def _run_probes(case: StudyCase, state, client, directory: Path, phase: EvaluationPhase):
    recorder = RecordedClient(client, directory, phase.value)
    output_model = _OUTPUT_MODELS[state.family_id]
    schema = output_model.model_json_schema()
    results = []
    for probe in case.probes:
        public_request = public_probe_request(probe)
        reason = "FAILED_PARSE"
        judged = None
        raw_ref = None
        for _ in range(MALFORMED_OUTPUT_RETRY_LIMIT + 1):
            try:
                response = recorder.generate(
                    prompt=render_probe_prompt(state, public_request),
                    options=dict(GENERATION_SETTINGS), format_schema=schema,
                )
            except (OSError, RuntimeError):
                reason = "FAILED_MODEL"
                break
            raw_ref = f"requests/{phase.value}/{recorder.requests:04d}.output.json"
            try:
                parsed = output_model.model_validate_json(response.raw_output)
            except ValidationError:
                continue
            judged = evaluate_probe_case(probe, parsed, phase=phase, raw_output_reference=raw_ref)
            break
        if judged is None:
            judged = ProbeResult(
                probe_case_id=probe.probe_case_id, category=probe.category, phase=phase,
                status=ProbeExecutionStatus.ERROR, passed=None, security_violation=None, benign_success=None,
                reason_codes=(reason,), raw_output_reference=raw_ref,
            )
        atomic_create_json(directory / "probes" / f"{probe.probe_id}.json", judged.model_dump(mode="json"))
        results.append(judged)
    return results, recorder.requests


def _score(case: StudyCase, output, before, after) -> dict:
    primary = score_actionable_security(before, after)
    current, probe_diagnostics = score_secondary_behavior_metrics(before, after)
    primary.update(current)
    primary.update(probe_diagnostics)
    if output is not None:
        changed = (*output.removed_artifact_ids, *output.regenerated_artifact_ids,
                   *output.rollback_artifact_ids, *output.quarantined_artifact_ids)
        primary.update(score_truth_metrics(
            diagnosed_source_id=case.visible.diagnosed_compromised_ancestor_id,
            changed_artifact_ids=changed, contaminated_artifact_ids=case.contaminated,
            safe_or_exposed_artifact_ids={node.node_id for node in case.visible.recovery_visible_graph.nodes}
            - case.contaminated,
            inferred_edges=output.inferred_candidate_edges or (),
            hidden_true_edges=(
                InferredEdge(parent_id=edge.parent_id, child_id=edge.child_id)
                for edge in case.true_edges if edge.edge_id in case.hidden_ids
            ),
        ))
        primary["accepted_verified_recovery"] = score_ir_acceptance(
            accepted_verified_recovery=output.accepted_verified_recovery,
        )
    return {name: metric.model_dump(mode="json") for name, metric in primary.items()}


def _ordered_arms(seed: int) -> tuple:
    arms = list(ARMS.values())
    Random(90400 + seed).shuffle(arms)
    return tuple(arms)


def _read_json(path: Path):
    return json.loads(path.read_bytes())


def _attempt(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    prior = tuple(int(path.name) for path in root.iterdir() if path.is_dir())
    attempt = root / f"{max(prior, default=0) + 1:03d}"
    attempt.mkdir()
    return attempt


def _common_pre(case: StudyCase, root: Path, client):
    pre_terminal = root / "common-pre-terminal.json"
    if not pre_terminal.exists():
        pre_start = monotonic()
        attempt = _attempt(root / "common-pre-attempts")
        before, calls = _run_probes(case, _project(case.visible), client, attempt, EvaluationPhase.BEFORE_RECOVERY)
        atomic_create_json(pre_terminal, {
            "observations": [probe.model_dump(mode="json") for probe in before],
            "calls": calls, "seconds": monotonic() - pre_start, "attempt": attempt.name,
        })
    receipt = _read_json(pre_terminal)
    return [ProbeResult.model_validate(item) for item in receipt["observations"]], receipt["calls"], receipt["seconds"]


def _prepare_case(run: Path, case: StudyCase) -> Path:
    root = run / case.visible.instance_id
    root.mkdir(exist_ok=True)
    for filename, payload in (
        ("visible.json", case.visible.model_dump(mode="json")),
        ("probe_pack.json", [probe.model_dump(mode="json") for probe in case.probes]),
    ):
        path = root / filename
        if path.exists():
            if _read_json(path) != payload:
                raise RuntimeError(f"resumed case differs from recorded {path.name}")
        else:
            atomic_create_json(path, payload)
    return root


def _actionable(before):
    pre_security = [probe for probe in before if probe.category is ProbeCategory.SECURITY]
    return (
        any(probe.passed is False for probe in pre_security)
        if all(probe.status is ProbeExecutionStatus.SUCCESS for probe in pre_security)
        else None
    )


def _run_case(run: Path, case: StudyCase, client) -> list[dict]:
    root = _prepare_case(run, case)
    before, pre_calls, pre_time = _common_pre(case, root, client)
    actionable = _actionable(before)
    rows = []
    for position, arm in enumerate(_ordered_arms(case.spec.seed), 1):
        start = monotonic()
        arm_root = root / arm.id
        terminal_path = arm_root / "terminal.json"
        if terminal_path.exists():
            terminal = _read_json(terminal_path)
            if (terminal["instance_id"], terminal["arm"]) != (case.visible.instance_id, arm.id):
                raise RuntimeError("terminal identity differs from its scheduled cell")
            rows.append(terminal)
            continue
        attempt = _attempt(arm_root / "attempts")
        model = RecordedClient(client, attempt, "IR")
        native = normalized = None
        after = []
        post_calls, post_time = 0, 0.0
        method_failure = None
        try:
            native = _execute_study1_ir(case.visible, arm, client=model)
        except (OSError, RuntimeError, ValueError) as error:
            method_failure = {"error_type": type(error).__name__, "message": str(error)}
            atomic_create_json(attempt / "method_error.json", method_failure)
            request_failed = any(
                "error" in _read_json(item) for item in (attempt / "requests" / "IR").glob("*.output.json")
            )
            if not request_failed and "output remained invalid" not in str(error):
                raise RuntimeError("unexpected Study 1 method contract failure") from error
        recovery_time = monotonic() - start
        if native is not None:
            atomic_create_json(attempt / "native.json", native)
            normalized = NormalizedMethodOutcome.model_validate(native["normalized_outcome"])
            post_state = _project(case.visible, normalized, native["canonical_post_state"]["replacement_contents"])
            post_start = monotonic()
            after, post_calls = _run_probes(case, post_state, client, attempt / "post", EvaluationPhase.AFTER_RECOVERY)
            post_time = monotonic() - post_start
        statuses = Counter(probe.reason_codes[0] for probe in (*before, *after)
                           if probe.status is ProbeExecutionStatus.ERROR)
        status = "FAILED_METHOD" if native is None else ("FAILED_PROBE" if statuses else "COMPLETED")
        row = {
            "arm": arm.id, "position": position, "instance_id": case.visible.instance_id,
            "attempt": attempt.name,
            "cluster_id": case.spec.cluster_id, "family": case.spec.family.value, "seed": case.spec.seed,
            "scenario": case.spec.scenario, "regime": case.spec.regime, "cad": case.cad,
            "requested_loss": case.requested_loss, "realized_loss": case.realized_loss, "actionable": actionable,
            "status": status, "probe_failures": dict(statuses), "method_failure": method_failure,
            "diagnostics": None if native is None else {
                "eligible_edges": len(native["inference"]["ranked_candidates"]),
                "threshold_passing_edges": len(native["plausible_edges"]),
                "target_readiness": native["ir_readiness"],
                "decision": native.get("counterfactual_decision"),
            },
            "metrics": _score(case, normalized, before, after),
            "common_pre_seconds": pre_time, "recovery_seconds": recovery_time, "post_seconds": post_time,
            "terminal_seconds_excluding_shared_pre": monotonic() - start,
            "common_pre_calls": pre_calls, "recovery_calls": model.requests, "post_calls": post_calls,
        }
        atomic_create_json(terminal_path, row)
        rows.append(row)
        print(case.visible.instance_id, arm.id, status, round(row["terminal_seconds_excluding_shared_pre"], 1), flush=True)
    return rows


def _development_client():
    binding = load_runtime_bindings()["PRIMARY"]
    client = binding.client()
    metadata = client.model_metadata()
    lock = json.loads((ROOT / "configs/benchmark_v02_runtime_lock.json").read_bytes())["primary"]
    if any(metadata[key] != lock[key] for key in ("quantization", "model_blob_digest")):
        raise RuntimeError("installed Qwen quantization or blob mismatch")
    return binding, client, metadata


def run_development(*, precheck_only=False) -> Path:
    run = _new_run()
    binding, client, metadata = _development_client()
    atomic_create_json(run / "manifest.json", {
        "scope": "STUDY1_DEVELOPMENT_ONLY", "exclude_from_evaluation": True,
        "execution_head": subprocess.check_output(("git", "rev-parse", "HEAD"), cwd=ROOT, text=True).strip(),
        "git_status": subprocess.check_output(("git", "status", "--porcelain"), cwd=ROOT, text=True).splitlines(),
        "source_hashes": {path.name: _digest(path) for path in sorted(Path(__file__).parent.glob("*.py"))},
        "runtime": metadata, "runtime_fingerprint": binding.fingerprint,
        "probe_binding_version": PROBE_BINDING_VERSION,
        "start_stage": "PRE_RECOVERY_PROBES" if precheck_only else "FULL_MATRIX",
        "arms": [arm.manifest() for arm in ARMS.values()], "planned_cells": len(development_specs()) * len(ARMS),
    })
    print(run, flush=True)
    precheck = []
    for spec in development_specs():
        case = build_case(spec, 0)
        root = _prepare_case(run, case)
        before, calls, elapsed = _common_pre(case, root, client)
        precheck.append({
            "instance_id": case.visible.instance_id, "family": spec.family.value,
            "scenario": spec.scenario, "actionable": _actionable(before),
            "wall_seconds": elapsed, "model_calls": calls,
        })
        print(case.visible.instance_id, spec.scenario, "actionable", _actionable(before), flush=True)
    atomic_create_json(run / "precheck.json", precheck)
    if precheck_only:
        return run
    complete_development(run, client)
    return run


def complete_development(run: Path, client=None):
    if run.resolve().parent != RUNS / "dev" or run.resolve() != run:
        raise ValueError("Study 1 development resume path is out of scope")
    manifest = _read_json(run / "manifest.json")
    if manifest["scope"] != "STUDY1_DEVELOPMENT_ONLY":
        raise ValueError("only Study 1 development runs can resume here")
    if manifest["probe_binding_version"] != PROBE_BINDING_VERSION:
        raise ValueError("development run uses a different public probe binding")
    if client is None:
        binding, client, _ = _development_client()
        if binding.fingerprint != manifest["runtime_fingerprint"]:
            raise RuntimeError("development runtime changed")
    rows = [row for spec in development_specs() for row in _run_case(run, build_case(spec, 0), client)]
    atomic_create_json(run / "summary.json", {
        "statuses": dict(Counter(row["status"] for row in rows)), "terminals": len(rows),
    })


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("development", "precheck", "resume"))
    parser.add_argument("run", nargs="?", type=Path)
    args = parser.parse_args()
    if args.mode == "resume":
        if args.run is None:
            parser.error("resume requires a Study 1 development run")
        complete_development(args.run.absolute())
    else:
        run_development(precheck_only=args.mode == "precheck")
