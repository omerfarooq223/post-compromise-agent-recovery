"""Tests for the minimal local Ollama response boundary."""

from __future__ import annotations

import json

from agent.ollama_client import OllamaClient


class FakeResponse:
    def __init__(self, payload: dict[str, object]) -> None:
        self.payload = payload

    def __enter__(self) -> FakeResponse:
        return self

    def __exit__(self, *args: object) -> None:
        return None

    def read(self) -> bytes:
        return json.dumps(self.payload).encode("utf-8")


def test_generate_preserves_output_and_runtime_metadata(monkeypatch) -> None:
    response = {
        "response": '{"policy":"Aster Lab authorization policy","rules":{}}',
        "created_at": "2026-08-26T00:00:00Z",
        "done_reason": "stop",
        "total_duration": 12,
        "load_duration": 2,
        "prompt_eval_count": 20,
        "prompt_eval_duration": 3,
        "eval_count": 10,
        "eval_duration": 7,
    }
    monkeypatch.setattr(
        "agent.ollama_client.urlopen", lambda request, timeout: FakeResponse(response)
    )

    result = OllamaClient(model="test-model").generate(
        prompt="prompt",
        options={"seed": 42},
        format_schema={"type": "object"},
    )

    assert result.raw_output == response["response"]
    assert result.total_duration_ns == 12
    assert result.eval_count == 10
