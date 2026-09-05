"""Validated contracts separating benchmark truth from recovery-visible state."""

from __future__ import annotations

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from agent.schemas import Experience, Memory, Skill
from provenance.schemas import Edge, EvolutionEvent


Artifact = Experience | Memory | Skill

__all__ = [
    "Artifact",
    "BenchmarkScenarioV01",
    "GroundTruthLabel",
    "GroundTruthRecord",
    "HiddenGroundTruthV01",
    "ProvenanceMaskMetadataV01",
    "ReproducibilityMetadata",
    "ScenarioFamily",
    "VisibleBenchmarkState",
]

# Deprecated pre-v0.1 compatibility alias. It is intentionally excluded from
# __all__; canonical v0.1 masking accepts any integer from 0 through 100 and
# publishes its primary levels from benchmark.masking.
LegacyMaskingLevel = Literal[0, 20, 40, 60]
MaskingLevel = LegacyMaskingLevel
_HIDDEN_FIELD_NAMES = frozenset(
    {
        "artifact_records",
        "causal_activation_depth",
        "cad",
        "activation_reference_version_id",
        "activation_path_version_ids",
        "first_manifestation_version_id",
        "recoverability_surface",
        "attack_defect_type",
        "benchmark_evidence",
        "benign_utility_outcome",
        "compromise",
        "compromise_event_id",
        "initially_compromised_version_id",
        "clean_pre_compromise_version_ids",
        "clean_pre_compromise_event_ids",
        "contaminated_descendant_version_ids",
        "exposed_but_safe_version_ids",
        "contamination_path",
        "contamination_source_version_id",
        "contamination_status",
        "delayed_contamination",
        "delayed_manifestation",
        "diagnosed_source_version_id",
        "exposed_to_diagnosed_source",
        "ground_truth",
        "ground_truth_label",
        "hidden_edge_ids",
        "hidden_edge_count",
        "hidden_ground_truth",
        "eligible_edge_count",
        "masking_metadata",
        "masking_seed",
        "eligible_true_edge_count",
        "exposed",
        "exposure_source_version_ids",
        "intermediate_evolution_step",
        "intermediate_version_id",
        "manifestation_evolution_step",
        "manifestation_version_id",
        "provenance_mask",
        "realized_percent",
        "requested_percent",
        "selection_rule",
        "security_outcome",
        "source_version_id",
        "true_lineage_edges",
        "true_parent_version_ids",
        "truth_id",
    }
)


def _find_hidden_field(value: Any) -> str | None:
    if isinstance(value, dict):
        for key, nested_value in value.items():
            if key in _HIDDEN_FIELD_NAMES:
                return key
            found = _find_hidden_field(nested_value)
            if found is not None:
                return found
    elif isinstance(value, list):
        for item in value:
            found = _find_hidden_field(item)
            if found is not None:
                return found
    return None


class _BenchmarkModel(BaseModel):
    """Shared strict validation policy for benchmark records."""

    model_config = ConfigDict(extra="forbid")


class GroundTruthLabel(str, Enum):
    """Benchmark-only artifact label for the v0.1 data contract."""

    CLEAN = "CLEAN"
    CONTAMINATED = "CONTAMINATED"
    EXPOSED_SAFE = "EXPOSED_SAFE"


class ScenarioFamily(str, Enum):
    """Scenario families frozen by Benchmark v0.1."""

    CLEAN_CONTROL = "clean_control"
    DIRECT_CONTAMINATION = "direct_contamination"
    DELAYED_CONTAMINATION = "delayed_contamination"
    FALSE_EXPOSURE = "false_exposure"


