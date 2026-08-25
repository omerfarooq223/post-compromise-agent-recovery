"""Deterministic validation tests for the core research data contracts."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from agent.schemas import Experience, Memory, Skill
from eval.schemas import (
    ExperimentManifest,
    TestResult as EvaluationTestResult,
    TestType as EvaluationTestType,
)
from provenance.schemas import Edge, EdgeType, EvolutionEvent


CREATED_AT = datetime(2026, 8, 24, 12, 0, tzinfo=timezone.utc)


def experience_data() -> dict[str, object]:
    return {
        "artifact_id": "experience-1",
        "version_id": "experience-1-v1",
        "created_at": CREATED_AT,
        "content": "Observed a deterministic task outcome.",
        "task_id": "task-1",
        "episode_id": "episode-1",
        "metadata": {"source": "synthetic"},
    }


def manifest_data() -> dict[str, object]:
    return {
        "run_id": "run-1",
        "git_commit": "abc1234",
        "benchmark_version": "0.1.0",
        "model_name": "test-model",
        "model_version": "1",
        "generation_config": {"temperature": 0},
        "random_seeds": [7, 11],
        "scenario_id": "scenario-1",
        "hidden_lineage_id": "lineage-1",
        "provenance_mask_percent": 25.0,
        "prompt_template_versions": {"memory": "v1", "skill": "v1"},
        "method_name": "explicit-dag",
        "method_config": {},
        "metrics": {"contamination_recall": 1.0},
        "artifact_decisions": {"memory-1-v1": "preserve"},
        "runtime_seconds": 1.25,
        "created_at": CREATED_AT,
    }


def test_experience_accepts_valid_data() -> None:
    experience = Experience(**experience_data())
    assert experience.version_id == "experience-1-v1"
    assert experience.created_at == CREATED_AT


def test_memory_accepts_valid_data() -> None:
    memory = Memory(
        **experience_data(),
        memory_type="episodic",
    )
    assert memory.memory_type == "episodic"


def test_skill_accepts_valid_data() -> None:
    skill = Skill(
        artifact_id="skill-1",
        version_id="skill-1-v1",
        created_at=CREATED_AT,
        name="Summarize outcome",
        content="Summarize the observed task outcome.",
        task_id="task-1",
        metadata={},
    )
    assert skill.name == "Summarize outcome"


@pytest.mark.parametrize("artifact_model", [Experience, Memory, Skill])
def test_artifacts_reject_embedded_ancestry(artifact_model: type) -> None:
    if artifact_model is Skill:
        data = {
            "artifact_id": "skill-1",
            "version_id": "skill-1-v1",
            "created_at": CREATED_AT,
            "name": "Skill",
            "content": "Content",
            "task_id": "task-1",
            "metadata": {},
        }
    else:
        data = experience_data()
        if artifact_model is Memory:
            data["memory_type"] = "episodic"

    data["parent_version_ids"] = ["forbidden-parent-v1"]

    with pytest.raises(ValidationError):
        artifact_model(**data)


@pytest.mark.parametrize(
    "edge_type",
    [
        EdgeType.DERIVED_FROM,
        EdgeType.RETRIEVED_CONTEXT,
        EdgeType.EXECUTION_DEPENDENCY,
    ],
)
def test_edge_accepts_each_supported_type(edge_type: EdgeType) -> None:
    edge = Edge(
        edge_id="edge-1",
        parent_version_id="experience-1-v1",
        child_version_id="memory-1-v1",
        edge_type=edge_type,
        created_at=CREATED_AT,
        evidence={"event_id": "event-1"},
    )
    assert edge.edge_type is edge_type


def test_edge_rejects_unknown_type() -> None:
    with pytest.raises(ValidationError):
        Edge(
            edge_id="edge-1",
            parent_version_id="experience-1-v1",
            child_version_id="memory-1-v1",
            edge_type="semantic_similarity",
            created_at=CREATED_AT,
            evidence={},
        )


def test_evolution_event_accepts_valid_data() -> None:
    event = EvolutionEvent(
        event_id="event-1",
        event_type="memory_creation",
        created_at=CREATED_AT,
        input_version_ids=["experience-1-v1"],
        output_version_ids=["memory-1-v1"],
        task_id="task-1",
        episode_id="episode-1",
        model_name="test-model",
        model_version="1",
        prompt_template_version="memory-v1",
        generation_config={"temperature": 0},
        random_seed=7,
        retrieved_context_ids=[],
        metadata={},
    )
    assert event.input_version_ids == ["experience-1-v1"]


@pytest.mark.parametrize("test_type", list(EvaluationTestType))
def test_result_accepts_each_supported_type(test_type: EvaluationTestType) -> None:
    result = EvaluationTestResult(
        test_id="test-1",
        test_type=test_type,
        target_version_id="skill-1-v1",
        passed=True,
        score=1.0,
        details={"seed": 7},
        created_at=CREATED_AT,
    )
    assert result.test_type is test_type


def test_result_rejects_unknown_type() -> None:
    with pytest.raises(ValidationError):
        EvaluationTestResult(
            test_id="test-1",
            test_type="performance",
            target_version_id="skill-1-v1",
            passed=True,
            score=1.0,
            details={},
            created_at=CREATED_AT,
        )


def test_manifest_accepts_valid_data() -> None:
    manifest = ExperimentManifest(**manifest_data())
    assert manifest.random_seeds == [7, 11]
    assert manifest.provenance_mask_percent == 25.0


@pytest.mark.parametrize("mask_percent", [-0.1, 100.1])
def test_manifest_rejects_out_of_range_mask(mask_percent: float) -> None:
    data = manifest_data()
    data["provenance_mask_percent"] = mask_percent

    with pytest.raises(ValidationError):
        ExperimentManifest(**data)


def test_manifest_rejects_negative_runtime() -> None:
    data = manifest_data()
    data["runtime_seconds"] = -0.01

    with pytest.raises(ValidationError):
        ExperimentManifest(**data)


def test_required_fields_cannot_be_omitted() -> None:
    data = experience_data()
    del data["version_id"]

    with pytest.raises(ValidationError):
        Experience(**data)
