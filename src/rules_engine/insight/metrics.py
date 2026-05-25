"""Compute simple per-process and per-activity metrics from the audit trail."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from statistics import mean, median

from rules_engine.audit.trail import AuditTrail


@dataclass
class ActivityMetrics:
    activity_id: str
    runs: int = 0
    failures: int = 0
    suspensions: int = 0
    durations_ms: list[int] = field(default_factory=list)

    @property
    def avg_ms(self) -> float:
        return mean(self.durations_ms) if self.durations_ms else 0.0

    @property
    def p50_ms(self) -> float:
        return median(self.durations_ms) if self.durations_ms else 0.0


@dataclass
class ProcessMetrics:
    by_model: dict[str, int] = field(default_factory=dict)            # name -> instance count
    completed_per_model: dict[str, int] = field(default_factory=dict)
    failed_per_model: dict[str, int] = field(default_factory=dict)
    cycle_times_per_model: dict[str, list[float]] = field(default_factory=dict)
    activities: dict[str, ActivityMetrics] = field(default_factory=dict)


def compute_metrics(trail: AuditTrail) -> ProcessMetrics:
    metrics = ProcessMetrics()
    events = trail.events()
    by_process: dict[str, list] = defaultdict(list)
    for e in events:
        if e.process_id:
            by_process[e.process_id].append(e)

    for pid, evs in by_process.items():
        model_name = next(
            (e.payload.get("model") for e in evs if e.event_type == "process.started"),
            "unknown",
        )
        metrics.by_model[model_name] = metrics.by_model.get(model_name, 0) + 1
        for e in evs:
            if e.event_type == "process.completed":
                metrics.completed_per_model[model_name] = metrics.completed_per_model.get(model_name, 0) + 1
                ct = e.payload.get("cycle_time_seconds")
                if ct is not None:
                    metrics.cycle_times_per_model.setdefault(model_name, []).append(float(ct))
            elif e.event_type == "process.failed":
                metrics.failed_per_model[model_name] = metrics.failed_per_model.get(model_name, 0) + 1

    for e in events:
        if e.event_type in ("activity.completed", "activity.failed", "activity.suspended"):
            aid = e.activity_id or "?"
            am = metrics.activities.setdefault(aid, ActivityMetrics(activity_id=aid))
            if e.event_type == "activity.completed":
                am.runs += 1
                if "duration_ms" in e.payload:
                    am.durations_ms.append(int(e.payload["duration_ms"]))
            elif e.event_type == "activity.failed":
                am.failures += 1
            elif e.event_type == "activity.suspended":
                am.suspensions += 1
                if "duration_ms" in e.payload:
                    am.durations_ms.append(int(e.payload["duration_ms"]))
    return metrics