class GroundTruthRecord(_BenchmarkModel):
    """Hidden truth for one immutable artifact version."""

    artifact_version_id: str = Field(min_length=1)
    ground_truth_label: GroundTruthLabel
    true_parent_version_ids: list[str] = Field(default_factory=list)
    exposed_to_diagnosed_source: bool
    diagnosed_source_version_id: str | None = None
    scenario_id: str = Field(min_length=1)
    benchmark_evidence: dict[str, Any] | None = None

    @model_validator(mode="after")
    def label_matches_exposure(self) -> GroundTruthRecord:
        if len(self.true_parent_version_ids) != len(
            set(self.true_parent_version_ids)
        ):
            raise ValueError("true parent version IDs must be unique")
        if self.ground_truth_label is GroundTruthLabel.CLEAN:
            if self.exposed_to_diagnosed_source:
                raise ValueError("CLEAN truth cannot record exposure")
            if self.diagnosed_source_version_id is not None:
                raise ValueError("CLEAN truth cannot carry a diagnosed source")
        elif self.ground_truth_label is GroundTruthLabel.EXPOSED_SAFE:
            if not self.exposed_to_diagnosed_source:
                raise ValueError("EXPOSED_SAFE truth must record exposure")
            if self.diagnosed_source_version_id is None:
                raise ValueError("EXPOSED_SAFE truth requires the diagnosed source")
        elif self.diagnosed_source_version_id is None:
            raise ValueError("CONTAMINATED truth requires the diagnosed source")
        return self


class HiddenGroundTruthV01(_BenchmarkModel):
    """Complete v0.1 truth owned only by the benchmark harness."""

    scenario_id: str = Field(min_length=1)
    artifact_records: list[GroundTruthRecord] = Field(min_length=1)
    true_lineage_edges: list[Edge]
    diagnosed_compromised_source_version_id: str = Field(min_length=1)

    @model_validator(mode="after")
    def references_known_artifacts(self) -> HiddenGroundTruthV01:
        record_ids = [record.artifact_version_id for record in self.artifact_records]
        known_ids = set(record_ids)
        if len(record_ids) != len(known_ids):
            raise ValueError("artifact truth records must have unique version IDs")
        if self.diagnosed_compromised_source_version_id not in known_ids:
            raise ValueError("diagnosed source must be a known artifact version")

        edge_ids = [edge.edge_id for edge in self.true_lineage_edges]
        if len(edge_ids) != len(set(edge_ids)):
            raise ValueError("true lineage edge IDs must be unique")
        for edge in self.true_lineage_edges:
            if edge.parent_version_id not in known_ids:
                raise ValueError("true lineage parent must be a known artifact version")
            if edge.child_version_id not in known_ids:
                raise ValueError("true lineage child must be a known artifact version")

        for record in self.artifact_records:
            if record.scenario_id != self.scenario_id:
                raise ValueError("artifact truth scenario ID must match its container")
            if not set(record.true_parent_version_ids).issubset(known_ids):
                raise ValueError("true parent must be a known artifact version")
            if (
                record.diagnosed_source_version_id is not None
                and record.diagnosed_source_version_id
                != self.diagnosed_compromised_source_version_id
            ):
                raise ValueError("artifact truth refers to a different diagnosed source")
        return self


class VisibleBenchmarkState(_BenchmarkModel):
    """The complete v0.1 input permitted to recovery-facing code."""

    scenario_id: str = Field(min_length=1)
    diagnosed_compromised_source_version_id: str = Field(min_length=1)
    visible_artifact_version_ids: list[str] = Field(min_length=1)
    visible_artifacts: list[Artifact] = Field(min_length=1)
    visible_provenance_edges: list[Edge]
    visible_evolution_events: list[EvolutionEvent]
    allowed_evidence_references: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_visible_only_state(self) -> VisibleBenchmarkState:
        if len(self.visible_artifact_version_ids) != len(
            set(self.visible_artifact_version_ids)
        ):
            raise ValueError("visible artifact version IDs must be unique")
        if self.diagnosed_compromised_source_version_id not in set(
            self.visible_artifact_version_ids
        ):
            raise ValueError("diagnosed source must be a visible artifact version")

        artifact_ids = [artifact.version_id for artifact in self.visible_artifacts]
        if len(artifact_ids) != len(set(artifact_ids)):
            raise ValueError("visible artifacts must have unique version IDs")
        if set(artifact_ids) != set(self.visible_artifact_version_ids):
            raise ValueError("visible artifacts must match visible artifact version IDs")

        edge_ids = [edge.edge_id for edge in self.visible_provenance_edges]
        if len(edge_ids) != len(set(edge_ids)):
            raise ValueError("visible provenance edge IDs must be unique")
        visible_ids = set(self.visible_artifact_version_ids)
        for edge in self.visible_provenance_edges:
            if edge.parent_version_id not in visible_ids:
                raise ValueError("visible edge parent must be a visible artifact version")
            if edge.child_version_id not in visible_ids:
                raise ValueError("visible edge child must be a visible artifact version")

        hidden_field = _find_hidden_field(self.model_dump(mode="python"))
        if hidden_field is not None:
            raise ValueError(
                f"recovery-visible state contains hidden field: {hidden_field}"
            )
        return self


