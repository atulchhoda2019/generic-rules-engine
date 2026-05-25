"""Plugin-function example."""

from rules_engine import Engine, Facts
from rules_engine.registry import Registry


reg = Registry()


@reg.rule(name="apply_us_tax", priority=10)
def apply_us_tax(facts):
    if facts.get("country") == "US":
        facts["tax"] = round(facts["subtotal"] * 0.07, 2)


@reg.rule(name="vip_discount", when=lambda f: f.get("tier") == "gold")
def vip_discount(facts):
    facts["discount"] = 0.2


def main() -> None:
    engine = Engine(rules=reg.build_rules())
    facts, fired = engine.run(Facts({"country": "US", "subtotal": 250, "tier": "gold"}))
    print("Facts:", facts.as_dict())
    print("Fired:", [r.name for r in fired])


if __name__ == "__main__":
    main()
