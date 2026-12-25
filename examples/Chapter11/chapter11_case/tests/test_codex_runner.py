import json
import subprocess
from pathlib import Path

import pytest

from chapter11_case.runtime_extension.codex_runner import CodexRunner, CodexTimeout
from chapter11_case.runtime_extension.llm_executor import OpenAIAPIExecutor


def test_runner_uses_argument_array_workspace_write_and_separate_stderr(tmp_path):
    calls = []

    def fake_run(args, **kwargs):
        calls.append((args, kwargs))
        if args[-1] == "--version":
            return subprocess.CompletedProcess(args, 0, "codex-cli 1.2.3\n", "")
        stdout = "\n".join(
            [
                json.dumps({"type": "thread.started", "thread_id": "t1"}),
                json.dumps({"type": "item.completed", "item": {"text": "done"}}),
            ]
        )
        return subprocess.CompletedProcess(args, 0, stdout, "plugin warning\n")

    result = CodexRunner(run=fake_run).execute(tmp_path, "Use $demo-skill.")

    command, kwargs = calls[1]
    assert command == [
        "codex",
        "exec",
        "--ephemeral",
        "--sandbox",
        "workspace-write",
        "--json",
        "-C",
        str(tmp_path),
        "Use $demo-skill.",
    ]
    assert kwargs["cwd"] == tmp_path
    assert kwargs["shell"] is False
    assert result.events[0]["type"] == "thread.started"
    assert result.stderr == "plugin warning\n"
    assert result.codex_version == "codex-cli 1.2.3"


def test_runner_preserves_nonzero_exit_code(tmp_path):
    def fake_run(args, **kwargs):
        if args[-1] == "--version":
            return subprocess.CompletedProcess(args, 0, "codex-cli test\n", "")
        return subprocess.CompletedProcess(args, 7, "", "failed")

    result = CodexRunner(run=fake_run).execute(tmp_path, "task")

    assert result.returncode == 7
    assert result.events == ()
    assert result.stderr == "failed"


def test_runner_reports_timeout_without_hiding_logs(tmp_path):
    def fake_run(args, **kwargs):
        if args[-1] == "--version":
            return subprocess.CompletedProcess(args, 0, "codex-cli test\n", "")
        raise subprocess.TimeoutExpired(args, kwargs["timeout"], output="partial", stderr="late")

    with pytest.raises(CodexTimeout) as exc:
        CodexRunner(run=fake_run).execute(tmp_path, "task", timeout=1)

    assert exc.value.stdout == "partial"
    assert exc.value.stderr == "late"


def test_openai_api_executor_is_an_explicit_empty_interface(tmp_path):
    with pytest.raises(NotImplementedError, match="intentionally not implemented"):
        OpenAIAPIExecutor().execute(tmp_path, "task")
