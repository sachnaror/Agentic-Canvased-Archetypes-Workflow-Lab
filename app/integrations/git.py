from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


class GitAdapter:
    def __init__(self, repo_root: Path, create_real_pr: bool = False):
        self.repo_root = repo_root
        self.create_real_pr = create_real_pr

    def changed_files(self) -> list[str]:
        result = subprocess.run(
            ["git", "status", "--short"],
            cwd=self.repo_root,
            text=True,
            capture_output=True,
            check=False,
        )
        if result.returncode != 0:
            return []
        files: list[str] = []
        for line in result.stdout.splitlines():
            if line.strip():
                files.append(line[3:].strip())
        return files

    def create_pull_request(self, run_id: str, title: str, body: str) -> dict[str, str]:
        if self.create_real_pr and shutil.which("gh"):
            result = subprocess.run(
                ["gh", "pr", "create", "--title", title, "--body", body],
                cwd=self.repo_root,
                text=True,
                capture_output=True,
                check=False,
            )
            if result.returncode == 0:
                return {"mode": "real", "url": result.stdout.strip(), "title": title}
            return {
                "mode": "simulated",
                "title": title,
                "url": f"mock://pull-request/{run_id}",
                "reason": result.stderr.strip() or "GitHub CLI PR creation failed.",
            }
        return {
            "mode": "simulated",
            "title": title,
            "url": f"mock://pull-request/{run_id}",
            "reason": "COMMAND_CENTER_REAL_PR is false or GitHub CLI is unavailable.",
        }
