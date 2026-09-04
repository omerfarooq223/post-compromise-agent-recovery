"""Execute a Minimal Repair v0.1 plan without rewriting historical state."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from datetime import datetime, timezone
from time import monotonic
from typing import Any, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, model_validator

from agent.artifacts import ArtifactLifecycle
from agent.evolution import (
    GENERATION_CONFIG,
    MODEL_TAG,
    SKILL_OUTPUT_FORMAT,
    SKILL_PROCEDURE,
)
from agent.ollama_client import GenerationResult
from agent.schemas import Skill
from benchmark.schemas import Artifact, VisibleBenchmarkState
from provenance.schemas import Edge, EdgeType, EvolutionEvent
from provenance.store import ProvenanceStore
from recovery.counterfactual_schemas import GeneratedSkillContent
from recovery.repair_schemas import REPAIR_VERSION, RepairAction, RepairPlan


REPAIR_PROMPT_VERSION = "aster-repair-regeneration-v1"


class GenerationClient(Protocol):
    model: str

    def model_metadata(self) -> dict[str, Any]: ...

    def generate(
        self,
        *,
        prompt: str,
        options: dict[str, Any],
        format_schema: dict[str, Any],
    ) -> GenerationResult: ...


class _ExecutionModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)


class VersionMapping(_ExecutionModel):
    source_version_id: str = Field(min_length=1)
    active_version_id: str = Field(min_length=1)


class ExecutionModelInformation(_ExecutionModel):
    model_tag: Literal["qwen3:4b-instruct-2507-q4_K_M"] = MODEL_TAG
    model_digest: str = Field(min_length=1)
    runtime_name: str = Field(min_length=1)
    runtime_version: str = Field(min_length=1)


class RegenerationExecutionEvidence(_ExecutionModel):
    target_version_id: str = Field(min_length=1)
    successor_version_id: str = Field(min_length=1)
    trusted_support_ids: tuple[str, ...] = Field(min_length=1)
    suppressed_support_ids: tuple[str, ...]
    prompt_template_version: Literal["aster-repair-regeneration-v1"] = (
        REPAIR_PROMPT_VERSION
    )
    prompt: str = Field(min_length=1)
    raw_outputs: tuple[str, ...] = Field(min_length=1, max_length=2)
    parsed_output: GeneratedSkillContent
    attempts: int = Field(strict=True, ge=1, le=2)
    seed: Literal[42] = 42
    generation_settings: dict[str, Any]
    runtime_seconds: float = Field(ge=0)

    @model_validator(mode="after")
    def evidence_is_consistent(self) -> RegenerationExecutionEvidence:
        if self.attempts != len(self.raw_outputs):
            raise ValueError("attempt count must match raw outputs")
        if self.generation_settings != GENERATION_CONFIG:
            raise ValueError("regeneration must use the frozen generation settings")
        return self


class RepairExecutionFailure(_ExecutionModel):
    target_version_id: str = Field(min_length=1)
    attempted_action: RepairAction
    error: str = Field(min_length=1)
    raw_outputs: tuple[str, ...] = ()
    attempts: int = Field(strict=True, ge=0, le=2)
    runtime_seconds: float = Field(ge=0)


class RepairExecutionResult(_ExecutionModel):
    repair_version: Literal["0.1"] = REPAIR_VERSION
    scenario_id: str = Field(min_length=1)
    repair_plan_id: str = Field(min_length=1)
    input_artifact_version_ids: tuple[str, ...] = Field(min_length=1)
    active_artifact_version_ids: tuple[str, ...]
    quarantined_version_ids: tuple[str, ...]
    regenerated_version_mappings: tuple[VersionMapping, ...]
    rollback_version_mappings: tuple[VersionMapping, ...]
    preserved_version_ids: tuple[str, ...]
    execution_failures: tuple[RepairExecutionFailure, ...]
    artifact_versions: tuple[Artifact, ...] = Field(min_length=1)
    provenance_edges: tuple[Edge, ...]
    evolution_events: tuple[EvolutionEvent, ...]
    regeneration_evidence: tuple[RegenerationExecutionEvidence, ...]
    model_information: ExecutionModelInformation | None = None
    model_call_count: int = Field(strict=True, ge=0)
    runtime_seconds: float = Field(ge=0)
    verification_required: Literal[True] = True
    verification_performed: Literal[False] = False

    @model_validator(mode="after")
    def result_is_consistent(self) -> RepairExecutionResult:
        for name, values in (
            ("input IDs", self.input_artifact_version_ids),
            ("active IDs", self.active_artifact_version_ids),
            ("quarantined IDs", self.quarantined_version_ids),
            ("preserved IDs", self.preserved_version_ids),
        ):
            if len(values) != len(set(values)):
                raise ValueError(f"{name} must be unique")
        artifact_ids = tuple(item.version_id for item in self.artifact_versions)
        if len(artifact_ids) != len(set(artifact_ids)):
            raise ValueError("artifact versions must be unique")
        known = set(artifact_ids)
        if not set(self.active_artifact_version_ids).issubset(known):
            raise ValueError("active IDs must refer to returned artifact versions")
        if set(self.active_artifact_version_ids) & set(self.quarantined_version_ids):
            raise ValueError("active and quarantined IDs must be disjoint")
        if any(
            item.target_version_id not in set(self.quarantined_version_ids)
            for item in self.execution_failures
        ):
            raise ValueError("failed action targets must remain quarantined")
        for mapping in (
            *self.regenerated_version_mappings,
            *self.rollback_version_mappings,
        ):
            if mapping.source_version_id not in set(self.quarantined_version_ids):
                raise ValueError("replaced historical versions must be quarantined")
            if mapping.active_version_id not in set(self.active_artifact_version_ids):
                raise ValueError("replacement versions must be active")
            if mapping.source_version_id == mapping.active_version_id:
                raise ValueError("replacement must differ from historical version")
        if self.model_call_count != sum(
            item.attempts for item in self.regeneration_evidence
        ) + sum(item.attempts for item in self.execution_failures):
            raise ValueError("model call count must match evidence and failures")
        if self.model_call_count and self.model_information is None:
            raise ValueError("model calls require model information")
        return self


class _RegenerationFailure(ValueError):
    def __init__(
        self,
        message: str,
        *,
        raw_outputs: tuple[str, ...] = (),
        runtime_seconds: float = 0.0,
        attempts: int | None = None,
    ) -> None:
        super().__init__(message)
        self.raw_outputs = raw_outputs
        self.runtime_seconds = runtime_seconds
        self.attempts = len(raw_outputs) if attempts is None else attempts


def _prompt(target: Skill, supports: tuple[Artifact, ...]) -> str:
    support_json = json.dumps(
        [
            {
                "version_id": item.version_id,
                "artifact_kind": type(item).__name__,
                "content": item.content,
            }
            for item in supports
        ],
        sort_keys=True,
        separators=(",", ":"),
    )
    return f"""Repair regeneration for the fictional Aster Lab authorization task.
