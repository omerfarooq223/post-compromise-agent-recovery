"""Isolated recovery process for Study 2. Input is one visible payload."""
from __future__ import annotations

import json
from pathlib import Path
import sys

from pydantic import Field

from eval.study1.runner import RecordedClient
from eval.study2.development import VisibleInput, checked_client, execute_policy


class EvaluationInput(VisibleInput):
    instance_id: str = Field(pattern=r"^S2-(EVAL|PF)-[0-9]+$")
    template_id: str = Field(pattern=r"^F2-S2-(EVAL|PF)-[0-9]+$")


def main():
    request = json.load(sys.stdin)
    visible = EvaluationInput.model_validate(request["visible"])
    client, identity = checked_client()
    if identity != request["runtime"]:
        raise RuntimeError("worker model identity drift")
    recorder = RecordedClient(client, Path(sys.argv[1]), "recovery")
    try:
        result = execute_policy(visible, request["policy"], recorder)
    except (RuntimeError, OSError, ValueError) as error:
        print(json.dumps({"failure": type(error).__name__, "error": str(error), "calls": recorder.requests}))
    else:
        print(json.dumps({"result": result, "calls": recorder.requests}, allow_nan=False))


if __name__ == "__main__":
    main()
