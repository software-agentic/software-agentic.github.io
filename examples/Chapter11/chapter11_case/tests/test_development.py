import subprocess
from pathlib import Path

import pytest

from chapter11_case.runtime_extension import development
from chapter11_case.runtime_extension.development import (
    ReconfigurationRequired,
    _prompt,
    run_development_demo,
)
from chapter11_case.runtime_extension.llm_executor import ExecutionResult
from chapter11_case.runtime_extension.router import (
    DataReference,
    ModelProfile,
    RoutingContext,
)


CASE_ROOT = Path(__file__).resolve().parents[1]


class StubExecutor:
    def __init__(self, returncodes: list[int]):
        self.returncodes = iter(returncodes)
        self.prompts: list[str] = []

    def execute(self, workspace, prompt, *, timeout=900):
        del workspace, timeout
        self.prompts.append(prompt)
        return ExecutionResult(
            events=(),
            stderr="",
            returncode=next(self.returncodes),
            provider="test",
            version="test",
            command=("test",),
        )


def _replace(path: Path, old: str, new: str) -> None:
    source = path.read_text(encoding="utf-8")
    assert old in source
    path.write_text(source.replace(old, new), encoding="utf-8")


class SupplierImplementer:
    """新版第6章アプリへ仕入先項目を実装する決定的なテスト実行器。"""

    def execute(self, workspace, prompt, *, timeout=900):
        del prompt, timeout
        workspace = Path(workspace)
        app = workspace / "app"

        _replace(
            app / "models.py",
            '    location = db.Column(db.String(64), nullable=False, default="")\n',
            '    location = db.Column(db.String(64), nullable=False, default="")\n'
            '    supplier = db.Column(\n'
            '        db.String(128), nullable=False, default="", server_default=""\n'
            '    )\n',
        )
        _replace(
            app / "views/parts.py",
            '        "location": (form.get("location") or "").strip(),\n'
            '        "note": (form.get("note") or "").strip(),\n',
            '        "location": (form.get("location") or "").strip(),\n'
            '        "supplier": (form.get("supplier") or "").strip(),\n'
            '        "note": (form.get("note") or "").strip(),\n',
        )
        _replace(
            app / "services.py",
            'CSV_COLUMNS = ["型番", "品名", "カテゴリ", "単価", "発注点", "保管場所", "備考"]',
            'CSV_COLUMNS = [\n'
            '    "型番", "品名", "カテゴリ", "単価", "発注点", "保管場所", "仕入先", "備考"\n'
            ']',
        )
        _replace(
            app / "services.py",
            '["R-1001", "抵抗 10kΩ 1/4W", "抵抗", "5", "100", "A-1-1", "汎用"],',
            '["R-1001", "抵抗 10kΩ 1/4W", "抵抗", "5", "100", "A-1-1", "", "汎用"],',
        )
        _replace(
            app / "services.py",
            '["C-2002", "積層セラミックコンデンサ 0.1uF", "コンデンサ", "8", "50", "A-1-2", ""],',
            '["C-2002", "積層セラミックコンデンサ 0.1uF", "コンデンサ", "8", "50", "A-1-2", "", ""],',
        )
        _replace(
            app / "services.py",
            '        part_number, name, category, unit_price, reorder_point, location, note = (\n',
            '        part_number, name, category, unit_price, reorder_point, location, supplier, note = (\n',
        )
        _replace(
            app / "services.py",
            '                location=location,\n                note=note,\n',
            '                location=location,\n'
            '                supplier=supplier,\n'
            '                note=note,\n',
        )
        _replace(
            app / "templates/parts/form.html",
            "  'location': part.location if part else '',\n  'note': part.note if part else '',\n",
            "  'location': part.location if part else '',\n"
            "  'supplier': part.supplier if part else '',\n"
            "  'note': part.note if part else '',\n",
        )
        _replace(
            app / "templates/parts/form.html",
            '          <div class="col-12">\n'
            '            <label for="note" class="form-label">備考</label>\n',
            '          <div class="col-12 col-md-6">\n'
            '            <label for="supplier" class="form-label">仕入先</label>\n'
            '            <input type="text" class="form-control" id="supplier" name="supplier" value="{{ values[\'supplier\'] }}" />\n'
            '          </div>\n'
            '          <div class="col-12">\n'
            '            <label for="note" class="form-label">備考</label>\n',
        )
        _replace(
            app / "templates/parts/import.html",
            '列は「型番, 品名, カテゴリ, 単価, 発注点, 保管場所, 備考」の順です。',
            '列は「型番, 品名, カテゴリ, 単価, 発注点, 保管場所, 仕入先, 備考」の順です。',
        )
        csv_tests = workspace / "tests/test_csv_import.py"
        source = csv_tests.read_text(encoding="utf-8")
        source = source.replace(
            'HEADER = "型番,品名,カテゴリ,単価,発注点,保管場所,備考"',
            'HEADER = "型番,品名,カテゴリ,単価,発注点,保管場所,仕入先,備考"',
        )
        source = source.replace("A-1-1,汎用", "A-1-1,,汎用")
        source = source.replace("A-1-2,", "A-1-2,,")
        source = source.replace(",A,", ",A,,")
        source = source.replace(",B,", ",B,,")
        source = source.replace('",,,,,,"', '",,,,,,,"')
        csv_tests.write_text(source, encoding="utf-8")

        migration = '''"""仕入先列の軽量SQLiteマイグレーション。"""


def migrate_supplier(engine) -> None:
    with engine.begin() as connection:
        rows = connection.exec_driver_sql("PRAGMA table_info(parts)").mappings()
        columns = {row["name"]: row for row in rows}
    current = columns.get("supplier")
    if current is None:
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "ALTER TABLE parts ADD COLUMN supplier VARCHAR(128) NOT NULL DEFAULT ''"
            )
        return
    actual = (
        str(current["type"]).upper(),
        int(current["notnull"]),
        current["dflt_value"],
    )
    if actual not in {
        ("VARCHAR(128)", 1, "''"),
        ("TEXT", 1, "''"),
    }:
        raise RuntimeError("supplier schema conflict; developer review required")
'''
        (app / "supplier_migration.py").write_text(migration, encoding="utf-8")
        _replace(
            app / "__init__.py",
            "        db.create_all()\n        _ensure_admin(app)\n",
            "        db.create_all()\n"
            "        from .supplier_migration import migrate_supplier\n"
            "        migrate_supplier(db.engine)\n"
            "        _ensure_admin(app)\n",
        )
        return ExecutionResult(
            events=({"type": "item.completed"},),
            stderr="",
            returncode=0,
            provider="test-supplier-implementer",
            version="1",
            command=("test-supplier-implementer",),
        )


