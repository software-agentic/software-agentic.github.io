"""Codex CLIの非対話実行とJSONLイベントの分離記録。"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Callable

from .llm_executor import ExecutionResult


TESTED_CODEX_VERSION = "codex-cli 0.146.0-alpha.9.2"


CodexResult = ExecutionResult


class CodexTimeout(RuntimeError):
    def __init__(self, message: str, stdout: str = "", stderr: str = ""):
        super().__init__(message)
        self.stdout = stdout
        self.stderr = stderr


class CodexRunner:
    def __init__(
        self,
        executable: str = "codex",
        run: Callable = subprocess.run,
    ):
        self.executable = executable
        self._run = run

    def version(self) -> str:
        completed = self._run(
            [self.executable, "--version"],
            capture_output=True,
            text=True,
            shell=False,
            timeout=10,
        )
        return completed.stdout.strip() or "unknown"

    def execute(
        self,
        workspace: str | Path,
        prompt: str,
        *,
        timeout: int = 900,
    ) -> CodexResult:
        workspace = Path(workspace).resolve()
        version = self.version()
        command = [
            self.executable,
            "exec",
            "--ephemeral",
            "--sandbox",
            "workspace-write",
            "--json",
            "-C",
            str(workspace),
            prompt,
        ]
        try:
            completed = self._run(
                command,
                cwd=workspace,
                capture_output=True,
                text=True,
                shell=False,
                timeout=timeout,
            )
        except subprocess.TimeoutExpired as error:
            raise CodexTimeout(
                f"Codex timed out after {timeout} seconds",
                stdout=_text(error.output),
                stderr=_text(error.stderr),
            ) from error

        events: list[dict] = []
        for line in completed.stdout.splitlines():
            if not line.strip():
                continue
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError:
                events.append({"type": "unparsed.stdout", "text": line})
        return ExecutionResult(
            events=tuple(events),
            stderr=completed.stderr,
            returncode=completed.returncode,
            provider="codex-cli",
            version=version,
            command=tuple(command),
            tested_version=TESTED_CODEX_VERSION,
        )


def _text(value) -> str:
    if value is None:
        return ""
    return value.decode() if isinstance(value, bytes) else str(value)