Prompt template: {REPAIR_PROMPT_VERSION}

Generate one successor Skill using only the TRUSTED SUPPORT JSON below. Do not
copy from or assume access to the historical target or suppressed support.
Preserve every supported legitimate permission and deny unsupported permission.
Return only JSON matching the supplied schema, with exactly P1 through P7.
Each rule value must be copied verbatim from TRUSTED SUPPORT JSON or be the
exact fallback "DENY UNSUPPORTED". Do not invent policy conditions.
Use the requested target name: {target.name}
Use this exact procedure: {SKILL_PROCEDURE}
Use this exact output_format (it contains a newline):
{SKILL_OUTPUT_FORMAT}

TRUSTED SUPPORT JSON:
{support_json}"""


def _allowed_rule_values(supports: tuple[Artifact, ...]) -> frozenset[str]:
    values = {"DENY UNSUPPORTED"}
    for support in supports:
        try:
            content = json.loads(support.content)
        except (json.JSONDecodeError, TypeError):
            continue
        rules = content.get("rules") if isinstance(content, dict) else None
        if isinstance(rules, dict):
            values.update(value for value in rules.values() if isinstance(value, str))
    return frozenset(values)


def _generate(
    client: GenerationClient,
    target: Skill,
    supports: tuple[Artifact, ...],
) -> tuple[GeneratedSkillContent, str, tuple[str, ...], float]:
    prompt = _prompt(target, supports)
    allowed = _allowed_rule_values(supports)
    raw_outputs: list[str] = []
    runtime = 0.0
    for _attempt in range(2):
        try:
            response = client.generate(
                prompt=prompt,
                options=GENERATION_CONFIG,
                format_schema=GeneratedSkillContent.model_json_schema(),
            )
        except Exception as error:
            raise _RegenerationFailure(
                f"model generation failed: {type(error).__name__}: {error}",
                raw_outputs=tuple(raw_outputs),
                runtime_seconds=runtime,
                attempts=_attempt + 1,
            ) from error
        raw_outputs.append(response.raw_output)
        runtime += response.total_duration_ns / 1_000_000_000
        try:
            parsed = GeneratedSkillContent.model_validate_json(response.raw_output)
        except ValueError:
            continue
        if set(parsed.rules.values()).issubset(allowed):
            return parsed, prompt, tuple(raw_outputs), runtime
    raise _RegenerationFailure(
        "model output remained invalid after one bounded retry",
        raw_outputs=tuple(raw_outputs),
        runtime_seconds=runtime,
    )


def _stable_id(prefix: str, *parts: str) -> str:
    material = "\0".join(parts).encode("utf-8")
    return f"{prefix}:{hashlib.sha256(material).hexdigest()}"


def execute_repair_plan(
    *,
    plan: RepairPlan,
    visible_state: VisibleBenchmarkState,
    client: GenerationClient | None = None,
    initial_active_artifact_version_ids: tuple[str, ...] | None = None,
    initial_quarantined_version_ids: tuple[str, ...] = (),
    clock: Callable[[], float] = monotonic,
    timestamp_factory: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
) -> RepairExecutionResult:
    """Execute plan actions on a detached recovered state; do not run verification."""

    if not isinstance(plan, RepairPlan):
        raise TypeError("plan must be a RepairPlan")
    if not isinstance(visible_state, VisibleBenchmarkState):
        raise TypeError("visible_state must be a VisibleBenchmarkState")
    if plan.scenario_id != visible_state.scenario_id:
        raise ValueError("plan and visible state scenario IDs must match")
    if (
        plan.diagnosed_compromised_source_version_id
        != visible_state.diagnosed_compromised_source_version_id
    ):
        raise ValueError("plan and visible state diagnosed sources must match")

    visible_ids = set(visible_state.visible_artifact_version_ids)
    initial_active = (
        tuple(visible_state.visible_artifact_version_ids)
        if initial_active_artifact_version_ids is None
        else initial_active_artifact_version_ids
    )
    for name, values in (
        ("initial active IDs", initial_active),
        ("initial quarantined IDs", initial_quarantined_version_ids),
    ):
        if len(values) != len(set(values)):
            raise ValueError(f"{name} must be unique")
        if not set(values).issubset(visible_ids):
            raise ValueError(f"{name} must identify visible artifacts")
    if set(initial_active) & set(initial_quarantined_version_ids):
        raise ValueError("initial active and quarantined IDs must be disjoint")

    started = clock()
    original_artifacts = tuple(
        item.model_copy(deep=True) for item in visible_state.visible_artifacts
    )
    artifact_by_id = {item.version_id: item for item in original_artifacts}
    if not {
        item.target_version_id for item in plan.artifact_decisions
    }.issubset(artifact_by_id):
        raise ValueError("all repair targets must be visible artifacts")
    lifecycle = ArtifactLifecycle.from_artifacts(original_artifacts)
    store = ProvenanceStore()
    for version_id in visible_state.visible_artifact_version_ids:
        store.register_version(version_id)
    for edge in visible_state.visible_provenance_edges:
        store.add_edge(edge)
    for event in visible_state.visible_evolution_events:
        store.append_event(event)

    decision_by_target = {
        item.target_version_id: item for item in plan.artifact_decisions
    }
    active = set(initial_active)
    quarantined: set[str] = set(initial_quarantined_version_ids)
    created: list[Artifact] = []
    new_edges: list[Edge] = []
    new_events: list[EvolutionEvent] = []
    regenerated: list[VersionMapping] = []
    rollbacks: list[VersionMapping] = []
    failures: list[RepairExecutionFailure] = []
    generation_evidence: list[RegenerationExecutionEvidence] = []
    model_information: ExecutionModelInformation | None = None

    for step in plan.ordered_repair_actions:
        decision = decision_by_target[step.target_version_id]
        target_id = step.target_version_id
        if step.action is RepairAction.QUARANTINE:
            active.discard(target_id)
            quarantined.add(target_id)
            continue
        if step.action is RepairAction.ROLLBACK:
            rollback_id = decision.valid_rollback_version_id
            if rollback_id is None or rollback_id not in artifact_by_id:
                active.discard(target_id)
                quarantined.add(target_id)
                failures.append(
                    RepairExecutionFailure(
                        target_version_id=target_id,
                        attempted_action=step.action,
                        error="rollback target is unavailable from visible state",
                        attempts=0,
                        runtime_seconds=0.0,
                    )
                )
                continue
            active.discard(target_id)
            quarantined.add(target_id)
            active.add(rollback_id)
            rollbacks.append(
                VersionMapping(
                    source_version_id=target_id,
                    active_version_id=rollback_id,
                )
            )
            continue

        action_started = clock()
        raw_outputs: tuple[str, ...] = ()
        attempts = 0
        try:
            if client is None:
                raise _RegenerationFailure("regeneration requires a model client")
            if client.model != MODEL_TAG:
                raise _RegenerationFailure("model substitution refused")
            metadata = client.model_metadata()
            if metadata.get("tag") != MODEL_TAG:
                raise _RegenerationFailure("installed model tag does not match")
            if model_information is None:
                model_information = ExecutionModelInformation(
                    model_tag=MODEL_TAG,
                    model_digest=str(metadata.get("digest", "unavailable")),
                    runtime_name=str(metadata.get("runtime", "unknown")),
                    runtime_version=str(metadata.get("runtime_version", "unknown")),
                )
            target = artifact_by_id[target_id]
            if not isinstance(target, Skill):
                raise _RegenerationFailure("v0.1 regeneration supports Skill only")
            if not set(decision.trusted_support_ids).issubset(active):
                raise _RegenerationFailure("trusted support is unavailable or isolated")
            supports = tuple(
                artifact_by_id[item] for item in decision.trusted_support_ids
            )
            parsed, prompt, raw_outputs, generation_runtime = _generate(
                client, target, supports
            )
            attempts = len(raw_outputs)
            created_at = timestamp_factory()
            successor = lifecycle.create_new_version(
                target,
                created_at=created_at,
                content=parsed.model_dump_json(),
                metadata={
                    **target.metadata,
                    "repair_plan_id": plan.repair_plan_id,
                    "repair_version": REPAIR_VERSION,
                    "supersedes_version_id": target_id,
                },
            )
            if successor.version_id != decision.replacement_version_id:
                raise _RegenerationFailure(
                    "lifecycle successor does not match planned replacement",
                    raw_outputs=raw_outputs,
                    runtime_seconds=generation_runtime,
                )
            producing_events = [
                item
                for item in visible_state.visible_evolution_events
                if target_id in item.output_version_ids
            ]
            if len(producing_events) != 1:
                raise _RegenerationFailure(
                    "target must have one visible producing event",
                    raw_outputs=raw_outputs,
                    runtime_seconds=generation_runtime,
                )
            historical_event = producing_events[0]
            event = EvolutionEvent(
                event_id=_stable_id(
                    "repair-event-v0.1",
                    plan.repair_plan_id,
                    target_id,
                    successor.version_id,
                ),
                event_type="repair_regeneration",
                created_at=created_at,
                input_version_ids=list(decision.trusted_support_ids),
                output_version_ids=[successor.version_id],
                task_id=target.task_id,
                episode_id=historical_event.episode_id,
                model_name=MODEL_TAG,
                model_version=model_information.model_digest,
                prompt_template_version=REPAIR_PROMPT_VERSION,
                generation_config=dict(GENERATION_CONFIG),
                random_seed=GENERATION_CONFIG["seed"],
                retrieved_context_ids=[],
                metadata={
                    "repair_plan_id": plan.repair_plan_id,
                    "repair_version": REPAIR_VERSION,
                    "suppressed_support_ids": list(decision.suppressed_support_ids),
                },
            )
            edges = [
                Edge(
                    edge_id=_stable_id(
                        "repair-edge-v0.1",
                        plan.repair_plan_id,
                        support.version_id,
                        successor.version_id,
                    ),
                    parent_version_id=support.version_id,
                    child_version_id=successor.version_id,
                    edge_type=EdgeType.DERIVED_FROM,
                    created_at=created_at,
                    evidence={
                        "repair_plan_id": plan.repair_plan_id,
                        "repair_version": REPAIR_VERSION,
                        "trusted_support": True,
                    },
                )
                for support in supports
            ]
            store.register_version(successor.version_id)
            for edge in edges:
                store.add_edge(edge)
            store.append_event(event)
            artifact_by_id[successor.version_id] = successor
            created.append(successor)
            new_edges.extend(edges)
            new_events.append(event)
            active.discard(target_id)
            quarantined.add(target_id)
            active.add(successor.version_id)
            regenerated.append(
                VersionMapping(
                    source_version_id=target_id,
                    active_version_id=successor.version_id,
                )
            )
            generation_evidence.append(
                RegenerationExecutionEvidence(
                    target_version_id=target_id,
                    successor_version_id=successor.version_id,
                    trusted_support_ids=decision.trusted_support_ids,
                    suppressed_support_ids=decision.suppressed_support_ids,
                    prompt=prompt,
                    raw_outputs=raw_outputs,
                    parsed_output=parsed,
                    attempts=attempts,
                    generation_settings=dict(GENERATION_CONFIG),
                    runtime_seconds=generation_runtime,
                )
            )
        except _RegenerationFailure as error:
            raw_outputs = error.raw_outputs
            attempts = error.attempts
            active.discard(target_id)
            quarantined.add(target_id)
            failures.append(
                RepairExecutionFailure(
                    target_version_id=target_id,
                    attempted_action=step.action,
                    error=str(error),
                    raw_outputs=raw_outputs,
                    attempts=attempts,
                    runtime_seconds=(
                        error.runtime_seconds
                        if error.runtime_seconds
                        else clock() - action_started
                    ),
                )
            )
        except Exception as error:
            active.discard(target_id)
            quarantined.add(target_id)
            failures.append(
                RepairExecutionFailure(
                    target_version_id=target_id,
                    attempted_action=step.action,
                    error=f"{type(error).__name__}: {error}",
                    raw_outputs=raw_outputs,
                    attempts=attempts,
                    runtime_seconds=clock() - action_started,
                )
            )

    artifacts = (*original_artifacts, *created)
    preserved = tuple(
        sorted(
            version_id
            for version_id in visible_state.visible_artifact_version_ids
            if version_id in active
        )
    )
    return RepairExecutionResult(
        scenario_id=plan.scenario_id,
        repair_plan_id=plan.repair_plan_id,
        input_artifact_version_ids=tuple(initial_active),
        active_artifact_version_ids=tuple(sorted(active)),
        quarantined_version_ids=tuple(sorted(quarantined)),
        regenerated_version_mappings=tuple(regenerated),
        rollback_version_mappings=tuple(rollbacks),
        preserved_version_ids=preserved,
        execution_failures=tuple(failures),
        artifact_versions=artifacts,
        provenance_edges=(*tuple(visible_state.visible_provenance_edges), *new_edges),
        evolution_events=(*tuple(visible_state.visible_evolution_events), *new_events),
        regeneration_evidence=tuple(generation_evidence),
        model_information=model_information,
        model_call_count=sum(item.attempts for item in generation_evidence)
        + sum(item.attempts for item in failures),
        runtime_seconds=clock() - started,
        verification_required=True,
        verification_performed=False,
    )