def _context(model: ModelProfile, classification: str) -> RoutingContext:
    return RoutingContext(
        model=model,
        referenced_data=(DataReference("repository", classification),),
    )


def _stub_attempt_side_effects(monkeypatch, tmp_path):
    monkeypatch.setattr(
        development,
        "_run_tests",
        lambda workspace: subprocess.CompletedProcess(
            ("pytest",), 0, stdout="", stderr=""
        ),
    )
    monkeypatch.setattr(
        development, "_changed_acceptance_tests", lambda workspace: []
    )
    artifacts = iter(tmp_path / f"artifact-{number}" for number in (1, 2))
    monkeypatch.setattr(
        development, "_save_artifacts", lambda *args, **kwargs: next(artifacts)
    )


def test_development_prompt_leaves_schema_strategy_to_selected_skill():
    prompt = _prompt(["$sqlite-schema-change-core"])

    assert "仕入先" in prompt
    assert "$sqlite-schema-change-core" in prompt
    assert "tests/test_supplier_ch11.py" in prompt
    assert "PRAGMA" not in prompt
    assert "no-op" not in prompt
    assert "衝突" not in prompt


def test_supplier_acceptance_tests_pass_against_refactored_application(
    monkeypatch, tmp_path
):
    artifact = tmp_path / "artifact"
    monkeypatch.setattr(
        development,
        "_save_artifacts",
        lambda *args, **kwargs: artifact,
    )

    result = run_development_demo(
        context=_context(ModelProfile.external_commercial(), "public"),
        attempts=1,
        executor=SupplierImplementer(),
        case_root=CASE_ROOT,
    )

    assert result.success is True
    assert result.test_returncode == 0
    assert result.executor_returncode == 0


