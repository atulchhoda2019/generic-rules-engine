"""YAML-loaded rules example."""

from pathlib import Path

from rules_engine import Engine, Facts
from rules_engine.loaders import load_yaml


def main() -> None:
    rules = load_yaml(Path(__file__).parent / "rules.yaml")
    engine = Engine(rules=rules)
    facts, fired = engine.run(Facts({"tier": "gold", "total": 250, "country": "US"}))
    print("Facts:", facts.as_dict())
    print("Fired:", [r.name for r in fired])


if __name__ == "__main__":
    main()
