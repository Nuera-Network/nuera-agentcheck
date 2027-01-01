"""Command-line interface. Exit 0=pass, 1=failed checks, 2=invalid input."""
import argparse
import json
import sys
from pathlib import Path
from .core import evaluate, compare_reports, load_json


def _load(path):
    return load_json(Path(path).read_text(encoding="utf-8"))


def main(argv=None):
    parser = argparse.ArgumentParser(prog="agentcheck")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="evaluate recorded traces")
    run.add_argument("cases")
    run.add_argument("traces")
    run.add_argument("--output")
    diff = commands.add_parser("compare", help="compare two reports")
    diff.add_argument("baseline")
    diff.add_argument("current")
    diff.add_argument("--output")
    args = parser.parse_args(argv)
    try:
        if args.command == "run":
            result = evaluate(_load(args.cases), _load(args.traces))
            failed = result["failed"] > 0
        else:
            result = compare_reports(_load(args.baseline), _load(args.current))
            failed = bool(result["regressions"] or result["removed_cases"])
        serialized = json.dumps(result, indent=2, ensure_ascii=True) + "\n"
        if args.output:
            Path(args.output).write_text(serialized, encoding="utf-8")
        else:
            sys.stdout.write(serialized)
        return int(failed)
    except (OSError, ValueError, RecursionError) as exc:
        print(f"agentcheck: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