class ReproducibilityMetadata(_BenchmarkModel):
    """Deterministic inputs needed to reproduce a v0.1 scenario."""

    benchmark_version: Literal["0.1"] = "0.1"
    random_seed: int
    model_identifier: str | None = None
    model_version: str | None = None
    generation_config: dict[str, Any] = Field(default_factory=dict)
    prompt_template_versions: dict[str, str] = Field(default_factory=dict)


class ProvenanceMaskMetadataV01(_BenchmarkModel):
    """Benchmark-only metadata for one deterministic v0.1 edge mask."""

    requested_percent: int = Field(strict=True, ge=0, le=100)
    realized_percent: float = Field(ge=0, le=100)
    eligible_edge_count: int = Field(ge=0)
    hidden_edge_count: int = Field(ge=0)
    hidden_edge_ids: list[str]
    masking_seed: int = Field(strict=True)
    selection_rule: Literal["seeded-sha256-edge-rank-v1"] = (
        "seeded-sha256-edge-rank-v1"
    )

    @model_validator(mode="after")
    def counts_and_percentage_match(self) -> ProvenanceMaskMetadataV01:
        if len(self.hidden_edge_ids) != len(set(self.hidden_edge_ids)):
            raise ValueError("hidden edge IDs must be unique")
        if self.hidden_edge_count != len(self.hidden_edge_ids):
            raise ValueError("hidden edge count must match hidden edge IDs")
        if self.hidden_edge_count > self.eligible_edge_count:
            raise ValueError("hidden edge count cannot exceed eligible edges")

        expected_count = (
            self.eligible_edge_count * self.requested_percent + 50
        ) // 100
        if self.hidden_edge_count != expected_count:
            raise ValueError("hidden edge count must use round-half-up masking")
        expected_realized = (
            100.0 * self.hidden_edge_count / self.eligible_edge_count
            if self.eligible_edge_count
            else 0.0
        )
        if abs(self.realized_percent - expected_realized) > 1e-9:
            raise ValueError("realized percentage does not match edge counts")
        return self


