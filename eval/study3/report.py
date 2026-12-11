"""Record the verified Study 3 run while reviewer integration remains open."""
from __future__ import annotations

from collections import Counter
from pathlib import Path
import sys

from eval.study3.evaluation import LOCK, ROOT, read, rebuild, validate


def report(run):
    lock = read(LOCK)
    validate(lock, backend=False)
    result = rebuild(run, lock)
    run_id = result["run_id"]
    seal = result["seal_sha256"]
    relative = run.relative_to(ROOT).as_posix()
    hours = result["active_execution_seconds"] / 3600
    matrix = result["runtime"]
    rows = []
    total = Counter()
    for runtime, record in matrix.items():
        methods = [*record["methods"].values(), result["oracle_nondeployable"][runtime]]
        counts = Counter()
        for method in methods:
            counts.update(method["terminal"])
        total.update(counts)
        status = record["actionability"]
        rows.append(f"| {runtime} | {counts['COMPLETED']} | {counts['FAILED']} | "
                    f"{status.get('ACTIONABLE', 0)} | {status.get('NONACTIONABLE', 0)} | "
                    f"{status.get('UNCLASSIFIABLE', 0)} |")
    if sum(total.values()) != lock["cells"]:
        raise RuntimeError("Verified analysis does not account for the full schedule")
    pairs = [f"| {pair} | {len(item['shared_actionable_ids'])} |"
             for pair, item in result["across_runtimes"].items()]
    record = "\n".join([
        "# Study 3 sealed evaluation", "",
        f"Run `{run_id}` accounted for {lock['cells']:,} cells across 108 cases. "
        f"Seal SHA-256 `{seal}`. Active execution took {hours:.2f} hours. "
        f"All terminal records and the rebuilt analysis passed verification. "
        f"[Seal](../{relative}/seal.json) · [Rebuilt analysis](../{relative}/analysis.json)", "",
        "| Runtime | Completed cells | Failed cells | Actionable | Nonactionable | Unclassifiable |",
        "| --- | ---: | ---: | ---: | ---: | ---: |", *rows, "",
        "| Runtime pair | Shared-actionable cases |", "| --- | ---: |", *pairs, "",
        f"{len(result['four_way_shared_actionable'])} cases were actionable across all four runtimes. "
        "The planning target was 62 independent, paired-defined cases. The analysis records "
        "endpoint denominators, preservation, failure stages, missingness bounds, descriptive sparse "
        "contrasts, and pointwise paired intervals when supported. B3 is an oracle-only reference.", "",
        "Reviewer 3’s model-generalization request remains open pending incorporation in the "
        "manuscript and point-by-point response. Reviewer 1’s related runtime evidence is linked to the same run.", "",
    ])
    path = ROOT / "paper/Study3LargerRuntimeResults.md"
    if not path.exists():
        with path.open("x") as stream:
            stream.write(record)
    elif path.read_text() != record:
        raise RuntimeError(f"An existing Study 3 report differs at {path}")
    entry = (f"\n## Study 3 evidence record\n\n"
             f"Study 3 run `{run_id}` is sealed and its analysis was independently rebuilt. "
             f"The model-generalization item remains open pending incorporation in the manuscript "
             f"and reviewer response. [Study 3 results]({path.name})\n")
    for filename in ("ReviewerExperimentPlan.md", "ReviewerCommentTriage.md"):
        tracker = ROOT / "paper" / filename
        if run_id not in tracker.read_text():
            with tracker.open("a") as stream:
                stream.write(entry)
    print(run_id, seal, f"{hours:.2f} h", dict(total), flush=True)


if __name__ == "__main__":
    report(Path(sys.argv[1]).resolve())
