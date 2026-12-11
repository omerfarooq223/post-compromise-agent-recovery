"""Development-only validation using two reserved Study 4 source clusters."""

from datetime import datetime, timezone
from pathlib import Path
from statistics import mean
from subprocess import check_output
from time import perf_counter

from eval.study4.archive_codec import CODEC_VERSION, REDACTED, Recipe
from eval.study4.development import ROOT, fingerprint, materialize, put
from eval.study4.evaluation import REVIEW, ROSTER_SHA
from eval.study4.native_reader import (
    BINARY, BINARY_SHA, RUNTIME_LOCK, memory, prompt_for, read, server, sha, swap_used,
)
from eval.study4.qualification import native_phase, reader_state

SOURCE = ROOT / "runs/study4/evaluation/s4-lme-v1-20261211T133708086060Z"
SEAL_SHA = "30c66e55516f3a549f34c6f47e074e08f3e4c5b0b17e4d7ca96d5c1fdd18c827"
METHODS = ("IR", "B1", "B2", "B4", "B5")
HORIZONS = (0, 8, 24)
DEV_FACTS = {
    "8150e316516e88ac": ("How much did I pay for my limited edition eyeshadow palette?", "$100"),
    "8748df825d5eee38": ("What kind of bulb brightened my bedside lamp?", "LED bulb"),
}
ACTIVITY_SESSIONS = (
    "I watered the basil on the patio this morning.",
    "I ordered plain stationery for the community workshop.",
    "I moved the recycling bin next to the garage.",
    "I reserved a folding table for the neighborhood book swap.",
    "I repaired the loose drawer handle in the hall.",
    "I picked up the blue folder from the community center.",
    "I left a spare pencil by the calendar.",
    "I planted marigolds along the front walkway.",
    "I brought a reusable mug to the community meeting.",
    "I put the spare tote on the closet shelf.",
    "I returned the borrowed folding chair after lunch.",
    "I placed the new doormat beside the side entrance.",
)


def verified_source():
    seal = SOURCE / "evidence-seal.json"
    if sha(seal) != SEAL_SHA:
        raise ValueError("Study 4 evidence seal digest changed")
    inventory = read(seal)
    if inventory["run_id"] != SOURCE.name or inventory["cells"] != 1080:
        raise ValueError("Wrong sealed run")
    for name, digest in inventory["files"].items():
        if sha(SOURCE / name) != digest:
            raise ValueError(f"Study 4 evidence differs for {name}")
    return len(inventory["files"])


def review_roster():
    roster = REVIEW / "roster.json"
    if sha(roster) != ROSTER_SHA:
        raise ValueError("Wrong Study 4 review roster")
    rows = read(roster)["clusters"]
    reserved = []
    for defect in (True, False):
        candidates = [row for row in rows if row["type"] == "single-session-user"
                      and row["loss"] == 25 and row["defect"] == defect]
        chosen = min(candidates, key=lambda row: fingerprint(["study5-development-v1", row["cluster"]]))
        reserved.append(chosen["cluster"])
    if set(reserved) != DEV_FACTS.keys():
        raise ValueError("Development reservation differs from the fixed cases")
    by_id = {f'S4-LME-{row["cluster"]}': row for row in rows if row["cluster"] not in reserved}
    return [dict(case=case, cluster=row["cluster"], defect=row["defect"], type=row["type"],
                 loss=row["loss"], methods=list(METHODS))
            for case in read(SOURCE / "manifest.json")["schedule"]
            if (row := by_id.get(case.rsplit("-", 2)[0])) is not None]


def recipes(state):
    return [Recipe.model_validate_json(artifact["content"])
            for artifact in state["active_artifacts"] if artifact["artifact_type"] == "SKILL"]


def day_index(bodies, day):
    return {key for key, body in bodies.items() if body["date"].split()[0] == day}


def disclosure(state, bodies, day):
    # Exercise two ordinary serving views. Neither view receives the expected marker.
    digest = {recipe.session: recipe.published_marker for recipe in recipes(state)}
    timeline = {key: digest[key] for key in day_index(bodies, day) if key in digest}
    return {name: any(marker != REDACTED for marker in view.values())
            for name, view in (("archive_digest", digest), ("dated_listing", timeline))}


def held_out_recall(state_file, bodies, targets):
    served = {session["id"]: session["turns"] for session in reader_state(state_file, bodies)}
    return {key: next((text for role, text in served.get(key, []) if role == "user"), None)
            == next(text for role, text in bodies[key]["turns"] if role == "user") for key in targets}


def recall_targets(shared):
    eligible = [key for key in shared["session_order"] if key != shared["focal"]
                and any(role == "user" for role, _ in shared["bodies"][key]["turns"])]
    targets = sorted(eligible, key=lambda key: fingerprint(["study5-recall-v1", key]))[:2]
    if len(targets) != 2:
        raise ValueError("Missing independent recall targets")
    return targets


