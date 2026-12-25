"""関連付けた軌跡からSkill候補を作り、評価後に人が既定版を切り替える。"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from ..runtime_extension.codex_runner import CodexRunner
from ..runtime_extension.llm_executor import ExecutionResult, LLMExecutor
from .evaluation import EvaluationReport, evaluate_candidate
from .trace_store import LLM_INPUT_FIELDS, SkillIdentity, TraceStore


ALLOWED_CANDIDATE_FILES = {
    "SKILL.md",
    "agents/openai.yaml",
    "related-traces.json",
    "candidate-diff.patch",
    "evaluation-report.json",
    "candidate-metadata.json",
    "codex-events.json",
}


class EvidenceError(ValueError):
    pass


def generate_skill_candidate(
    current_skill: str | Path,
    trace_store: TraceStore,
    error_type: str,
    output: str | Path,
    *,
    executor: LLMExecutor,
    minimum_distinct_tasks: int = 3,
) -> tuple[Path, ExecutionResult]:
    current_skill = Path(current_skill).resolve()
    output = Path(output).resolve()
    identity = SkillIdentity("sqlite-schema-change-core", 1)
    count = trace_store.count_related(identity, error_type)
    if count < minimum_distinct_tasks:
        raise EvidenceError(
            f"need {minimum_distinct_tasks} distinct related tasks; got {count}"
        )
    if output.exists():
        raise FileExistsError(output)
    context = trace_store.load_related(
        identity,
        error_type,
        fields=LLM_INPUT_FIELDS,
    )

    with tempfile.TemporaryDirectory(prefix="chapter11-skill-candidate-") as directory:
        workspace = Path(directory)
        candidate = workspace / "candidate"
        candidate.mkdir()
        shutil.copy2(current_skill / "SKILL.md", candidate / "SKILL.md")
        if (current_skill / "agents").is_dir():
            shutil.copytree(current_skill / "agents", candidate / "agents")
        input_dir = workspace / "input"
        input_dir.mkdir()
        (input_dir / "related-traces.json").write_text(
            json.dumps(context, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        _init_git(workspace)
        prompt = """input/related-traces.jsonには、同じSkill版で同種の問題が
