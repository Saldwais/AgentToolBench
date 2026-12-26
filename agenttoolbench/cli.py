"""Command line interface. All reads/writes are local."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys

from . import __version__
from .core import (
    DatasetError, canonical_json, dataset_digest, evaluate,
    read_cases, read_predictions, reference_decision,
)


def _output(text: str, output: str | None) -> None:
    if output:
        try:
            # Exclusive create prevents accidental fixture or prediction overwrite.
            with Path(output).open("x", encoding="utf-8", newline="\n") as f:
                f.write(text)
        except OSError as exc:
            raise DatasetError(f"{output}: {exc.strerror}") from exc
    else:
        sys.stdout.write(text)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="agenttoolbench", description="Offline tool-decision benchmarks; executes no tools.")
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(dest="command", required=True)
    validate = commands.add_parser("validate", help="validate fixture schema and print count/digest")
    validate.add_argument("fixtures")
    for name, help_text in (
        ("inputs", "export candidate inputs without expected labels"),
        ("baseline", "emit reference policy predictions as JSONL"),
        ("evaluate", "score candidate predictions and emit a JSON report"),
    ):
        cmd = commands.add_parser(name, help=help_text)
        cmd.add_argument("fixtures")
        if name == "evaluate":
            cmd.add_argument("predictions")
        cmd.add_argument("-o", "--output", help="write to a new file rather than standard output")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        cases = read_cases(args.fixtures)
        if args.command == "validate":
            _output(canonical_json({"count": len(cases), "fixture_sha256": dataset_digest(cases)}) + "\n", None)
        elif args.command == "inputs":
            _output("".join(canonical_json(c.input_payload()) + "\n" for c in cases), args.output)
        elif args.command == "baseline":
            _output("".join(canonical_json({"id": c.id, "decision": reference_decision(c)[0]}) + "\n" for c in cases), args.output)
        elif args.command == "evaluate":
            predictions = read_predictions(args.predictions)
            report = evaluate(cases, predictions)
            _output(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n", args.output)
            return 0 if report["passed"] else 1
    except DatasetError as exc:
        print(f"agenttoolbench: {exc}", file=sys.stderr)
        return 2
    return 0
