"""LLM実行器の共通インタフェース。"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class ExecutionResult:
    events: tuple[dict, ...]
    stderr: str
    returncode: int
    provider: str
    version: str
    command: tuple[str, ...]
    tested_version: str | None = None

    @property
    def version_warning(self) -> str | None:
        if not self.tested_version or self.version == self.tested_version:
            return None
        return f"tested with {self.tested_version}; current version is {self.version}"

    @property
    def codex_version(self) -> str:
        """旧実行ログとの互換用。新規コードはversionを使う。"""
        return self.version

    def to_dict(self) -> dict:
        return {
            "events": list(self.events),
            "stderr": self.stderr,
            "returncode": self.returncode,
            "provider": self.provider,
            "version": self.version,
            "command": list(self.command),
            "version_warning": self.version_warning,
        }


class LLMExecutor(Protocol):
    def execute(
        self,
        workspace: str | Path,
        prompt: str,
        *,
        timeout: int = 900,
    ) -> ExecutionResult: ...


class OpenAIAPIExecutor:
    """将来のOpenAI API接続用に予約した空実装。"""

    def execute(
        self,
        workspace: str | Path,
        prompt: str,
        *,
        timeout: int = 900,
    ) -> ExecutionResult:
        del workspace, prompt, timeout
        raise NotImplementedError(
            "OpenAI API executor is intentionally not implemented; use CodexRunner"
        )
