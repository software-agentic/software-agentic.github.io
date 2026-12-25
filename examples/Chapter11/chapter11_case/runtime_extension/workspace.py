"""第6章アプリを変更しない一時開発ワークスペース。"""
from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path


class TemporaryDevelopmentWorkspace:
    def __init__(self, app_root: str | Path, case_root: str | Path, keep: bool = False):
        self.app_root = Path(app_root).resolve()
        self.case_root = Path(case_root).resolve()
        self.keep = keep
        self.path = Path()

    def __enter__(self) -> "TemporaryDevelopmentWorkspace":
        self.path = Path(tempfile.mkdtemp(prefix="chapter11-inventory-"))
        self._copy_application()
        fixture = self.case_root / "fixtures/test_supplier_feature.py"
        shutil.copy2(fixture, self.path / "tests/test_supplier_ch11.py")
        self._git("init", "-q")
        self._git("config", "user.email", "chapter11@example.invalid")
        self._git("config", "user.name", "Chapter 11 Demo")
        self._git("add", ".")
        self._git("commit", "-q", "-m", "Temporary Chapter 11 baseline")
        return self

    def __exit__(self, exc_type, exc, traceback):
        if not self.keep and self.path.exists():
            shutil.rmtree(self.path)
        return False

    def _copy_application(self) -> None:
        ignored = shutil.ignore_patterns(
            "chapter11_case", ".git", ".venv", "__pycache__", ".pytest_cache", "*.db"
        )
        for source in self.app_root.iterdir():
            if source.name in {"chapter11_case", ".git", ".venv", "__pycache__", ".pytest_cache"}:
                continue
            target = self.path / source.name
            if source.is_dir():
                shutil.copytree(source, target, ignore=ignored)
            elif not source.name.endswith(".db"):
                shutil.copy2(source, target)

    def _git(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["git", *args],
            cwd=self.path,
            check=True,
            capture_output=True,
            text=True,
            shell=False,
        )
