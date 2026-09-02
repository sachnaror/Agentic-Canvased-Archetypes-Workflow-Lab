from __future__ import annotations

import asyncio
from typing import Any

from app.agents.base import AgentContext
from app.agents.security import (
    ClassificationAgent,
    DependencyUpdateAgent,
    PullRequestAgent,
    RecommendationAgent,
    RescanAgent,
    ScanAgent,
    TestAgent,
)
from app.config import Settings
from app.integrations.git import GitAdapter
from app.models import (
    ApprovalDecision,
    EventType,
    StartWorkflowRequest,
    WorkflowEvent,
    WorkflowRun,
    WorkflowStatus,
    WorkflowTask,
    new_id,
    utc_now,
)
from app.persistence import WorkflowStore
from app.workflows.loader import load_workflow_definition


class WorkflowOrchestrator:
    def __init__(self, settings: Settings, store: WorkflowStore):
        self.settings = settings
        self.store = store
        self.definition = load_workflow_definition(settings.absolute_workflow_config())
        self.git = GitAdapter(settings.repo_root, settings.create_real_pr)

    def create_run(self, request: StartWorkflowRequest | None = None) -> WorkflowRun:
        request = request or StartWorkflowRequest()
        run = WorkflowRun(workflow_id=self.definition.id, name=self.definition.name)
        run.summary["simulate_test_failure"] = request.simulate_test_failure
        run.tasks = [
            WorkflowTask(
                id=new_id(),
                workflow_run_id=run.id,
                stage_id=stage.id,
                name=stage.name,
                description=stage.description,
                agent=stage.agent,
            )
            for stage in self.definition.stages
        ]
        self.store.create_run(run)
        self._event(run.id, None, EventType.workflow_started, WorkflowStatus.queued, "Workflow run queued.")
        return self.store.get_run(run.id)

    async def run_until_approval(self, run_id: str) -> None:
        await asyncio.to_thread(self._run_until_approval_sync, run_id)

    async def continue_after_approval(self, run_id: str, decision: ApprovalDecision) -> WorkflowRun:
        return await asyncio.to_thread(self._continue_after_approval_sync, run_id, decision)

    def _run_until_approval_sync(self, run_id: str) -> None:
        run = self.store.get_run(run_id)
        data: dict[str, Any] = {"simulate_test_failure": run.summary.get("simulate_test_failure", False)}
        context = self._context(run_id, data)
        self.store.update_run(run_id, status=WorkflowStatus.running, started_at=utc_now())
        agents = {
            "scan_repository": ScanAgent("Scan Agent"),
            "classify_issues": ClassificationAgent("Classification Agent"),
            "recommend_upgrades": RecommendationAgent("Upgrade Recommendation Agent"),
            "apply_dependency_changes": DependencyUpdateAgent("Dependency Update Agent"),
            "run_tests": TestAgent("Test Agent"),
            "security_rescan": RescanAgent("Rescan Agent"),
        }
        for task in self.store.get_run(run_id).tasks:
            if task.stage_id == "human_approval":
                task.status = WorkflowStatus.waiting_for_approval
                task.started_at = utc_now()
                self.store.upsert_task(task)
                self.store.update_run(
                    run_id,
                    status=WorkflowStatus.waiting_for_approval,
                    current_stage_id=task.stage_id,
                    summary_patch={"approval": {"state": "waiting"}},
                )
                self._event(
                    run_id,
                    task.id,
                    EventType.approval_requested,
                    WorkflowStatus.waiting_for_approval,
                    "Human approval is required before PR creation.",
                )
                return
            agent = agents.get(task.stage_id)
            if agent:
                ok = self._execute_task(task, context, agent)
                if not ok:
                    self._block_remaining(run_id, after_stage_id=task.stage_id)
                    return

    def _continue_after_approval_sync(self, run_id: str, decision: ApprovalDecision) -> WorkflowRun:
        run = self.store.get_run(run_id)
        approval_task = next(task for task in run.tasks if task.stage_id == "human_approval")
        self.store.record_approval(run_id, decision.approved, decision.actor, decision.comment)
        approval_task.ended_at = utc_now()
        approval_task.metadata = {"approved": decision.approved, "actor": decision.actor, "comment": decision.comment}
        if not decision.approved:
            approval_task.status = WorkflowStatus.blocked
            approval_task.error = "Human rejected remediation."
            self.store.upsert_task(approval_task)
            self.store.update_run(
                run_id,
                status=WorkflowStatus.rejected,
                ended_at=utc_now(),
                summary_patch={"approval": approval_task.metadata},
            )
            self._event(run_id, approval_task.id, EventType.approval_recorded, WorkflowStatus.rejected, "Human rejected remediation.")
            self._mark_stage(run_id, "create_pull_request", WorkflowStatus.skipped, error="Skipped after rejection.")
            return self.store.get_run(run_id)

        approval_task.status = WorkflowStatus.completed
        self.store.upsert_task(approval_task)
        self._event(run_id, approval_task.id, EventType.approval_recorded, WorkflowStatus.completed, "Human approved remediation.")
        data = dict(run.summary)
        context = self._context(run_id, data)
        pr_task = next(task for task in self.store.get_run(run_id).tasks if task.stage_id == "create_pull_request")
        ok = self._execute_task(pr_task, context, PullRequestAgent("PR Agent", self.git), final_task=True)
        if ok:
            self.store.update_run(run_id, status=WorkflowStatus.completed, ended_at=utc_now())
            self._event(run_id, pr_task.id, EventType.workflow_completed, WorkflowStatus.completed, "Workflow completed.")
        return self.store.get_run(run_id)

    def _execute_task(self, task: WorkflowTask, context: AgentContext, agent, final_task: bool = False) -> bool:
        task.status = WorkflowStatus.running
        task.started_at = utc_now()
        self.store.upsert_task(task)
        self.store.update_run(context.run_id, status=WorkflowStatus.running, current_stage_id=task.stage_id)
        self._event(context.run_id, task.id, EventType.task_started, WorkflowStatus.running, f"{task.name} started.")
        try:
            result = agent.run(task, context)
            task.status = WorkflowStatus.completed
            task.ended_at = utc_now()
            task.command = result.command or task.command
            task.metadata = {**task.metadata, **result.metadata}
            self.store.upsert_task(task)
            self.store.update_run(context.run_id, summary_patch=result.summary_patch)
            event_type = EventType.pr_created if final_task else EventType.task_completed
            self._event(context.run_id, task.id, event_type, WorkflowStatus.completed, f"{task.name} completed.", result.metadata)
            return True
        except Exception as exc:
            task.status = WorkflowStatus.failed
            task.ended_at = utc_now()
            task.error = str(exc)
            self.store.upsert_task(task)
            self.store.update_run(context.run_id, status=WorkflowStatus.blocked, ended_at=utc_now())
            self._event(context.run_id, task.id, EventType.task_failed, WorkflowStatus.failed, f"{task.name} failed: {exc}")
            return False

    def _block_remaining(self, run_id: str, after_stage_id: str) -> None:
        seen = False
        for task in self.store.get_run(run_id).tasks:
            if seen and task.status == WorkflowStatus.queued:
                task.status = WorkflowStatus.blocked
                task.error = f"Blocked because {after_stage_id} did not complete."
                self.store.upsert_task(task)
            if task.stage_id == after_stage_id:
                seen = True

    def _mark_stage(self, run_id: str, stage_id: str, status: WorkflowStatus, error: str | None = None) -> None:
        for task in self.store.get_run(run_id).tasks:
            if task.stage_id == stage_id:
                task.status = status
                task.error = error
                task.ended_at = utc_now()
                self.store.upsert_task(task)

    def _context(self, run_id: str, data: dict[str, Any]) -> AgentContext:
        return AgentContext(
            run_id=run_id,
            repo_root=self.settings.repo_root,
            requirements_file=self.settings.absolute_requirements_file(),
            vulnerability_catalog=self.settings.absolute_vulnerability_catalog(),
            store=self.store,
            emit=lambda task_id, event_type, status, message, metadata=None: self._event(
                run_id, task_id, event_type, status, message, metadata
            ),
            data=data,
        )

    def _event(
        self,
        run_id: str,
        task_id: str | None,
        event_type: EventType | str,
        status: WorkflowStatus | str,
        message: str,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        self.store.record_event(
            WorkflowEvent(
                workflow_run_id=run_id,
                task_id=task_id,
                event_type=event_type,
                status=status,
                message=message,
                metadata=metadata or {},
            )
        )
