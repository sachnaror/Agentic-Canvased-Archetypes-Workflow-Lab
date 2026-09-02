# Quick Context

Project: Agentic Canvased Archetypes Workflow Lab.

Purpose: Phase 1 POC for an Agent Command Center / Agentic Canvas that visualizes a Python dependency vulnerability remediation workflow.

Start here in future sessions:

1. Read this file.
2. Read `CURRENT_STATUS.md`.
3. Inspect `app/orchestrator.py`, `app/agents/security.py`, and `config/workflow.python-dependency-remediation.json`.
4. Run `.venv/bin/python -m pytest`.
5. Update `.context-memory/` before ending meaningful work.

Current workflow:

Scan Repository -> Classify Issues -> Recommend Safe Upgrades -> Apply Dependency Changes -> Run Tests -> Security Rescan -> Human Approval -> Create Pull Request.

Important implementation detail: runtime dependencies live in `requirements.txt`; controlled vulnerable demo pins live in `demo-requirements.txt` so the app remains installable.
