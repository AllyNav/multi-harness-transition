#!/usr/bin/env python3
"""CLI entrypoint to run the Harness Shift ablation & benchmark suite locally or on Colab."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Set, Tuple

from .conditions import ABLATION_CONDITIONS
from .metrics import summarize_by_condition
from .models import GeminiBackend, MockModelBackend, ModelBackend, OpenAICompatBackend
from .report import render_markdown_table, write_eval_artifacts
from .runner import TrialResult, run_trial
from .tasks import get_tasks


def _build_backend(args: argparse.Namespace) -> ModelBackend:
    if args.provider == "mock":
        return MockModelBackend()
    if args.provider == "gemini":
        return GeminiBackend(model_name=args.model, api_key=args.api_key)
    if args.provider == "openai":
        return OpenAICompatBackend(
            model_name=args.model,
            api_key=args.api_key,
            base_url=args.base_url,
        )
    raise ValueError(f"Unsupported provider: {args.provider}")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Run Harness Shift research evaluation & ablations.")
    p.add_argument(
        "--provider",
        choices=["mock", "gemini", "openai"],
        default="mock",
        help="Model provider (use 'openai' with --base-url for local Colab vLLM servers).",
    )
    p.add_argument("--model", default="gemini-2.5-flash", help="Model name/ID.")
    p.add_argument("--api-key", default=None, help="API key (falls back to env var).")
    p.add_argument(
        "--base-url",
        default="https://api.openai.com/v1",
        help="Base URL for OpenAI-compatible or local vLLM endpoint.",
    )
    p.add_argument(
        "--conditions",
        nargs="+",
        default=list(ABLATION_CONDITIONS),
        choices=list(ABLATION_CONDITIONS),
        help="Ablation conditions to evaluate.",
    )
    p.add_argument(
        "--harness",
        default="codex-cli",
        help="Target harness for C1..C4 (e.g., claude-code, codex-cli, cursor-agent, aider, devin-swe).",
    )
    p.add_argument(
        "--harnesses",
        nargs="+",
        default=None,
        help="Optional list of target harnesses to sweep (overrides --harness for cross-harness studies).",
    )
    p.add_argument(
        "--tasks",
        nargs="*",
        default=None,
        help="Optional subset of task IDs (or 'core5' / 'full15' / 'hard5' / 'all20').",
    )
    p.add_argument(
        "--swebench-jsonl",
        default=None,
        help="Optional path to a local SWE-bench Lite/Verified JSONL file (overrides --tasks).",
    )
    p.add_argument(
        "--swebench-hf",
        default=None,
        help="Optional HuggingFace dataset ID (e.g., 'princeton-nlp/SWE-bench_Verified'; overrides --tasks).",
    )
    p.add_argument("--swebench-limit", type=int, default=10, help="Max SWE-bench instances to evaluate.")
    p.add_argument(
        "--swebench-repos",
        nargs="*",
        default=None,
        help="Optional repo allowlist for SWE-bench (e.g., pytest-dev/pytest pallets/flask).",
    )
    p.add_argument("--max-turns", type=int, default=24, help="Max agent turns per trial.")
    p.add_argument(
        "--explore-cap",
        type=int,
        default=5,
        help="Max exploration turns in C5_adaptive before auto-switching to implementation (0=unbounded).",
    )
    p.add_argument("--temperature", type=float, default=0.0, help="Sampling temperature.")
    p.add_argument(
        "--output-dir",
        default="eval_results",
        help="Directory to save JSONL trajectories, summary.json, report.md, and table_ablation.tex.",
    )
    p.add_argument(
        "--resume",
        action="store_true",
        help="Resume from existing trajectories.jsonl in --output-dir, skipping completed trials.",
    )
    args = p.parse_args(argv)

    if args.swebench_jsonl:
        from .swebench_loader import load_swebench_jsonl

        tasks = load_swebench_jsonl(
            Path(args.swebench_jsonl), limit=args.swebench_limit, repos=args.swebench_repos
        )
    elif args.swebench_hf:
        from .swebench_loader import load_swebench_hf

        tasks = load_swebench_hf(
            dataset_name=args.swebench_hf, limit=args.swebench_limit, repos=args.swebench_repos
        )
    else:
        tasks = get_tasks(args.tasks)
    target_harnesses = list(args.harnesses) if args.harnesses else [args.harness]
    output_dir = Path(args.output_dir)
    trials: List[TrialResult] = []
    completed_keys: Set[Tuple[str, str, str]] = set()
    errors: List[str] = []

    traj_file = output_dir / "trajectories.jsonl"
    if args.resume and traj_file.is_file():
        for raw_line in traj_file.read_text(encoding="utf-8").splitlines():
            raw_line = raw_line.strip()
            if not raw_line:
                continue
            try:
                loaded = TrialResult.from_dict(json.loads(raw_line))
                key = (loaded.condition_id, loaded.target_harness, loaded.task_id)
                if key not in completed_keys:
                    trials.append(loaded)
                    completed_keys.add(key)
            except Exception as exc:
                print(f"[eval] Warning: skipped malformed checkpoint line: {exc}", file=sys.stderr)
        if trials:
            print(f"[eval] Resumed {len(trials)} completed trial(s) from {traj_file}")

    total_planned = len(args.conditions) * len(target_harnesses) * len(tasks)
    step_idx = 0
    try:
        for cond in args.conditions:
            for harness_id in target_harnesses:
                eff_harness = (
                    "native"
                    if cond == "C0_native"
                    else ("adaptive" if cond == "C5_adaptive" else harness_id)
                )
                for task in tasks:
                    step_idx += 1
                    if (cond, eff_harness, task.task_id) in completed_keys:
                        print(
                            f"[eval {step_idx}/{total_planned}] Skipping {cond} | harness={eff_harness} | task={task.task_id} (already completed)"
                        )
                        continue
                    print(
                        f"[eval {step_idx}/{total_planned}] Running {cond} | harness={harness_id} | task={task.task_id} ..."
                    )
                    try:
                        backend = _build_backend(args)
                        res = run_trial(
                            task=task,
                            condition_id=cond,
                            target_harness=harness_id,
                            backend=backend,
                            max_turns=args.max_turns,
                            temperature=args.temperature,
                            explore_cap_turns=args.explore_cap,
                        )
                    except Exception as exc:
                        msg = f"{cond}/{harness_id}/{task.task_id}: {exc}"
                        errors.append(msg)
                        print(f"       -> ERROR: {exc}", file=sys.stderr)
                        err_low = str(exc).lower()
                        if "http 429" in err_low and ("per day" in err_low or "resource_exhausted" in err_low):
                            print(
                                "[eval] Daily API quota reached; stopping early and saving completed trials. "
                                "Re-run with --resume once quota resets.",
                                file=sys.stderr,
                            )
                            raise KeyboardInterrupt("quota_exhausted") from exc
                        continue

                    status = "PASS" if res.passed else "FAIL"
                    print(
                        f"       -> {status} | {res.wall_seconds:.1f}s | turns={res.total_turns} | "
                        f"diff={res.diff_lines}L | nudges={res.stop_gate_nudges} | transitions={res.harness_transitions}"
                    )
                    trials.append(res)
                    completed_keys.add((res.condition_id, res.target_harness, res.task_id))
                    # Checkpoint artifacts incrementally so summary.json always reflects completed trials
                    write_eval_artifacts(trials, output_dir)
    finally:
        if trials:
            paths = write_eval_artifacts(trials, output_dir)

    if not trials:
        print(
            "[eval] No trials completed successfully; summary.json was not written.",
            file=sys.stderr,
        )
        return 1

    summaries = summarize_by_condition(trials)
    print("\n" + render_markdown_table(summaries) + "\n")
    paths = write_eval_artifacts(trials, output_dir)
    print("Artifacts written:")
    for k, v in paths.items():
        print(f"  - {k}: {v}")
    if errors:
        print(f"\nCompleted with {len(errors)} trial error(s):", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
