# rules-engine

A generic Python rules engine **and** an embedded four-layer process platform that runs AI inside deterministic workflows 

You can use it as a plain rules library. You can also use it to compose a `Document → DocIntel → RulesEngine → Agent → HumanTask → RecordUpdate → Dashboard` flow in one file, with audit trail and HITL queue thrown in.

## The four layers

```
┌─────────────────────────────────────────────────────────────────┐
│  insight   — Process HQ: metrics + self-contained HTML dashboard │
├─────────────────────────────────────────────────────────────────┤
│  ai        — providers, skills, agents, document intelligence    │
│  process   — ProcessModel + Activities + HITL queue              │
│  rules     — DSL / JSON / YAML / TOML / decision tables / plugins│
├─────────────────────────────────────────────────────────────────┤
│  data_fabric — RecordTypes over memory or SQLite + documents     │
├─────────────────────────────────────────────────────────────────┤
│  audit       — append-only event log every layer emits to        │
└─────────────────────────────────────────────────────────────────┘
```

Every step in a process emits an `AuditEvent`. The insight layer derives metrics straight from that log — no separate telemetry pipeline.

## Install

```bash
pip install -e ".[dev]"
# Optional AI providers:
pip install -e ".[anthropic]"   # or .[openai] or .[all-ai]
```

## Two-minute tour

### Rules engine

```python
from rules_engine import Engine, Rule, dsl

engine = Engine()
engine.add(Rule(
    name="vip_discount",
    when=dsl("tier == 'gold' AND total > 100"),
    then=lambda f: f.update(discount=0.2),
))
facts, fired = engine.run({"tier": "gold", "total": 250})
print(facts["discount"])  # 0.2
```

For TOML, put each rule in a `[[rules]]` table in `rules.toml`:

```toml
[[rules]]
name = "vip_discount"
when = "tier == 'gold' AND total > 100"
then.set.discount = 0.2
```

Use `from rules_engine.loaders import load_toml` and pass `load_toml("rules.toml")`
to `Engine(rules=...)`, or run `rules-engine run --rules rules.toml --facts facts.json`.
Python 3.11+ uses the standard library; earlier supported versions install `tomli`.

The CLI prints dates, times and datetimes as ISO 8601 strings, including inside
lists and tables. The Python API keeps the native values. Non-finite numbers
(`nan`, `inf`, `-inf`) cannot be represented in JSON: the CLI reports an error on
stderr and exits with status 2 without writing a partial result.

### Data Fabric

```python
from rules_engine.data_fabric import RecordType, FieldSpec, MemorySource, Query

invoices = RecordType(
    name="Invoice",
    fields=[FieldSpec("vendor", str, required=True), FieldSpec("amount", float)],
    source=MemorySource(),
)
invoices.upsert("inv-1", vendor="Acme", amount=1043.25)
big = invoices.list(Query().gt("amount", 1000))
```

### AI: a skill in 5 lines

```python
from rules_engine.ai import ClassifySkill, AnthropicProvider

provider = AnthropicProvider()  # uses ANTHROPIC_API_KEY
skill = ClassifySkill("cat", provider, labels=["finance", "facilities", "software"])
print(skill.run(text="May 2026 office cleaning invoice"))   # "facilities"
```

Swap providers without changing the skill:

```python
from rules_engine.ai import MockProvider, OpenAIProvider, OllamaProvider
skill = ClassifySkill("cat", MockProvider(["finance"]), labels=[...])
```

### A full process

```python
from rules_engine.process import ProcessEngine, ProcessModel, ScriptActivity, AISkillActivity

model = ProcessModel(name="intake", start_activity="extract")
model.add(ScriptActivity(id="extract", name="...", handler=...))
model.add(AISkillActivity(id="classify", name="...", skill=skill, input_key="text",
                          output_key="category"))
model.goto("extract", "classify")

engine = ProcessEngine()
future = engine.start(model, initial_context={"text": "..."})
instance = future.result()
```

### Insight

```python
from rules_engine.insight import render_dashboard
open("hq.html", "w").write(render_dashboard(engine.audit))
```

## The end-to-end demo

`demos/invoice_intake/run.py` wires everything together. Runs offline with a mock AI provider:

```bash
PYTHONPATH=src python -m demos.invoice_intake.run
```

With a real model:

```bash
PROVIDER=anthropic ANTHROPIC_API_KEY=... python -m demos.invoice_intake.run
```

It ingests a sample invoice, extracts fields with confidence scoring, validates with the rules engine, classifies the vendor with an AI skill, asks an agent (with a `lookup_vendor` tool wired into the Data Fabric) to decide routing, branches to a `HumanTask` if the amount exceeds the threshold, resumes after approval, and writes `process_hq.html` showing the full audit timeline.

## Project layout

```
src/rules_engine/
  engine.py, dsl.py, facts.py, registry.py, cli.py
  loaders/         # JSON, YAML, TOML, decision-table loaders
  data_fabric/     # RecordType, FieldSpec, sources/memory.py, sources/sqlite.py, documents.py
  process/         # model, activities, instance, engine, hitl
  ai/              # providers, skills, agents, doc_intel
  audit/           # trail (in-memory + SQLite)
  insight/         # metrics, dashboard
demos/invoice_intake/  # end-to-end demo
tests/             # 53 tests covering rules + all four platform layers
```

## Mapping to the "AI in a Process" pattern

| Appian concept       | This project                                                         |
| -------------------- | -------------------------------------------------------------------- |
| Data Fabric          | `rules_engine.data_fabric` (memory + SQLite sources)                 |
| Process model        | `rules_engine.process.ProcessModel` + `Activity` types               |
| Case Management      | (Open — `HumanTask` + HITL queue are the building blocks)            |
| AI Skills            | `rules_engine.ai.Skill` (Classify / Extract / Summarize)             |
| Agent Studio         | `rules_engine.ai.Agent` with bounded tool-use loop                   |
| DocCenter            | `rules_engine.ai.DocIntel` with confidence threshold + HITL fallback |
| Process HQ           | `rules_engine.insight.render_dashboard`                              |
| Private / BYO models | `ModelProvider` protocol — Anthropic, OpenAI, Ollama, or mock        |

## Running the tests

```bash
pytest
```

53 tests, no external services required (AI tests use `MockProvider`).

## License

MIT
