"""Insight: derive metrics and a dashboard from the audit trail.

The smallest possible version of Process HQ: read every event the audit
trail emitted, compute per-process metrics, and render a self-contained
HTML page.
"""

from rules_engine.insight.dashboard import render_dashboard
from rules_engine.insight.metrics import ProcessMetrics, compute_metrics

__all__ = ["ProcessMetrics", "compute_metrics", "render_dashboard"]
