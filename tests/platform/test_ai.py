import json

import pytest

from rules_engine.ai import (
    Agent,
    ClassifySkill,
    DocIntel,
    ExtractionField,
    ExtractSkill,
    MockProvider,
    SummarizeSkill,
    Tool,
)
from rules_engine.ai.providers import ChatMessage, ProviderResponse, ToolCall
from rules_engine.data_fabric import Document


def test_classify_skill_picks_label():
    provider = MockProvider(["finance"])
    skill = ClassifySkill("cat", provider, labels=["finance", "ops", "engineering"])
    assert skill.run(text="Q3 revenue forecast and AP aging report") == "finance"


def test_classify_skill_tolerates_fuzz():
    provider = MockProvider(["The answer is FINANCE."])
    skill = ClassifySkill("cat", provider, labels=["finance", "ops"])
    assert skill.run(text="anything") == "finance"


def test_classify_skill_raises_on_unknown():
    provider = MockProvider(["totally-not-a-label"])
    skill = ClassifySkill("cat", provider, labels=["finance", "ops"])
    with pytest.raises(ValueError):
        skill.run(text="x")


def test_extract_skill_returns_json():
    provider = MockProvider([json.dumps({"name": "Acme", "amount": 100.0})])
    skill = ExtractSkill("ex", provider, fields={"name": "...", "amount": "..."})
    assert skill.run(text="invoice text") == {"name": "Acme", "amount": 100.0}


def test_summarize_skill_strips_whitespace():
    provider = MockProvider(["  a short summary  \n"])
    skill = SummarizeSkill("s", provider)
    assert skill.run(text="long text") == "a short summary"


def test_agent_returns_after_text_response():
    provider = MockProvider([ProviderResponse(text="final answer")])
    agent = Agent("a", provider)
    result = agent.run("hi")
    assert result.answer == "final answer"
    assert result.stopped_reason == "answer"
    assert len(result.steps) == 1


def test_agent_executes_tool_then_returns():
    calls = []

    def add(a: int, b: int) -> int:
        calls.append((a, b))
        return a + b

    tool = Tool(
        name="add",
        description="add two ints",
        parameters={"type": "object", "properties": {
            "a": {"type": "integer"}, "b": {"type": "integer"}}},
        handler=add,
    )

    provider = MockProvider([
        ProviderResponse(
            text="I need to add",
            tool_calls=[ToolCall(id="t1", name="add", arguments={"a": 2, "b": 3})],
        ),
        ProviderResponse(text="The answer is 5."),
    ])
    agent = Agent("calc", provider, tools=[tool])
    result = agent.run("what is 2+3")
    assert result.answer == "The answer is 5."
    assert calls == [(2, 3)]
    assert len(result.steps) == 2


def test_agent_stops_at_max_steps():
    looping = ProviderResponse(
        text="thinking",
        tool_calls=[ToolCall(id="t", name="noop", arguments={})],
    )
    provider = MockProvider([looping, looping, looping])

    def noop():
        return None

    agent = Agent("loop", provider, tools=[
        Tool(name="noop", description="", parameters={"type": "object", "properties": {}}, handler=noop)
    ], max_steps=3)
    result = agent.run("go forever")
    assert result.stopped_reason == "max_steps"


def test_doc_intel_routes_low_confidence_to_hitl():
    payload = json.dumps({
        "vendor": {"value": "Acme", "confidence": 0.99},
        "amount": {"value": 1000.0, "confidence": 0.4},
        "due": {"value": None, "confidence": 0.0},
    })
    provider = MockProvider([payload])

    hitl_calls: list = []
    doc_intel = DocIntel(
        provider=provider,
        fields=[
            ExtractionField("vendor", "vendor name", required=True),
            ExtractionField("amount", "total amount"),
            ExtractionField("due", "due date", required=True),
        ],
        threshold=0.85,
        hitl_callback=lambda doc, result: hitl_calls.append((doc.id, result.needs_review)),
    )
    doc = Document(id="d1", filename="x.txt", mime_type="text/plain",
                   raw_bytes=b"some text", extracted_text="some text")
    result = doc_intel.extract(doc)
    assert not result.auto_approved
    assert set(result.needs_review) == {"amount", "due"}
    assert hitl_calls == [("d1", ["amount", "due"])]
