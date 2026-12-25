"""Codex CLI、Skill検出、JSONL出力を最小ワークスペースで確認する。"""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from .codex_runner import CodexRunner
from .llm_executor import LLMExecutor
from .router import (
    DataReference,
    ModelProfile,
    RoutingContext,
    SkillRouter,
)


EXPECTED = {"status": "ok", "skill": "sqlite-schema-change-core"}


@dataclass(frozen=True)
class SmokeResult:
    success: bool
    artifact_dir: Path
    workspace: Path


def run_smoke(
    *,
    executor: LLMExecutor | None = None,
    case_root: str | Path | None = None,
    artifact_root: str | Path | None = None,
) -> SmokeResult:
    case_root = Path(case_root or Path(__file__).resolve().parents[1]).resolve()
    artifact_root = Path(artifact_root or case_root / "runs").resolve()
    artifact_root.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    artifact_dir = artifact_root / f"smoke-{timestamp}"
    artifact_dir.mkdir()
    workspace = Path(tempfile.mkdtemp(prefix="chapter11-codex-smoke-"))
    active_executor = executor or CodexRunner()
    try:
        (workspace / "README.md").write_text(
            "# Chapter 11 Codex smoke workspace\n", encoding="utf-8"
        )
        _init_git(workspace)
        router = SkillRouter(case_root / "skill-registry.json")
        decision = router.resolve_skills(
            "inventory-schema-change",
            RoutingContext(
                model=ModelProfile.external_commercial(),
                referenced_data=(DataReference("smoke-input", "public"),),
            ),
        )
        router.materialize(decision, workspace)
        prompt = """$sqlite-schema-change-core を明示的に読み、Skill名を確認してください。
他のファイルを変更せず、smoke-result.jsonだけを次の正確なJSONで作成してください。
{"status":"ok","skill":"sqlite-schema-change-core"}
"""
        execution = active_executor.execute(workspace, prompt, timeout=300)
        output = workspace / "smoke-result.json"
        payload = None
        if output.is_file():
            try:
                payload = json.loads(output.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                payload = None
            shutil.copy2(output, artifact_dir / "smoke-result.json")
        (artifact_dir / "events.jsonl").write_text(
            "".join(
                json.dumps(event, ensure_ascii=False) + "\n"
                for event in execution.events
            ),
            encoding="utf-8",
        )
        (artifact_dir / "stderr.log").write_text(
            execution.stderr, encoding="utf-8"
        )
        success = execution.returncode == 0 and payload == EXPECTED
        (artifact_dir / "summary.json").write_text(
            json.dumps(
                {
                    "success": success,
                    "executor": execution.provider,
                    "executor_version": execution.version,
                    "returncode": execution.returncode,
                    "version_warning": execution.version_warning,
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        return SmokeResult(success, artifact_dir, workspace)
    finally:
        shutil.rmtree(workspace)


def _init_git(workspace: Path) -> None:
    for command in (
        ("git", "init", "-q"),
        ("git", "config", "user.email", "chapter11@example.invalid"),
        ("git", "config", "user.name", "Chapter 11 Demo"),
        ("git", "add", "."),
        ("git", "commit", "-q", "-m", "Smoke baseline"),
    ):
        subprocess.run(
            command,
            cwd=workspace,
            check=True,
            capture_output=True,
            text=True,
            shell=False,
        )