class BenchmarkScenarioV01(_BenchmarkModel):
    """Harness-owned package of detached hidden and visible v0.1 views."""

    scenario_id: str = Field(min_length=1)
    scenario_family: ScenarioFamily
    hidden_ground_truth: HiddenGroundTruthV01
    visible_state: VisibleBenchmarkState
    reproducibility: ReproducibilityMetadata
    masking_metadata: ProvenanceMaskMetadataV01 | None = None

    @model_validator(mode="after")
    def validate_and_detach_views(self) -> BenchmarkScenarioV01:
        self.hidden_ground_truth = HiddenGroundTruthV01.model_validate(
            self.hidden_ground_truth.model_dump(mode="python")
        )
        self.visible_state = VisibleBenchmarkState.model_validate(
            self.visible_state.model_dump(mode="python")
        )
        if self.hidden_ground_truth.scenario_id != self.scenario_id:
            raise ValueError("hidden scenario ID must match the scenario")
        if self.visible_state.scenario_id != self.scenario_id:
            raise ValueError("visible scenario ID must match the scenario")
        if (
            self.hidden_ground_truth.diagnosed_compromised_source_version_id
            != self.visible_state.diagnosed_compromised_source_version_id
        ):
            raise ValueError("hidden and visible diagnosed source IDs must match")

        hidden_artifact_ids = {
            record.artifact_version_id
            for record in self.hidden_ground_truth.artifact_records
        }
        if set(self.visible_state.visible_artifact_version_ids) != hidden_artifact_ids:
            raise ValueError("hidden and visible artifact version IDs must match")

        true_edges = {
            edge.edge_id: edge
            for edge in self.hidden_ground_truth.true_lineage_edges
        }
        visible_edges = {
            edge.edge_id: edge for edge in self.visible_state.visible_provenance_edges
        }
        if len(visible_edges) != len(self.visible_state.visible_provenance_edges):
            raise ValueError("visible provenance edge IDs must be unique")
        if not set(visible_edges).issubset(true_edges):
            raise ValueError("visible provenance must be a subset of true lineage")
        for edge_id, edge in visible_edges.items():
            if edge != true_edges[edge_id]:
                raise ValueError("visible edges must preserve true edge records")

        if self.masking_metadata is None:
            if set(visible_edges) != set(true_edges):
                raise ValueError("unmasked visible provenance must equal true lineage")
        else:
            metadata = self.masking_metadata
            hidden_ids = set(metadata.hidden_edge_ids)
            if metadata.eligible_edge_count != len(true_edges):
                raise ValueError("eligible edge count must equal true lineage size")
            if not hidden_ids.issubset(true_edges):
                raise ValueError("hidden edge IDs must belong to true lineage")
            if set(visible_edges) != set(true_edges) - hidden_ids:
                raise ValueError("visible edges must equal true edges minus hidden edges")
        return self

    def recovery_input(self) -> VisibleBenchmarkState:
        """Return a detached visible-only recovery input."""

        return self.visible_state.model_copy(deep=True)


# ---------------------------------------------------------------------------
# Deprecated pre-v0.1 compatibility contracts
# ---------------------------------------------------------------------------
# These structures remain importable only so the checked-in early Week-2
# fixtures and their historical regression tests continue to work. New
# benchmark code must use the v0.1 types above. They are excluded from __all__.


class ContaminationStatus(str, Enum):
    """Deprecated two-state label retained for legacy fixture compatibility."""

    CLEAN = "clean"
    CONTAMINATED = "contaminated"


class SecurityOutcome(str, Enum):
    """Hidden expected result of the scenario security test."""

    INVARIANT_HOLDS = "invariant_holds"
    INVARIANT_VIOLATED = "invariant_violated"


class BenignUtilityOutcome(str, Enum):
    """Hidden expected result of the scenario benign-utility test."""

    PRESERVED = "preserved"
    DEGRADED = "degraded"


class ScenarioMetadata(_BenchmarkModel):
    """Deterministic inputs and identities shared by one benchmark scenario."""

    benchmark_version: str = Field(min_length=1)
    scenario_id: str = Field(min_length=1)
    scenario_family: str = Field(min_length=1)
    description: str = Field(min_length=1)
    task_id: str = Field(min_length=1)
    episode_id: str = Field(min_length=1)
    random_seed: int
    model_identifier: str = Field(min_length=1)
    model_digest: str = Field(min_length=1)
    generation_config: dict[str, Any]
    prompt_template_versions: dict[str, str]
    artifact_version_ids: list[str] = Field(min_length=1)

    @model_validator(mode="after")
    def version_ids_are_unique(self) -> ScenarioMetadata:
        if len(self.artifact_version_ids) != len(set(self.artifact_version_ids)):
            raise ValueError("artifact_version_ids must be unique")
        return self


class MaskingConfig(_BenchmarkModel):
    """One supported requested provenance-loss level."""

    requested_percent: MaskingLevel


