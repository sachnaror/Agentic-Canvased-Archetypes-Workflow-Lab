# Current Status

Phase 1 implementation is present.

Working:

- FastAPI backend and Canvas UI.
- Config-driven workflow stage definitions.
- SQLite workflow persistence.
- Logical deterministic agents for scan, classification, recommendation, dependency update, test, rescan, approval, and PR.
- Catalog-backed controlled dependency scanner.
- Human approval/rejection API and UI.
- Canvas now auto-focuses `Human Approval` and shows approve/reject controls when a run enters `waiting_for_approval`.
- Simulated PR fallback.
- Failure demo where tests fail and remaining stages are blocked.
- Test suite passes locally with `.venv/bin/python -m pytest`.

Known caveat:

- Running the normal workflow rewrites `demo-requirements.txt` to safe versions. Reset it manually or from git before replaying the vulnerable starting state.
- Tests now seed their own vulnerable manifest, so they are not affected by the local demo file being left in a remediated state.
