from pathlib import Path

from chapter11_case.runtime_extension.workspace import TemporaryDevelopmentWorkspace


CASE_ROOT = Path(__file__).resolve().parents[1]
APP_ROOT = CASE_ROOT.parent


def test_workspace_copies_application_injects_tests_and_leaves_source_unchanged():
    source_model = APP_ROOT / "app/models.py"
    before = source_model.read_bytes()

    with TemporaryDevelopmentWorkspace(APP_ROOT, CASE_ROOT) as workspace:
        assert (workspace.path / "app/models.py").is_file()
        assert (workspace.path / "app/services.py").is_file()
        assert (workspace.path / "app/views/parts.py").is_file()
        assert (workspace.path / "tests/test_supplier_ch11.py").is_file()
        assert not (workspace.path / "chapter11_case").exists()
        (workspace.path / "app/models.py").write_text("temporary", encoding="utf-8")

    assert source_model.read_bytes() == before
    assert not workspace.path.exists()