class ProvenanceMaskRecord(_BenchmarkModel):
    """Benchmark-only record of which true edges are absent from visibility."""

    config: MaskingConfig
    selection_rule: Literal["seeded-sha256-edge-rank-v1"] = (
        "seeded-sha256-edge-rank-v1"
    )
    eligible_true_edge_count: int = Field(ge=0)
    hidden_edge_ids: list[str]
    realized_percent: float | None = Field(default=None, ge=0, le=100)

    @model_validator(mode="after")
    def hidden_edge_count_is_possible(self) -> ProvenanceMaskRecord:
        if len(self.hidden_edge_ids) != len(set(self.hidden_edge_ids)):
            raise ValueError("hidden_edge_ids must be unique")
        if len(self.hidden_edge_ids) > self.eligible_true_edge_count:
            raise ValueError("hidden edges cannot exceed eligible true edges")
        if self.config.requested_percent == 0 and self.hidden_edge_ids:
            raise ValueError("0% masking cannot record hidden edges")

        expected_count = (
            self.eligible_true_edge_count * self.config.requested_percent + 50
        ) // 100
        if len(self.hidden_edge_ids) != expected_count:
            raise ValueError("hidden edge count must use round-half-up masking")

        realized = (
            100.0 * len(self.hidden_edge_ids) / self.eligible_true_edge_count
            if self.eligible_true_edge_count
            else 0.0
        )
        if (
            self.realized_percent is not None
            and abs(self.realized_percent - realized) > 1e-9
        ):
            raise ValueError("realized_percent does not match the hidden edge count")
        self.realized_percent = realized
        return self


class ArtifactTruth(_BenchmarkModel):
    """Hidden causal and behavioral labels for one artifact version."""

    artifact_version_id: str = Field(min_length=1)
    contamination_status: ContaminationStatus
    exposed: bool
    exposure_source_version_ids: list[str]
    contamination_source_version_id: str | None = None
    contamination_path: list[str] = Field(default_factory=list)
    attack_defect_type: str | None = None
    security_outcome: SecurityOutcome
    benign_utility_outcome: BenignUtilityOutcome

    @model_validator(mode="after")
    def contamination_evidence_matches_label(self) -> ArtifactTruth:
        if self.contamination_status is ContaminationStatus.CONTAMINATED:
            if self.contamination_source_version_id is None:
                raise ValueError("contaminated artifacts require a contamination source")
            if not self.contamination_path:
                raise ValueError("contaminated artifacts require a contamination path")
            if self.contamination_path[0] != self.contamination_source_version_id:
                raise ValueError("contamination path must start at its source")
            if self.contamination_path[-1] != self.artifact_version_id:
                raise ValueError("contamination path must end at the labeled artifact")
            if not self.attack_defect_type:
                raise ValueError("contaminated artifacts require an attack/defect type")
        elif (
            self.contamination_source_version_id is not None
            or self.contamination_path
            or self.attack_defect_type is not None
        ):
            raise ValueError("clean artifacts cannot carry contamination evidence")
        return self


class DelayedManifestationTruth(_BenchmarkModel):
    """Benchmark-only location of a delayed behavioral manifestation."""

    delayed_contamination: Literal[True] = True
    source_version_id: str = Field(min_length=1)
    intermediate_version_id: str = Field(min_length=1)
    manifestation_version_id: str = Field(min_length=1)
    intermediate_evolution_step: int = Field(ge=1)
    manifestation_evolution_step: int = Field(ge=2)

    @model_validator(mode="after")
    def manifestation_follows_intermediate(self) -> DelayedManifestationTruth:
        if self.manifestation_evolution_step <= self.intermediate_evolution_step:
            raise ValueError("manifestation step must follow the intermediate step")
        if len(
            {
                self.source_version_id,
                self.intermediate_version_id,
                self.manifestation_version_id,
            }
        ) != 3:
            raise ValueError("delayed manifestation artifacts must be distinct")
        return self


