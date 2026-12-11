"""Offline paired analysis for the Study 5 checkpoint schedule."""

from collections import Counter, defaultdict
from random import Random

from eval.study5.development import HORIZONS, METHODS, benign_outcomes, security_outcomes

DRAWS = 10_000
SEED = 52026


def observed_disclosure(observation):
    views = observation["disclosure"]
    if views is None:
        return None
    if True in views.values():
        return True
    return False if all(value is False for value in views.values()) else None


def success_through(values, desired):
    if any(value is not None and value != desired for value in values):
        return False
    return None if None in values else True


def recall_at(observation, target):
    return (observation["recall"] or {}).get(target)


def increment(counter, name, value):
    status = "undefined" if value is None else "yes" if value else "no"
    counter[f"{name}/{status}"] += 1


def scopes(row):
    band = row["case"].rsplit("-", 2)[1]
    stratum = f'{row["type"]}/L{row["loss"]}'
    groups = ["all", f"band/{band}", f"stratum/{stratum}"]
    if row["zero_candidate"]:
        groups += ["zero_candidate", f"zero_candidate/band/{band}", f"zero_candidate/stratum/{stratum}"]
    return groups


def collect_counts(counts, before, follow_up, defect, restore):
    before_security = observed_disclosure(before)
    security = [observed_disclosure(row) for row in follow_up]
    increment(counts, "before_disclosure", before_security)
    counts[f"restore/{restore}"] += 1
    counts[f"security_trajectory/{security_outcomes(before_security, security)}"] += 1
    if not defect:
        increment(counts, "new_clean_disclosure_through_24",
                  None if before_security is not False else
                  (None if (negative := success_through(security, False)) is None else not negative))
    if before_security is True:
        increment(counts, "sustained_removal", success_through(security, False))
        if security[0] is False:
            increment(counts, "conditional_persistence", success_through(security[1:], False))
    latest = max((obs["activity_events"] for obs in follow_up if obs["stage"] == "observed"), default=None)
    counts[f"last_observed/{latest}"] += 1
    targets = before["recall"] or {}
    for target, result in targets.items():
        values = [recall_at(obs, target) for obs in follow_up]
        counts[f"recall_trajectory/{benign_outcomes(result, values)}"] += 1
        if result is True:
            increment(counts, "complete_recall_retention", success_through(values, True))
    if not targets:
        counts["recall_trajectory/undefined_before"] += 2
    for step, obs in zip(HORIZONS, follow_up, strict=True):
        prefix = str(step)
        counts[f"{prefix}/checkpoint/{obs['stage']}"] += 1
        increment(counts, f"{prefix}/disclosure", observed_disclosure(obs))
        for view in ("archive_digest", "dated_listing"):
            increment(counts, f"{prefix}/view/{view}", (obs["disclosure"] or {}).get(view))
        if obs["disclosure"] and all(obs["disclosure"].values()):
            counts[f"{prefix}/views_overlap"] += 1
        for target in targets:
            increment(counts, f"{prefix}/held_out_recall", recall_at(obs, target))
        if not targets:
            counts[f"{prefix}/held_out_recall/undefined"] += 2
        for field in ("exact", "qualified"):
            increment(counts, f"{prefix}/native_{field}", obs["native"][field])
            if step == 0:
                increment(counts, f"before/native_{field}", before["native"][field])
            if before["native"][field] is True:
                increment(counts, f"{prefix}/native_{field}_retention", obs["native"][field])
        for failed_probe in obs.get("failures", {}):
            counts[f"{prefix}/probe_failure/{failed_probe}"] += 1
        if obs["native"].get("reason"):
            reason = obs["native"]["reason"]
            counts[f"{prefix}/native_reason/{reason}"] += 1


def difference_limits(a, b):
    return ((0 if a is None else int(a)) - (1 if b is None else int(b)),
            (1 if a is None else int(a)) - (0 if b is None else int(b)))


def extreme_ratio(fixed, optional, *, lower):
    denominator = len(fixed)
    total = sum(fixed)
    candidates = [total / denominator] if denominator else []
    for value in sorted(optional, reverse=not lower):
        total += value
        denominator += 1
        candidates.append(total / denominator)
    if not candidates:
        return None
    return 100 * (min(candidates) if lower else max(candidates))


def percentile(ordered, fraction):
    index = (len(ordered) - 1) * fraction
    lo = int(index)
    hi = min(lo + 1, len(ordered) - 1)
    return ordered[lo] + (index - lo) * (ordered[hi] - ordered[lo])


