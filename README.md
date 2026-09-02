# Agentic Canvased Archetypes Workflow Lab

This repository is a Phase 1 proof of concept for an Agent Command Center / Agentic Canvas that makes a long-running engineering workflow visible outside an IDE chat window.

The demo workflow remediates controlled Python dependency vulnerabilities:

```mermaid
flowchart TD
    A[Scan] --> B[Classify]
    B --> C[Recommend Upgrade]
    C --> D[Apply Changes]
    D --> E[Test]
    E --> F[Rescan]
    F --> G[Human Approval]
    G --> H[PR]
```

Phase 1 keeps the scope deliberately small: one FastAPI app, one remediation archetype, one controlled vulnerable manifest, sequential agents, SQLite persistence, a basic Canvas UI, and one human approval gate.

## What It Demonstrates

- A visible workflow canvas with stage status, agents, progress, events, changed files, dependency diffs, test results, vulnerability counts, approval state, and PR state.
- Config-driven workflow stages in `config/workflow.python-dependency-remediation.json`.
- Logical agents that execute deterministic responsibilities and emit structured events.
- Persistent workflow runs in SQLite so state survives backend restarts.
- A stable vulnerability demo using `demo-requirements.txt` plus `config/vulnerability_catalog.json`.
- A GitHub PR adapter that can use `gh` when enabled, otherwise returns a clearly simulated PR.

## Phase 2 Vision

```mermaid
flowchart TD
    A[Security Scan] --> B[Classification]
    B --> C[Dependency Fix]
    B --> D[Code Vulnerability]
    B --> E[Configuration]
    C --> F[Workflow A]
    D --> G[Workflow B]
    E --> H[Workflow C]
    F --> I[Tests / Rescan]
    G --> I
    H --> I
    I --> J[Human Approval]
    J --> K[PR]
```

Phase 2 can add multiple repositories, vulnerability archetypes, dynamic tasks, parallel agents, retries, rollback, prioritization, audit history, metrics, MCP/tool integrations, richer approvals, and organization-level GitHub execution.

## Setup

```bash
cd /Users/homesachin/Desktop/zoneone/Agentic-Canvased-Archetypes-Workflow-Lab
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

`requirements.txt` installs the command center itself. The intentionally vulnerable demo input is `demo-requirements.txt`; it is not installed into the runtime environment because those historical pins can conflict with modern FastAPI/test tooling.

## Run

```bash
.venv/bin/uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000`.

## Demo

1. Click `Start Workflow`.
2. Watch the workflow advance through scan, classification, recommendation, dependency update, tests, and rescan.
3. Inspect each stage for events and metadata.
4. Approve or reject at `Human Approval`.
5. On approval, inspect the simulated or real PR metadata.

Use `Start Failure Demo` to show the blocked path where the test stage fails and later stages are marked blocked.

## Tests

```bash
.venv/bin/python -m pytest
```

Current coverage verifies workflow creation, scanning, recommendations, dependency update, successful tests, failed tests, rescan, approval, rejection, simulated PR creation, and persistence recovery.

## Repository Structure

```text
app/
  agents/          logical deterministic agents
  integrations/    Git/GitHub adapter
  scanners/        dependency scanner
  static/          Canvas JavaScript and CSS
  templates/       Canvas HTML
  workflows/       workflow config loader
config/            workflow definition and vulnerability catalog
docs/              concise project documentation
tests/             unit and workflow tests
.context-memory/   handoff notes for future sessions
```

## Assumptions

1. The test repository is intentionally controlled.
2. Only 3-4 vulnerable/outdated dependencies are required initially.
3. Dependency upgrades are assumed to be automatable for the chosen examples.
4. The POC proves workflow orchestration and visibility, not security completeness.
5. One workflow is enough for Phase 1.
6. Sequential execution is acceptable.
7. One human approval point is enough.
8. Local/demo GitHub integration is acceptable.
9. The Canvas UI can initially be application-specific.
10. Enterprise scale is explicitly out of scope.

## Current Limitations

Phase 1 does not prove enterprise scale, parallel workflows, multiple archetypes, sophisticated agent reasoning, fully autonomous remediation, rollback across arbitrary repositories, production authorization, multi-tenant isolation, enterprise audit/compliance, high availability, complex retries, or organization-wide GitHub integration.
