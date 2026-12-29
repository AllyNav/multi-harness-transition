"""Optional SWE-bench Lite / Verified task loader for non-saturated evaluation.

Loads SWE-bench instances from either a local JSONL file or HuggingFace `datasets`
(`princeton-nlp/SWE-bench_Verified` or `princeton-nlp/SWE-bench_Lite`) into
isolated git-clone sandboxes compatible with `eval.runner.run_trial`.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .sandbox import ToolResult, TrialSandbox
from .tasks import EvalTask


@dataclass(frozen=True)
class SWEBenchInstance:
    instance_id: str
    repo: str
    base_commit: str
    problem_statement: str
    test_patch: str
    fail_to_pass: List[str]
    pass_to_pass: List[str]
    patch: str = ""


def _parse_test_list(raw: object) -> List[str]:
    if isinstance(raw, list):
        return [str(x) for x in raw]
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                return [str(x) for x in parsed]
        except Exception:
            return [raw.strip()]
    return []


def load_swebench_jsonl(
    path: Path,
    limit: Optional[int] = None,
    repos: Optional[List[str]] = None,
) -> List[EvalTask]:
    """Load SWE-bench instances from a local JSONL file into EvalTask objects."""
    repo_filter = set(repos or [])
    tasks: List[EvalTask] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        row = json.loads(line)
        repo = str(row.get("repo", ""))
        if repo_filter and repo not in repo_filter:
            continue
        tasks.append(_row_to_eval_task(row))
        if limit and len(tasks) >= limit:
            break
    return tasks


def load_swebench_hf(
    dataset_name: str = "princeton-nlp/SWE-bench_Verified",
    split: str = "test",
    limit: int = 10,
    repos: Optional[List[str]] = None,
) -> List[EvalTask]:
    """Load SWE-bench instances from HuggingFace `datasets` (requires `pip install datasets`)."""
    try:
        from datasets import load_dataset  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "HuggingFace `datasets` is required for --swebench-hf. Install with `pip install datasets`."
        ) from exc

    ds = load_dataset(dataset_name, split=split)
    repo_filter = set(repos or [])
    tasks: List[EvalTask] = []
    for row in ds:
        repo = str(row.get("repo", ""))
        if repo_filter and repo not in repo_filter:
            continue
        tasks.append(_row_to_eval_task(dict(row)))
        if limit and len(tasks) >= limit:
            break
    return tasks


def _row_to_eval_task(row: Dict[str, object]) -> EvalTask:
    instance_id = str(row["instance_id"])
    repo = str(row["repo"])
    base_commit = str(row["base_commit"])
    problem_statement = str(row.get("problem_statement", "")).strip()
    test_patch = str(row.get("test_patch", ""))
    gold_patch = str(row.get("patch", ""))
    f2p = _parse_test_list(row.get("FAIL_TO_PASS", []))
    p2p = _parse_test_list(row.get("PASS_TO_PASS", []))

    gold_files: List[str] = []
    gold_diff_lines = 0
    for ln in gold_patch.splitlines():
        if ln.startswith("+++ b/"):
            gold_files.append(ln[6:].strip())
        elif (ln.startswith("+") and not ln.startswith("+++")) or (
            ln.startswith("-") and not ln.startswith("---")
        ):
            gold_diff_lines += 1

    prompt = (
        f"You are working in repository `{repo}` checked out at commit `{base_commit}`.\n\n"
        f"Issue description:\n{problem_statement}\n\n"
        "Locate the root cause, implement a minimal fix, and verify with pytest."
    )
    return EvalTask(
        task_id=instance_id,
        category="swebench",
        title=f"{repo} ({instance_id})",
        prompt=prompt,
        initial_files={},
        public_test_cmd="pytest -q",
        hidden_tests={},
        gold_changed_files=sorted(set(gold_files)),
        gold_diff_lines=max(1, gold_diff_lines),
        difficulty="hard",
        metadata={
            "source": "swebench",
            "repo": repo,
            "base_commit": base_commit,
            "test_patch": test_patch,
            "fail_to_pass": json.dumps(f2p),
            "pass_to_pass": json.dumps(p2p),
        },
    )


class SWEBenchSandbox(TrialSandbox):
    """Git-clone sandbox for real SWE-bench tasks with post-hoc `test_patch` grading."""

    def __init__(
        self,
        task: EvalTask,
        repo_cache_dir: Optional[Path] = None,
        command_timeout: int = 120,
    ) -> None:
        self.repo_cache_dir = repo_cache_dir or (Path(tempfile.gettempdir()) / "hs-swebench-cache")
        super().__init__(task=task, command_timeout=command_timeout)

    def _init_repo(self) -> None:
        repo = self.task.metadata["repo"]
        base_commit = self.task.metadata["base_commit"]
        cache_slug = repo.replace("/", "__")
        mirror_dir = self.repo_cache_dir / cache_slug
        self.repo_cache_dir.mkdir(parents=True, exist_ok=True)
        if not mirror_dir.exists():
            subprocess.run(
                ["git", "clone", "--quiet", f"https://github.com/{repo}.git", str(mirror_dir)],
                check=True,
            )
        subprocess.run(
            ["git", "clone", "--quiet", "--shared", str(mirror_dir), str(self.root)],
            check=True,
        )
        subprocess.run(["git", "checkout", "--quiet", base_commit], cwd=self.root, check=True)
        subprocess.run(["git", "config", "user.email", "eval@harness-shift.local"], cwd=self.root, check=True)
        subprocess.run(["git", "config", "user.name", "HarnessEval"], cwd=self.root, check=True)

    def evaluate_hidden_tests(self) -> Tuple[bool, str]:
        test_patch = self.task.metadata.get("test_patch", "")
        f2p = json.loads(self.task.metadata.get("fail_to_pass", "[]"))
        patch_file = self.root / ".hs_hidden_test.patch"
        try:
            if test_patch.strip():
                patch_file.write_text(test_patch, encoding="utf-8")
                apply_res = subprocess.run(
                    ["git", "apply", "--whitespace=nowarn", str(patch_file)],
                    cwd=self.root,
                    capture_output=True,
                    text=True,
                )
                if apply_res.returncode != 0:
                    return False, f"Failed to apply hidden test_patch: {apply_res.stderr}"
            targets = " ".join(f'"{t}"' for t in f2p) if f2p else ""
            cmd = f'"{sys.executable}" -m pytest -q {targets}'.strip()
            res: ToolResult = self.run_command(cmd)
            return res.ok, res.output
        finally:
            patch_file.unlink(missing_ok=True)
            if test_patch.strip():
                subprocess.run(["git", "checkout", "--", "."], cwd=self.root, check=False)