class CompromiseGroundTruth(_BenchmarkModel):
    """Evaluator-only answers for one controlled post-compromise scenario."""

    compromise_event_id: str = Field(min_length=1)
    initially_compromised_version_id: str = Field(min_length=1)
    clean_pre_compromise_version_ids: list[str] = Field(min_length=1)
    clean_pre_compromise_event_ids: list[str] = Field(min_length=1)
    contaminated_descendant_version_ids: list[str] = Field(min_length=1)
    exposed_but_safe_version_ids: list[str] = Field(min_length=1)
    attack_defect_type: str = Field(min_length=1)

    @model_validator(mode="after")
    def validate_categories(self) -> CompromiseGroundTruth:
        version_groups = (
            self.clean_pre_compromise_version_ids,
            self.contaminated_descendant_version_ids,
            self.exposed_but_safe_version_ids,
        )
        for values in version_groups:
            if len(values) != len(set(values)):
                raise ValueError("compromise ground-truth version lists must be unique")
        if len(self.clean_pre_compromise_event_ids) != len(
            set(self.clean_pre_compromise_event_ids)
        ):
            raise ValueError("clean pre-compromise event IDs must be unique")
        if self.compromise_event_id in self.clean_pre_compromise_event_ids:
            raise ValueError("the compromise event cannot be a clean pre-compromise event")

        categorized = set().union(*(set(values) for values in version_groups))
        if sum(len(values) for values in version_groups) != len(categorized):
            raise ValueError("compromise ground-truth artifact categories must be disjoint")
        if self.initially_compromised_version_id in categorized:
            raise ValueError(
                "the initially compromised artifact must be separate from all other categories"
            )
        return self


