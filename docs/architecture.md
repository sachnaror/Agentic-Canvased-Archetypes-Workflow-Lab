# Architecture

Phase 1 separates the command center into small boundaries:

- API/backend: `app/main.py`
- workflow orchestration: `app/orchestrator.py`
- models/schemas: `app/models.py`
- persistence: `app/persistence.py`
- agents: `app/agents/`
- scanners: `app/scanners/`
- Git/GitHub integration: `app/integrations/`
- UI: `app/templates/` and `app/static/`
- workflow config: `config/`

SQLite persists workflow runs, tasks, events, approvals, metadata, scan results, dependency changes, test results, and PR metadata.

The Canvas UI currently polls JSON APIs. An SSE endpoint exists at `/api/workflows/{run_id}/stream` for lightweight event streaming experiments.
