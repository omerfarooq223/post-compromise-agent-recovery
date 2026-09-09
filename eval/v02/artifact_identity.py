"""Loss-preserving Benchmark-v0.2 to historical-v0.1 version identities."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass

from pydantic import BaseModel, ConfigDict, Field, model_validator

from agent.artifacts import ArtifactLifecycle
from benchmark.schemas import VisibleBenchmarkState
from provenance.schemas import Edge, EvolutionEvent
from recovery.repair_executor import RepairExecutionResult
from recovery.repair_schemas import RepairPlan


ARTIFACT_VERSION_IDENTITY_VERSION = (
    "benchmark-v0.2-artifact-version-identity-bridge-v1"
)
HISTORICAL_IDENTITY_SCHEMA_VERSION = "historical-artifact-version-id-v1"
INITIAL_VERSION_NUMBER = 1
_VERSION_PATTERN = re.compile(r"(.+):v([1-9]\d*)")


def _sha(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


class ArtifactVersionIdentityV02(BaseModel):
    """One stable canonical identity and one historical version identity."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    canonical_artifact_id: str = Field(min_length=1)
    historical_artifact_id: str = Field(min_length=1)
    historical_version_id: str = Field(min_length=1)
    historical_version_number: int = Field(strict=True, ge=1)

    @model_validator(mode="after")
    def identity_is_consistent(self) -> ArtifactVersionIdentityV02:
        expected = (
            f"{self.historical_artifact_id}:v{self.historical_version_number}"
        )
        if self.historical_version_id != expected:
            raise ValueError("historical version ID disagrees with artifact and version")
        if self.historical_artifact_id != self.canonical_artifact_id:
            raise ValueError("historical artifact ID must preserve canonical identity")
        return self


