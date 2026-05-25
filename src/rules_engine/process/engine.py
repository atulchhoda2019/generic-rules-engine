"""ProcessEngine: executes a ProcessModel.

Sync today, returning a `ProcessFuture` so callers can stay agnostic
about async. The future resolves when the process completes (or
suspends — `done()` is True but `instance.status` indicates state).
"""

from __future__ import annotations

import time
from concurrent.futures import Future
from typing import Any

from rules_engine.audit.trail import AuditEvent, AuditTrail, MemoryAuditTrail
from rules_engine.process.activities import Activity, ActivityResult, HumanTask
from rules_engine.process.hitl import HITLQueue
from rules_engine.process.instance import ActivityRecord, ProcessInstance, ProcessStatus
from rules_engine.process.model import ProcessModel


ProcessFuture = Future  # Re-export so callers don't need concurrent.futures.


class ProcessEngine:
    def __init__(
        self,
        *,
        audit: AuditTrail | None = None,
        hitl: HITLQueue | None = None,
    ) -> None:
        self.audit: AuditTrail = audit or MemoryAuditTrail()
        self.hitl = hitl or HITLQueue(":memory:")
        self._instances: dict[str, tuple[ProcessModel, ProcessInstance]] = {}

    # --- public API ---------------------------------------------------
    def start(self, model: ProcessModel, initial_context: dict[str, Any]) -> ProcessFuture:
        instance = ProcessInstance(
            process_name=model.name,
            context=dict(initial_context),
            current_activity=model.start_activity,
        )
        self._instances[instance.id] = (model, instance)
        self._emit("process.started", "process_engine",
                   process_id=instance.id,
                   payload={"model": model.name, "context_keys": sorted(initial_context.keys())})
        future: Future = Future()
        future.set_running_or_notify_cancel()
        self._run_loop(model, instance, future)
        return future

    def resume(self, process_id: str, output: dict[str, Any]) -> ProcessFuture:
        """Resume a suspended process with the output from its human task."""
        model, instance = self._instances[process_id]
        if instance.status is not ProcessStatus.SUSPENDED:
            raise RuntimeError(f"Process {process_id} is not suspended (status={instance.status})")
        instance.context.update(output)
        instance.status = ProcessStatus.RUNNING
        self._emit(
            "process.resumed", "process_engine",
            process_id=process_id,
            payload={"output_keys": sorted(output.keys())},
        )
        # Move to the next activity after the suspended one.
        suspended_id = instance.current_activity
        assert suspended_id is not None
        instance.current_activity = model.next_activity_id(suspended_id, instance.context)
        future: Future = Future()
        future.set_running_or_notify_cancel()
        self._run_loop(model, instance, future)
        return future

    def get_instance(self, process_id: str) -> ProcessInstance:
        return self._instances[process_id][1]

    # --- internals ----------------------------------------------------
    def _run_loop(self, model: ProcessModel, instance: ProcessInstance, future: Future) -> None:
        try:
            while instance.current_activity is not None:
                activity = model.activities[instance.current_activity]
                self._execute_activity(activity, instance)
                if instance.status is ProcessStatus.SUSPENDED:
                    # Don't advance; engine will be resumed externally.
                    future.set_result(instance)
                    return
                instance.current_activity = model.next_activity_id(
                    activity.id, instance.context  # type: ignore[attr-defined]
                )
            instance.status = ProcessStatus.COMPLETED
            instance.completed_at = time.time()
            self._emit(
                "process.completed", "process_engine",
                process_id=instance.id,
                payload={"cycle_time_seconds": instance.cycle_time_seconds},
            )
            future.set_result(instance)
        except Exception as e:  # noqa: BLE001 - propagate everything
            instance.status = ProcessStatus.FAILED
            instance.error = f"{type(e).__name__}: {e}"
            instance.completed_at = time.time()
            self._emit(
                "process.failed", "process_engine",
                process_id=instance.id,
                payload={"error": instance.error},
            )
            future.set_exception(e)

    def _execute_activity(self, activity: Activity, instance: ProcessInstance) -> None:
        record = ActivityRecord(activity_id=activity.id, started_at=time.time())
        self._emit(
            "activity.started",
            f"activity:{activity.id}",
            process_id=instance.id,
            activity_id=activity.id,
            payload={"name": activity.name},
        )
        try:
            result: ActivityResult = activity.run(instance.context)
        except Exception as e:
            record.error = f"{type(e).__name__}: {e}"
            record.completed_at = time.time()
            instance.history.append(record)
            self._emit(
                "activity.failed",
                f"activity:{activity.id}",
                process_id=instance.id,
                activity_id=activity.id,
                payload={"error": record.error},
            )
            raise

        record.output = dict(result.output)
        record.completed_at = time.time()
        instance.history.append(record)
        instance.context.update(result.output)

        if result.suspended:
            instance.status = ProcessStatus.SUSPENDED
            instance.waiting_on_task_id = result.output.get("_human_task_id")
            self._emit(
                "activity.suspended",
                f"activity:{activity.id}",
                process_id=instance.id,
                activity_id=activity.id,
                payload={"human_task_id": instance.waiting_on_task_id,
                         "duration_ms": int((record.completed_at - record.started_at) * 1000)},
            )
        else:
            self._emit(
                "activity.completed",
                f"activity:{activity.id}",
                process_id=instance.id,
                activity_id=activity.id,
                payload={
                    "output_keys": sorted(result.output.keys()),
                    "duration_ms": int((record.completed_at - record.started_at) * 1000),
                },
            )

    def _emit(self, event_type: str, actor: str, **kwargs: Any) -> None:
        self.audit.emit(AuditEvent(event_type=event_type, actor=actor, **kwargs))
