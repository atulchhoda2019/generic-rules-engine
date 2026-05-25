from rules_engine.audit import MemoryAuditTrail
from rules_engine.insight import compute_metrics, render_dashboard
from rules_engine.process import ProcessEngine, ProcessModel, ScriptActivity


def make_model(name="m"):
    model = ProcessModel(name=name, start_activity="a")
    model.add(ScriptActivity(id="a", name="A", handler=lambda c: {"x": 1}))
    model.add(ScriptActivity(id="b", name="B", handler=lambda c: {"y": 2}))
    model.goto("a", "b")
    return model


def test_metrics_count_processes_and_activities():
    audit = MemoryAuditTrail()
    engine = ProcessEngine(audit=audit)
    for _ in range(3):
        engine.start(make_model("flow1"), {}).result()
    engine.start(make_model("flow2"), {}).result()

    metrics = compute_metrics(audit)
    assert metrics.by_model == {"flow1": 3, "flow2": 1}
    assert metrics.completed_per_model == {"flow1": 3, "flow2": 1}
    assert "a" in metrics.activities and "b" in metrics.activities
    assert metrics.activities["a"].runs == 4


def test_dashboard_renders_html():
    audit = MemoryAuditTrail()
    engine = ProcessEngine(audit=audit)
    engine.start(make_model(), {}).result()
    html = render_dashboard(audit, title="Test HQ")
    assert "<title>Test HQ</title>" in html
    assert "process.completed" in html
    assert "activity.completed" in html
