from __future__ import annotations

import shutil
from pathlib import Path

from app.config import Settings
from app.models import ApprovalDecision, StartWorkflowRequest, WorkflowStatus
from app.orchestrator import WorkflowOrchestrator
from app.persistence import WorkflowStore
from app.scanners.dependency import DependencyScanner


ROOT = Path(__file__).resolve().parents[1]

VULNERABLE_DEMO_REQUIREMENTS = """\
# Controlled vulnerable dependency pins for the Phase 1 demo workflow.
# This file is intentionally scanned and rewritten by the command center.
requests==2.20.0
urllib3==1.24.1
idna==2.7
certifi==2018.11.29
"""


def make_settings(tmp_path: Path) -> Settings:
    repo = tmp_path / "repo"
    repo.mkdir()
    shutil.copy(ROOT / "requirements.txt", repo / "requirements.txt")
    (repo / "demo-requirements.txt").write_text(VULNERABLE_DEMO_REQUIREMENTS)
    (repo / "config").mkdir()
    shutil.copy(ROOT / "config" / "workflow.python-dependency-remediation.json", repo / "config" / "workflow.python-dependency-remediation.json")
    shutil.copy(ROOT / "config" / "vulnerability_catalog.json", repo / "config" / "vulnerability_catalog.json")
    (repo / "tests").mkdir()
    (repo / "tests" / "test_smoke.py").write_text("def test_smoke():\n    assert 1 + 1 == 2\n")
    return Settings(
        repo_root=repo,
        database_path=repo / "command_center.sqlite3",
        workflow_config=repo / "config" / "workflow.python-dependency-remediation.json",
        vulnerability_catalog=repo / "config" / "vulnerability_catalog.json",
        requirements_file=repo / "demo-requirements.txt",
    )


def test_scan_finds_controlled_vulnerabilities(tmp_path):
    settings = make_settings(tmp_path)
    scanner = DependencyScanner(settings.absolute_requirements_file(), settings.absolute_vulnerability_catalog())

    findings = scanner.scan()

    assert {finding.package for finding in findings} == {"requests", "urllib3", "idna", "certifi"}


def test_workflow_success_reaches_waiting_for_approval_then_creates_simulated_pr(tmp_path):
    settings = make_settings(tmp_path)
    store = WorkflowStore(settings.absolute_database_path())
    orchestrator = WorkflowOrchestrator(settings, store)

    run = orchestrator.create_run(StartWorkflowRequest())
    orchestrator._run_until_approval_sync(run.id)
    waiting = store.get_run(run.id)

    assert waiting.status == WorkflowStatus.waiting_for_approval
    assert waiting.summary["initial_vulnerability_count"] == 4
    assert waiting.summary["new_vulnerability_count"] == 0
    assert waiting.tasks[6].status == WorkflowStatus.waiting_for_approval

    completed = orchestrator._continue_after_approval_sync(
        run.id, ApprovalDecision(approved=True, actor="tester", comment="Looks good")
    )

    assert completed.status == WorkflowStatus.completed
    assert completed.summary["pull_request"]["mode"] == "simulated"
    assert completed.tasks[-1].status == WorkflowStatus.completed


def test_rejection_stops_before_pr_creation(tmp_path):
    settings = make_settings(tmp_path)
    store = WorkflowStore(settings.absolute_database_path())
    orchestrator = WorkflowOrchestrator(settings, store)

    run = orchestrator.create_run(StartWorkflowRequest())
    orchestrator._run_until_approval_sync(run.id)
    rejected = orchestrator._continue_after_approval_sync(
        run.id, ApprovalDecision(approved=False, actor="tester", comment="Need review")
    )

    assert rejected.status == WorkflowStatus.rejected
    assert rejected.tasks[6].status == WorkflowStatus.blocked
    assert rejected.tasks[7].status == WorkflowStatus.skipped


def test_failed_test_path_blocks_remaining_work(tmp_path):
    settings = make_settings(tmp_path)
    store = WorkflowStore(settings.absolute_database_path())
    orchestrator = WorkflowOrchestrator(settings, store)

    run = orchestrator.create_run(StartWorkflowRequest(simulate_test_failure=True))
    orchestrator._run_until_approval_sync(run.id)
    blocked = store.get_run(run.id)

    assert blocked.status == WorkflowStatus.blocked
    assert next(task for task in blocked.tasks if task.stage_id == "run_tests").status == WorkflowStatus.failed
    assert next(task for task in blocked.tasks if task.stage_id == "security_rescan").status == WorkflowStatus.blocked
    assert next(task for task in blocked.tasks if task.stage_id == "human_approval").status == WorkflowStatus.blocked


def test_persistence_recovery_reconstructs_canvas_state(tmp_path):
    settings = make_settings(tmp_path)
    store = WorkflowStore(settings.absolute_database_path())
    orchestrator = WorkflowOrchestrator(settings, store)

    run = orchestrator.create_run(StartWorkflowRequest())
    orchestrator._run_until_approval_sync(run.id)
    recovered = WorkflowStore(settings.absolute_database_path()).get_run(run.id)

    assert recovered.id == run.id
    assert recovered.status == WorkflowStatus.waiting_for_approval
    assert len(recovered.tasks) == 8
    assert recovered.events
