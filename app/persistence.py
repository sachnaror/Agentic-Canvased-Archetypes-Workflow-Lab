from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from app.models import WorkflowEvent, WorkflowRun, WorkflowStatus, WorkflowTask, utc_now


class WorkflowStore:
    def __init__(self, db_path: Path):
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.initialize()

    def connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def initialize(self) -> None:
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS workflow_runs (
                    id TEXT PRIMARY KEY,
                    workflow_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    status TEXT NOT NULL,
                    current_stage_id TEXT,
                    created_at TEXT NOT NULL,
                    started_at TEXT,
                    ended_at TEXT,
                    updated_at TEXT NOT NULL,
                    summary_json TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS workflow_tasks (
                    id TEXT PRIMARY KEY,
                    workflow_run_id TEXT NOT NULL,
                    stage_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    description TEXT NOT NULL,
                    agent TEXT NOT NULL,
                    status TEXT NOT NULL,
                    started_at TEXT,
                    ended_at TEXT,
                    command TEXT,
                    error TEXT,
                    metadata_json TEXT NOT NULL,
                    FOREIGN KEY(workflow_run_id) REFERENCES workflow_runs(id)
                );
                CREATE TABLE IF NOT EXISTS workflow_events (
                    id TEXT PRIMARY KEY,
                    workflow_run_id TEXT NOT NULL,
                    task_id TEXT,
                    event_type TEXT NOT NULL,
                    status TEXT NOT NULL,
                    message TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    metadata_json TEXT NOT NULL,
                    FOREIGN KEY(workflow_run_id) REFERENCES workflow_runs(id)
                );
                CREATE TABLE IF NOT EXISTS approvals (
                    workflow_run_id TEXT PRIMARY KEY,
                    approved INTEGER NOT NULL,
                    actor TEXT NOT NULL,
                    comment TEXT,
                    decided_at TEXT NOT NULL,
                    FOREIGN KEY(workflow_run_id) REFERENCES workflow_runs(id)
                );
                """
            )

    def create_run(self, run: WorkflowRun) -> WorkflowRun:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO workflow_runs
                (id, workflow_id, name, status, current_stage_id, created_at, started_at, ended_at, updated_at, summary_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run.id,
                    run.workflow_id,
                    run.name,
                    run.status,
                    run.current_stage_id,
                    run.created_at,
                    run.started_at,
                    run.ended_at,
                    run.updated_at,
                    json.dumps(run.summary),
                ),
            )
            for task in run.tasks:
                self.upsert_task(task, conn=conn)
        return run

    def list_runs(self) -> list[WorkflowRun]:
        with self.connect() as conn:
            rows = conn.execute("SELECT * FROM workflow_runs ORDER BY created_at DESC").fetchall()
        return [self.get_run(row["id"]) for row in rows]

    def get_run(self, run_id: str) -> WorkflowRun:
        with self.connect() as conn:
            run_row = conn.execute("SELECT * FROM workflow_runs WHERE id = ?", (run_id,)).fetchone()
            if not run_row:
                raise KeyError(run_id)
            task_rows = conn.execute(
                "SELECT * FROM workflow_tasks WHERE workflow_run_id = ? ORDER BY rowid", (run_id,)
            ).fetchall()
            event_rows = conn.execute(
                "SELECT * FROM workflow_events WHERE workflow_run_id = ? ORDER BY created_at, rowid", (run_id,)
            ).fetchall()
        run = WorkflowRun(
            id=run_row["id"],
            workflow_id=run_row["workflow_id"],
            name=run_row["name"],
            status=WorkflowStatus(run_row["status"]),
            current_stage_id=run_row["current_stage_id"],
            created_at=run_row["created_at"],
            started_at=run_row["started_at"],
            ended_at=run_row["ended_at"],
            updated_at=run_row["updated_at"],
            summary=json.loads(run_row["summary_json"]),
            tasks=[self._task_from_row(row) for row in task_rows],
            events=[self._event_from_row(row) for row in event_rows],
        )
        return run

    def update_run(
        self,
        run_id: str,
        *,
        status: WorkflowStatus | None = None,
        current_stage_id: str | None = None,
        started_at: str | None = None,
        ended_at: str | None = None,
        summary_patch: dict[str, Any] | None = None,
    ) -> WorkflowRun:
        run = self.get_run(run_id)
        summary = {**run.summary, **(summary_patch or {})}
        with self.connect() as conn:
            conn.execute(
                """
                UPDATE workflow_runs
                SET status = ?, current_stage_id = ?, started_at = COALESCE(?, started_at),
                    ended_at = COALESCE(?, ended_at), updated_at = ?, summary_json = ?
                WHERE id = ?
                """,
                (
                    status or run.status,
                    current_stage_id if current_stage_id is not None else run.current_stage_id,
                    started_at,
                    ended_at,
                    utc_now(),
                    json.dumps(summary),
                    run_id,
                ),
            )
        return self.get_run(run_id)

    def upsert_task(self, task: WorkflowTask, conn: sqlite3.Connection | None = None) -> None:
        owns_connection = conn is None
        conn = conn or self.connect()
        try:
            conn.execute(
                """
                INSERT INTO workflow_tasks
                (id, workflow_run_id, stage_id, name, description, agent, status, started_at, ended_at, command, error, metadata_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    status=excluded.status,
                    started_at=excluded.started_at,
                    ended_at=excluded.ended_at,
                    command=excluded.command,
                    error=excluded.error,
                    metadata_json=excluded.metadata_json
                """,
                (
                    task.id,
                    task.workflow_run_id,
                    task.stage_id,
                    task.name,
                    task.description,
                    task.agent,
                    task.status,
                    task.started_at,
                    task.ended_at,
                    task.command,
                    task.error,
                    json.dumps(task.metadata),
                ),
            )
            if owns_connection:
                conn.commit()
        finally:
            if owns_connection:
                conn.close()

    def record_event(self, event: WorkflowEvent) -> WorkflowEvent:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO workflow_events
                (id, workflow_run_id, task_id, event_type, status, message, created_at, metadata_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event.id,
                    event.workflow_run_id,
                    event.task_id,
                    event.event_type,
                    event.status,
                    event.message,
                    event.created_at,
                    json.dumps(event.metadata),
                ),
            )
        return event

    def record_approval(self, run_id: str, approved: bool, actor: str, comment: str | None) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO approvals (workflow_run_id, approved, actor, comment, decided_at)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(workflow_run_id) DO UPDATE SET
                    approved=excluded.approved,
                    actor=excluded.actor,
                    comment=excluded.comment,
                    decided_at=excluded.decided_at
                """,
                (run_id, int(approved), actor, comment, utc_now()),
            )

    def _task_from_row(self, row: sqlite3.Row) -> WorkflowTask:
        return WorkflowTask(
            id=row["id"],
            workflow_run_id=row["workflow_run_id"],
            stage_id=row["stage_id"],
            name=row["name"],
            description=row["description"],
            agent=row["agent"],
            status=WorkflowStatus(row["status"]),
            started_at=row["started_at"],
            ended_at=row["ended_at"],
            command=row["command"],
            error=row["error"],
            metadata=json.loads(row["metadata_json"]),
        )

    def _event_from_row(self, row: sqlite3.Row) -> WorkflowEvent:
        return WorkflowEvent(
            id=row["id"],
            workflow_run_id=row["workflow_run_id"],
            task_id=row["task_id"],
            event_type=row["event_type"],
            status=row["status"],
            message=row["message"],
            created_at=row["created_at"],
            metadata=json.loads(row["metadata_json"]),
        )
