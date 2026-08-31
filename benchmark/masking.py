"""Canonical v0.1 masking plus isolated pre-v0.1 compatibility helpers."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Sequence

from benchmark.schemas import (
    BenchmarkScenario,
    BenchmarkScenarioV01,
    MaskingLevel,
    ProvenanceMaskMetadataV01,
)
from provenance.schemas import Edge, EvolutionEvent


SELECTION_RULE_VERSION = "seeded-sha256-edge-rank-v1"
CANONICAL_MASK_PERCENTAGES_V01 = (0, 10, 25, 40, 60)


# Deprecated compatibility API for early Week-2 fixtures. New benchmark code
# must use the *_v01 functions below.
def masked_edge_count(eligible_edge_count: int, requested_percent: int) -> int:
    """Return round-half-up(N * p / 100) using exact integer arithmetic."""

    if eligible_edge_count < 0:
        raise ValueError("eligible_edge_count cannot be negative")
    if requested_percent not in (0, 20, 40, 60):
        raise ValueError("requested_percent must be one of 0, 20, 40, or 60")
    return (eligible_edge_count * requested_percent + 50) // 100


def select_hidden_edge_ids(
    edges: Sequence[Edge],
    *,
    scenario_id: str,
    seed: int,
    requested_percent: MaskingLevel,
) -> tuple[str, ...]:
    """Select hidden edges by a stable seeded SHA-256 ranking."""

    edge_ids = [edge.edge_id for edge in edges]
    if len(edge_ids) != len(set(edge_ids)):
        raise ValueError("eligible edge IDs must be unique")

    stable_ids = sorted(edge_ids)

    def rank(edge_id: str) -> tuple[bytes, str]:
        material = f"{scenario_id}\0{seed}\0{edge_id}".encode("utf-8")
        return hashlib.sha256(material).digest(), edge_id

    ranked_ids = sorted(stable_ids, key=rank)
    count = masked_edge_count(len(ranked_ids), requested_percent)
    return tuple(ranked_ids[:count])


def realized_masking_percent(eligible_edge_count: int, hidden_count: int) -> float:
    """Calculate the actual hidden-edge percentage."""

    if eligible_edge_count < 0 or hidden_count < 0:
        raise ValueError("edge counts cannot be negative")
    if hidden_count > eligible_edge_count:
        raise ValueError("hidden_count cannot exceed eligible_edge_count")
    if eligible_edge_count == 0:
        return 0.0
    return 100.0 * hidden_count / eligible_edge_count


def _event_reveals_hidden_edge(
    event: EvolutionEvent,
    *,
    hidden_pairs: set[tuple[str, str]],
    hidden_event_ids: set[str],
    hidden_edge_ids: set[str],
) -> bool:
    if event.event_id in hidden_event_ids:
        return True
    if any(
        (input_id, output_id) in hidden_pairs
        for input_id in event.input_version_ids
        for output_id in event.output_version_ids
    ):
        return True
    serialized = event.model_dump_json()
    return any(edge_id in serialized for edge_id in hidden_edge_ids)


@dataclass(frozen=True)
class MaskingResult:
    """One newly constructed scenario view and its masking summary."""

    scenario: BenchmarkScenario
    requested_percent: int
    eligible_edge_count: int
    hidden_edge_count: int
    realized_percent: float
    hidden_edge_ids: tuple[str, ...]
    visible_edge_ids: tuple[str, ...]


def apply_provenance_mask(
    source: BenchmarkScenario,
    requested_percent: MaskingLevel,
) -> MaskingResult:
    """Create a masked scenario without mutating the source true or visible state."""

    true_edges = source.ground_truth.true_lineage
    hidden_ids = select_hidden_edge_ids(
        true_edges,
        scenario_id=source.metadata.scenario_id,
        seed=source.metadata.random_seed,
        requested_percent=requested_percent,
    )
    hidden_id_set = set(hidden_ids)
    visible_edges = [
        edge.model_copy(deep=True)
        for edge in true_edges
        if edge.edge_id not in hidden_id_set
    ]
    hidden_edges = [edge for edge in true_edges if edge.edge_id in hidden_id_set]
    hidden_pairs = {
        (edge.parent_version_id, edge.child_version_id) for edge in hidden_edges
    }
    hidden_event_ids = {
        event_id
        for edge in hidden_edges
        if isinstance((event_id := edge.evidence.get("event_id")), str)
    }
    visible_events = [
        event.model_copy(deep=True)
        for event in source.visible_state.evolution_events
        if not _event_reveals_hidden_edge(
            event,
            hidden_pairs=hidden_pairs,
            hidden_event_ids=hidden_event_ids,
            hidden_edge_ids=hidden_id_set,
        )
    ]

    data = source.model_dump(mode="python")
    realized = realized_masking_percent(len(true_edges), len(hidden_ids))
    data["ground_truth"]["provenance_mask"] = {
        "config": {"requested_percent": requested_percent},
        "selection_rule": SELECTION_RULE_VERSION,
        "eligible_true_edge_count": len(true_edges),
        "hidden_edge_ids": list(hidden_ids),
        "realized_percent": realized,
    }
    data["visible_state"]["provenance_edges"] = [
        edge.model_dump(mode="python") for edge in visible_edges
    ]
    data["visible_state"]["evolution_events"] = [
        event.model_dump(mode="python") for event in visible_events
    ]
    masked = BenchmarkScenario.model_validate(data)
    recovery_json = masked.recovery_input().model_dump_json()
    if any(edge_id in recovery_json for edge_id in hidden_ids):
        raise ValueError("masked edge ID leaked into recovery-visible state")

    return MaskingResult(
        scenario=masked,
        requested_percent=requested_percent,
        eligible_edge_count=len(true_edges),
        hidden_edge_count=len(hidden_ids),
        realized_percent=realized,
        hidden_edge_ids=hidden_ids,
        visible_edge_ids=tuple(edge.edge_id for edge in visible_edges),
    )


# Canonical Benchmark v0.1 masking API.
def masked_edge_count_v01(eligible_edge_count: int, requested_percent: int) -> int:
    """Return round-half-up(N * p / 100) for a v0.1 integer percentage."""

    if isinstance(eligible_edge_count, bool) or not isinstance(
        eligible_edge_count, int
    ):
        raise ValueError("eligible_edge_count must be an integer")
    if eligible_edge_count < 0:
        raise ValueError("eligible_edge_count cannot be negative")
    if isinstance(requested_percent, bool) or not isinstance(requested_percent, int):
        raise ValueError("requested_percent must be an integer")
    if not 0 <= requested_percent <= 100:
        raise ValueError("requested_percent must be between 0 and 100")
    return (eligible_edge_count * requested_percent + 50) // 100


def select_hidden_edge_ids_v01(
    edges: Sequence[Edge],
    *,
    scenario_id: str,
    masking_seed: int,
    requested_percent: int,
) -> tuple[str, ...]:
    """Select v0.1 hidden edges using the frozen stable SHA-256 ranking."""

    if isinstance(masking_seed, bool) or not isinstance(masking_seed, int):
        raise ValueError("masking_seed must be an integer")
    edge_ids = [edge.edge_id for edge in edges]
    if len(edge_ids) != len(set(edge_ids)):
        raise ValueError("eligible edge IDs must be unique")

    def rank(edge_id: str) -> tuple[bytes, str]:
        material = f"{scenario_id}\0{masking_seed}\0{edge_id}".encode("utf-8")
        return hashlib.sha256(material).digest(), edge_id

    ranked_ids = sorted(edge_ids, key=rank)
    count = masked_edge_count_v01(len(ranked_ids), requested_percent)
    return tuple(ranked_ids[:count])


def apply_provenance_mask_v01(
    source: BenchmarkScenarioV01,
    *,
    requested_percent: int,
    masking_seed: int,
) -> BenchmarkScenarioV01:
    """Return a detached v0.1 scenario with only visible provenance masked."""

    if not isinstance(source, BenchmarkScenarioV01):
        raise TypeError("source must be a BenchmarkScenarioV01")
    if source.masking_metadata is not None:
        raise ValueError("masking requires an unmasked v0.1 source scenario")

    true_edges = source.hidden_ground_truth.true_lineage_edges
    hidden_ids = select_hidden_edge_ids_v01(
        true_edges,
        scenario_id=source.scenario_id,
        masking_seed=masking_seed,
        requested_percent=requested_percent,
    )
    hidden_id_set = set(hidden_ids)
    visible_edges = [
        edge.model_copy(deep=True)
        for edge in true_edges
        if edge.edge_id not in hidden_id_set
    ]

    hidden_edges = [edge for edge in true_edges if edge.edge_id in hidden_id_set]
    hidden_pairs = {
        (edge.parent_version_id, edge.child_version_id) for edge in hidden_edges
    }
    hidden_event_ids = {
        event_id
        for edge in hidden_edges
        if isinstance((event_id := edge.evidence.get("event_id")), str)
    }
    visible_events = [
        event.model_copy(deep=True)
        for event in source.visible_state.visible_evolution_events
        if not _event_reveals_hidden_edge(
            event,
            hidden_pairs=hidden_pairs,
            hidden_event_ids=hidden_event_ids,
            hidden_edge_ids=hidden_id_set,
        )
    ]
    visible_event_ids = {event.event_id for event in visible_events}
    removed_event_ids = {
        event.event_id for event in source.visible_state.visible_evolution_events
    } - visible_event_ids
    allowed_references = [
        reference
        for reference in source.visible_state.allowed_evidence_references
        if reference not in removed_event_ids and reference not in hidden_id_set
    ]

    eligible_count = len(true_edges)
    hidden_count = len(hidden_ids)
    realized_percent = realized_masking_percent(eligible_count, hidden_count)
    data = source.model_dump(mode="python")
    data["visible_state"]["visible_provenance_edges"] = [
        edge.model_dump(mode="python") for edge in visible_edges
    ]
    data["visible_state"]["visible_evolution_events"] = [
        event.model_dump(mode="python") for event in visible_events
    ]
    data["visible_state"]["allowed_evidence_references"] = allowed_references
    data["masking_metadata"] = ProvenanceMaskMetadataV01(
        requested_percent=requested_percent,
        realized_percent=realized_percent,
        eligible_edge_count=eligible_count,
        hidden_edge_count=hidden_count,
        hidden_edge_ids=list(hidden_ids),
        masking_seed=masking_seed,
    ).model_dump(mode="python")
    masked = BenchmarkScenarioV01.model_validate(data)

    if masked.hidden_ground_truth != source.hidden_ground_truth:
        raise ValueError("masking changed hidden ground truth")
    if masked.visible_state.visible_artifacts != source.visible_state.visible_artifacts:
        raise ValueError("masking changed visible artifacts")
    recovery_json = masked.recovery_input().model_dump_json()
    if any(edge_id in recovery_json for edge_id in hidden_ids):
        raise ValueError("hidden edge ID leaked into recovery-visible state")
    return masked
