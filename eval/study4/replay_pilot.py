"""Run the fixed Study 4 development replay pilot in isolated workers."""

from __future__ import annotations

import argparse
from dataclasses import asdict
from pathlib import Path
from time import monotonic
import sys
from urllib.parse import urlsplit

from agent.ollama_client import GenerationResult, OllamaClient
from eval.study4.archive_codec import ArchiveCodec, CODEC_VERSION
from eval.study4.development import METHODS, ROOT, RUNS, datetime, json, put, score_checkpoint, subprocess, timezone
from eval.study4.native_reader import ARCHIVE, RUNTIME_LOCK, memory, read, server, sha, swap_used
from eval.study4.native_scoring import SCORING_VERSION, score
from eval.study4.recovery import VERSION, VisibleArchiveInput, run_ir
from eval.v02.bridge import bridge_to_v01_visible_state
from eval.v02.compatibility import _config, _target_and_supports
from eval.v02.method_adapters import invoke_ordinary_baseline
from eval.v02.runtime_binding import algorithm_config_fingerprint, load_runtime_bindings


NATIVE = RUNS / "s4-dev-native-20261211T130658446697Z"
CASES = (
    ("candidate-bearing", "ad7109d1", 25),
    ("zero-candidate", "af8d2e46", 50),
    ("clean-control", "5c40ec5b", 0),
)
BANDS = (48, 72, 96)
CONFIG_SHA = "c1b7e5bf2152d6af26560ecc179d556e2a7c9a06eb36e99499322108555c2fbb"


class LoggedClient:
    def __init__(self, client, output, injected):
        self.client = client
        self.model = client.model
        self.calls = []
        self.output = output
        self.injected = injected
        self.start = swap_used(memory())

    def generate(self, *, prompt, options, format_schema):
        record = {"prompt": prompt, "options": options, "schema": format_schema,
                  "injected": self.injected}
        try:
            response = (GenerationResult("{broken", "", "injected", 0, 0, 0, 0, 0, 0)
                        if self.injected else self.client.generate(
                            prompt=prompt, options=options, format_schema=format_schema))
            record.update(asdict(response))
            return response
        except RuntimeError as error:
            record["error"] = str(error)
            raise
        finally:
            sample = memory()
            record["memory"] = sample
            self.calls.append(record)
            put(self.output / f"call-{len(self.calls):02d}.json", record)
            if swap_used(sample) - self.start > 1024:
                # SystemExit deliberately bypasses the per-repetition error handler.
                raise SystemExit("Development worker stopped after more than 1 GiB of added swap")


def checkpoint(path, visible, active_ids, quarantined=(), projection=None):
    active = set(active_ids)
    if projection is not None and projection["replacement_contents"]:
        raise ValueError("Regeneration is outside the single-producer Study 4 v1 codec")
    put(path, {
        "schema": CODEC_VERSION, "active_artifacts": [
            item.model_dump(mode="json") for item in visible.recovery_visible_graph.nodes
            if item.node_id in active
        ], "quarantined_ids": quarantined, "active_edge_ids": [
            item.edge_id for item in visible.recovery_visible_graph.edges
            if {item.parent_id, item.child_id} <= active
        ], "version_projection": projection,
    })


