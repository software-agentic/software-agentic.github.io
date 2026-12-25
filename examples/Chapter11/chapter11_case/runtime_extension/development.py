"""RouterでSkillを注入し、LLMに在庫アプリの一時コピーを変更させる。"""
from __future__ import annotations

import json
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from ..skill_evolution.trace_store import SkillIdentity, TaskIdentity, TraceStore
from .codex_runner import CodexRunner
from .llm_executor import ExecutionResult, LLMExecutor
from .router import RouteDecision, RoutingContext, SkillRouter
from .workspace import TemporaryDevelopmentWorkspace


TASK_ID = "add_supplier"
TASK = (
    "在庫システムに仕入先項目を追加し、新規登録、編集、CSVテンプレートとCSV取込で"
    "仕入先を扱えるようにしてください。既存データを保持したまま旧データベースを"
    "移行し、データベース初期化を二回続けて実行しても成功するようにしてください。"
)


@dataclass(frozen=True)
class DevelopmentAttempt:
    success: bool
    artifact_dir: Path
    workspace: Path
    test_returncode: int
    executor_returncode: int
    routing_context: RoutingContext
    route_decision: RouteDecision

    @property
    def codex_returncode(self) -> int:
        """旧ログ参照用の互換プロパティ。"""
        return self.executor_returncode


class ReconfigurationRequired(RuntimeError):
    """現在のモデルと参照データを安全に組み合わせられない。"""

    def __init__(
        self,
        attempt: int,
        reason: str,
        context: RoutingContext,
    ) -> None:
        super().__init__(reason)
        self.attempt = attempt
        self.reason = reason
        self.context = context


def run_development_demo(
    *,
    context: RoutingContext,
    context_for_attempt: Callable[
        [int, DevelopmentAttempt | None], RoutingContext
    ]
    | None = None,
    attempts: int = 2,
    keep_workspace: bool = False,
    executor: LLMExecutor | None = None,
    case_root: str | Path | None = None,
) -> DevelopmentAttempt:
    if not 1 <= attempts <= 2:
        raise ValueError("attempts must be between 1 and 2")
    active_executor = executor or CodexRunner()
    case_root = Path(case_root or Path(__file__).resolve().parents[1]).resolve()
    app_root = case_root.parent
    skill_router = SkillRouter(case_root / "skill-registry.json")
    last: DevelopmentAttempt | None = None
    for number in range(1, attempts + 1):
        current_context = (
            context_for_attempt(number, last)
            if context_for_attempt is not None
            else context
        )
        if executor is None and current_context.model.id != "external-commercial":
            raise RuntimeError(
                f"no executor configured for {current_context.model.id}"
            )
        decision = skill_router.resolve_skills(
            "inventory-schema-change", current_context
        )
        if decision.error:
            raise ReconfigurationRequired(number, decision.error, current_context)
        selected = [f"${skill.id}" for skill in decision.loaded_skills]
        core = next(
            skill
            for skill in decision.loaded_skills
            if skill.id == "sqlite-schema-change-core"
        )
        manager = TemporaryDevelopmentWorkspace(app_root, case_root, keep_workspace)
        with manager as workspace:
            skill_router.materialize(decision, workspace.path)
            execution = active_executor.execute(workspace.path, _prompt(selected))
            tests = _run_tests(workspace.path)
            forbidden = _changed_acceptance_tests(workspace.path)
            success = (
                execution.returncode == 0
                and tests.returncode == 0
                and not forbidden
            )
            artifact_dir = _save_artifacts(
                case_root,
                number,
                decision.to_dict(),
                current_context,
                SkillIdentity(core.id, core.version),
                execution,
                tests,
                workspace.path,
                forbidden,
            )
            last = DevelopmentAttempt(
                success=success,
                artifact_dir=artifact_dir,
                workspace=workspace.path,
                test_returncode=tests.returncode,
                executor_returncode=execution.returncode,
                routing_context=current_context,
                route_decision=decision,
            )
        if success:
            return last
    assert last is not None
    return last


