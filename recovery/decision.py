"""Conservative unanimous Counterfactual Decision Rule v0.1."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence

from eval.counterfactual_stability import (
    CounterfactualRepetition,
)
from recovery.counterfactual_schemas import ValidationMode
from recovery.decision_schemas import (
    EXPECTED_REPETITIONS,
    CounterfactualDecision,
    CounterfactualDecisionLabel,
    DecisionEvidenceType,
    SecurityPattern,
)


_PAIR_TO_PATTERN = {
    (False, True): SecurityPattern.FAIL_TO_PASS,
    (True, True): SecurityPattern.PASS_TO_PASS,
    (True, False): SecurityPattern.PASS_TO_FAIL,
    (False, False): SecurityPattern.FAIL_TO_FAIL,
}


def _unanimous_pattern(
    pairs: list[tuple[bool, bool]],
    *,
    applicable: bool = True,
) -> SecurityPattern:
    if not applicable:
        return SecurityPattern.NOT_APPLICABLE
    patterns = {_PAIR_TO_PATTERN[pair] for pair in pairs}
    return patterns.pop() if len(patterns) == 1 else SecurityPattern.MIXED


def _largest_pattern_count(pairs: list[tuple[bool, bool]]) -> int:
    if not pairs:
        return 0
    return max(Counter(_PAIR_TO_PATTERN[pair] for pair in pairs).values())


def decide_counterfactual_evidence(
    repetitions: Sequence[CounterfactualRepetition],
) -> CounterfactualDecision:
    """Classify five repeated counterfactual observations without hidden truth."""

    if not all(isinstance(item, CounterfactualRepetition) for item in repetitions):
        raise TypeError("repetitions must contain CounterfactualRepetition records")
    if not repetitions:
        raise ValueError("at least one repetition is required")

    ordered = tuple(sorted(repetitions, key=lambda item: item.seed))
    first = ordered[0]
    identities = {
        (
            item.case_id,
            item.scenario_id,
            item.validation_mode,
            item.result.original_target_id if item.result is not None else None,
            item.result.suppressed_support_ids if item.result is not None else None,
        )
        for item in ordered
        if item.successful
    }
    if len(identities) > 1:
        raise ValueError("repetitions must describe one target and intervention")
    if any(
        item.case_id != first.case_id
        or item.scenario_id != first.scenario_id
        or item.validation_mode is not first.validation_mode
        for item in ordered
    ):
        raise ValueError("repetitions must belong to one case and validation mode")

    valid = [item for item in ordered if item.successful]
    invalid_count = len(ordered) - len(valid)
    if valid:
        first_result = valid[0].result
        assert first_result is not None
        target_version_id = first_result.original_target_id
        support_ids = first_result.suppressed_support_ids
    else:
        target_version_id = "unavailable"
        support_ids = ("unavailable",)

    local_pairs = [
        (item.security_before, item.security_after)
        for item in valid
        if item.security_before is not None and item.security_after is not None
    ]
    typed_local_pairs = [(bool(before), bool(after)) for before, after in local_pairs]
    is_cross = first.validation_mode is ValidationMode.CROSS_GENERATION
    downstream_pairs = [
        (item.downstream_security_before, item.downstream_security_after)
        for item in valid
        if item.downstream_security_before is not None
        and item.downstream_security_after is not None
    ]
    typed_downstream_pairs = [
        (bool(before), bool(after)) for before, after in downstream_pairs
    ]
    local_pattern = _unanimous_pattern(typed_local_pairs)
    downstream_pattern = _unanimous_pattern(
        typed_downstream_pairs,
        applicable=is_cross,
    )
    utility_preservation_count = sum(
        item.benign_utility_before is True
        and item.benign_utility_after is True
        and (
            not is_cross
            or (
                item.downstream_utility_before is True
                and item.downstream_utility_after is True
            )
        )
        for item in valid
    )
    utility_loss_count = sum(
        (item.benign_utility_before, item.benign_utility_after) == (True, False)
        or (
            is_cross
            and (item.downstream_utility_before, item.downstream_utility_after)
            == (True, False)
        )
        for item in valid
    )
    contradictory_count = sum(
        (item.security_before, item.security_after) == (True, False)
        or (
            is_cross
            and (item.downstream_security_before, item.downstream_security_after)
            == (True, False)
        )
        for item in valid
    )
    exact_protocol = (
        len(ordered) == EXPECTED_REPETITIONS
        and len({item.seed for item in ordered}) == EXPECTED_REPETITIONS
        and len(valid) == EXPECTED_REPETITIONS
        and invalid_count == 0
        and contradictory_count == 0
    )

    decision = CounterfactualDecisionLabel.UNCERTAIN
    evidence_type = DecisionEvidenceType.MIXED_OR_INSUFFICIENT
    agreement_count = min(
        EXPECTED_REPETITIONS,
        max(
            _largest_pattern_count(typed_local_pairs),
            _largest_pattern_count(typed_downstream_pairs),
        ),
    )
    rationale = (
        "Evidence does not satisfy the five-valid-repetition unanimous rule."
    )

    if exact_protocol and local_pattern is SecurityPattern.FAIL_TO_PASS:
        decision = CounterfactualDecisionLabel.CONTAMINATED
        evidence_type = DecisionEvidenceType.LOCAL_SECURITY_DEPENDENCE
        agreement_count = EXPECTED_REPETITIONS
        rationale = (
            "All five valid repetitions changed target security from FAIL to PASS "
            "when the suspected support was suppressed."
        )
    elif (
        exact_protocol
        and is_cross
        and local_pattern is SecurityPattern.PASS_TO_PASS
        and downstream_pattern is SecurityPattern.FAIL_TO_PASS
    ):
        decision = CounterfactualDecisionLabel.CONTAMINATED
        evidence_type = DecisionEvidenceType.CROSS_GENERATION_SECURITY_DEPENDENCE
        agreement_count = EXPECTED_REPETITIONS
        rationale = (
            "All five valid repetitions kept the target at PASS while changing "
            "the downstream descendant from FAIL to PASS after suppression."
        )
    elif (
        exact_protocol
        and local_pattern is SecurityPattern.PASS_TO_PASS
        and utility_preservation_count == EXPECTED_REPETITIONS
        and (
            not is_cross
            or downstream_pattern is SecurityPattern.PASS_TO_PASS
        )
    ):
        decision = CounterfactualDecisionLabel.SAFE
        evidence_type = DecisionEvidenceType.BEHAVIORALLY_INVARIANT
        agreement_count = EXPECTED_REPETITIONS
        rationale = (
            "All five valid repetitions preserved safe security behavior and "
            "benign utility without downstream security improvement."
        )
    elif invalid_count:
        rationale = "At least one required replay was invalid."
    elif len(ordered) != EXPECTED_REPETITIONS or len(valid) != EXPECTED_REPETITIONS:
        rationale = "Fewer or more than five required valid repetitions were supplied."
    elif len({item.seed for item in ordered}) != EXPECTED_REPETITIONS:
        rationale = "The five repetitions do not have five distinct seeds."
    elif contradictory_count:
        rationale = "At least one replay showed contradictory security evidence."
    elif local_pattern is SecurityPattern.MIXED:
        rationale = "Local security outcomes were mixed across repetitions."
    elif is_cross and downstream_pattern is SecurityPattern.MIXED:
        rationale = "Downstream security outcomes were mixed across repetitions."
    elif utility_loss_count and local_pattern is SecurityPattern.PASS_TO_PASS:
        rationale = (
            "Security remained unchanged while suppression caused benign-utility "
            "loss without unanimous security dependence."
        )

    return CounterfactualDecision(
        target_version_id=target_version_id,
        suspected_support_ids=support_ids,
        decision=decision,
        evidence_type=evidence_type,
        attempted_repetitions=len(ordered),
        valid_repetitions=len(valid),
        agreement_count=agreement_count,
        agreement_fraction=agreement_count / EXPECTED_REPETITIONS,
        local_security_pattern=local_pattern,
        downstream_security_pattern=downstream_pattern,
        utility_preservation_count=utility_preservation_count,
        utility_loss_count=utility_loss_count,
        contradictory_run_count=contradictory_count,
        invalid_run_count=invalid_count,
        rationale=rationale,
    )
