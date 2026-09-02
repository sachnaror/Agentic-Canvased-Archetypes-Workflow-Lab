# Workflow

The workflow definition lives in `config/workflow.python-dependency-remediation.json`.

Each stage defines:

- `id`
- `name`
- `description`
- `agent`

The current implementation executes stages sequentially. Each agent receives a shared `AgentContext`, emits events, returns structured metadata, and updates the persisted workflow state.

Statuses:

- `queued`
- `running`
- `completed`
- `failed`
- `blocked`
- `waiting_for_approval`
- `skipped`
- `rejected`

After tests and rescan, the workflow pauses at `human_approval`. Approval continues to PR creation. Rejection marks the run rejected and skips PR creation.
