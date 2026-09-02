from __future__ import annotations

from datetime import datetime, timezone
from enum import StrEnum
from typing import Any
from uuid import uuid4

from pydantic import BaseModel, Field


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_id() -> str:
    return str(uuid4())


class WorkflowStatus(StrEnum):
    queued = "queued"
    running = "running"
    completed = "completed"
    failed = "failed"
    blocked = "blocked"
    waiting_for_approval = "waiting_for_approval"
    skipped = "skipped"
    rejected = "rejected"


class EventType(StrEnum):
    workflow_started = "workflow_started"
    workflow_completed = "workflow_completed"
    task_started = "task_started"
    task_progress = "task_progress"
    task_completed = "task_completed"
    task_failed = "task_failed"
    approval_requested = "approval_requested"
    approval_recorded = "approval_recorded"
    pr_created = "pr_created"


class WorkflowStageDefinition(BaseModel):
    id: str
    name: str
    description: str
    agent: str


class WorkflowDefinition(BaseModel):
    id: str
    name: str
    description: str
    stages: list[WorkflowStageDefinition]


class WorkflowTask(BaseModel):
    id: str
    workflow_run_id: str
    stage_id: str
    name: str
    description: str
    agent: str
    status: WorkflowStatus = WorkflowStatus.queued
    started_at: str | None = None
    ended_at: str | None = None
    command: str | None = None
    error: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class WorkflowEvent(BaseModel):
    id: str = Field(default_factory=new_id)
    workflow_run_id: str
    task_id: str | None = None
    event_type: EventType | str
    status: WorkflowStatus | str
    message: str
    created_at: str = Field(default_factory=utc_now)
    metadata: dict[str, Any] = Field(default_factory=dict)


class WorkflowRun(BaseModel):
    id: str = Field(default_factory=new_id)
    workflow_id: str
    name: str
    status: WorkflowStatus = WorkflowStatus.queued
    current_stage_id: str | None = None
    created_at: str = Field(default_factory=utc_now)
    started_at: str | None = None
    ended_at: str | None = None
    updated_at: str = Field(default_factory=utc_now)
    summary: dict[str, Any] = Field(default_factory=dict)
    tasks: list[WorkflowTask] = Field(default_factory=list)
    events: list[WorkflowEvent] = Field(default_factory=list)


class DependencyFinding(BaseModel):
    package: str
    current_version: str
    safe_version: str
    severity: str
    cves: list[str]
    summary: str


class DependencyChange(BaseModel):
    package: str
    from_version: str
    to_version: str
    file: str


class ApprovalDecision(BaseModel):
    approved: bool
    actor: str = "demo-user"
    comment: str | None = None


class StartWorkflowRequest(BaseModel):
    simulate_test_failure: bool = False