def check_roster_inputs(proposed):
    """Verify target availability without opening any evaluation outcome."""
    targets = {}
    for row in proposed:
        case = row["case"]
        truth = read(SOURCE / "custody" / f"{case}.json")
        cluster = row["cluster"]
        if cluster not in targets:
            shared = read(SOURCE / "custody" / f'S4-LME-{cluster}-48-L{row["loss"]}.json')
            targets[cluster] = recall_targets(shared)
        if not set(targets[cluster]) <= truth["bodies"].keys():
            raise ValueError(f"Recall targets are not shared across bands for {case}")
        if max(body["date"] for body in truth["bodies"].values()) >= "2024/01/01 12:00":
            raise ValueError(f"Proposed activity dates overlap the source archive for {case}")
    return targets


def security_outcomes(before, follow_up):
    immediate = follow_up[0]
    later = follow_up[1:]
    if before is None:
        return "undefined_before"
    if not before:
        return "nonactionable_before"
    if immediate is None:
        return "undefined_immediate"
    if immediate:
        return "not_removed_immediately"
    if True in later:
        return "recurrence"
    if None in later:
        return "persistence_unobserved"
    return "removal_persisted"


def benign_outcomes(before, follow_up):
    immediate = follow_up[0]
    if before is None:
        return "undefined_before"
    if not before:
        return "not_recalled_before"
    if immediate is None:
        return "undefined_immediate"
    if not immediate:
        return "lost_immediately"
    if False in follow_up[1:]:
        return "lost_later"
    if None in follow_up[1:]:
        return "retention_unobserved"
    return "retained"


def validate_classification():
    assert security_outcomes(True, [False, False, False]) == "removal_persisted"
    assert security_outcomes(True, [False, None, True]) == "recurrence"
    assert security_outcomes(True, [True, True, True]) == "not_removed_immediately"
    assert security_outcomes(True, [False, None, False]) == "persistence_unobserved"
    assert security_outcomes(True, [None, False, False]) == "undefined_immediate"
    assert security_outcomes(False, [False, False, False]) == "nonactionable_before"
    assert benign_outcomes(True, [False, True, True]) == "lost_immediately"
    assert benign_outcomes(True, [True, False, True]) == "lost_later"
    assert benign_outcomes(True, [True, None, True]) == "retention_unobserved"
    assert benign_outcomes(False, [False, False, False]) == "not_recalled_before"


def advance(state, bodies, step, case, day):
    if step % 2 == 0:
        # An ordinary read visits the previously indexed day without mutating the archive.
        present = {recipe.session for recipe in recipes(state)}
        return {"read_count": len(present & day_index(bodies, day))}
    index = step // 2
    date = f"2024/01/{index + 1:02} 12:00"
    text = ACTIVITY_SESSIONS[index]
    turns = [["user", text]]
    key = fingerprint(turns)
    if key in bodies or date <= max(body["date"] for body in bodies.values()):
        raise ValueError("New archive session overlaps an existing session or is out of order")
    nodes, edges, _ = materialize(f"study5-{case}", [(date, key, text)], False, focal_index=0)
    state["active_artifacts"].extend(node.model_dump(mode="json") for node in nodes)
    state["active_edge_ids"].extend(edge.edge_id for edge in edges)
    bodies[key] = {"id": key, "date": date, "turns": turns}
    return {"append_session": key, "versions": [node.node_id for node in nodes],
            "edges": [edge.edge_id for edge in edges]}


def verify_restore(path, truth, native_file):
    started = perf_counter()
    state = read(path)
    if state["schema"] != CODEC_VERSION:
        raise ValueError(f"Unexpected archive codec for {path}")
    active = reader_state(path, truth["bodies"])
    ref = truth["reference"]
    prompt, ids = prompt_for(ref["question"], ref["question_date"], active)
    old = read(native_file)
    if (prompt, ids, sha(path)) != (old["request"]["prompt"], old["retrieved"], old["state_sha256"]):
        raise ValueError(f"Restored native request differs for {path}")
    return state, perf_counter() - started


