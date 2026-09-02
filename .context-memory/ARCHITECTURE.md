# Architecture

Boundaries:

- `app/main.py`: FastAPI routes and static Canvas serving.
- `app/orchestrator.py`: sequential workflow runner and approval continuation.
- `app/models.py`: Pydantic workflow, task, event, finding, change, and approval models.
- `app/persistence.py`: SQLite tables and reconstruction.
- `app/agents/security.py`: deterministic Phase 1 agents.
- `app/scanners/dependency.py`: catalog-backed dependency scanner.
- `app/integrations/git.py`: changed-file and PR adapter.
- `config/`: workflow and vulnerability catalog.

Phase 2 should add new workflow definitions and agents behind these boundaries instead of rewriting the API/UI contract.
