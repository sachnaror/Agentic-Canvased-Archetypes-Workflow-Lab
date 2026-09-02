from __future__ import annotations

import json
import re
from pathlib import Path

from app.models import DependencyFinding


PIN_PATTERN = re.compile(r"^\s*([A-Za-z0-9_.-]+)==([^\s#]+)")


class DependencyScanner:
    """Controlled dependency scanner with a stable catalog-backed demo mode."""

    def __init__(self, requirements_path: Path, catalog_path: Path):
        self.requirements_path = requirements_path
        self.catalog_path = catalog_path

    def scan(self) -> list[DependencyFinding]:
        installed = self._read_pinned_requirements()
        catalog = json.loads(self.catalog_path.read_text())["packages"]
        findings: list[DependencyFinding] = []
        for package, current_version in installed.items():
            record = catalog.get(package.lower())
            if not record:
                continue
            if current_version in record["vulnerable_versions"]:
                findings.append(
                    DependencyFinding(
                        package=package,
                        current_version=current_version,
                        safe_version=record["safe_version"],
                        severity=record["severity"],
                        cves=record["cves"],
                        summary=record["summary"],
                    )
                )
        return findings

    def safe_version_for(self, package: str) -> str | None:
        catalog = json.loads(self.catalog_path.read_text())["packages"]
        record = catalog.get(package.lower())
        return record["safe_version"] if record else None

    def _read_pinned_requirements(self) -> dict[str, str]:
        deps: dict[str, str] = {}
        for line in self.requirements_path.read_text().splitlines():
            match = PIN_PATTERN.match(line)
            if match:
                deps[match.group(1)] = match.group(2)
        return deps
