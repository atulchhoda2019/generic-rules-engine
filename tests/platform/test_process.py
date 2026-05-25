import pytest

from rules_engine.audit import MemoryAuditTrail
from rules_engine.process import (
    HITLQueue,
    HumanTask,
    ProcessEngine,
    ProcessModel,
    ProcessStatus,
    ScriptActivity,
)


def make_simple_model():
    model = ProcessModel(name="simple", start_activity="a")
    model.add(ScriptActivity(id="a", name="A", handler=lambda ctx: {"step_a": True}))
    model.add(ScriptActivity(id="b", name="B", handler=lambda ctx: {"step_b": True}))
    model.goto("a", "b")
    return model


def test_engine_runs_linear_process():
    engine = ProcessEngine()
    instance = engine.start(make_simple_model(), {}).result()
    assert instance.status is ProcessStatus.COMPLETED
    assert instance.context == {"step_a": True, "step_b": True}
    assert [r.activity_id for r in instance.history] == ["a", "b"]


def test_branching_picks_open_transition():
    model = ProcessModel(name="branch", start_activity="start")
    model.add(ScriptActivity(id="start", name="s", handler=lambda c: {}))
    model.add(ScriptActivity(id="left",  name="l", handler=lambda c: {"path": "L"}))
    model.add(ScriptActivity(id="right", name="r", handler=lambda c: {"path": "R"}))
    model.goto("start", "left",  condition=lambda c: c["which"] == "L")
    model.goto("start", "right", condition=lambda c: c["which"] == "R")

    engine = ProcessEngine()
    instance = engine.start(model, {"which": "R"}).result()
    assert instance.context["path"] == "R"


def test_human_task_suspends_and_resumes():
    hitl = HITLQueue(":memory:")
    model = ProcessModel(name="hitl", start_activity="ask")
    model.add(HumanTask(id="ask", name="Ask", queue=hitl,
                        assignee_role="reviewer", payload_keys=("subject",)))
    model.add(ScriptActivity(id="after", name="After",
                             handler=lambda c: {"after_decision": c.get("decision")}))
    model.goto("ask", "after")

    engine = ProcessEngine(hitl=hitl)
    instance = engine.start(model, {"subject": "hello"}).result()
    assert instance.status is ProcessStatus.SUSPENDED
    assert instance.waiting_on_task_id is not None

    task = hitl.get(instance.waiting_on_task_id)
    assert task.payload == {"subject": "hello"}
    assert task.assignee_role == "reviewer"

    hitl.complete(task.id, output={"decision": "approve"})
    instance = engine.resume(instance.id, output={"decision": "approve"}).result()
    assert instance.status is ProcessStatus.COMPLETED
    assert instance.context["after_decision"] == "approve"


def test_failed_activity_marks_instance_failed():
    def boom(ctx):
        raise RuntimeError("kaboom")

    model = ProcessModel(name="bad", start_activity="x")
    model.add(ScriptActivity(id="x", name="X", handler=boom))

    engine = ProcessEngine()
    fut = engine.start(model, {})
    with pytest.raises(RuntimeError, match="kaboom"):
        fut.result()
    instance = engine.get_instance(list(engine._instances.keys())[0])
    assert instance.status is ProcessStatus.FAILED
    assert "kaboom" in (instance.error or "")


def test_audit_trail_captures_lifecycle():
    audit = MemoryAuditTrail()
    engine = ProcessEngine(audit=audit)
    instance = engine.start(make_simple_model(), {}).result()
    event_types = [e.event_type for e in audit.events(process_id=instance.id)]
    assert event_types[0] == "process.started"
    assert event_types[-1] == "process.completed"
    assert "activity.started" in event_types
    assert "activity.completed" in event_types
