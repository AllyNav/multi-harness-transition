"""Isolated per-trial temporary git repository & tool execution sandbox."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .tasks import EvalTask


@dataclass
class ToolResult:
    ok: bool
    output: str
    error: str = ""
    exit_code: int = 0


class TrialSandbox:
    """Spins up a fresh git-initialized workspace for a single evaluation trial."""

    def __init__(self, task: EvalTask, command_timeout: int = 30) -> None:
        self.task = task
        self.command_timeout = command_timeout
        self.root = Path(tempfile.mkdtemp(prefix=f"hs-eval-{task.task_id}-"))
        self._init_repo()

    def _init_repo(self) -> None:
        for rel_path, content in self.task.initial_files.items():
            full = self.root / rel_path
            full.parent.mkdir(parents=True, exist_ok=True)
            full.write_text(content, encoding="utf-8")

        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        subprocess.run(["git", "config", "user.email", "eval@harness-shift.local"], cwd=self.root, check=True)
        subprocess.run(["git", "config", "user.name", "HarnessEval"], cwd=self.root, check=True)
        subprocess.run(["git", "add", "."], cwd=self.root, check=True)
        subprocess.run(["git", "commit", "-q", "-m", "initial"], cwd=self.root, check=True)

    def _safe_path(self, rel_or_abs: str) -> Path:
        p = Path(rel_or_abs)
        if not p.is_absolute():
            p = (self.root / p).resolve()
        else:
            p = p.resolve()
        root_resolved = self.root.resolve()
        if p != root_resolved and root_resolved not in p.parents:
            raise ValueError(f"Path escapes sandbox root: {rel_or_abs}")
        return p

    def read_file(
        self, path: str, start_line: Optional[int] = None, end_line: Optional[int] = None
    ) -> ToolResult:
        try:
            target = self._safe_path(path)
            if not target.is_file():
                return ToolResult(ok=False, output="", error=f"File not found: {path}")
            lines = target.read_text(encoding="utf-8").splitlines()
            s = max(1, int(start_line)) if start_line else 1
            e = min(len(lines), int(end_line)) if end_line else len(lines)
            numbered = [f"{idx}: {lines[idx - 1]}" for idx in range(s, e + 1)]
            return ToolResult(ok=True, output="\n".join(numbered))
        except Exception as exc:
            return ToolResult(ok=False, output="", error=str(exc))

    def edit_file(self, path: str, target_text: str, replacement: str) -> ToolResult:
        try:
            target = self._safe_path(path)
            if not target.is_file():
                return ToolResult(ok=False, output="", error=f"File not found: {path}")
            text = target.read_text(encoding="utf-8")
            if target_text not in text:
                return ToolResult(ok=False, output="", error="Target text not found in file.")
            updated = text.replace(target_text, replacement)
            target.write_text(updated, encoding="utf-8")
            return ToolResult(ok=True, output=f"Updated {path}")
        except Exception as exc:
            return ToolResult(ok=False, output="", error=str(exc))

    def write_file(self, path: str, content: str, overwrite: bool = True) -> ToolResult:
        try:
            target = self._safe_path(path)
            if target.exists() and not overwrite:
                return ToolResult(ok=False, output="", error=f"File already exists: {path}")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8")
            return ToolResult(ok=True, output=f"Wrote {path}")
        except Exception as exc:
            return ToolResult(ok=False, output="", error=str(exc))

    def run_command(self, cmd: str) -> ToolResult:
        try:
            exec_cmd = cmd
            if os.name == "nt":
                # On Windows, `python3` often invokes the MS Store stub or fails;
                # normalize leading/chained `python3 ` invocations to sys.executable.
                py_exe = f'"{sys.executable}"'
                exec_cmd = re.sub(
                    r'(^|[;&|]\s*)python3(?=\s|$)',
                    lambda m: f"{m.group(1)}{py_exe}",
                    exec_cmd,
                )
            proc = subprocess.run(
                exec_cmd,
                shell=True,
                cwd=self.root,
                capture_output=True,
                text=True,
                timeout=self.command_timeout,
            )
            combined = (proc.stdout or "") + (("\n" + proc.stderr) if proc.stderr else "")
            combined = combined.strip()[:8000]
            return ToolResult(
                ok=(proc.returncode == 0),
                output=combined,
                error="" if proc.returncode == 0 else f"exit_code={proc.returncode}",
                exit_code=proc.returncode,
            )
        except subprocess.TimeoutExpired:
            return ToolResult(ok=False, output="", error="Command timed out", exit_code=124)
        except Exception as exc:
            return ToolResult(ok=False, output="", error=str(exc), exit_code=1)

    def git_diff_stats(self) -> Tuple[List[str], int]:
        """Return (changed_relative_files, total_added_plus_deleted_lines)."""
        names_proc = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=self.root,
            capture_output=True,
            text=True,
        )
        changed_files: List[str] = []
        for line in names_proc.stdout.splitlines():
            if len(line) >= 4:
                changed_files.append(line[3:].strip())

        diff_proc = subprocess.run(
            ["git", "diff", "--numstat"],
            cwd=self.root,
            capture_output=True,
            text=True,
        )
        total_lines = 0
        for line in diff_proc.stdout.splitlines():
            parts = line.split("\t")
            if len(parts) >= 2 and parts[0].isdigit() and parts[1].isdigit():
                total_lines += int(parts[0]) + int(parts[1])
        return sorted(set(changed_files)), total_lines

    def evaluate_hidden_tests(self) -> Tuple[bool, str]:
        """Inject hidden ground-truth tests and run unittest to grade Pass@1."""
        written: List[Path] = []
        try:
            for rel_path, content in self.task.hidden_tests.items():
                full = self._safe_path(rel_path)
                full.parent.mkdir(parents=True, exist_ok=True)
                full.write_text(content, encoding="utf-8")
                written.append(full)

            res = self.run_command(f'"{sys.executable}" -m unittest discover -s tests -v')
            return res.ok, res.output
        finally:
            for p in written:
                try:
                    p.unlink(missing_ok=True)
                except OSError:
                    pass

    def cleanup(self) -> None:
        shutil.rmtree(self.root, ignore_errors=True)
