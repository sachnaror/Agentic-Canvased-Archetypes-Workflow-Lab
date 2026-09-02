from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from app.models import EventType, WorkflowEvent, WorkflowStatus, WorkflowTask
from app.persistence import WorkflowStore


EventEmitter = Callable[[str, EventType | str, WorkflowStatus | str, str, dict[str, Any] | None], None]


@dataclass
class AgentContext:
    run_id: str
    repo_root: Path
    requirements_file: Path
    vulnerability_catalog: Path
    store: WorkflowStore
    emit: EventEmitter
    data: dict[str, Any] = field(default_factory=dict)


@dataclass
class AgentResult:
    metadata: dict[str, Any] = field(default_factory=dict)
    summary_patch: dict[str, Any] = field(default_factory=dict)
    command: str | None = None


class BaseAgent:
    def __init__(self, name: str):
        self.name = name

    def run(self, task: WorkflowTask, context: AgentContext) -> AgentResult:
        raise NotImplementedError

    def log(
        self,
        task: WorkflowTask,
        context: AgentContext,
        message: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        context.emit(task.id, EventType.task_progress, WorkflowStatus.running, message, metadata)
