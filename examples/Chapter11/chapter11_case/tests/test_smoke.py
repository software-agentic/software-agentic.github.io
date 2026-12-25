import json
from pathlib import Path

from chapter11_case.runtime_extension.llm_executor import ExecutionResult
from chapter11_case.runtime_extension.smoke import run_smoke


CASE_ROOT = Path(__file__).resolve().parents[1]


class SmokeWriter:
    def execute(self, workspace, prompt, *, timeout=900):
        del timeout
        workspace = Path(workspace)
        assert "$sqlite-schema-change-core" in prompt
        assert (
            workspace / ".agents/skills/sqlite-schema-change-core/SKILL.md"
        ).is_file()
        (workspace / "smoke-result.json").write_text(
            json.dumps(
                {"status": "ok", "skill": "sqlite-schema-change-core"}
            ),
            encoding="utf-8",
        )
        return ExecutionResult(
            events=({"type": "thread.started"}, {"type": "item.completed"}),
            stderr="",
            returncode=0,
            provider="test-executor",
            version="1",
            command=("test-executor",),
        )


def test_smoke_materializes_skill_validates_output_and_removes_workspace(tmp_path):
    result = run_smoke(
        executor=SmokeWriter(),
        case_root=CASE_ROOT,
        artifact_root=tmp_path,
    )

    assert result.success is True
    assert not result.workspace.exists()
    assert json.loads(
        (result.artifact_dir / "smoke-result.json").read_text(encoding="utf-8")
    ) == {"status": "ok", "skill": "sqlite-schema-change-core"}
    events = (result.artifact_dir / "events.jsonl").read_text(encoding="utf-8")
    assert "thread.started" in events
