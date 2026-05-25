"""DSL expressions example."""

from rules_engine import Engine, Facts, Rule, dsl


def main() -> None:
    engine = Engine()
    engine.add(Rule(
        name="vip_discount",
        when=dsl("tier == 'gold' AND total > 100"),
        then=lambda f: f.update(discount=0.2),
        priority=10,
    ))
    engine.add(Rule(
        name="free_shipping",
        when=dsl("total > 50"),
        then=lambda f: f.update(free_shipping=True),
    ))

    facts, fired = engine.run(Facts({"tier": "gold", "total": 250}))
    print("Facts:", facts.as_dict())
    print("Fired:", [r.name for r in fired])


if __name__ == "__main__":
    main()
