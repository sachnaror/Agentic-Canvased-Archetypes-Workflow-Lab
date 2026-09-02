# Phase 1

Phase 1 proves the end-to-end concept on one small Python repository.

Workflow:

1. Scan Repository
2. Classify Issues
3. Recommend Safe Upgrades
4. Apply Dependency Changes
5. Run Tests
6. Security Rescan
7. Human Approval
8. Create Pull Request

The vulnerable dependency input is `demo-requirements.txt`. It is deliberately separate from the application runtime dependencies so the command center remains installable on modern Python while the demo still has controlled vulnerable pins.

The scanner is catalog-backed for deterministic demo behavior. A `pip-audit` adapter can be added later behind the same scanner boundary.

## Assumptions

1. The test repository is intentionally controlled.
2. Only 3-4 vulnerable/outdated dependencies are required initially.
3. Dependency upgrades are assumed to be automatable for the chosen examples.
4. The goal is workflow orchestration and visibility, not security completeness.
5. One workflow is enough for Phase 1.
6. Sequential execution is acceptable.
7. One human approval point is enough.
8. Local/demo GitHub integration is acceptable.
9. The Canvas UI can initially be application-specific.
10. Enterprise scale is explicitly out of scope.

## Limitations

Phase 1 does not prove enterprise scale, hundreds or thousands of applications, parallel remediation workflows, multiple vulnerability archetypes, sophisticated agent reasoning, fully autonomous security remediation, rollback across arbitrary repositories, production-grade authorization, multi-tenant isolation, enterprise audit/compliance, high availability, complex retry strategies, or organization-wide GitHub integration.
