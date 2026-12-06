"""The prespecified one-factor IR contrasts."""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType

from recovery.scoring import CandidateScoreWeights, CandidateScoringConfig


REFERENCE_SEEDS = (42, 43, 44, 45, 46)
FEATURES = ("semantic", "temporal", "retrieval", "shared_context")


@dataclass(frozen=True)
class Arm:
    id: str
    scoring: CandidateScoringConfig = CandidateScoringConfig()
    replay_seeds: tuple[int, ...] = REFERENCE_SEEDS

    def manifest(self) -> dict:
        return {
            "id": self.id,
            "scoring": self.scoring.model_dump(mode="json"),
            "replay_seeds": list(self.replay_seeds),
        }


def _weight_arm(feature: str, *, omit: bool) -> Arm:
    if omit:
        weights = dict.fromkeys(FEATURES, 0.3333333333)
        weights[feature] = 0.0
        last_retained = next(item for item in reversed(FEATURES) if item != feature)
        weights[last_retained] = 0.3333333334
        arm_id = f"omit_{feature}"
    else:
        weights = dict.fromkeys(FEATURES, 0.2)
        weights[feature] = 0.4
        arm_id = f"upweight_{feature}"
    return Arm(arm_id, CandidateScoringConfig(weights=CandidateScoreWeights(**weights)))


_ARMS = (
    Arm("ir_reference"),
    Arm("threshold_045", CandidateScoringConfig(
        candidate_threshold=0.45, threshold_policy="explicit-override",
    )),
    Arm("threshold_065", CandidateScoringConfig(
        candidate_threshold=0.65, threshold_policy="explicit-override",
    )),
    *(_weight_arm(feature, omit=True) for feature in FEATURES),
    *(_weight_arm(feature, omit=False) for feature in FEATURES),
    Arm("replay_3_v1", replay_seeds=REFERENCE_SEEDS[:3]),
    Arm("replay_7_v1", replay_seeds=(*REFERENCE_SEEDS, 47, 48)),
)
ARMS = MappingProxyType({arm.id: arm for arm in _ARMS})
