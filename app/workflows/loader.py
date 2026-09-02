from __future__ import annotations

import json
from pathlib import Path

from app.models import WorkflowDefinition


def load_workflow_definition(path: Path) -> WorkflowDefinition:
    return WorkflowDefinition.model_validate(json.loads(path.read_text()))