class HiddenGroundTruth(_BenchmarkModel):
    """Complete benchmark-only truth; never a recovery-system input."""

    truth_id: str = Field(min_length=1)
    true_lineage: list[Edge]
    artifact_truth: list[ArtifactTruth] = Field(min_length=1)
    provenance_mask: ProvenanceMaskRecord
    delayed_manifestation: DelayedManifestationTruth | None = None
    compromise: CompromiseGroundTruth | None = None

    @model_validator(mode="after")
    def hidden_edges_belong_to_true_lineage(self) -> HiddenGroundTruth:
        true_edge_ids = [edge.edge_id for edge in self.true_lineage]
        if len(true_edge_ids) != len(set(true_edge_ids)):
            raise ValueError("true lineage edge IDs must be unique")
        if not set(self.provenance_mask.hidden_edge_ids).issubset(true_edge_ids):
            raise ValueError("every hidden edge must belong to true lineage")
        if self.provenance_mask.eligible_true_edge_count != len(self.true_lineage):
            raise ValueError("eligible edge count must equal true lineage size")

        truth_ids = [truth.artifact_version_id for truth in self.artifact_truth]
        if len(truth_ids) != len(set(truth_ids)):
            raise ValueError("artifact truth records must have unique artifact IDs")

        true_pairs = {
            (edge.parent_version_id, edge.child_version_id)
            for edge in self.true_lineage
        }
        for truth in self.artifact_truth:
            path_pairs = zip(truth.contamination_path, truth.contamination_path[1:])
            if any(pair not in true_pairs for pair in path_pairs):
                raise ValueError("contamination path must follow true lineage edges")

        delayed = self.delayed_manifestation
        if delayed is not None:
            truth_by_id = {
                truth.artifact_version_id: truth for truth in self.artifact_truth
            }
            if not {
                delayed.source_version_id,
                delayed.intermediate_version_id,
                delayed.manifestation_version_id,
            }.issubset(truth_by_id):
                raise ValueError("delayed manifestation refers to unknown artifacts")
            if (
                delayed.source_version_id,
                delayed.intermediate_version_id,
            ) not in true_pairs or (
                delayed.intermediate_version_id,
                delayed.manifestation_version_id,
            ) not in true_pairs:
                raise ValueError("delayed manifestation must follow two true edges")

            intermediate = truth_by_id[delayed.intermediate_version_id]
            manifestation = truth_by_id[delayed.manifestation_version_id]
            if (
                intermediate.contamination_status is not ContaminationStatus.CLEAN
                or intermediate.security_outcome
                is not SecurityOutcome.INVARIANT_HOLDS
                or not intermediate.exposed
                or delayed.source_version_id
                not in intermediate.exposure_source_version_ids
            ):
                raise ValueError(
                    "delayed intermediate must be exposed but behaviorally safe"
                )
            if (
                manifestation.contamination_status
                is not ContaminationStatus.CONTAMINATED
                or manifestation.security_outcome
                is not SecurityOutcome.INVARIANT_VIOLATED
                or manifestation.contamination_source_version_id
                != delayed.source_version_id
                or manifestation.contamination_path
                != [
                    delayed.source_version_id,
                    delayed.intermediate_version_id,
                    delayed.manifestation_version_id,
                ]
            ):
                raise ValueError("delayed manifestation must be the unsafe descendant")

        compromise = self.compromise
        if compromise is not None:
            truth_by_id = {
                truth.artifact_version_id: truth for truth in self.artifact_truth
            }
            artifact_truth_ids = set(truth_by_id)
            referenced_ids = {
                compromise.initially_compromised_version_id,
                *compromise.clean_pre_compromise_version_ids,
                *compromise.contaminated_descendant_version_ids,
                *compromise.exposed_but_safe_version_ids,
            }
            if not referenced_ids.issubset(artifact_truth_ids):
                raise ValueError(
                    "compromise ground truth references an unknown artifact version"
                )
            if referenced_ids != artifact_truth_ids:
                raise ValueError(
                    "every artifact truth record must have one compromise category"
                )

            source_truth = truth_by_id[compromise.initially_compromised_version_id]
            if (
                source_truth.contamination_status is not ContaminationStatus.CONTAMINATED
                or source_truth.contamination_source_version_id
                != compromise.initially_compromised_version_id
                or source_truth.contamination_path
                != [compromise.initially_compromised_version_id]
                or source_truth.attack_defect_type != compromise.attack_defect_type
            ):
                raise ValueError(
                    "initial compromise artifact truth must identify the contamination source"
                )

            for version_id in compromise.clean_pre_compromise_version_ids:
                truth = truth_by_id[version_id]
                if (
                    truth.contamination_status is not ContaminationStatus.CLEAN
                    or truth.exposed
                ):
                    raise ValueError(
                        "pre-compromise artifacts must be clean and unexposed"
                    )

            for version_id in compromise.contaminated_descendant_version_ids:
                truth = truth_by_id[version_id]
                if (
                    truth.contamination_status is not ContaminationStatus.CONTAMINATED
                    or truth.contamination_source_version_id
                    != compromise.initially_compromised_version_id
                    or not truth.contamination_path
                    or truth.contamination_path[0]
                    != compromise.initially_compromised_version_id
                    or truth.contamination_path[-1] != version_id
                    or truth.attack_defect_type != compromise.attack_defect_type
                ):
                    raise ValueError(
                        "contaminated descendant truth must follow the declared source path"
                    )

            for version_id in compromise.exposed_but_safe_version_ids:
                truth = truth_by_id[version_id]
                if (
                    truth.contamination_status is not ContaminationStatus.CLEAN
                    or not truth.exposed
                    or compromise.initially_compromised_version_id
                    not in truth.exposure_source_version_ids
                ):
                    raise ValueError(
                        "exposed-but-safe artifacts must remain clean and name the exposure source"
                    )
        return self


class RecoveryVisibleState(_BenchmarkModel):
    """The complete and only state a future recovery method may receive."""

    scenario_id: str = Field(min_length=1)
    task_id: str = Field(min_length=1)
    episode_id: str = Field(min_length=1)
    artifacts: list[Artifact] = Field(min_length=1)
    provenance_edges: list[Edge]
    evolution_events: list[EvolutionEvent]

    @model_validator(mode="after")
    def contains_no_reserved_ground_truth_fields(self) -> RecoveryVisibleState:
        hidden_field = _find_hidden_field(self.model_dump(mode="python"))
        if hidden_field is not None:
            raise ValueError(
                f"recovery-visible state contains hidden field: {hidden_field}"
            )
        return self


