import json
from pathlib import Path

from chapter11_case.__main__ import main


def test_route_cli_accepts_model_and_repeatable_data_references(capsys):
    returncode = main(
        [
            "route",
            "--model",
            "external-commercial",
            "--reference",
            "repository:public",
            "--reference",
            "test-data:public",
        ]
    )

    payload = json.loads(capsys.readouterr().out)
    assert returncode == 0
    assert payload["loaded_skills"] == ["sqlite-schema-change-core@1"]
    assert payload["error"] is None


def test_route_cli_returns_error_for_external_model_and_internal_data(
    tmp_path, capsys
):
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    returncode = main(
        [
            "route",
            "--model",
            "external-commercial",
            "--reference",
            "repository:internal",
            "--workspace",
            str(workspace),
        ]
    )

    payload = json.loads(capsys.readouterr().out)
    assert returncode == 2
    assert payload["error"] == "internal data requires an internal model"
    assert not (workspace / ".agents/skills").exists()


def test_develop_cli_reports_that_reconfiguration_is_required(capsys):
    returncode = main(
        [
            "develop",
            "--model",
            "external-commercial",
            "--reference",
            "repository:internal",
            "--attempts",
            "1",
        ]
    )

    payload = json.loads(capsys.readouterr().out)
    assert returncode == 2
    assert payload == {
        "success": False,
        "reconfiguration_required": True,
        "attempt": 1,
        "error": "internal data requires an internal model",
    }
