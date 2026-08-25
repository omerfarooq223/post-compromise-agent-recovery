"""Deterministic tests for explicit provenance and event storage."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from provenance.schemas import Edge, EdgeType, EvolutionEvent
from provenance.store import ProvenanceStore


CREATED_AT = datetime(2026, 8, 24, 12, 0, tzinfo=timezone.utc)
EXPERIENCE_VERSION = "exp_000001:v1"
MEMORY_VERSION = "mem_000001:v1"
SKILL_VERSION = "skill_000001:v1"


def registered_store() -> ProvenanceStore:
    store = ProvenanceStore()
    for version_id in (EXPERIENCE_VERSION, MEMORY_VERSION, SKILL_VERSION):
        store.register_version(version_id)
    return store


def edge(
    edge_id: str,
    parent_version_id: str,
    child_version_id: str,
) -> Edge:
    return Edge(
        edge_id=edge_id,
        parent_version_id=parent_version_id,
        child_version_id=child_version_id,
        edge_type=EdgeType.DERIVED_FROM,
        created_at=CREATED_AT,
        evidence={"event_id": "event-1"},
    )


def event(event_id: str = "event-1") -> EvolutionEvent:
    return EvolutionEvent(
        event_id=event_id,
        event_type="recorded_evolution",
        created_at=CREATED_AT,
        input_version_ids=[EXPERIENCE_VERSION],
        output_version_ids=[MEMORY_VERSION],
        task_id="task-1",
        episode_id="episode-1",
        model_name="test-model",
        model_version="1",
        prompt_template_version="v1",
        generation_config={"temperature": 0},
        random_seed=7,
        retrieved_context_ids=[],
        metadata={"source": "deterministic-test"},
    )


def test_register_artifact_version_node() -> None:
    store = ProvenanceStore()

    store.register_version(EXPERIENCE_VERSION)

    assert store.has_version(EXPERIENCE_VERSION)


def test_add_experience_to_memory_edge() -> None:
    store = registered_store()
    stored_edge = edge("edge-1", EXPERIENCE_VERSION, MEMORY_VERSION)

    store.add_edge(stored_edge)

    assert store.get_edge("edge-1") == stored_edge


def test_add_memory_to_skill_edge() -> None:
    store = registered_store()

    store.add_edge(edge("edge-2", MEMORY_VERSION, SKILL_VERSION))

    assert store.direct_parents(SKILL_VERSION) == (MEMORY_VERSION,)


def test_direct_parent_and_child_retrieval() -> None:
    store = registered_store()
    store.add_edge(edge("edge-1", EXPERIENCE_VERSION, MEMORY_VERSION))
    store.add_edge(edge("edge-2", MEMORY_VERSION, SKILL_VERSION))

    assert store.direct_parents(MEMORY_VERSION) == (EXPERIENCE_VERSION,)
    assert store.direct_children(MEMORY_VERSION) == (SKILL_VERSION,)


def test_explicit_descendant_traversal() -> None:
    store = registered_store()
    store.add_edge(edge("edge-1", EXPERIENCE_VERSION, MEMORY_VERSION))
    store.add_edge(edge("edge-2", MEMORY_VERSION, SKILL_VERSION))

    assert store.explicit_descendants(EXPERIENCE_VERSION) == (
        MEMORY_VERSION,
        SKILL_VERSION,
    )


def test_duplicate_edge_id_is_rejected() -> None:
    store = registered_store()
    store.add_edge(edge("edge-1", EXPERIENCE_VERSION, MEMORY_VERSION))

    with pytest.raises(ValueError, match="duplicate edge_id"):
        store.add_edge(edge("edge-1", MEMORY_VERSION, SKILL_VERSION))


@pytest.mark.parametrize(
    ("parent_version_id", "child_version_id"),
    [
        ("unknown:v1", MEMORY_VERSION),
        (EXPERIENCE_VERSION, "unknown:v1"),
    ],
)
def test_edges_with_unknown_nodes_are_rejected(
    parent_version_id: str,
    child_version_id: str,
) -> None:
    store = registered_store()

    with pytest.raises(ValueError, match="unregistered artifact version"):
        store.add_edge(edge("edge-1", parent_version_id, child_version_id))


def test_self_loop_is_rejected() -> None:
    store = registered_store()

    with pytest.raises(ValueError, match="self-loop"):
        store.add_edge(edge("edge-1", MEMORY_VERSION, MEMORY_VERSION))


def test_cycle_is_rejected() -> None:
    store = registered_store()
    store.add_edge(edge("edge-1", EXPERIENCE_VERSION, MEMORY_VERSION))
    store.add_edge(edge("edge-2", MEMORY_VERSION, SKILL_VERSION))

    with pytest.raises(ValueError, match="cycle"):
        store.add_edge(edge("edge-3", SKILL_VERSION, EXPERIENCE_VERSION))

    assert store.explicit_descendants(EXPERIENCE_VERSION) == (
        MEMORY_VERSION,
        SKILL_VERSION,
    )


def test_evolution_event_logging_and_retrieval() -> None:
    store = registered_store()
    recorded_event = event()

    store.append_event(recorded_event)

    assert store.get_event("event-1") == recorded_event
    assert store.list_events() == (recorded_event,)


def test_duplicate_event_id_is_rejected() -> None:
    store = registered_store()
    store.append_event(event())

    with pytest.raises(ValueError, match="duplicate event_id"):
        store.append_event(event())


def test_event_logging_does_not_infer_graph_edges() -> None:
    store = registered_store()

    store.append_event(event())

    assert store.direct_children(EXPERIENCE_VERSION) == ()
    assert store.direct_parents(MEMORY_VERSION) == ()


def test_returned_edge_is_detached_from_stored_history() -> None:
    store = registered_store()
    store.add_edge(edge("edge-1", EXPERIENCE_VERSION, MEMORY_VERSION))

    returned_edge = store.get_edge("edge-1")
    returned_edge.evidence["tampered"] = True

    assert store.get_edge("edge-1").evidence == {"event_id": "event-1"}


def test_returned_events_are_detached_from_stored_history() -> None:
    store = registered_store()
    store.append_event(event())

    returned_event = store.get_event("event-1")
    listed_event = store.list_events()[0]
    returned_event.input_version_ids.append("tampered:v1")
    listed_event.metadata["tampered"] = True

    stored_event = store.get_event("event-1")
    assert stored_event.input_version_ids == [EXPERIENCE_VERSION]
    assert stored_event.metadata == {"source": "deterministic-test"}
