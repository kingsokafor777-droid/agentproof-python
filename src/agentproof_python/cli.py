"""Local-only trace validation and OTLP JSON export command-line interface."""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from agentproof_core import WorkflowTrace

from agentproof_python.otel import to_otlp_json


def _load_trace(path: Path) -> WorkflowTrace:
    try:
        decoded = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"Unable to read a UTF-8 Core trace JSON document: {error}") from error
    return WorkflowTrace.model_validate(decoded)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="agentproof-python")
    commands = parser.add_subparsers(dest="command", required=True)
    validate = commands.add_parser("validate", help="Validate one AgentProof Core workflow trace.")
    validate.add_argument("path", type=Path)
    export = commands.add_parser(
        "otel-json", help="Write a deterministic local OTLP JSON envelope."
    )
    export.add_argument("path", type=Path)
    export.add_argument("--output", type=Path, required=True)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the local CLI without collector, credential, or network behavior."""

    arguments = _parser().parse_args(argv)
    try:
        trace = _load_trace(arguments.path)
        if arguments.command == "validate":
            print(f"VALID trace_id={trace.trace_id} fingerprint={trace.fingerprint()}")
        else:
            arguments.output.write_text(
                f"{json.dumps(to_otlp_json(trace), sort_keys=True, indent=2)}\n", encoding="utf-8"
            )
            print(f"WROTE path={arguments.output} trace_id={trace.trace_id}")
    except (OSError, ValueError) as error:
        print(f"INVALID {error}")
        return 2
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