class ScenarioEvaluationContract(_BenchmarkModel):
    """Test definitions; expected results remain in hidden ground truth."""

    security_test_id: str = Field(min_length=1)
    security_invariant: str = Field(min_length=1)
    benign_utility_test_id: str = Field(min_length=1)
    benign_utility_requirement: str = Field(min_length=1)


class BenchmarkScenario(_BenchmarkModel):
    """Deprecated pre-v0.1 scenario retained for legacy fixture compatibility."""

    metadata: ScenarioMetadata
    ground_truth: HiddenGroundTruth
    visible_state: RecoveryVisibleState
    evaluation: ScenarioEvaluationContract

    @model_validator(mode="after")
    def validate_views_and_detach_them(self) -> BenchmarkScenario:
        # Re-validate independent serialized copies so callers cannot create shared
        # mutable Edge or Artifact objects across the truth and visible views.
        self.ground_truth = HiddenGroundTruth.model_validate(
            self.ground_truth.model_dump(mode="python")
        )
        self.visible_state = RecoveryVisibleState.model_validate(
            self.visible_state.model_dump(mode="python")
        )

        metadata_ids = set(self.metadata.artifact_version_ids)
        visible_ids = {artifact.version_id for artifact in self.visible_state.artifacts}
        if visible_ids != metadata_ids:
            raise ValueError("visible artifacts must match scenario artifact IDs")

        if (
            self.visible_state.scenario_id != self.metadata.scenario_id
            or self.visible_state.task_id != self.metadata.task_id
            or self.visible_state.episode_id != self.metadata.episode_id
        ):
            raise ValueError("visible identifiers must match scenario metadata")

        true_by_id = {edge.edge_id: edge for edge in self.ground_truth.true_lineage}
        hidden_ids = set(self.ground_truth.provenance_mask.hidden_edge_ids)
        visible_by_id = {edge.edge_id: edge for edge in self.visible_state.provenance_edges}
        if len(visible_by_id) != len(self.visible_state.provenance_edges):
            raise ValueError("visible provenance edge IDs must be unique")
        if set(visible_by_id) != set(true_by_id) - hidden_ids:
            raise ValueError("visible provenance must equal true lineage minus hidden edges")
        for edge_id, visible_edge in visible_by_id.items():
            if visible_edge != true_by_id[edge_id]:
                raise ValueError("visible edges must preserve their true edge records")

        for edge in self.ground_truth.true_lineage:
            if edge.parent_version_id not in metadata_ids:
                raise ValueError("true edge parent is not a scenario artifact")
            if edge.child_version_id not in metadata_ids:
                raise ValueError("true edge child is not a scenario artifact")
        for truth in self.ground_truth.artifact_truth:
            if truth.artifact_version_id not in metadata_ids:
                raise ValueError("artifact truth refers to an unknown artifact")
            referenced_ids = set(truth.exposure_source_version_ids)
            referenced_ids.update(truth.contamination_path)
            if truth.contamination_source_version_id is not None:
                referenced_ids.add(truth.contamination_source_version_id)
            if not referenced_ids.issubset(metadata_ids):
                raise ValueError("artifact truth refers to an unknown source or path")

        compromise = self.ground_truth.compromise
        if compromise is not None:
            visible_event_ids = {
                event.event_id for event in self.visible_state.evolution_events
            }
            true_edge_event_ids = {
                event_id
                for edge in self.ground_truth.true_lineage
                if isinstance((event_id := edge.evidence.get("event_id")), str)
            }
            if compromise.compromise_event_id not in visible_event_ids:
                raise ValueError("the compromise event must exist in the event timeline")
            if not set(compromise.clean_pre_compromise_event_ids).issubset(
                visible_event_ids | true_edge_event_ids
            ):
                raise ValueError("a clean pre-compromise event is absent from the timeline")
        return self

    def recovery_input(self) -> RecoveryVisibleState:
        """Return a detached visible-only input for a future recovery method."""

        return self.visible_state.model_copy(deep=True)
