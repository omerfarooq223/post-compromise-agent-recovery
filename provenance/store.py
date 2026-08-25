"""In-memory storage for visible explicit provenance and evolution events."""

from __future__ import annotations

import networkx as nx

from provenance.schemas import Edge, EvolutionEvent


class ProvenanceStore:
    """Maintain an explicit version-level provenance DAG and event log."""

    def __init__(self) -> None:
        self._graph = nx.MultiDiGraph()
        self._edges: dict[str, Edge] = {}
        self._events: dict[str, EvolutionEvent] = {}

    def register_version(self, version_id: str) -> None:
        """Register an artifact version ID as a provenance node."""

        if not isinstance(version_id, str) or not version_id:
            raise ValueError("version_id must be a non-empty string")
        self._graph.add_node(version_id)

    def has_version(self, version_id: str) -> bool:
        """Return whether a version ID has been registered."""

        return self._graph.has_node(version_id)

    def add_edge(self, edge: Edge) -> None:
        """Add one validated explicit edge without violating the DAG."""

        stored_edge = self._validated_edge(edge)
        if stored_edge.edge_id in self._edges:
            raise ValueError(f"duplicate edge_id: {stored_edge.edge_id}")

        parent_id = stored_edge.parent_version_id
        child_id = stored_edge.child_version_id
        self._require_version(parent_id)
        self._require_version(child_id)

        if parent_id == child_id:
            raise ValueError("self-loops are not allowed")
        if nx.has_path(self._graph, child_id, parent_id):
            raise ValueError("edge would introduce a cycle")

        self._graph.add_edge(parent_id, child_id, key=stored_edge.edge_id)
        self._edges[stored_edge.edge_id] = stored_edge.model_copy(deep=True)

    def get_edge(self, edge_id: str) -> Edge:
        """Return a detached copy of a stored edge."""

        try:
            edge = self._edges[edge_id]
        except KeyError as error:
            raise KeyError(f"unknown edge: {edge_id}") from error
        return edge.model_copy(deep=True)

    def direct_parents(self, version_id: str) -> tuple[str, ...]:
        """Return directly recorded parent version IDs in stable order."""

        self._require_version(version_id)
        return tuple(sorted(self._graph.predecessors(version_id)))

    def direct_children(self, version_id: str) -> tuple[str, ...]:
        """Return directly recorded child version IDs in stable order."""

        self._require_version(version_id)
        return tuple(sorted(self._graph.successors(version_id)))

    def explicit_descendants(self, version_id: str) -> tuple[str, ...]:
        """Return descendants reachable only through recorded edges."""

        self._require_version(version_id)
        return tuple(sorted(nx.descendants(self._graph, version_id)))

    def append_event(self, event: EvolutionEvent) -> None:
        """Append one validated evolution event without inferring edges."""

        stored_event = self._validated_event(event)
        if stored_event.event_id in self._events:
            raise ValueError(f"duplicate event_id: {stored_event.event_id}")
        self._events[stored_event.event_id] = stored_event.model_copy(deep=True)

    def get_event(self, event_id: str) -> EvolutionEvent:
        """Return a detached copy of a recorded event."""

        try:
            event = self._events[event_id]
        except KeyError as error:
            raise KeyError(f"unknown event: {event_id}") from error
        return event.model_copy(deep=True)

    def list_events(self) -> tuple[EvolutionEvent, ...]:
        """Return detached event snapshots in append order."""

        return tuple(event.model_copy(deep=True) for event in self._events.values())

    def _require_version(self, version_id: str) -> None:
        if not self._graph.has_node(version_id):
            raise ValueError(f"unregistered artifact version: {version_id}")

    @staticmethod
    def _validated_edge(edge: Edge) -> Edge:
        if not isinstance(edge, Edge):
            raise TypeError("edge must be an Edge")
        return Edge.model_validate(edge.model_dump(mode="python"))

    @staticmethod
    def _validated_event(event: EvolutionEvent) -> EvolutionEvent:
        if not isinstance(event, EvolutionEvent):
            raise TypeError("event must be an EvolutionEvent")
        return EvolutionEvent.model_validate(event.model_dump(mode="python"))