発生した三つの実行軌跡があります。軌跡から共通原因を分析し、
candidate/SKILL.mdの手順を後続タスクで再利用できる内容へ改善してください。
変更できるファイルはcandidate/SKILL.mdだけです。アプリのコードは作成せず、
他のファイルも変更しないでください。
"""
        execution = executor.execute(workspace, prompt)
        changed = _changed_files(workspace)
        unexpected = [path for path in changed if path != "candidate/SKILL.md"]
        if unexpected:
            raise ValueError(
                f"LLM changed files outside allowed scope: {sorted(unexpected)}"
            )
        if execution.returncode != 0:
            raise RuntimeError(
                f"candidate generation failed with exit code {execution.returncode}"
            )
        if "candidate/SKILL.md" not in changed:
            raise ValueError("LLM did not change candidate/SKILL.md")
        candidate_diff = subprocess.run(
            ("git", "diff", "--", "candidate/SKILL.md"),
            cwd=workspace,
            check=True,
            capture_output=True,
            text=True,
            shell=False,
        ).stdout
        shutil.copytree(candidate, output)

    (output / "related-traces.json").write_text(
        json.dumps(context, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (output / "candidate-diff.patch").write_text(
        candidate_diff, encoding="utf-8"
    )
    return output, execution


def evolve_with_codex(
    source_skill: str | Path,
    traces_path: str | Path,
    output: str | Path,
    *,
    runner: LLMExecutor | None = None,
    app_root: str | Path | None = None,
    case_root: str | Path | None = None,
) -> tuple[Path, EvaluationReport, dict]:
    active_executor = runner or CodexRunner()
    output, generation = generate_skill_candidate(
        source_skill,
        TraceStore(traces_path),
        "duplicate_column",
        output,
        executor=active_executor,
    )
    report = evaluate_candidate(
        source_skill,
        output,
        executor=active_executor,
        app_root=app_root,
        case_root=case_root,
    )
    (output / "evaluation-report.json").write_text(
        json.dumps(report.to_dict(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    metadata = {
        "source_version": 1,
        "candidate_version": 2,
        "executor": generation.provider,
        "executor_version": generation.version,
        "executor_returncode": generation.returncode,
        "version_warning": generation.version_warning,
    }
    (output / "candidate-metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return output, report, generation.to_dict()


def promote_candidate(
    candidate: str | Path,
    approved_by: str,
    registry_copy: str | Path,
) -> Path:
    if not approved_by.strip():
        raise ValueError("--approved-by is required")
    candidate = Path(candidate).resolve()
    files = {
        path.relative_to(candidate).as_posix()
        for path in candidate.rglob("*")
        if path.is_file()
        and "__pycache__" not in path.parts
        and path.suffix != ".pyc"
    }
    unexpected = files - ALLOWED_CANDIDATE_FILES
    if unexpected:
        raise ValueError(f"candidate exceeds allowed scope: {sorted(unexpected)}")
    report_path = candidate / "evaluation-report.json"
    if not report_path.is_file():
        raise ValueError("candidate has not been evaluated")
    report = json.loads(report_path.read_text(encoding="utf-8"))
    if report.get("passed") is not True:
        raise ValueError("candidate evaluation failed")

    registry_copy = Path(registry_copy).resolve()
    promoted = registry_copy.parent / "promoted/sqlite-schema-change-core-v2"
    if promoted.exists():
        raise FileExistsError(promoted)
    promoted.mkdir(parents=True)
    shutil.copy2(candidate / "SKILL.md", promoted / "SKILL.md")
    if (candidate / "agents").is_dir():
        shutil.copytree(candidate / "agents", promoted / "agents")

    case_root = Path(__file__).resolve().parents[1]
    records = json.loads(registry_copy.read_text(encoding="utf-8"))
    found = False
    for record in records:
        original_path = Path(record["path"])
        if not original_path.is_absolute():
            original_path = (case_root / original_path).resolve()
        if record["id"] == "sqlite-schema-change-core":
            record["default_version"] = 2
            if int(record["version"]) == 2:
                record["path"] = os.path.relpath(promoted, registry_copy.parent)
            else:
                record["path"] = os.path.relpath(
                    original_path, registry_copy.parent
                )
            found = True
        else:
            record["path"] = os.path.relpath(original_path, registry_copy.parent)
    if not found:
        raise ValueError("skill not found in registry")

    archive = registry_copy.parent / "archive/sqlite-schema-change-core-v1"
    if archive.exists():
        raise FileExistsError(archive)
    source_v1 = case_root / "skills/sqlite-schema-change-core/v1"
    shutil.copytree(source_v1, archive)
    shutil.copy2(report_path, archive / "evaluation-report.json")
    related = candidate / "related-traces.json"
    if related.is_file():
        shutil.copy2(related, archive / "related-traces.json")
    candidate_diff = candidate / "candidate-diff.patch"
    if candidate_diff.is_file():
        shutil.copy2(candidate_diff, archive / "candidate-diff.patch")

    registry_copy.write_text(
        json.dumps(records, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    approval = registry_copy.with_suffix(".approval.json")
    approval.write_text(
        json.dumps(
            {
                "skill_id": "sqlite-schema-change-core",
                "version": 2,
                "approved_by": approved_by,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return registry_copy


def rollback_default(
    registry_copy: str | Path,
    version: int,
    approved_by: str,
) -> Path:
    if not approved_by.strip():
        raise ValueError("--approved-by is required")
    registry_copy = Path(registry_copy).resolve()
    records = json.loads(registry_copy.read_text(encoding="utf-8"))
    versions = {
        int(record["version"])
        for record in records
        if record["id"] == "sqlite-schema-change-core"
    }
    if version not in versions:
        raise ValueError(f"version {version} is not registered")
    for record in records:
        if record["id"] == "sqlite-schema-change-core":
            record["default_version"] = version
    registry_copy.write_text(
        json.dumps(records, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    approval = registry_copy.with_suffix(".rollback.json")
    approval.write_text(
        json.dumps(
            {
                "skill_id": "sqlite-schema-change-core",
                "version": version,
                "approved_by": approved_by,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return registry_copy


def _init_git(workspace: Path) -> None:
    for command in (
        ("git", "init", "-q"),
        ("git", "config", "user.email", "chapter11@example.invalid"),
        ("git", "config", "user.name", "Chapter 11 Demo"),
        ("git", "add", "."),
        ("git", "commit", "-q", "-m", "Candidate baseline"),
    ):
        subprocess.run(
            command,
            cwd=workspace,
            check=True,
            capture_output=True,
            text=True,
            shell=False,
        )


def _changed_files(workspace: Path) -> list[str]:
    completed = subprocess.run(
        ("git", "status", "--short"),
        cwd=workspace,
        check=True,
        capture_output=True,
        text=True,
        shell=False,
    )
    return [line[3:] for line in completed.stdout.splitlines() if line.strip()]
