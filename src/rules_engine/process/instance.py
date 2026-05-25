"""ProcessInstance: per-run state machine."""

from __future__ import annotations

import time
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class ProcessStatus(str, Enum):
    RUNNING = "running"
    SUSPENDED = "suspended"     # waiting on a HumanTask
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class ActivityRecord:
    activity_id: str
    started_at: float
    completed_at: float | None = None
    output: dict[str, Any] = field(default_factory=dict)
    error: str | None = None


@dataclass
class ProcessInstance:
    process_name: str
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    status: ProcessStatus = ProcessStatus.RUNNING
    context: dict[str, Any] = field(default_factory=dict)
    current_activity: str | None = None
    history: list[ActivityRecord] = field(default_factory=list)
    waiting_on_task_id: str | None = None
    started_at: float = field(default_factory=time.time)
    completed_at: float | None = None
    error: str | None = None

    @property
    def cycle_time_seconds(self) -> float | None:
        if self.completed_at is None:
            return None
        return self.completed_at - self.started_at