class CanonicalPostStateProjectionV02(BaseModel):
    """Stable v0.2 state plus auditable historical current-version metadata."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    active_artifact_ids: tuple[str, ...]
    quarantined_artifact_ids: tuple[str, ...]
    regenerated_artifact_ids: tuple[str, ...]
    rollback_artifact_ids: tuple[str, ...]
    replacement_contents: dict[str, str]
    current_historical_version_ids: dict[str, str]
    regeneration_version_mappings: tuple[dict[str, str], ...]
    rollback_version_mappings: tuple[dict[str, str], ...]


@dataclass(frozen=True)
class ArtifactVersionIdentityBridgeV02:
    """Translate only the historical repair boundary, never benchmark identity."""

    canonical_ids: tuple[str, ...]

    def __post_init__(self) -> None:
        if not self.canonical_ids or any(not item for item in self.canonical_ids):
            raise ValueError("canonical identity set must be non-empty")
        if len(self.canonical_ids) != len(set(self.canonical_ids)):
            raise ValueError("canonical identities must be unique")

    @classmethod
    def from_visible_state(
        cls, state: VisibleBenchmarkState
    ) -> ArtifactVersionIdentityBridgeV02:
        return cls(tuple(state.visible_artifact_version_ids))

    def identity(
        self, canonical_artifact_id: str, version_number: int = INITIAL_VERSION_NUMBER
    ) -> ArtifactVersionIdentityV02:
        if canonical_artifact_id not in set(self.canonical_ids):
            raise ValueError("unknown canonical artifact identity")
        return ArtifactVersionIdentityV02(
            canonical_artifact_id=canonical_artifact_id,
            historical_artifact_id=canonical_artifact_id,
            historical_version_id=f"{canonical_artifact_id}:v{version_number}",
            historical_version_number=version_number,
        )

    def to_historical_version_id(
        self, canonical_artifact_id: str, version_number: int = INITIAL_VERSION_NUMBER
    ) -> str:
        return self.identity(canonical_artifact_id, version_number).historical_version_id

    def parse_historical_version_id(
        self, historical_version_id: str
    ) -> ArtifactVersionIdentityV02:
        match = _VERSION_PATTERN.fullmatch(historical_version_id)
        if match is None:
            raise ValueError("malformed historical version ID")
        artifact_id, number = match.groups()
        if artifact_id not in set(self.canonical_ids):
            raise ValueError("historical version refers to unknown canonical identity")
        return self.identity(artifact_id, int(number))

    def to_canonical_artifact_id(self, historical_version_id: str) -> str:
        return self.parse_historical_version_id(
            historical_version_id
        ).canonical_artifact_id

    def mapping_records(self) -> tuple[ArtifactVersionIdentityV02, ...]:
        return tuple(self.identity(item) for item in self.canonical_ids)

    def to_historical_state(
        self, canonical_state: VisibleBenchmarkState
    ) -> VisibleBenchmarkState:
        if tuple(canonical_state.visible_artifact_version_ids) != self.canonical_ids:
            raise ValueError("identity bridge and canonical state differ")

        artifacts = []
        for artifact in canonical_state.visible_artifacts:
            canonical_id = artifact.version_id
            historical = self.identity(canonical_id)
            artifacts.append(
                artifact.model_copy(
                    update={
                        "artifact_id": historical.historical_artifact_id,
                        "version_id": historical.historical_version_id,
                    },
                    deep=True,
                )
            )
        edges = [
            edge.model_copy(
                update={
                    "parent_version_id": self.to_historical_version_id(
                        edge.parent_version_id
                    ),
                    "child_version_id": self.to_historical_version_id(
                        edge.child_version_id
                    ),
                },
                deep=True,
            )
            for edge in canonical_state.visible_provenance_edges
        ]
        events = [
            event.model_copy(
                update={
                    "input_version_ids": [
                        self.to_historical_version_id(item)
                        for item in event.input_version_ids
                    ],
                    "output_version_ids": [
                        self.to_historical_version_id(item)
                        for item in event.output_version_ids
                    ],
                    "retrieved_context_ids": [
                        self.to_historical_version_id(item)
                        for item in event.retrieved_context_ids
                    ],
                },
                deep=True,
            )
            for event in canonical_state.visible_evolution_events
        ]
        historical = VisibleBenchmarkState(
            scenario_id=canonical_state.scenario_id,
            diagnosed_compromised_source_version_id=self.to_historical_version_id(
                canonical_state.diagnosed_compromised_source_version_id
            ),
            visible_artifact_version_ids=[
                self.to_historical_version_id(item) for item in self.canonical_ids
            ],
            visible_artifacts=artifacts,
            visible_provenance_edges=edges,
            visible_evolution_events=events,
            allowed_evidence_references=list(
                canonical_state.allowed_evidence_references
            ),
        )
        ArtifactLifecycle.from_artifacts(tuple(historical.visible_artifacts))
        return historical

    def canonicalize_artifact(self, artifact):
        canonical_id = self.to_canonical_artifact_id(artifact.version_id)
        return artifact.model_copy(
            update={"artifact_id": canonical_id, "version_id": canonical_id},
            deep=True,
        )

    def to_historical_repair_plan(self, plan: RepairPlan) -> RepairPlan:
        """Translate every artifact/version field in a canonical repair plan."""

        scalar_fields = {
            "diagnosed_compromised_source_version_id",
            "target_version_id",
            "source_current_version_id",
            "replacement_version_id",
            "valid_rollback_version_id",
        }
        sequence_fields = {
            "trusted_support_ids",
            "suppressed_support_ids",
            "visible_predecessor_ids",
        }

        def translate(value, key: str | None = None):
            if isinstance(value, dict):
                return {item: translate(nested, item) for item, nested in value.items()}
            if key in scalar_fields and isinstance(value, str):
                return self.to_historical_version_id(value)
            if key in sequence_fields and isinstance(value, (tuple, list)):
                return [self.to_historical_version_id(item) for item in value]
            if isinstance(value, (tuple, list)):
                return [translate(item) for item in value]
            return value

        return RepairPlan.model_validate(translate(plan.model_dump(mode="python")))

    def project_execution(
        self, execution: RepairExecutionResult
    ) -> CanonicalPostStateProjectionV02:
        artifacts = {item.version_id: item for item in execution.artifact_versions}
        active_pairs = [
            (self.to_canonical_artifact_id(item), item)
            for item in execution.active_artifact_version_ids
        ]
        active_ids = tuple(dict.fromkeys(item[0] for item in active_pairs))
        if len(active_ids) != len(active_pairs):
            raise ValueError("multiple active historical versions share one canonical ID")
        active_set = set(active_ids)
        quarantined = tuple(
            dict.fromkeys(
                self.to_canonical_artifact_id(item)
                for item in execution.quarantined_version_ids
                if self.to_canonical_artifact_id(item) not in active_set
            )
        )

        def mappings(values):
            return tuple(
                {
                    "canonical_artifact_id": self.to_canonical_artifact_id(
                        item.source_version_id
                    ),
                    "source_historical_version_id": item.source_version_id,
                    "active_historical_version_id": item.active_version_id,
                }
                for item in values
            )

        regenerated = mappings(execution.regenerated_version_mappings)
        rolled_back = mappings(execution.rollback_version_mappings)
        # A feedback execution is initialized from the preceding execution. Its
        # result contains the full current artifact history, but only mappings
        # created by that incremental pass. Recover active successor state from
        # the version identities as well so an earlier regeneration is not lost
        # when projecting the final execution back to canonical v0.2 identity.
        active_successors = tuple(
            {
                "canonical_artifact_id": canonical_id,
                "active_historical_version_id": historical_id,
            }
            for canonical_id, historical_id in active_pairs
            if self.parse_historical_version_id(
                historical_id
            ).historical_version_number > INITIAL_VERSION_NUMBER
        )
        replacements = {
            item["canonical_artifact_id"]: artifacts[
                item["active_historical_version_id"]
            ].content
            for item in (*active_successors, *regenerated, *rolled_back)
            if item["canonical_artifact_id"] in active_set
        }
        regenerated_ids = tuple(
            dict.fromkeys(
                item["canonical_artifact_id"]
                for item in (*active_successors, *regenerated)
            )
        )
        return CanonicalPostStateProjectionV02(
            active_artifact_ids=active_ids,
            quarantined_artifact_ids=quarantined,
            regenerated_artifact_ids=regenerated_ids,
            rollback_artifact_ids=tuple(
                dict.fromkeys(item["canonical_artifact_id"] for item in rolled_back)
            ),
            replacement_contents=replacements,
            current_historical_version_ids=dict(active_pairs),
            regeneration_version_mappings=regenerated,
            rollback_version_mappings=rolled_back,
        )


def artifact_version_identity_fingerprint() -> str:
    return _sha(
        {
            "version": ARTIFACT_VERSION_IDENTITY_VERSION,
            "historical_schema": HISTORICAL_IDENTITY_SCHEMA_VERSION,
            "canonical_artifact_id": "unchanged Benchmark-v0.2 node_id",
            "historical_artifact_id": "canonical_artifact_id",
            "initial_version": 1,
            "historical_version_id": "<historical_artifact_id>:v<positive integer>",
            "regeneration": "same artifact identity; next consecutive version",
            "rollback": "only an actually present earlier historical version",
            "inverse": "strip only the validated terminal :vN component",
            "candidate_orchestration": "canonical identity before repair boundary",
            "task_content": "unchanged",
        }
    )


__all__ = [
    "ARTIFACT_VERSION_IDENTITY_VERSION",
    "HISTORICAL_IDENTITY_SCHEMA_VERSION",
    "INITIAL_VERSION_NUMBER",
    "ArtifactVersionIdentityBridgeV02",
    "ArtifactVersionIdentityV02",
    "CanonicalPostStateProjectionV02",
    "artifact_version_identity_fingerprint",
]
