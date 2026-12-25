"""未使用の列追加タスクでSkill変更前後を機能・回帰テストする。"""
from __future__ import annotations

import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from ..runtime_extension.codex_runner import CodexRunner
from ..runtime_extension.llm_executor import LLMExecutor


HELD_OUT_TASK = (
    "partsテーブルにwarehouse_zone列（TEXT NOT NULL DEFAULT ''）を追加し、"
    "既存データベースを保持して移行してください。"
)


@dataclass(frozen=True)
class TestGroupReport:
    returncode: int
    output: str

    @property
    def passed(self) -> bool:
        return self.returncode == 0

    def to_dict(self) -> dict:
        return {
            "passed": self.passed,
            "returncode": self.returncode,
            "output": self.output,
        }


@dataclass(frozen=True)
class SkillEvaluation:
    functional_tests: TestGroupReport
    regression_tests: TestGroupReport
    executor_returncode: int
    acceptance_tests_unchanged: bool

    @property
    def passed(self) -> bool:
        return (
            self.executor_returncode == 0
            and self.acceptance_tests_unchanged
            and self.functional_tests.passed
            and self.regression_tests.passed
        )

    def to_dict(self) -> dict:
        return {
            "functional_tests": self.functional_tests.to_dict(),
            "regression_tests": self.regression_tests.to_dict(),
            "executor_returncode": self.executor_returncode,
            "acceptance_tests_unchanged": self.acceptance_tests_unchanged,
            "passed": self.passed,
        }


@dataclass(frozen=True)
class EvaluationReport:
    current: SkillEvaluation
    candidate: SkillEvaluation

    @property
    def regression_no_worse(self) -> bool:
        return int(self.candidate.regression_tests.passed) >= int(
            self.current.regression_tests.passed
        )

    @property
    def passed(self) -> bool:
        return self.candidate.passed and self.regression_no_worse

    def to_dict(self) -> dict:
        return {
            "current": self.current.to_dict(),
            "candidate": self.candidate.to_dict(),
            "regression_no_worse": self.regression_no_worse,
            "passed": self.passed,
        }


def evaluate_candidate(
    current_skill: str | Path,
    candidate: str | Path,
    *,
    executor: LLMExecutor | None = None,
    app_root: str | Path | None = None,
    case_root: str | Path | None = None,
) -> EvaluationReport:
    case_root = Path(case_root or Path(__file__).resolve().parents[1]).resolve()
    app_root = Path(app_root or case_root.parent).resolve()
    active_executor = executor or CodexRunner()
    current = _evaluate_skill(
        Path(current_skill).resolve(), active_executor, app_root, case_root
    )
    changed = _evaluate_skill(
        Path(candidate).resolve(), active_executor, app_root, case_root
    )
    return EvaluationReport(current=current, candidate=changed)


def _evaluate_skill(
    skill: Path,
    executor: LLMExecutor,
    app_root: Path,
    case_root: Path,
) -> SkillEvaluation:
    with tempfile.TemporaryDirectory(prefix="chapter11-held-out-") as directory:
        workspace = Path(directory)
        _copy_application(app_root, workspace)
        fixture_root = workspace / "chapter11_eval"
        fixture_root.mkdir()
        for name in (
            "test_schema_migration_heldout.py",
            "test_data_preservation_heldout.py",
        ):
            shutil.copy2(case_root / "fixtures" / name, fixture_root / name)
        skill_target = workspace / ".agents/skills/sqlite-schema-change-core"
        skill_target.mkdir(parents=True)
        shutil.copy2(skill / "SKILL.md", skill_target / "SKILL.md")
        if (skill / "agents").is_dir():
            shutil.copytree(skill / "agents", skill_target / "agents")
        _init_git(workspace)

        prompt = f"""$sqlite-schema-change-core を明示的に読み、次の変更を実装してください。

タスク：{HELD_OUT_TASK}

chapter11_eval/のテストは修正しないでください。データベース変更だけを
必要最小限で実装し、機能テストと既存テストを実行してください。
"""
        execution = executor.execute(workspace, prompt)
        protected_unchanged = not any(
            path.startswith("chapter11_eval/") for path in _changed_files(workspace)
        )
        functional = _run_pytest(
            workspace, ("chapter11_eval/test_schema_migration_heldout.py",)
        )
        regression = _run_pytest(
            workspace,
            ("tests", "chapter11_eval/test_data_preservation_heldout.py"),
        )
        return SkillEvaluation(
            functional_tests=functional,
            regression_tests=regression,
            executor_returncode=execution.returncode,
            acceptance_tests_unchanged=protected_unchanged,
        )


def _copy_application(app_root: Path, workspace: Path) -> None:
    ignored = shutil.ignore_patterns(
        "chapter11_case", ".git", ".venv", "__pycache__", ".pytest_cache", "*.db"
    )
    for source in app_root.iterdir():
        if source.name in {
            "chapter11_case",
            ".git",
            ".venv",
            "__pycache__",
            ".pytest_cache",
        }:
            continue
        target = workspace / source.name
        if source.is_dir():
            shutil.copytree(source, target, ignore=ignored)
        elif not source.name.endswith(".db"):
            shutil.copy2(source, target)


def _init_git(workspace: Path) -> None:
    for command in (
        ("git", "init", "-q"),
        ("git", "config", "user.email", "chapter11@example.invalid"),
        ("git", "config", "user.name", "Chapter 11 Demo"),
        ("git", "add", "."),
        ("git", "commit", "-q", "-m", "Held-out evaluation baseline"),
    ):
        subprocess.run(
            command,
            cwd=workspace,
            check=True,
            capture_output=True,
            text=True,
            shell=False,
        )


def _run_pytest(workspace: Path, paths: tuple[str, ...]) -> TestGroupReport:
    completed = subprocess.run(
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
            *paths,
        ],
        cwd=workspace,
        capture_output=True,
        text=True,
        shell=False,
        timeout=180,
    )
    return TestGroupReport(completed.returncode, completed.stdout + completed.stderr)


def _changed_files(workspace: Path) -> tuple[str, ...]:
    completed = subprocess.run(
        ("git", "status", "--short"),
        cwd=workspace,
        check=True,
        capture_output=True,
        text=True,
        shell=False,
    )
    return tuple(line[3:] for line in completed.stdout.splitlines() if line.strip())
