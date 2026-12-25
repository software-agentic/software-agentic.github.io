import json
import shutil
from pathlib import Path

import pytest

from chapter11_case.runtime_extension.llm_executor import ExecutionResult
from chapter11_case.runtime_extension.router import (
    DataReference,
    ModelProfile,
    RoutingContext,
    SkillRouter,
)
from chapter11_case.skill_evolution.evaluation import evaluate_candidate
from chapter11_case.skill_evolution.evolution import (
    EvidenceError,
    generate_skill_candidate,
    promote_candidate,
    rollback_default,
)
from chapter11_case.skill_evolution.trace_store import SkillIdentity, TraceStore


CASE_ROOT = Path(__file__).resolve().parents[1]
APP_ROOT = CASE_ROOT.parent
CURRENT_SKILL = CASE_ROOT / "skills/sqlite-schema-change-core/v1"
CANDIDATE_SKILL = CASE_ROOT / "skills/sqlite-schema-change-core/candidate-v2"


class CandidateWriter:
    def __init__(self, *, unexpected_file: bool = False):
        self.unexpected_file = unexpected_file

    def execute(self, workspace, prompt, *, timeout=900):
        del prompt, timeout
        workspace = Path(workspace)
        skill = workspace / "candidate/SKILL.md"
        skill.write_text(
            CANDIDATE_SKILL.joinpath("SKILL.md").read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        if self.unexpected_file:
            (workspace / "candidate/unexpected.py").write_text("bad", encoding="utf-8")
        return result()


class MigrationImplementer:
    """Codexの外部呼出しだけを代替し、実際の一時アプリを修正する。"""

    def execute(self, workspace, prompt, *, timeout=900):
        del prompt, timeout
        workspace = Path(workspace)
        skill = (workspace / ".agents/skills/sqlite-schema-change-core/SKILL.md").read_text(
            encoding="utf-8"
        )
        visible_files = {
            path.relative_to(workspace / ".agents/skills/sqlite-schema-change-core").as_posix()
            for path in (workspace / ".agents/skills/sqlite-schema-change-core").rglob("*")
            if path.is_file()
        }
        assert visible_files == {"SKILL.md", "agents/openai.yaml"}
        robust = "candidate version 2" in skill
        init_path = workspace / "app/__init__.py"
        source = init_path.read_text(encoding="utf-8")
        original = "        db.create_all()\n        _ensure_admin(app)\n"
        replacement = (
            "        db.create_all()\n"
            "        from .chapter11_migration import migrate_warehouse_zone\n"
            "        migrate_warehouse_zone(db.engine)\n"
            "        _ensure_admin(app)\n"
        )
        assert original in source
        init_path.write_text(source.replace(original, replacement), encoding="utf-8")
        if robust:
            migration = '''"""第11章の評価用に生成するSQLiteマイグレーション。"""


def migrate_warehouse_zone(engine) -> None:
    with engine.begin() as connection:
        rows = connection.exec_driver_sql("PRAGMA table_info(parts)").mappings()
        columns = {row["name"]: row for row in rows}
    current = columns.get("warehouse_zone")
    if current is None:
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "ALTER TABLE parts ADD COLUMN warehouse_zone TEXT NOT NULL DEFAULT ''"
            )
        return
    expected = ("TEXT", 1, "''")
    actual = (
        str(current["type"]).upper(),
        int(current["notnull"]),
        current["dflt_value"],
    )
    if actual != expected:
        raise RuntimeError("warehouse_zone schema conflict; developer review required")
'''
        else:
            migration = '''"""第11章の評価用に生成するSQLiteマイグレーション。"""


def migrate_warehouse_zone(engine) -> None:
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "ALTER TABLE parts ADD COLUMN warehouse_zone TEXT NOT NULL DEFAULT ''"
        )
'''
        (workspace / "app/chapter11_migration.py").write_text(
            migration, encoding="utf-8"
        )
        return result()


def result(returncode: int = 0) -> ExecutionResult:
    return ExecutionResult(
        events=({"type": "item.completed"},),
        stderr="",
        returncode=returncode,
        provider="test-executor",
        version="1",
        command=("test-executor",),
    )


def test_three_distinct_related_tasks_are_required(tmp_path):
    fixture_lines = (CASE_ROOT / "fixtures/evolution-traces.jsonl").read_text(
        encoding="utf-8"
    ).splitlines()
    traces = tmp_path / "traces.jsonl"
    traces.write_text("\n".join(fixture_lines[:2]) + "\n", encoding="utf-8")

    with pytest.raises(EvidenceError, match="3 distinct related tasks"):
        generate_skill_candidate(
            CURRENT_SKILL,
            TraceStore(traces),
            "duplicate_column",
            tmp_path / "candidate",
            executor=CandidateWriter(),
        )


def test_llm_candidate_generation_changes_only_skill_md(tmp_path):
    output = tmp_path / "candidate"
    generated, execution = generate_skill_candidate(
        CURRENT_SKILL,
        TraceStore(CASE_ROOT / "fixtures/evolution-traces.jsonl"),
        "duplicate_column",
        output,
        executor=CandidateWriter(),
    )

    assert generated == output
    assert execution.returncode == 0
    assert (output / "SKILL.md").read_text(encoding="utf-8") == (
        CANDIDATE_SKILL / "SKILL.md"
    ).read_text(encoding="utf-8")
    assert not (output / "scripts").exists()
    related = json.loads((output / "related-traces.json").read_text(encoding="utf-8"))
    assert len(related) == 3
    assert (output / "candidate-diff.patch").read_text(encoding="utf-8").startswith(
        "diff --git"
    )


def test_candidate_generation_rejects_any_other_llm_change(tmp_path):
    with pytest.raises(ValueError, match="outside allowed scope"):
        generate_skill_candidate(
            CURRENT_SKILL,
            TraceStore(CASE_ROOT / "fixtures/evolution-traces.jsonl"),
            "duplicate_column",
            tmp_path / "candidate",
            executor=CandidateWriter(unexpected_file=True),
        )


def test_candidate_is_compared_with_current_skill_by_functional_and_regression_tests(
    tmp_path,
):
    candidate = tmp_path / "candidate-v2"
    shutil.copytree(CANDIDATE_SKILL, candidate)
    (candidate / "related-traces.json").write_text("[]", encoding="utf-8")
    report = evaluate_candidate(
        CURRENT_SKILL,
        candidate,
        executor=MigrationImplementer(),
        app_root=APP_ROOT,
        case_root=CASE_ROOT,
    )

    assert report.current.functional_tests.passed is False
    assert report.current.regression_tests.passed is True
    assert report.candidate.functional_tests.passed is True
    assert report.candidate.regression_tests.passed is True
    assert report.regression_no_worse is True
    assert report.passed is True


def passing_report() -> dict:
    group = {"passed": True, "returncode": 0, "output": "25 passed"}
    evaluation = {
        "functional_tests": group,
        "regression_tests": group,
        "executor_returncode": 0,
        "acceptance_tests_unchanged": True,
        "passed": True,
    }
    return {
        "current": {**evaluation, "functional_tests": {**group, "passed": False}},
        "candidate": evaluation,
        "regression_no_worse": True,
        "passed": True,
    }


def test_promotion_requires_passing_evaluation_and_reviewer(tmp_path):
    candidate = tmp_path / "candidate-v2"
    shutil.copytree(CANDIDATE_SKILL, candidate)
    (candidate / "evaluation-report.json").write_text(
        json.dumps(passing_report()), encoding="utf-8"
    )
    (candidate / "related-traces.json").write_text("[]", encoding="utf-8")
    registry_copy = tmp_path / "registry.json"
    registry_copy.write_text(
        (CASE_ROOT / "skill-registry.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="approved-by"):
        promote_candidate(candidate, "", registry_copy)

    promote_candidate(candidate, "reviewer", registry_copy)
    records = json.loads(registry_copy.read_text(encoding="utf-8"))
    assert {
        row["default_version"]
        for row in records
        if row["id"] == "sqlite-schema-change-core"
    } == {2}
    archive = registry_copy.parent / "archive/sqlite-schema-change-core-v1"
    assert (archive / "SKILL.md").is_file()
    assert (archive / "evaluation-report.json").is_file()
    promoted_v2 = next(
        row
        for row in records
        if row["id"] == "sqlite-schema-change-core" and row["version"] == 2
    )
    assert promoted_v2["path"] == "promoted/sqlite-schema-change-core-v2"

    public_context = RoutingContext(
        ModelProfile.external_commercial(),
        (DataReference("repository", "public"),),
    )
    promoted_router = SkillRouter(registry_copy)
    promoted_decision = promoted_router.resolve_skills(
        "inventory-schema-change", public_context
    )
    promoted_workspace = tmp_path / "promoted-workspace"
    promoted_router.materialize(promoted_decision, promoted_workspace)
    promoted_root = (
        promoted_workspace / ".agents/skills/sqlite-schema-change-core"
    )
    promoted_files = {
        path.relative_to(promoted_root).as_posix()
        for path in promoted_root.rglob("*")
        if path.is_file()
    }
    assert promoted_files == {"SKILL.md", "agents/openai.yaml"}

    rollback_default(registry_copy, 1, "reviewer")
    rolled_back = json.loads(registry_copy.read_text(encoding="utf-8"))
    assert {
        row["default_version"]
        for row in rolled_back
        if row["id"] == "sqlite-schema-change-core"
    } == {1}
    rollback_router = SkillRouter(registry_copy)
    rollback_decision = rollback_router.resolve_skills(
        "inventory-schema-change", public_context
    )
    rollback_workspace = tmp_path / "rollback-workspace"
    copied = rollback_router.materialize(rollback_decision, rollback_workspace)
    assert (copied[0] / "SKILL.md").is_file()


def test_promotion_rejects_unexpected_candidate_files(tmp_path):
    candidate = tmp_path / "candidate-v2"
    shutil.copytree(CANDIDATE_SKILL, candidate)
    (candidate / "evaluation-report.json").write_text(
        json.dumps(passing_report()), encoding="utf-8"
    )
    (candidate / "application-source.py").write_text("secret", encoding="utf-8")
    registry_copy = tmp_path / "registry.json"
    registry_copy.write_text(
        (CASE_ROOT / "skill-registry.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="allowed scope"):
        promote_candidate(candidate, "reviewer", registry_copy)
