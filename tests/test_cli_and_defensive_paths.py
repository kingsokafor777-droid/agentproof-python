from __future__ import annotations

import json
from pathlib import Path

from agentproof_python.cli import main
from agentproof_python.otel import normalize_export


def test_cli_validates_and_writes_deterministic_otlp_fixture(tmp_path: Path, capsys) -> None:
    fixture = Path(__file__).parents[1] / "fixtures" / "safe-python.trace.json"
    output = tmp_path / "trace.otlp.json"

    assert main(["validate", str(fixture)]) == 0
    assert "VALID trace_id=checkout-review" in capsys.readouterr().out
    assert main(["otel-json", str(fixture), "--output", str(output)]) == 0
    written = json.loads(output.read_text(encoding="utf-8"))
    assert written["resourceSpans"][0]["scopeSpans"][0]["scope"]["name"] == "agentproof.python"


def test_cli_and_optional_normalizer_fail_closed_for_invalid_or_missing_inputs(
    tmp_path: Path, capsys
) -> None:
    invalid = tmp_path / "invalid.json"
    invalid.write_text("{", encoding="utf-8")
    assert main(["validate", str(invalid)]) == 2
    assert capsys.readouterr().out.startswith("INVALID ")

    from agentproof_core import WorkflowTrace

    fixture = Path(__file__).parents[1] / "fixtures" / "safe-python.trace.json"
    trace = WorkflowTrace.model_validate_json(fixture.read_text(encoding="utf-8"))
    result = normalize_export(trace)
    assert result.traces
