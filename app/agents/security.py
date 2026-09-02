from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from app.agents.base import AgentContext, AgentResult, BaseAgent
from app.integrations.git import GitAdapter
from app.models import DependencyChange, WorkflowStatus
from app.scanners.dependency import DependencyScanner


class ScanAgent(BaseAgent):
    def run(self, task, context: AgentContext) -> AgentResult:
        scanner = DependencyScanner(context.requirements_file, context.vulnerability_catalog)
        findings = scanner.scan()
        self.log(task, context, f"Found {len(findings)} vulnerable dependency pins.")
        data = [finding.model_dump() for finding in findings]
        context.data["initial_findings"] = data
        return AgentResult(
            metadata={"vulnerabilities": data, "vulnerability_count": len(data), "scanner": "catalog-demo"},
            summary_patch={"initial_vulnerability_count": len(data), "initial_findings": data},
        )


class ClassificationAgent(BaseAgent):
    def run(self, task, context: AgentContext) -> AgentResult:
        findings = context.data.get("initial_findings", [])
        classified = [
            {
                **finding,
                "archetype": "dependency_vulnerability_remediation",
                "risk": "urgent" if finding["severity"] == "high" else "standard",
            }
            for finding in findings
        ]
        self.log(task, context, f"Classified {len(classified)} issues into the dependency remediation archetype.")
        context.data["classified_findings"] = classified
        return AgentResult(metadata={"classified_findings": classified}, summary_patch={"classified_findings": classified})


class RecommendationAgent(BaseAgent):
    def run(self, task, context: AgentContext) -> AgentResult:
        findings = context.data.get("classified_findings", [])
        recommendations = [
            {
                "package": finding["package"],
                "from_version": finding["current_version"],
                "to_version": finding["safe_version"],
                "reason": f"Upgrade addresses {', '.join(finding['cves'])}.",
            }
            for finding in findings
        ]
        self.log(task, context, f"Recommended {len(recommendations)} safe dependency upgrades.")
        context.data["recommendations"] = recommendations
        return AgentResult(metadata={"recommendations": recommendations}, summary_patch={"recommendations": recommendations})


class DependencyUpdateAgent(BaseAgent):
    def run(self, task, context: AgentContext) -> AgentResult:
        recommendations = context.data.get("recommendations", [])
        changes = self._apply_recommendations(context.requirements_file, recommendations)
        self.log(task, context, f"Applied {len(changes)} dependency changes to {context.requirements_file.name}.")
        context.data["dependency_changes"] = [change.model_dump() for change in changes]
        return AgentResult(
            metadata={
                "dependency_changes": [change.model_dump() for change in changes],
                "changed_files": [context.requirements_file.name],
            },
            summary_patch={
                "dependency_changes": [change.model_dump() for change in changes],
                "changed_files": [context.requirements_file.name],
            },
        )

    def _apply_recommendations(self, requirements_path: Path, recommendations: list[dict]) -> list[DependencyChange]:
        lines = requirements_path.read_text().splitlines()
        changes: list[DependencyChange] = []
        lookup = {item["package"].lower(): item for item in recommendations}
        rewritten: list[str] = []
        for line in lines:
            stripped = line.strip()
            if "==" in stripped and not stripped.startswith("#"):
                package, version = stripped.split("==", 1)
                recommendation = lookup.get(package.lower())
                if recommendation:
                    rewritten.append(f"{package}=={recommendation['to_version']}")
                    changes.append(
                        DependencyChange(
                            package=package,
                            from_version=version,
                            to_version=recommendation["to_version"],
                            file=str(requirements_path.name),
                        )
                    )
                    continue
            rewritten.append(line)
        requirements_path.write_text("\n".join(rewritten) + "\n")
        return changes


class TestAgent(BaseAgent):
    def run(self, task, context: AgentContext) -> AgentResult:
        if context.data.get("simulate_test_failure"):
            command = f"{sys.executable} -c import sys; sys.exit(1)"
            task.command = command
            context.store.upsert_task(task)
            self.log(task, context, "Running simulated failing test command.")
            result = subprocess.run([sys.executable, "-c", "import sys; sys.exit(1)"], cwd=context.repo_root, text=True)
        else:
            command = f"{sys.executable} -m pytest"
            task.command = command
            context.store.upsert_task(task)
            self.log(task, context, "Running pytest.")
            result = subprocess.run(
                [sys.executable, "-m", "pytest"],
                cwd=context.repo_root,
                text=True,
                capture_output=True,
                check=False,
            )
        if result.returncode != 0:
            output = getattr(result, "stdout", "") or ""
            error = getattr(result, "stderr", "") or ""
            raise RuntimeError((output + "\n" + error).strip() or "Tests failed after dependency upgrade.")
        output = result.stdout.strip()
        self.log(task, context, "Pytest completed successfully.", {"output_tail": output[-1000:]})
        return AgentResult(
            command=command,
            metadata={"passed": True, "command": command, "output": output[-4000:]},
            summary_patch={"test_result": {"passed": True, "command": command}},
        )


class RescanAgent(BaseAgent):
    def run(self, task, context: AgentContext) -> AgentResult:
        scanner = DependencyScanner(context.requirements_file, context.vulnerability_catalog)
        findings = scanner.scan()
        data = [finding.model_dump() for finding in findings]
        before = len(context.data.get("initial_findings", []))
        after = len(data)
        self.log(task, context, f"Rescan completed: {before} before, {after} after.")
        context.data["rescan_findings"] = data
        return AgentResult(
            metadata={"vulnerabilities": data, "previous_vulnerability_count": before, "new_vulnerability_count": after},
            summary_patch={"new_vulnerability_count": after, "rescan_findings": data},
        )


class PullRequestAgent(BaseAgent):
    def __init__(self, name: str, git: GitAdapter):
        super().__init__(name)
        self.git = git

    def run(self, task, context: AgentContext) -> AgentResult:
        changed_files = self.git.changed_files()
        title = "Remediate Python dependency vulnerabilities"
        body = f"Automated Phase 1 remediation run: {context.run_id}\n\nChanged files: {', '.join(changed_files) or 'none'}"
        metadata = self.git.create_pull_request(context.run_id, title, body)
        metadata["changed_files"] = changed_files
        self.log(task, context, f"PR step completed in {metadata['mode']} mode.", metadata)
        return AgentResult(metadata=metadata, summary_patch={"pull_request": metadata})
