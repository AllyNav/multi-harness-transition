#!/usr/bin/env python3
"""Build a strictly double-anonymous ASE 2027 replication artifact archive.

Packages source code, hooks, 7-Axis playbooks, evaluation harness, unit tests,
and raw result summaries WITHOUT `.git/`, `__pycache__/`, author names,
affiliations, repository URLs, or Zenodo DOIs, then runs an automated
zero-leak audit over every file in the resulting ZIP archive.
"""

from __future__ import annotations

import argparse
import re
import sys
import zipfile
from pathlib import Path
from typing import Iterable, List, Tuple

REPO_ROOT = Path(__file__).resolve().parents[1]

INCLUDE_PATHS = [
    "README.md",
    "LICENSE",
    "hooks.json",
    "hooks",
    "rules",
    "skills",
    "eval",
    "tests",
    "paper/results",
]

SKIP_DIR_NAMES = {".git", "__pycache__", ".pytest_cache", ".venv", "eval_results"}
SKIP_SUFFIXES = {".pyc", ".pyo", ".pdf", ".gz", ".zip", ".aux", ".bbl", ".blg", ".log", ".out"}

FORBIDDEN_TOKENS = [
    "arunav",
    "ghosh",
    "allynav",
    "madras",
    "22f3001699",
    "24910382",
    "24918702",
    "multi-harness-transition",
    "antigravity-harness-shift",
    "iitm.ac.in",
]

SCRUB_RULES: List[Tuple[re.Pattern[str], str]] = [
    (re.compile(r"https?://colab\.research\.google\.com/github/AllyNav/[^\s)\"]+", re.I),
     "https://anonymous.example.invalid/colab_eval.ipynb"),
    (re.compile(r"https?://github\.com/AllyNav/multi-harness-transition(\.git)?(/[^\s)\"]*)?", re.I),
     "https://anonymous.example.invalid/harness-shift-anon"),
    (re.compile(r"https?://doi\.org/10\.5281/zenodo\.\d+", re.I),
     "https://anonymous.example.invalid/zenodo-redacted"),
    (re.compile(r"https?://zenodo\.org/badge/DOI/10\.5281/zenodo\.\d+\.svg", re.I),
     "https://anonymous.example.invalid/badge.svg"),
    (re.compile(r"https?://img\.shields\.io/badge/Paper%20DOI[^\s)\"]+", re.I),
     "https://anonymous.example.invalid/paper-badge.svg"),
    (re.compile(r"10\.5281/zenodo\.\d+", re.I), "10.5281/zenodo.ANONYMIZED"),
    (re.compile(r"22f3001699@ds\.study\.iitm\.ac\.in", re.I), "anonymous@submission.invalid"),
    (re.compile(r"Indian Institute of Technology Madras", re.I), "Anonymous Institution"),
    (re.compile(r"Arunav\s+Ghosh", re.I), "Anonymous Author(s)"),
    (re.compile(r"ghosh2026harnessshift_(paper|code)", re.I), r"anon2026harnessshift_\1"),
    (re.compile(r"AllyNav", re.I), "anonymous-org"),
    (re.compile(r"multi-harness-transition", re.I), "harness-shift-anon"),
    (re.compile(r"antigravity-harness-shift", re.I), "harness-shift-anon"),
]


def _iter_source_files(repo_root: Path) -> Iterable[Path]:
    for rel in INCLUDE_PATHS:
        p = repo_root / rel
        if not p.exists():
            continue
        if p.is_file():
            yield p
        elif p.is_dir():
            for child in sorted(p.rglob("*")):
                if any(part in SKIP_DIR_NAMES for part in child.parts):
                    continue
                if child.is_file() and child.suffix.lower() not in SKIP_SUFFIXES:
                    yield child


def _scrub_text(text: str) -> str:
    out = text
    for pattern, repl in SCRUB_RULES:
        out = pattern.sub(repl, out)
    return out


def build_archive(output_path: Path, repo_root: Path = REPO_ROOT) -> Tuple[int, List[str]]:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    file_count = 0
    leaks: List[str] = []

    with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for src in _iter_source_files(repo_root):
            rel_path = src.relative_to(repo_root).as_posix()
            arcname = f"harness-shift-anon/{rel_path}"
            raw_bytes = src.read_bytes()
            try:
                text = raw_bytes.decode("utf-8")
                cleaned = _scrub_text(text)
                lowered = cleaned.lower()
                for tok in FORBIDDEN_TOKENS:
                    if tok in lowered:
                        leaks.append(f"{rel_path}: contains '{tok}'")
                data = cleaned.encode("utf-8")
            except UnicodeDecodeError:
                data = raw_bytes
            zf.writestr(arcname, data)
            file_count += 1

    if leaks:
        output_path.unlink(missing_ok=True)
    return file_count, leaks


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build double-anonymous ASE 2027 replication zip.")
    parser.add_argument(
        "--output",
        default=str(REPO_ROOT / "paper" / "ase2027_anon_artifact.zip"),
        help="Destination zip path.",
    )
    args = parser.parse_args(argv)
    out_path = Path(args.output).resolve()
    count, leaks = build_archive(out_path)
    if leaks:
        print("FAIL: Double-anonymous leaks detected in replication artifact:", file=sys.stderr)
        for item in leaks:
            print(f"  - {item}", file=sys.stderr)
        return 1
    size_kb = out_path.stat().st_size / 1024.0
    print(f"PASS: Built double-anonymous artifact {out_path} ({count} files, {size_kb:.1f} KB, 0 leaks)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