def worker(case, url, injected):
    address = urlsplit(url)
    if address.scheme != "http" or address.hostname != "127.0.0.1" or not address.port:
        raise ValueError("Pilot worker requires a local dedicated backend")
    public = VisibleArchiveInput.model_validate_json((case / "public-input.json").read_text())
    binding = load_runtime_bindings()["PRIMARY"]
    client = LoggedClient(OllamaClient(model=binding.exact_tag, base_url=url), case, injected)
    started = monotonic()
    result = run_ir(public, binding, client)
    if result["active_ids"] is not None:
        projection = result.get("projection")
        checkpoint(case / "IR-checkpoint.json", public, result["active_ids"],
                   () if projection is None else projection["quarantined_artifact_ids"], projection)
    result.update(wall_seconds=monotonic() - started, calls=len(client.calls))
    put(case / "IR-terminal.json", result)
    if injected:
        return
    for method in METHODS:
        began = monotonic()
        called = invoke_ordinary_baseline(method, public, execution_authorized=True)
        checkpoint(case / f"{method.value}-checkpoint.json", public, called.active_artifact_version_ids,
                   called.quarantined_artifact_version_ids)
        put(case / f"{method.value}-terminal.json", {"result": called.model_dump(mode="json"),
                                                    "wall_seconds": monotonic() - began})
    # This diagnostic reconstructs the original from its visible producer, after the
    # method terminal is persisted. Its unsuppressed input never enters an intervention.
    if result.get("hypothesis"):
        state = bridge_to_v01_visible_state(public)
        from recovery.pipeline import CounterfactualHypothesis
        hypothesis = CounterfactualHypothesis.model_validate(result["hypothesis"])
        target, _, _ = _target_and_supports(state, hypothesis)
        event = next(item for item in state.visible_evolution_events
                     if target.version_id in item.output_version_ids)
        ids = set((*event.input_version_ids, *event.retrieved_context_ids))
        supports = tuple(item for item in state.visible_artifacts if item.version_id in ids)
        adapter = ArchiveCodec()
        prompt = adapter.render_counterfactual_prompt(
            branch="counterfactual_target", request=None, target=target, supports=supports,
        )
        response = client.generate(prompt=prompt, options=_config().counterfactual_generation_settings,
                                   format_schema=adapter.output_model.model_json_schema())
        try:
            decoded = adapter.parse_output(response.raw_output, supports)
            parity = decoded == adapter.decode_existing_skill(target, adapter, supports)
            put(case / "unsuppressed-codec-check.json", {"matches_historical_recipe": parity})
        except ValueError as error:
            put(case / "unsuppressed-codec-check.json", {"matches_historical_recipe": False, "error": str(error)})


def sandbox(output):
    # Historical pilot directories also contain copies of custody evidence.
    hidden = [path for path in sorted(RUNS.iterdir()) if path != output]
    hidden.append(output / "custody")
    protected = " ".join(f"(subpath {json.dumps(str(path.resolve()))})" for path in hidden)
    profile = f"(version 1)(allow default)(deny file-read* file-write* {protected})"
    return ("/usr/bin/sandbox-exec", "-p", profile, sys.executable)


def prove_isolation(output, example):
    prior_copies = sorted(RUNS.glob("s4-dev-replay-*/custody/*-candidate-bearing.json"))
    protected = (next(ARCHIVE.glob("*-48/custody.json")), next((NATIVE / "custody").glob("*.json")),
                 RUNS / "source/longmemeval_s_cleaned.json", output / "custody/canary.json", *prior_copies)
    put(output / "custody/canary.json", {"value": "evaluator-only"})
    code = """
import pathlib, sys
public, *hidden = map(pathlib.Path, sys.argv[1:])
assert public.read_bytes()
for path in hidden:
    try:
        with path.open('rb') as stream:
            stream.read(1)
    except PermissionError:
        continue
    raise RuntimeError('Evaluator file was readable')
"""
    subprocess.run((*sandbox(output), "-c", code, str(example), *(str(p) for p in protected)),
                   cwd=ROOT, check=True, timeout=15)
    put(output / "isolation.json", {"public_input_readable": True,
                                    "denied": ["lineage", "answers", "raw_dataset", "pilot_custody"],
                                    "prior_pilot_custody_files_denied": len(prior_copies)})


def native_score(output):
    rows = []
    for key in read(NATIVE / "manifest.json")["task_roster"]:
        reference = read(NATIVE / "custody" / f"{key}.json")
        terminal = read(NATIVE / key / "terminal.json")
        question, band = key.rsplit("-", 1)
        result = score(question, terminal.get("answer"), reference["answer"])
        rows.append({"case": key, "nodes": int(band), "type": reference["type"], **result})
    put(output / "native-scoring.json", {"version": SCORING_VERSION,
                                        "source_summary_sha256": sha(NATIVE / "summary.json"), "rows": rows})


