"""End-to-end invoice-intake demo.

Wires Data Fabric + AI + Process + Insight together. By default uses a
MockProvider so it runs with zero dependencies and no network. Set
PROVIDER=anthropic and ANTHROPIC_API_KEY=... to use the real model.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from rules_engine import Engine as RulesEngine
from rules_engine import Rule, dsl
from rules_engine.ai import (
    Agent,
    AnthropicProvider,
    ClassifySkill,
    DocIntel,
    ExtractionField,
    MockProvider,
    Tool,
)
from rules_engine.ai.providers import ProviderResponse
from rules_engine.audit import MemoryAuditTrail
from rules_engine.data_fabric import (
    DocumentStore,
    FieldSpec,
    MemorySource,
    RecordType,
)
from rules_engine.insight import render_dashboard
from rules_engine.process import (
    AISkillActivity,
    AgentActivity,
    HumanTask,
    ProcessEngine,
    ProcessModel,
    ProcessStatus,
    ScriptActivity,
)
from rules_engine.process.hitl import HITLQueue


HERE = Path(__file__).parent
APPROVAL_THRESHOLD = 1000.0


# ---------------------------------------------------------------------------
# Provider selection
# ---------------------------------------------------------------------------


def build_provider():
    name = os.environ.get("PROVIDER", "mock").lower()
    if name == "anthropic":
        return AnthropicProvider(model=os.environ.get("MODEL", "claude-haiku-4-5-20251001"))

    # Mock script: doc extract -> vendor classify -> agent routing answer.
    extract_response = ProviderResponse(text=json.dumps({
        "vendor_name":  {"value": "Acme Cleaning Services", "confidence": 0.97},
        "invoice_id":   {"value": "ACS-2026-0042", "confidence": 0.99},
        "total_amount": {"value": 1043.25, "confidence": 0.95},
        "due_date":     {"value": "2026-06-19", "confidence": 0.92},
    }))
    classify_response = ProviderResponse(text="facilities")
    agent_step_1 = ProviderResponse(
        text="I'll look up the vendor to see if they're approved.",
        tool_calls=[
            __import__("rules_engine.ai.providers", fromlist=["ToolCall"]).ToolCall(
                id="t1", name="lookup_vendor",
                arguments={"vendor_name": "Acme Cleaning Services"},
            ),
        ],
    )
    agent_final = ProviderResponse(text=(
        "ROUTE: approve_with_review. Vendor is approved (id v-001). Amount $1043.25 "
        "exceeds the $1000 auto-approval threshold, so this needs a manager review."
    ))
    return MockProvider([extract_response, classify_response, agent_step_1, agent_final])


# ---------------------------------------------------------------------------
# Data Fabric: define record types and seed vendors.
# ---------------------------------------------------------------------------


def build_data_fabric():
    vendors = RecordType(
        name="Vendor",
        fields=[
            FieldSpec("name", str, required=True),
            FieldSpec("category", str),
            FieldSpec("approved", bool, default=False),
        ],
        source=MemorySource(),
    )
    invoices = RecordType(
        name="Invoice",
        fields=[
            FieldSpec("vendor_name", str, required=True),
            FieldSpec("total_amount", float),
            FieldSpec("due_date", str),
            FieldSpec("status", str),
            FieldSpec("document_id", str),
        ],
        source=MemorySource(),
    )

    # Seed approved vendors.
    vendors.upsert("v-001", name="Acme Cleaning Services", category="facilities", approved=True)
    vendors.upsert("v-002", name="WidgetCorp Inc", category="supplies", approved=True)
    return vendors, invoices


# ---------------------------------------------------------------------------
# Demo orchestration.
# ---------------------------------------------------------------------------


def run() -> int:
    provider = build_provider()
    vendors, invoices = build_data_fabric()
    documents = DocumentStore()
    audit = MemoryAuditTrail()
    hitl = HITLQueue(":memory:")

    # Load the source document.
    doc = documents.from_file(HERE / "sample_invoice.txt", doc_id="invoice-001",
                              mime_type="text/plain")
    doc.extracted_text = doc.raw_bytes.decode("utf-8")
    print(f"[1/6] Ingested document {doc.id} ({doc.size_bytes} bytes)")

    # AI layer: doc intel.
    doc_intel = DocIntel(
        provider=provider,
        fields=[
            ExtractionField("vendor_name", "Legal name of the vendor", required=True),
            ExtractionField("invoice_id", "Vendor's invoice number"),
            ExtractionField("total_amount", "Total amount due, as a number"),
            ExtractionField("due_date", "Date the invoice is due, ISO 8601 if possible"),
        ],
        threshold=0.90,
    )
    extraction = doc_intel.extract(doc)
    print(f"[2/6] Extracted fields: {extraction.as_facts()} "
          f"(needs_review={extraction.needs_review})")

    # Rules engine: validation.
    rules_engine = RulesEngine()
    rules_engine.add(Rule(
        name="reject_zero_amount",
        when=dsl("total_amount <= 0"),
        then=lambda f: f.update(validation="rejected", reason="non-positive total"),
        priority=100,
    ))
    rules_engine.add(Rule(
        name="ok_default",
        when=dsl("total_amount > 0"),
        then=lambda f: f.update(validation="ok"),
    ))

    # AI: vendor classifier (slot into a process activity below).
    classify = ClassifySkill(
        name="vendor_category",
        provider=provider,
        labels=["facilities", "supplies", "software", "consulting", "other"],
    )

    # Agent: routing decision with a tool that hits the Data Fabric.
    def lookup_vendor(vendor_name: str) -> dict:
        from rules_engine.data_fabric.query import Query
        v = vendors.find_one(Query().eq("name", vendor_name))
        return {"found": v is not None, "id": v.id if v else None,
                "approved": v.get("approved") if v else False}

    agent = Agent(
        name="invoice_router",
        provider=provider,
        tools=[Tool(
            name="lookup_vendor",
            description="Look up a vendor by exact name in the corporate vendor list.",
            parameters={
                "type": "object",
                "properties": {"vendor_name": {"type": "string"}},
                "required": ["vendor_name"],
            },
            handler=lookup_vendor,
        )],
        system="You decide how to route an invoice. End with a line like 'ROUTE: <decision>'.",
        max_steps=4,
    )

    # Process model.
    model = ProcessModel(name="invoice_intake", start_activity="apply_extraction")

    model.add(ScriptActivity(
        id="apply_extraction",
        name="Promote extracted fields into context",
        handler=lambda ctx: {
            **{k: v.value for k, v in extraction.values.items()},
            "document_id": doc.id,
        },
    ))

    # Run the rules engine via a ScriptActivity to keep things explicit.
    def run_rules(ctx):
        from rules_engine.facts import Facts
        facts = Facts(ctx)
        rules_engine.run(facts)
        return facts.as_dict()

    model.add(ScriptActivity(
        id="validate", name="Validate invoice fields", handler=run_rules,
    ))

    model.add(AISkillActivity(
        id="classify_vendor",
        name="Classify vendor category",
        skill=classify,
        input_key="vendor_name",
        output_key="vendor_category",
    ))

    model.add(AgentActivity(
        id="route", name="Decide routing",
        agent=agent,
        prompt_template=(
            "Invoice from {vendor_name} for ${total_amount:.2f}, category {vendor_category}. "
            "Auto-approval threshold is ${threshold}. "
            "Use the lookup_vendor tool, then decide routing."
        ),
    ))

    model.add(ScriptActivity(
        id="route_gateway",
        name="Branch on amount + agent decision",
        handler=lambda ctx: {"needs_review": ctx["total_amount"] > APPROVAL_THRESHOLD},
    ))

    model.add(HumanTask(
        id="manager_review",
        name="Manager reviews invoice",
        queue=hitl,
        assignee_role="ap_manager",
        payload_keys=("vendor_name", "total_amount", "agent_answer"),
    ))

    model.add(ScriptActivity(
        id="post_invoice",
        name="Post invoice to Data Fabric",
        handler=lambda ctx: {
            "_persisted_id": invoices.upsert(
                record_id=ctx.get("invoice_id") or "auto-" + ctx["document_id"],
                vendor_name=ctx["vendor_name"],
                total_amount=float(ctx["total_amount"]),
                due_date=ctx.get("due_date"),
                status="approved",
                document_id=ctx["document_id"],
            ).id
        },
    ))

    # Transitions.
    (model
        .goto("apply_extraction", "validate")
        .goto("validate", "classify_vendor")
        .goto("classify_vendor", "route")
        .goto("route", "route_gateway")
        .goto("route_gateway", "manager_review",
              condition=lambda c: c["needs_review"], label="needs review")
        .goto("route_gateway", "post_invoice",
              condition=lambda c: not c["needs_review"], label="auto approve")
        .goto("manager_review", "post_invoice"))

    # Run.
    engine = ProcessEngine(audit=audit, hitl=hitl)
    initial = {"threshold": int(APPROVAL_THRESHOLD)}
    print("[3/6] Starting process...")
    future = engine.start(model, initial)
    instance = future.result()

    # If suspended on a human task, simulate the manager approving.
    if instance.status is ProcessStatus.SUSPENDED:
        task = hitl.get(instance.waiting_on_task_id)
        print(f"[4/6] Suspended on HITL task {task.id} for role={task.assignee_role}; "
              f"simulating manager approval...")
        hitl.claim(task.id, user="manager@acme.test")
        hitl.complete(task.id, output={"hitl_decision": "approved",
                                       "hitl_reviewer": "manager@acme.test"})
        future = engine.resume(instance.id, output={"hitl_decision": "approved"})
        instance = future.result()
    else:
        print("[4/6] No HITL needed (auto-approved).")

    print(f"[5/6] Process status = {instance.status.value}; "
          f"cycle = {instance.cycle_time_seconds:.3f}s; "
          f"invoice persisted as id={instance.context.get('_persisted_id')}")

    # Insight: dashboard.
    html = render_dashboard(audit, title="Invoice Intake — Process HQ")
    out = HERE / "process_hq.html"
    out.write_text(html)
    print(f"[6/6] Wrote dashboard to {out.relative_to(HERE.parent.parent)}")
    return 0


if __name__ == "__main__":
    sys.exit(run())
