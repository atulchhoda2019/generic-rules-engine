# Invoice intake demo

End-to-end demo wiring all four platform layers together.

```
Document (PDF/text) ─▶ DocIntel extracts fields (AI layer)
                       │
                       ▼
                  Data Fabric records  ◀── audit trail (every step)
                       │
                       ▼
                  Rules engine validates + classifies risk
                       │
                       ▼
                  Agent decides routing
                       │
                       ▼
       low-value? ──── Yes ─▶ auto-approve + post to GL
                       │
                       No
                       ▼
                  Human task (HITL): manager reviews + approves
                       │
                       ▼
                  Insight: Process HQ dashboard generated
```

## Run

```bash
# Mock AI provider (no API key needed):
python -m demos.invoice_intake.run

# Real AI provider:
ANTHROPIC_API_KEY=... PROVIDER=anthropic python -m demos.invoice_intake.run
```

The script prints what happened at each step and writes
`process_hq.html` to the demo folder — open it in a browser to see the
audit timeline.

## What this exercises

- **Data Fabric**: `Invoice` and `Vendor` record types over an in-memory
  source; a `Document` flows through unchanged.
- **AI**: `DocIntel` extracts fields with confidence scoring; a
  classify skill labels the vendor category; an `Agent` decides routing.
- **Process**: a `ProcessModel` chains all of it, with a gateway that
  branches on the invoice amount; a `HumanTask` triggers HITL only when
  needed.
- **Audit + Insight**: every step lands in the audit trail and the
  dashboard renders the timeline.