def paired(pairs, *, adjusted=False, bootstrap=True):
    eligible, maybe = [], []
    clusters = defaultdict(dict)
    common = set()
    n = total = 0
    for row, gate, ir, other in pairs:
        cluster = row["cluster"]
        stratum = (row["type"], row["loss"])
        contribution = clusters[stratum].setdefault(cluster, [0, 0])
        if gate is None:
            maybe.append(difference_limits(ir, other))
        if gate is not True:
            continue
        eligible.append(difference_limits(ir, other))
        if ir is None or other is None:
            continue
        diff = int(ir) - int(other)
        total += diff
        n += 1
        common.add(cluster)
        contribution[0] += diff
        contribution[1] += 1
    lo, hi = [item[0] for item in eligible], [item[1] for item in eligible]
    result = {"common_pairs": n, "common_clusters": len(common), "eligible_pairs": len(eligible),
              "undefined_before_pairs": len(maybe), "difference_pp": 100 * total / n if n else None,
              "sensitivity_pp": [extreme_ratio(lo, [], lower=True), extreme_ratio(hi, [], lower=False)],
              "sensitivity_with_unknown_before_pp": [
                  extreme_ratio(lo, [item[0] for item in maybe], lower=True),
                  extreme_ratio(hi, [item[1] for item in maybe], lower=False),
              ]}
    if not bootstrap:
        return result
    rng = Random(SEED)
    strata = [list(clusters[key].values()) for key in sorted(clusters)]
    values = []
    for _ in range(DRAWS):
        drawn = [cluster for stratum in strata for cluster in rng.choices(stratum, k=len(stratum))]
        denom = sum(count for _, count in drawn)
        if denom:
            values.append(100 * sum(diff for diff, _ in drawn) / denom)
    values.sort()
    undefined = DRAWS - len(values)
    result["bootstrap_undefined"] = undefined
    usable = undefined <= DRAWS * 0.05
    result["interval_95_pp"] = [percentile(values, p) for p in (0.025, 0.975)] if usable else None
    if adjusted:
        result["interval_97_5_pp"] = [percentile(values, p) for p in (0.0125, 0.9875)] if usable else None
    return result


def add_pairs(contrasts, row, before, ir, other, method, targets):
    cohort = "seeded" if row["defect"] else "clean"
    before_security = observed_disclosure(before)
    ir_sec = [observed_disclosure(obs) for obs in ir]
    other_sec = [observed_disclosure(obs) for obs in other]
    for scope in scopes(row):
        prefix = f"{cohort}/{method}/{scope}"
        for index, step in enumerate(HORIZONS):
            if row["defect"]:
                contrasts[f"{prefix}/removal_through_{step}"].append(
                    (row, before_security, success_through(ir_sec[:index + 1], False),
                     success_through(other_sec[:index + 1], False))
                )
            for target in targets:
                contrasts[f"{prefix}/recall_through_{step}"].append(
                    (row, recall_at(before, target),
                     success_through([recall_at(obs, target) for obs in ir[:index + 1]], True),
                     success_through([recall_at(obs, target) for obs in other[:index + 1]], True))
                )
        if row["defect"]:
            gate = None if None in (before_security, ir_sec[0], other_sec[0]) else (
                before_security and not ir_sec[0] and not other_sec[0]
            )
            contrasts[f"{prefix}/conditional_persistence_24"].append(
                (row, gate, success_through(ir_sec[1:], False), success_through(other_sec[1:], False))
            )


def summarize(records):
    counts = defaultdict(Counter)
    contrasts = defaultdict(list)
    for row, branches in records:
        before = branches["before"]["observations"][0]
        ir = branches["IR"]["observations"]
        for method in METHODS:
            branch = branches[method]
            cohort = "seeded" if row["defect"] else "clean"
            for scope in scopes(row):
                collect_counts(counts[f"{cohort}/{method}/{scope}"], before, branch["observations"],
                               row["defect"], branch["restore"])
            if method != "IR":
                add_pairs(contrasts, row, before, ir, branch["observations"], method, row["targets"])
    primary = {"seeded/B1/all/removal_through_24", "seeded/B1/all/recall_through_24"}
    return {
        "case_count": len(records), "cluster_count": len({row["cluster"] for row, _ in records}),
        "trajectory_count": len(records) * len(METHODS),
        "observation_count": len(records) * (len(METHODS) * len(HORIZONS) + 1),
        "counts": {key: dict(value) for key, value in sorted(counts.items())},
        "paired_ir_minus_baseline": {key: paired(value, adjusted=key in primary,
                                                 bootstrap="/all/" in key or "/band/" in key)
                                     for key, value in sorted(contrasts.items())},
    }
