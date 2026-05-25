# rules-engine

A small, generic Python rules engine that supports four rule styles in one runtime:

1. **DSL expressions** — `amount > 100 AND region == "EU"` parsed into a safe AST.
2. **JSON / YAML declarative rules** — conditions and actions as data.
3. **Decision tables** — rows are rules, columns are conditions/outputs.
4. **Plugin functions** — Python callables registered against the engine.

All four compile down to the same `Rule` object, so you can mix styles inside one `RuleSet`.

## Install

```bash
pip install -e ".[dev]"
```

## Quickstart

```python
from rules_engine import Engine, Rule, dsl

engine = Engine()
engine.add(Rule(
    name="vip_discount",
    when=dsl("tier == 'gold' AND total > 100"),
    then=lambda facts: facts.update(discount=0.2),
))

facts = {"tier": "gold", "total": 250}
engine.run(facts)
print(facts["discount"])  # 0.2
```

See [`examples/`](examples) for one file per rule style.

## Why another rules engine?

Most Python rules engines pick one style and lock you in. This one keeps the core small — a `Rule` is just `(name, when, then)` — and lets each loader translate its preferred format into that shape. Adding a fifth style is a single module.

## Project layout

```
src/rules_engine/
  engine.py        # Engine, Rule, RuleSet, ExecutionMode
  facts.py         # Facts (dict-like fact container with change tracking)
  dsl.py           # Safe expression parser + evaluator (AST-based, no eval)
  loaders/
    json_yaml.py   # Load rules from JSON/YAML files
    decision_table.py  # Load CSV-like decision tables
  registry.py      # Plugin-function registry
  cli.py           # `rules-engine run --rules ... --facts ...`
tests/             # pytest suite, one file per rule style
examples/          # Runnable examples
```

## Safety

The DSL uses Python's `ast` module with a strict allowlist (no attribute access, no calls except a whitelisted set, no imports). `eval()` is never used on user input.

## Running the tests

```bash
pytest
```

## License

MIT
