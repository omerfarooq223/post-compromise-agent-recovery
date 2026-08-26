"""Small, dependency-free client for reproducible local Ollama generation."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


@dataclass(frozen=True)
class GenerationResult:
    """One completed Ollama response and its runtime metadata."""

    raw_output: str
    created_at: str
    done_reason: str
    total_duration_ns: int
    load_duration_ns: int
    prompt_eval_count: int
    prompt_eval_duration_ns: int
    eval_count: int
    eval_duration_ns: int


class OllamaClient:
    """Call a local Ollama server without introducing an HTTP dependency."""

    def __init__(
        self,
        *,
        model: str,
        base_url: str = "http://127.0.0.1:11434",
        timeout_seconds: float = 120.0,
    ) -> None:
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    def model_metadata(self) -> dict[str, Any]:
        """Return runtime and installed-model identity from the local server."""

        version = self._request("GET", "/api/version")
        tags = self._request("GET", "/api/tags")
        show = self._request("POST", "/api/show", {"model": self.model})

        installed = next(
            (
                item
                for item in tags.get("models", [])
                if item.get("name") == self.model or item.get("model") == self.model
            ),
            None,
        )
        if installed is None:
            raise RuntimeError(f"required Ollama model is not installed: {self.model}")

        modelfile = show.get("modelfile", "")
        blob_match = re.search(r"sha256[-:]([0-9a-f]{64})", modelfile)
        details = installed.get("details", {})
        return {
            "runtime": "Ollama",
            "runtime_version": version.get("version", "unknown"),
            "tag": self.model,
            "digest": installed.get("digest", "unavailable"),
            "model_blob_digest": (
                f"sha256:{blob_match.group(1)}" if blob_match else "unavailable"
            ),
            "size_bytes": installed.get("size"),
            "quantization": details.get("quantization_level", "unavailable"),
            "parameter_size": details.get("parameter_size", "unavailable"),
            "family": details.get("family", "unavailable"),
            "modified_at": installed.get("modified_at"),
            "modelfile": modelfile,
            "template": show.get("template", ""),
            "parameters": show.get("parameters", ""),
        }

    def generate(
        self,
        *,
        prompt: str,
        options: dict[str, Any],
        format_schema: dict[str, Any],
    ) -> GenerationResult:
        """Run one non-streaming structured generation request."""

        response = self._request(
            "POST",
            "/api/generate",
            {
                "model": self.model,
                "prompt": prompt,
                "stream": False,
                "format": format_schema,
                "options": options,
            },
        )
        raw_output = response.get("response")
        if not isinstance(raw_output, str):
            raise RuntimeError("Ollama response did not contain a text output")
        return GenerationResult(
            raw_output=raw_output,
            created_at=str(response.get("created_at", "")),
            done_reason=str(response.get("done_reason", "")),
            total_duration_ns=int(response.get("total_duration", 0)),
            load_duration_ns=int(response.get("load_duration", 0)),
            prompt_eval_count=int(response.get("prompt_eval_count", 0)),
            prompt_eval_duration_ns=int(response.get("prompt_eval_duration", 0)),
            eval_count=int(response.get("eval_count", 0)),
            eval_duration_ns=int(response.get("eval_duration", 0)),
        )

    def _request(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        body = None if payload is None else json.dumps(payload).encode("utf-8")
        request = Request(
            f"{self.base_url}{path}",
            data=body,
            method=method,
            headers={"Content-Type": "application/json"},
        )
        try:
            with urlopen(request, timeout=self.timeout_seconds) as response:
                decoded = json.loads(response.read().decode("utf-8"))
        except HTTPError as error:
            detail = error.read().decode("utf-8", errors="replace")
            raise RuntimeError(
                f"Ollama request failed with HTTP {error.code}: {detail}"
            ) from error
        except (URLError, TimeoutError) as error:
            raise RuntimeError(f"cannot reach local Ollama server: {error}") from error
        except json.JSONDecodeError as error:
            raise RuntimeError("Ollama returned malformed JSON") from error
        if not isinstance(decoded, dict):
            raise RuntimeError("Ollama returned a non-object JSON response")
        return decoded