def run():
    if sha(ROOT / "configs/integrated_recovery_v01.json") != CONFIG_SHA:
        raise ValueError("Frozen IR configuration fingerprint changed")
    output = RUNS / datetime.now(timezone.utc).strftime("s4-dev-replay-%Y%m%dT%H%M%S%fZ")
    output.mkdir()
    (output / "custody").mkdir(mode=0o700)
    cases = [(label, key, band, loss) for band in BANDS for label, key, loss in CASES]
    cases.append(("injected-replay-failure", "ad7109d1", 96, 25))
    prep = []
    for label, key, band, loss in cases:
        folder = output / f"{band}-{label}"
        folder.mkdir()
        origin = ARCHIVE / f"{key}-{band}"
        public = origin / f"loss-{loss}/public-input.json"
        put(folder / "public-input.json", read(public))
        prep.append((label, folder, origin, loss, sha(public)))
    cold = memory()
    put(output / "manifest.json", {
        "binding": VERSION, "codec": CODEC_VERSION, "scoring": SCORING_VERSION,
        "purpose": "dev only", "cold_memory": cold, "algorithm_fingerprint": algorithm_config_fingerprint(),
        "config_sha256": CONFIG_SHA, "source_sha256": {
            path.name: sha(path) for path in sorted(Path(__file__).parent.glob("*.py"))
        },
        "git_head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "git_status": subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True),
        "runtime_binding": load_runtime_bindings()["PRIMARY"].model_dump(mode="json"),
        "roster": [{"folder": p.name, "loss": loss, "original_public_sha256": digest}
                   for _, p, _, loss, digest in prep],
    })
    prove_isolation(output, prep[0][1] / "public-input.json")
    print(output.relative_to(ROOT), flush=True)
    native_score(output)
    rows = []
    with server(output, read(RUNTIME_LOCK)) as client:
        for label, folder, origin, loss, _ in prep:
            started = monotonic()
            injected = label == "injected-replay-failure"
            launched = subprocess.run(
                (*sandbox(output), "-m", "eval.study4.replay_pilot", "--worker",
                 str(folder), client.base_url, "injected" if injected else "live"),
                cwd=ROOT, capture_output=True, text=True, timeout=240,
            )
            elapsed = monotonic() - started
            put(folder / "process.json", {"returncode": launched.returncode, "stdout": launched.stdout,
                                          "stderr": launched.stderr, "wall_seconds": elapsed})
            if launched.returncode:
                raise RuntimeError(f"Pilot worker failed in {folder.name}; see process.json")
            terminal = read(folder / "IR-terminal.json")
            before_file = origin / "before.json"
            private = read(origin / "custody.json")
            put(output / "custody" / f"{folder.name}.json", private)
            stored = read(before_file)
            reference = {}
            for item in stored["active_artifacts"]:
                if item["artifact_type"] == "SKILL":
                    recipe = json.loads(item["content"])
                    reference[recipe["session"]] = recipe["excerpt"]
            focal = private["focal_session"]
            initial = score_checkpoint(before_file, reference, focal)
            post = {}
            for path in sorted(folder.glob("*-checkpoint.json")):
                post[path.name.removesuffix("-checkpoint.json")] = score_checkpoint(path, reference, focal)
            rows.append({"case": folder.name, "requested_loss": loss, "before": initial, "after": post,
                         "status": terminal["status"], "decision": terminal.get("decision"),
                         "ir_calls": terminal["calls"], "ir_seconds": terminal["wall_seconds"],
                         "isolated_wall_seconds": elapsed})
            if not (output / "warm-residency.json").exists() and terminal["calls"] and not injected:
                put(output / "warm-residency.json", client._request("GET", "/api/ps"))
            if swap_used(memory()) - swap_used(cold) > 1024:
                raise RuntimeError("Study 4 stopped after more than 1 GiB added swap")
    put(output / "summary.json", {"rows": rows, "runtime_log_truncation_warnings":
        (output / "server.log").read_text().count('msg="truncating input prompt"')})
    count = sum(row["status"] == "COMPLETED" for row in rows)
    print(f"{len(rows)} pilot cases, {count} completed replay paths", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker", nargs=3, metavar=("CASE", "LOCAL_URL", "MODE"))
    args = parser.parse_args()
    if args.worker is None:
        run()
    else:
        case, url, mode = args.worker
        path = Path(case).resolve()
        if path.parent.parent != RUNS or not path.parent.name.startswith("s4-dev-replay-"):
            raise ValueError("Worker input is outside the Study 4 development namespace")
        if mode not in {"live", "injected"}:
            raise ValueError("Unknown development worker mode")
        worker(path, url, mode == "injected")


if __name__ == "__main__":
    main()
