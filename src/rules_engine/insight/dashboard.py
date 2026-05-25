"""Render a self-contained HTML dashboard from ProcessMetrics + audit trail."""

from __future__ import annotations

import html
import json
from statistics import mean
from typing import Iterable

from rules_engine.audit.trail import AuditEvent, AuditTrail
from rules_engine.insight.metrics import ProcessMetrics, compute_metrics


def render_dashboard(trail: AuditTrail, *, title: str = "Process HQ") -> str:
    metrics = compute_metrics(trail)
    events = trail.events()

    rows_models = []
    for name, count in sorted(metrics.by_model.items()):
        completed = metrics.completed_per_model.get(name, 0)
        failed = metrics.failed_per_model.get(name, 0)
        cts = metrics.cycle_times_per_model.get(name, [])
        avg_ct = f"{mean(cts):.2f}s" if cts else "—"
        rows_models.append(
            f"<tr><td>{html.escape(name)}</td><td>{count}</td>"
            f"<td>{completed}</td><td>{failed}</td><td>{avg_ct}</td></tr>"
        )

    rows_activities = []
    for aid, am in sorted(metrics.activities.items()):
        rows_activities.append(
            f"<tr><td>{html.escape(aid)}</td><td>{am.runs}</td>"
            f"<td>{am.failures}</td><td>{am.suspensions}</td>"
            f"<td>{am.avg_ms:.0f} ms</td><td>{am.p50_ms:.0f} ms</td></tr>"
        )

    timeline = _render_timeline(events)
    return _TEMPLATE.format(
        title=html.escape(title),
        rows_models="\n".join(rows_models) or "<tr><td colspan='5'>No processes yet.</td></tr>",
        rows_activities="\n".join(rows_activities) or "<tr><td colspan='6'>No activities yet.</td></tr>",
        timeline=timeline,
        event_count=len(events),
    )


def _render_timeline(events: Iterable[AuditEvent]) -> str:
    items = []
    for e in events:
        payload = html.escape(json.dumps(e.payload, default=str))
        actor = html.escape(e.actor)
        items.append(
            "<li>"
            f"<span class='ts'>{_fmt_ts(e.timestamp)}</span> "
            f"<span class='etype'>{html.escape(e.event_type)}</span> "
            f"<span class='actor'>{actor}</span>"
            f"<details><summary>payload</summary><pre>{payload}</pre></details>"
            "</li>"
        )
    return "<ol class='timeline'>" + "\n".join(items) + "</ol>"


def _fmt_ts(ts: float) -> str:
    import datetime as dt
    return dt.datetime.fromtimestamp(ts).strftime("%H:%M:%S.%f")[:-3]


_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{title}</title>
<style>
  :root {{ color-scheme: light; --fg: #0f172a; --muted: #64748b; --bg: #f8fafc;
           --border: #e2e8f0; --accent: #2563eb; }}
  body {{ margin: 0; padding: 24px; font: 14px/1.4 -apple-system, system-ui, sans-serif;
          color: var(--fg); background: var(--bg); }}
  h1 {{ margin: 0 0 4px; font-size: 22px; }}
  .sub {{ color: var(--muted); margin-bottom: 24px; }}
  section {{ background: #fff; border: 1px solid var(--border); border-radius: 8px;
             padding: 16px; margin-bottom: 16px; }}
  section h2 {{ margin: 0 0 12px; font-size: 15px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
  th, td {{ text-align: left; padding: 6px 8px; border-bottom: 1px solid var(--border); }}
  th {{ background: #f1f5f9; font-weight: 600; }}
  .timeline {{ list-style: none; padding: 0; margin: 0; max-height: 50vh; overflow: auto;
               font-family: ui-monospace, SFMono-Regular, monospace; font-size: 12px; }}
  .timeline li {{ padding: 4px 0; border-bottom: 1px dotted var(--border); }}
  .ts {{ color: var(--muted); }}
  .etype {{ color: var(--accent); font-weight: 600; }}
  .actor {{ color: #475569; margin-left: 6px; }}
  pre {{ margin: 4px 0 0; padding: 6px; background: #f8fafc; border-radius: 4px; overflow: auto; }}
</style>
</head>
<body>
  <h1>{title}</h1>
  <div class="sub">{event_count} audit events captured.</div>

  <section>
    <h2>Processes</h2>
    <table>
      <thead><tr><th>Model</th><th>Started</th><th>Completed</th><th>Failed</th><th>Avg cycle</th></tr></thead>
      <tbody>{rows_models}</tbody>
    </table>
  </section>

  <section>
    <h2>Activities</h2>
    <table>
      <thead><tr><th>Activity ID</th><th>Runs</th><th>Failures</th><th>Suspensions</th><th>Avg</th><th>p50</th></tr></thead>
      <tbody>{rows_activities}</tbody>
    </table>
  </section>

  <section>
    <h2>Audit timeline</h2>
    {timeline}
  </section>
</body>
</html>
"""
