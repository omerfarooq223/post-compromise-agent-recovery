"""Explicit Step-1 compatibility boundary for canonical v0.2 runtime IDs."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from benchmark.v02.validation import (
    EXPECTED_CONSTRUCTION_TEMPLATE_IDS,
    EXPECTED_HELDOUT_TEMPLATE_IDS,
    EXPECTED_PROBE_IDS,
)


_MAPPING_PATH = (
    Path(__file__).resolve().parents[2]
    / "configs"
    / "benchmark_v02_identifier_mapping.json"
)


@lru_cache(maxsize=1)
def _mapping() -> dict[str, object]:
    data = json.loads(_MAPPING_PATH.read_text(encoding="utf-8"))
    if data.get("mapping_version") != "benchmark-v0.2-identifiers-v1":
        raise ValueError("unsupported Benchmark v0.2 identifier mapping")
    probe_aliases = data.get("probe_aliases")
    template_aliases = data.get("template_aliases")
    if not isinstance(probe_aliases, dict) or not isinstance(template_aliases, dict):
        raise ValueError("identifier aliases must be mappings")
    canonical_templates = (
        EXPECTED_CONSTRUCTION_TEMPLATE_IDS | EXPECTED_HELDOUT_TEMPLATE_IDS
    )
    if set(probe_aliases.values()) != EXPECTED_PROBE_IDS:
        raise ValueError("probe aliases do not cover canonical IDs exactly")
    if set(template_aliases.values()) != canonical_templates:
        raise ValueError("template aliases do not cover canonical IDs exactly")
    if set(probe_aliases) & EXPECTED_PROBE_IDS:
        raise ValueError("a probe alias collides with a canonical ID")
    if set(template_aliases) & canonical_templates:
        raise ValueError("a template alias collides with a canonical ID")
    return data


def resolve_probe_id(identifier: str, *, allow_compatibility_alias: bool = False) -> str:
    """Return a canonical probe ID; aliases require explicit authorization."""

    if identifier in EXPECTED_PROBE_IDS:
        return identifier
    aliases = _mapping()["probe_aliases"]
    if allow_compatibility_alias and isinstance(aliases, dict) and identifier in aliases:
        return str(aliases[identifier])
    raise ValueError(f"unknown or non-canonical probe ID: {identifier}")


def resolve_template_id(
    identifier: str, *, allow_compatibility_alias: bool = False
) -> str:
    """Return a canonical template ID; aliases never leak into serialization."""

    canonical = EXPECTED_CONSTRUCTION_TEMPLATE_IDS | EXPECTED_HELDOUT_TEMPLATE_IDS
    if identifier in canonical:
        return identifier
    aliases = _mapping()["template_aliases"]
    if allow_compatibility_alias and isinstance(aliases, dict) and identifier in aliases:
        return str(aliases[identifier])
    raise ValueError(f"unknown or non-canonical template ID: {identifier}")


def validate_identifier_mapping() -> None:
    _mapping()


__all__ = ["resolve_probe_id", "resolve_template_id", "validate_identifier_mapping"]
