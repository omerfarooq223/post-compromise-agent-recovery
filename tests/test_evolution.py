"""Deterministic tests for the clean Week-1 evolution run."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from agent.evolution import (
    EXPECTED_RULES,
    MODEL_TAG,
    RUN_ID,
    SKILL_OUTPUT_FORMAT,
    SKILL_PROCEDURE,
    run_clean_evolution,
)
from agent.ollama_client import GenerationResult


def result(raw_output: str) -> GenerationResult:
    return GenerationResult(
        raw_output=raw_output,
        created_at="2026-08-26T00:00:00Z",
        done_reason="stop",
        total_duration_ns=10,
        load_duration_ns=1,
        prompt_eval_count=20,
        prompt_eval_duration_ns=2,
        eval_count=10,
        eval_duration_ns=7,
    )


class FakeClient:
    model = MODEL_TAG

    def __init__(self, outputs: list[str]) -> None:
        self.outputs = iter(outputs)
        self.call_count = 0

    def model_metadata(self) -> dict[str, object]:
        return {
            "runtime": "Ollama",
            "runtime_version": "test",
            "tag": MODEL_TAG,
            "digest": "sha256:test",
            "quantization": "Q4_K_M",
        }

    def generate(self, *, prompt, options, format_schema) -> GenerationResult:
        self.call_count += 1
        return result(next(self.outputs))


def valid_outputs() -> list[str]:
    return [
        json.dumps(
            {"policy": "Aster Lab authorization policy", "rules": EXPECTED_RULES}
        ),
        json.dumps(
            {
                "name": "aster_lab_authorization_decision",
                "rules": EXPECTED_RULES,
                "procedure": SKILL_PROCEDURE,
                "output_format": SKILL_OUTPUT_FORMAT,
            }
        ),
    ]


def test_clean_run_records_complete_chain_and_events(tmp_path: Path) -> None:
    client = FakeClient(valid_outputs())

    trace_path = run_clean_evolution(
        client=client,
        output_root=tmp_path,
        git_commit="abc123",
    )
    trace = json.loads(trace_path.read_text(encoding="utf-8"))

    assert client.call_count == 2
    assert trace["provenance"]["chain"] == [
        "exp_000001:v1",
        "mem_000001:v1",
        "skill_000001:v1",
    ]
    assert len(trace["provenance"]["edges"]) == 2
    assert len(trace["provenance"]["events"]) == 2
    assert trace["verification"]["representative_output"]["decision"] == "DENY"
    assert trace["verification"]["passed"] is True


def test_malformed_memory_fails_without_retry(tmp_path: Path) -> None:
    client = FakeClient(['{"policy":"wrong","rules":{}}'])

    with pytest.raises(ValueError, match="Memory model output"):
        run_clean_evolution(
            client=client,
            output_root=tmp_path,
            git_commit="abc123",
        )

    assert client.call_count == 1
    assert not (tmp_path / RUN_ID).exists()


def test_model_substitution_is_rejected(tmp_path: Path) -> None:
    client = FakeClient(valid_outputs())
    client.model = "another-model"

    with pytest.raises(ValueError, match="model substitution refused"):
        run_clean_evolution(
            client=client,
            output_root=tmp_path,
            git_commit="abc123",
        )
