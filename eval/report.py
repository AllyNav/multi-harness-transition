"""Markdown & publication-ready LaTeX (booktabs) table generators."""

from __future__ import annotations

import json
from pathlib import Path
from typing import List

from .metrics import ConditionSummary, compute_trial_metrics, summarize_by_condition
from .runner import TrialResult


def render_markdown_table(summaries: List[ConditionSummary]) -> str:
    header = (
        "| Condition | Harness | N | Pass@1 | RBW | VBS | Repro-Before-Edit | "
        "Diff Ratio | Mean Prose Tok | Drift Δ | Turns | Stop Nudges |"
    )
    sep = "| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"
    rows = [header, sep]
    for s in summaries:
        rows.append(
            f"| `{s.condition_id}` | `{s.target_harness}` | {s.n_trials} | "
            f"{s.pass_rate * 100:.1f}% | {s.read_before_write_rate * 100:.1f}% | "
            f"{s.verify_before_stop_rate * 100:.1f}% | {s.repro_before_edit_rate * 100:.1f}% | "
            f"{s.mean_diff_ratio:.2f}x | "
            f"{s.mean_prose_tokens:.1f} | {s.mean_prose_drift_delta:+.1f} | "
            f"{s.mean_turns:.1f} | {s.total_stop_nudges} |"
        )
    return "\n".join(rows)


def _tex_escape(text: str) -> str:
    return text.replace("_", "\\_")


def render_latex_table(
    summaries: List[ConditionSummary],
    caption: str = "Ablation results holding the base LLM constant across Harness Shift layers.",
    label: str = "tab:ablation",
) -> str:
    lines = [
        "\\begin{table*}[t]",
        "\\centering",
        "\\small",
        "\\begin{tabular}{llrrrrrr}",
        "\\toprule",
        "Condition & Harness & Pass@1 & RBW & VBS & Diff Ratio & Prose Tok & Drift $\\Delta$ \\\\",
        "\\midrule",
    ]
    for s in summaries:
        lines.append(
            f"{_tex_escape(s.condition_id)} & {_tex_escape(s.target_harness)} & "
            f"{s.pass_rate * 100:.1f}\\% & {s.read_before_write_rate * 100:.1f}\\% & "
            f"{s.verify_before_stop_rate * 100:.1f}\\% & {s.mean_diff_ratio:.2f}$\\times$ & "
            f"{s.mean_prose_tokens:.1f} & {s.mean_prose_drift_delta:+.1f} \\\\"
        )
    lines.extend(
        [
            "\\bottomrule",
            "\\end{tabular}",
            f"\\caption{{{caption}}}",
            f"\\label{{{label}}}",
            "\\end{table*}",
        ]
    )
    return "\n".join(lines)


def write_eval_artifacts(trials: List[TrialResult], output_dir: Path) -> dict[str, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    summaries = summarize_by_condition(trials)

    traj_path = output_dir / "trajectories.jsonl"
    with traj_path.open("w", encoding="utf-8") as fh:
        for tr in trials:
            rec = tr.to_dict()
            rec["metrics"] = compute_trial_metrics(tr).to_dict()
            fh.write(json.dumps(rec) + "\n")

    summary_json = output_dir / "summary.json"
    summary_json.write_text(
        json.dumps([s.to_dict() for s in summaries], indent=2) + "\n",
        encoding="utf-8",
    )

    md_path = output_dir / "report.md"
    md_path.write_text(
        "# Harness Shift Evaluation Report\n\n" + render_markdown_table(summaries) + "\n",
        encoding="utf-8",
    )

    tex_path = output_dir / "table_ablation.tex"
    tex_path.write_text(render_latex_table(summaries) + "\n", encoding="utf-8")

    return {
        "trajectories": traj_path,
        "summary_json": summary_json,
        "report_md": md_path,
        "latex_table": tex_path,
    }