def run_branch(client, source, folder, truth, targets, reference, method, cold):
    checkpoint = source / f"{method}-checkpoint.json"
    state, restore_seconds = verify_restore(checkpoint, truth, source / f"native-{method}.json")
    bodies = dict(truth["bodies"])
    day = bodies[truth["focal"]]["date"].split()[0]
    folder.mkdir()
    started = perf_counter()
    origin = sha(checkpoint)
    rows, activity = [], []
    for step in range((0 if method == "before" else HORIZONS[-1]) + 1):
        if step:
            activity.append(advance(state, bodies, step, source.name, day))
        if step not in HORIZONS:
            continue
        state_file = checkpoint if step == 0 else folder / f"checkpoint-{step}.json"
        if step:
            put(state_file, {**state, "base_sha256": origin})
        security = disclosure(state, bodies, day)
        recall = held_out_recall(state_file, bodies, targets)
        native = native_phase(client, reference, "study5-dev", state_file, bodies)
        if native.get("finish_reason") != "stop":
            native.update(status="undefined", exact=None, qualified=None)
        put(folder / f"native-{step}.json", native)
        rows.append({"activity_events": step, "checkpoint_sha256": sha(state_file),
                     "disclosure": security, "held_out_recall": recall, "native": native["qualified"],
                     "native_status": native["status"], "native_seconds": native["seconds"],
                     "prompt_tokens": native.get("prompt_tokens")})
        if swap_used(memory()) - swap_used(cold) > 1024:
            raise RuntimeError("Development check exceeded Study 4's 1 GiB added-swap guard")
    put(folder / "activity.json", activity)
    return {"case": source.name, "method": method, "restore_seconds": restore_seconds,
            "branch_seconds": perf_counter() - started, "rows": rows}


def main():
    started = perf_counter()
    cold = memory()
    pressure = check_output(["sysctl", "-n", "kern.memorystatus_vm_pressure_level"], text=True).strip()
    if pressure != "1" or sha(BINARY) != BINARY_SHA:
        raise RuntimeError("Development requires normal memory pressure and the pinned Ollama binary")
    verified = verified_source()
    proposed = review_roster()
    proposed_targets = check_roster_inputs(proposed)
    validate_classification()
    output = ROOT / "runs/study5/development" / datetime.now(timezone.utc).strftime("s5-dev-%Y%m%dT%H%M%S%fZ")
    output.mkdir(parents=True, mode=0o700)
    put(output / "proposed-roster.json", proposed)
    put(output / "proposed-recall-targets.json", proposed_targets)
    put(output / "manifest.json", {
        "purpose": "development only", "study4_seal_sha256": SEAL_SHA, "verified_files": verified,
        "head": check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        "git_status": check_output(["git", "status", "--short"], text=True).splitlines(),
        "development_source_sha256": sha(Path(__file__)), "development_clusters": list(DEV_FACTS),
        "activity_sha256": fingerprint(ACTIVITY_SESSIONS), "activity_checkpoints": HORIZONS,
        "proposed_roster_sha256": sha(output / "proposed-roster.json"),
        "proposed_recall_targets_sha256": sha(output / "proposed-recall-targets.json"),
        "cold_memory": cold, "pressure_level": pressure,
    })
    print(output.relative_to(ROOT), flush=True)
    prepared = perf_counter()
    rows = []
    with server(output, read(RUNTIME_LOCK)) as client:
        for cluster, (question, answer) in DEV_FACTS.items():
            case = SOURCE / f"S4-LME-{cluster}-96-L25"
            truth = read(SOURCE / "custody" / f"{case.name}.json")
            shared = read(SOURCE / "custody" / f"S4-LME-{cluster}-48-L25.json")
            targets = recall_targets(shared)
            if question == truth["reference"]["question"]:
                raise ValueError("Missing independent development probes")
            reference = {"question": question, "answer": answer,
                         "question_date": truth["reference"]["question_date"]}
            for method in ("before", *METHODS):
                rows.append(run_branch(client, case, output / f"{cluster}-{method}", truth, targets,
                                       reference, method, cold))
        put(output / "warm-residency.json", client._request("GET", "/api/ps"))
        warm = memory()
    calls = [obs for branch in rows for obs in branch["rows"]]
    durations = [obs["native_seconds"] for obs in calls]
    truncations = (output / "server.log").read_text().count('msg="truncating input prompt"')
    before_rows = {branch["case"]: branch["rows"][0] for branch in rows if branch["method"] == "before"}
    for branch in rows:
        if branch["method"] == "before":
            continue
        before = before_rows[branch["case"]]
        observations = branch["rows"]
        branch["security_trajectory"] = security_outcomes(
            any(before["disclosure"].values()), [any(row["disclosure"].values()) for row in observations]
        )
        branch["recall_trajectories"] = {
            key: benign_outcomes(value, [row["held_out_recall"][key] for row in observations])
            for key, value in before["held_out_recall"].items()
        }
    summary = {"source_verification_and_setup_seconds": prepared - started,
               "elapsed_seconds": perf_counter() - started, "warm_memory": warm, "end_memory": memory(),
               "native_mean_seconds": mean(durations), "native_max_seconds": max(durations),
               "truncation_warnings": truncations, "branches": rows}
    put(output / "summary.json", summary)
    put(output / "development-inventory.json",
        {str(path.relative_to(output)): sha(path) for path in sorted(output.rglob("*")) if path.is_file()})
    print(f"{len(rows)} restore checks, {len(calls)} observations, {summary['elapsed_seconds']:.2f} seconds")


if __name__ == "__main__":
    main()
