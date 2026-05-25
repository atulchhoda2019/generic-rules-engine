"""Audit: append-only event log used by every layer.

Every process step, rule firing, AI call, and human decision lands here
so downstream insight tools can reconstruct what happened and why.
"""

from rules_engine.audit.trail import AuditEvent, AuditTrail, MemoryAuditTrail, SQLiteAuditTrail

__all__ = ["AuditEvent", "AuditTrail", "MemoryAuditTrail", "SQLiteAuditTrail"]