def test_internal_model_without_an_executor_stops_before_development():
    context = RoutingContext(
        model=ModelProfile.internal_local(),
        referenced_data=(DataReference("repository", "internal"),),
    )

    with pytest.raises(RuntimeError, match="no executor configured for internal-local"):
        run_development_demo(context=context, attempts=1, case_root=CASE_ROOT)


def test_development_uses_existing_context_when_no_provider_is_given(
    monkeypatch, tmp_path
):
    _stub_attempt_side_effects(monkeypatch, tmp_path)
    executor = StubExecutor([0])

    result = run_development_demo(
        context=_context(ModelProfile.external_commercial(), "public"),
        attempts=1,
        executor=executor,
        case_root=CASE_ROOT,
    )

    assert result.success is True
    assert len(executor.prompts) == 1
    assert "$sqlite-schema-change-core" in executor.prompts[0]
    assert "$inventory-schema-internal" not in executor.prompts[0]


def test_development_reroutes_with_the_current_context_before_each_attempt(
    monkeypatch, tmp_path
):
    _stub_attempt_side_effects(monkeypatch, tmp_path)
    executor = StubExecutor([1, 0])
    registry = CASE_ROOT / "skill-registry.json"
    registry_before = registry.read_text(encoding="utf-8")
    contexts = {
        1: _context(ModelProfile.external_commercial(), "public"),
        2: _context(ModelProfile.internal_local(), "internal"),
    }
    previous_attempts = []

    def context_for_attempt(number, previous):
        previous_attempts.append(previous)
        return contexts[number]

    result = run_development_demo(
        context=contexts[1],
        context_for_attempt=context_for_attempt,
        attempts=2,
        executor=executor,
        case_root=CASE_ROOT,
    )

    assert result.success is True
    assert len(executor.prompts) == 2
    assert "$inventory-schema-internal" not in executor.prompts[0]
    assert "$inventory-schema-internal" in executor.prompts[1]
    assert previous_attempts[0] is None
    assert previous_attempts[1] is not None
    assert previous_attempts[1].success is False
    assert previous_attempts[1].routing_context == contexts[1]
    assert result.routing_context == contexts[2]
    assert [skill.id for skill in result.route_decision.loaded_skills] == [
        "sqlite-schema-change-core",
        "inventory-schema-internal",
    ]
    assert not result.workspace.exists()
    assert registry.read_text(encoding="utf-8") == registry_before


def test_development_stops_before_execution_when_updated_context_is_rejected(
    monkeypatch, tmp_path
):
    _stub_attempt_side_effects(monkeypatch, tmp_path)
    executor = StubExecutor([1])
    external = ModelProfile.external_commercial()
    contexts = {
        1: _context(external, "public"),
        2: _context(external, "internal"),
    }

    def context_for_attempt(number, previous):
        del previous
        return contexts[number]

    with pytest.raises(
        ReconfigurationRequired,
        match="internal data requires an internal model",
    ) as exc:
        run_development_demo(
            context=contexts[1],
            context_for_attempt=context_for_attempt,
            attempts=2,
            executor=executor,
            case_root=CASE_ROOT,
        )

    assert len(executor.prompts) == 1
    assert exc.value.attempt == 2
    assert exc.value.context == contexts[2]
