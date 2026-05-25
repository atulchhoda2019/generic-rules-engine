"""Decision-table example."""

from pathlib import Path

from rules_engine import Engine, ExecutionMode, Facts
from rules_engine.loaders import load_decision_table


def main() -> None:
    rules = load_decision_table(Path(__file__).parent / "shipping.csv")
    engine = Engine(rules=rules, mode=ExecutionMode.FIRST_MATCH)

    for f in [
        {"country": "US", "total": 200},
        {"country": "US", "total": 50},
        {"country": "DE", "total": 80},
        {"country": "JP", "total": 10},
    ]:
        facts, fired = engine.run(Facts(f))
        print(f"input={f} -> fired={[r.name for r in fired]} facts={facts.as_dict()}")


if __name__ == "__main__":
    main()
