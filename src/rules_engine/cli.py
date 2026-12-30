"""Tiny CLI: `rules-engine run --rules file --facts file [--mode all]`."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from rules_engine.engine import Engine, ExecutionMode
from rules_engine.facts import Facts
from rules_engine.loaders import load_decision_table, load_json, load_toml, load_yaml


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="rules-engine")
    sub = parser.add_subparsers(dest="cmd", required=True)

    run = sub.add_parser("run", help="Run a rules file against a facts file.")
    run.add_argument(
        "--rules", required=True, help="Path to .json, .yaml/.yml, .toml, or .csv rules file."
    )
    run.add_argument("--facts", required=True, help="Path to a JSON facts file.")
    run.add_argument(
        "--mode",
        choices=[m.value for m in ExecutionMode],
        default=ExecutionMode.ALL_MATCH.value,
    )

    args = parser.parse_args(argv)
    if args.cmd == "run":
        return _cmd_run(args.rules, args.facts, ExecutionMode(args.mode))
    return 0


def _cmd_run(rules_path: str, facts_path: str, mode: ExecutionMode) -> int:
    p = Path(rules_path)
    suffix = p.suffix.lower()
    if suffix == ".json":
        rules = load_json(p)
    elif suffix in (".yml", ".yaml"):
        rules = load_yaml(p)
    elif suffix == ".toml":
        rules = load_toml(p)
    elif suffix == ".csv":
        rules = load_decision_table(p)
    else:
        print(f"Unsupported rules file extension: {suffix}", file=sys.stderr)
        return 2

    facts_data = json.loads(Path(facts_path).read_text())
    engine = Engine(rules=rules, mode=mode)
    facts, fired = engine.run(Facts(facts_data))
    print(json.dumps({
        "facts": facts.as_dict(),
        "fired": [{"name": f.name, "pass": f.pass_number} for f in fired],
    }, indent=2))
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
