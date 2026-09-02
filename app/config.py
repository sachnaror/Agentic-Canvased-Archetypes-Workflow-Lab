from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    app_name: str = "Agent Command Center"
    repo_root: Path = Path(os.getenv("COMMAND_CENTER_REPO_ROOT", Path.cwd()))
    database_path: Path = Path(os.getenv("COMMAND_CENTER_DB", "command_center.sqlite3"))
    workflow_config: Path = Path(
        os.getenv("COMMAND_CENTER_WORKFLOW_CONFIG", "config/workflow.python-dependency-remediation.json")
    )
    vulnerability_catalog: Path = Path(
        os.getenv("COMMAND_CENTER_VULN_CATALOG", "config/vulnerability_catalog.json")
    )
    requirements_file: Path = Path(os.getenv("COMMAND_CENTER_REQUIREMENTS", "demo-requirements.txt"))
    create_real_pr: bool = os.getenv("COMMAND_CENTER_REAL_PR", "false").lower() == "true"

    def absolute_database_path(self) -> Path:
        return self.database_path if self.database_path.is_absolute() else self.repo_root / self.database_path

    def absolute_workflow_config(self) -> Path:
        return self.workflow_config if self.workflow_config.is_absolute() else self.repo_root / self.workflow_config

    def absolute_vulnerability_catalog(self) -> Path:
        return self.vulnerability_catalog if self.vulnerability_catalog.is_absolute() else self.repo_root / self.vulnerability_catalog

    def absolute_requirements_file(self) -> Path:
        return self.requirements_file if self.requirements_file.is_absolute() else self.repo_root / self.requirements_file


settings = Settings()
