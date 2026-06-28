from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class AgentRole(str, Enum):
    RETRIEVER = "retriever"
    ANALYZER = "analyzer"
    WRITER = "writer"
    VALIDATOR = "validator"


class StepStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETE = "complete"
    FAILED = "failed"
    SKIPPED = "skipped"


class EventType(str, Enum):
    PLAN_CREATED = "plan_created"
    BATCH_STARTED = "batch_started"
    STEP_STARTED = "step_started"
    STEP_TOKEN = "step_token"
    STEP_COMPLETED = "step_completed"
    STEP_FAILED = "step_failed"
    STEP_RETRYING = "step_retrying"
    STEP_FALLBACK = "step_fallback"
    PIPELINE_COMPLETED = "pipeline_completed"
    PIPELINE_ABORTED = "pipeline_aborted"


@dataclass(frozen=True)
class TaskStep:
    id: str
    role: AgentRole
    title: str
    objective: str
    dependencies: tuple[str, ...] = ()
    recoverable: bool = True


@dataclass
class AgentResult:
    step_id: str
    role: AgentRole
    content: str
    from_fallback: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class PipelineEvent:
    type: EventType
    message: str
    step_id: str | None = None
    role: AgentRole | None = None
    data: dict[str, Any] = field(default_factory=dict)


@dataclass
class ExecutionState:
    request: str
    steps: list[TaskStep]
    results: dict[str, AgentResult] = field(default_factory=dict)
    statuses: dict[str, StepStatus] = field(default_factory=dict)
    errors: dict[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for step in self.steps:
            self.statuses.setdefault(step.id, StepStatus.PENDING)

    def completed_dependency_ids(self) -> set[str]:
        return {
            step_id
            for step_id, status in self.statuses.items()
            if status == StepStatus.COMPLETE
        }