def _prompt(selected: list[str]) -> str:
    skill_instruction = "，続いて".join(selected)
    return f"""{skill_instruction} を明示的に読み、その手順に従ってください。

タスク：{TASK}

tests/test_supplier_ch11.py は第11章の受入テストです。テストファイル自体は変更しないで
ください。第6章の既存テストを含む全テストを実行し、失敗を直してください。変更はユーザ要求の
実現に必要な範囲に限定してください。
"""


def _run_tests(workspace: Path) -> subprocess.CompletedProcess:
    return subprocess.run(
        [
            "uv",
            "run",
            "--isolated",
            "--with-requirements",
            "requirements.txt",
            "python",
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
        ],
        cwd=workspace,
        capture_output=True,
        text=True,
        shell=False,
        timeout=180,
    )


def _changed_acceptance_tests(workspace: Path) -> list[str]:
    completed = subprocess.run(
        ["git", "diff", "--name-only"],
        cwd=workspace,
        check=True,
        capture_output=True,
        text=True,
        shell=False,
    )
    return [
        line
        for line in completed.stdout.splitlines()
        if line == "tests/test_supplier_ch11.py"
    ]


def _save_artifacts(
    case_root: Path,
    attempt: int,
    decision: dict,
    context: RoutingContext,
    skill: SkillIdentity,
    execution: ExecutionResult,
    tests: subprocess.CompletedProcess,
    workspace: Path,
    forbidden: list[str],
) -> Path:
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    artifact_dir = case_root / "runs" / f"develop-{timestamp}-a{attempt}"
    artifact_dir.mkdir(parents=True, exist_ok=False)
    (artifact_dir / "route-decision.json").write_text(
        json.dumps(decision, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (artifact_dir / "executor-events.jsonl").write_text(
        "".join(
            json.dumps(event, ensure_ascii=False) + "\n" for event in execution.events
        ),
        encoding="utf-8",
    )
    (artifact_dir / "executor-stderr.log").write_text(
        execution.stderr, encoding="utf-8"
    )
    patch = subprocess.run(
        ["git", "diff", "--binary"],
        cwd=workspace,
        check=True,
        capture_output=True,
        text=True,
        shell=False,
    ).stdout
    (artifact_dir / "changes.patch").write_text(patch, encoding="utf-8")
    test_output = tests.stdout + tests.stderr
    (artifact_dir / "tests.log").write_text(test_output, encoding="utf-8")
    summary = {
        "executor": execution.provider,
        "executor_version": execution.version,
        "executor_returncode": execution.returncode,
        "test_returncode": tests.returncode,
        "acceptance_test_modified": bool(forbidden),
        "version_warning": execution.version_warning,
    }
    (artifact_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    trace = _record_trace(
        case_root,
        artifact_dir.name,
        context,
        skill,
        execution,
        tests,
        forbidden,
    )
    (artifact_dir / "execution-trace.json").write_text(
        json.dumps(trace, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return artifact_dir


def _record_trace(
    case_root: Path,
    trace_id: str,
    context: RoutingContext,
    skill: SkillIdentity,
    execution: ExecutionResult,
    tests: subprocess.CompletedProcess,
    forbidden: list[str],
) -> dict:
    test_output = tests.stdout + tests.stderr
    if "duplicate column name" in test_output.lower():
        error_type = "duplicate_column"
    elif execution.returncode != 0:
        error_type = "executor_failure"
    elif tests.returncode != 0:
        error_type = "test_failure"
    elif forbidden:
        error_type = "acceptance_test_modified"
    else:
        error_type = "none"
    message = ""
    if error_type != "none":
        message = next(
            (line.strip() for line in test_output.splitlines() if line.strip()),
            execution.stderr.strip() or error_type,
        )
    raw_trace = {
        "trace_id": trace_id,
        "model": context.model.id,
        "outcome": {
            "status": "passed" if error_type == "none" else "failed",
            "error_type": error_type,
            "message": message,
            "confirmed": tests.returncode != 0 or error_type == "none",
        },
        "events": [
            {"type": "executor", "status": execution.returncode},
            {"type": "tests", "status": tests.returncode},
        ],
    }
    record = TraceStore(case_root / "runs/execution-traces.jsonl").record_and_link(
        TaskIdentity(TASK_ID, "仕入先項目の追加"),
        skill,
        raw_trace,
    )
    return record.to_dict()
