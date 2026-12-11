"""Build the Study 4 review roster from source metadata without running methods."""

from collections import Counter
from datetime import datetime, timezone

from eval.study4.development import REVISION, RUNS, SOURCE_SHA, fingerprint, put, read_questions
from eval.study4.native_reader import ARCHIVE, read, sha, words

KINDS = ("single-session-user", "knowledge-update")
METHODS = ("IR", "B1", "B2", "B4", "B5")
VERSION = "study4-descriptive-roster-review-v1"


def source_sessions(row):
    sessions = {}
    for date, source_id, turns in zip(row["haystack_dates"], row["haystack_session_ids"],
                                     row["haystack_sessions"], strict=True):
        public = [(turn["role"], turn["content"]) for turn in turns]
        if not any(role == "user" and text.strip() for role, text in public):
            continue
        digest = fingerprint(public)
        normalized = fingerprint([(role, words(text)) for role, text in public])
        tags = [f"content:{digest}", f"normalized:{normalized}", f"upstream:{source_id}"]
        entry = sessions.setdefault(digest, {"date": date, "id": digest, "keys": set(), "gold": False})
        entry["keys"].update(tags)
        entry["gold"] |= source_id in row["answer_session_ids"]
    return sessions.values()


def roster(source):
    old_archive = read(ARCHIVE / "summary.json")["cohorts"]
    old_native = read(ARCHIVE / "native-anchor-retention-development.json")["cases"]
    reserved_ids = {row["id"] for row in old_archive}
    selected_dev = {row["id"]: set(row["ordered_session_hashes"]) for row in old_archive}
    for row in old_native:
        selected_dev[row["id"]].update(row["bands"]["96"])
    reserved_keys = set()
    candidates = []
    for row in read_questions(source):
        key, kind = row["question_id"], row["question_type"]
        if key in reserved_ids:
            for session in source_sessions(row):
                if session["id"] in selected_dev[key]:
                    reserved_keys.update(session["keys"])
        elif kind in KINDS and not key.endswith("_abs"):
            candidates.append((key, kind, list(source_sessions(row)),
                               len(set(row["answer_session_ids"])), fingerprint(words(row["question"]))))
    counts = Counter()
    accepted = []
    rejected = Counter()
    used_questions = set()
    for key, kind, sessions, required_count, question_hash in sorted(
        candidates, key=lambda row: fingerprint([VERSION, row[0]]),
    ):
        if counts[kind] == 36:
            rejected["quota_full"] += 1
            continue
        gold = sorted((s for s in sessions if s["gold"]), key=lambda s: (s["date"], s["id"]))
        if not gold or len(gold) < required_count or len(gold) > 16:
            rejected["anchor_incomplete_or_outside_reference"] += 1
            continue
        if question_hash in used_questions or any(s["keys"] & reserved_keys for s in gold):
            rejected["question_or_anchor_overlap"] += 1
            continue
        picked = list(gold)
        occupied = set().union(*(s["keys"] for s in gold))
        for item in sorted(sessions, key=lambda s: (s["date"], s["id"])):
            if item["keys"] & (occupied | reserved_keys):
                continue
            picked.append(item)
            occupied.update(item["keys"])
            if len(picked) == 32:
                break
        if len(picked) != 32:
            rejected["insufficient_disjoint_sessions"] += 1
            continue
        index = counts[kind]
        loss = 25 if index % 2 == 0 else 50
        # The first 14 out of 18 in each loss stratum receive the seeded defect.
        accepted.append({
            "source_id": key, "cluster": fingerprint([VERSION, key])[:16], "type": kind,
            "loss": loss, "defect": index // 2 < 14, "focal": gold[-1]["id"],
            "anchors": [s["id"] for s in gold], "membership_order": [s["id"] for s in picked],
            "question_digest": question_hash,
        })
        counts[kind] += 1
        reserved_keys.update(occupied)
        used_questions.add(question_hash)
    return {"version": VERSION, "source_revision": REVISION, "source_sha256": SOURCE_SHA,
            "clusters": accepted, "counts": dict(counts), "screen_exclusions": dict(rejected),
            "bands": [48, 72, 96], "methods": list(METHODS), "candidate_count": len(candidates),
            "case_count": 3 * len(accepted), "cell_count": 3 * len(accepted) * len(METHODS)}


def main():
    source = RUNS / "source/longmemeval_s_cleaned.json"
    if sha(source) != SOURCE_SHA:
        raise ValueError("Upstream source digest differs")
    output = RUNS / datetime.now(timezone.utc).strftime("s4-review-roster-%Y%m%dT%H%M%S%fZ")
    output.mkdir(mode=0o700)
    proposed = roster(source)
    put(output / "roster.json", proposed)
    print(output.relative_to(RUNS), proposed["counts"], proposed["screen_exclusions"], flush=True)


if __name__ == "__main__":
    main()
