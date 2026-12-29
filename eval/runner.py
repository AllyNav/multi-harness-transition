"""Controlled agent execution loop & ablation experiment runner."""

from __future__ import annotations

import json
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

REPO_ROOT = Path(__file__).resolve().parents[1]
HOOKS_DIR = REPO_ROOT / "hooks"
if str(HOOKS_DIR) not in sys.path:
    sys.path.insert(0, str(HOOKS_DIR))

import common  # noqa: E402

from .conditions import (
    ConditionConfig,
    build_condition,
    build_handoff_injection,
    load_harness_kernel,
)
from .models import ModelBackend
from .sandbox import TrialSandbox
from .tasks import EvalTask

TOOL_DECLARATIONS: List[Dict[str, Any]] = [
    {
        "name": "read_file",
        "description": "Read a file inside the workspace (optional 1-based StartLine/EndLine).",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "start_line": {"type": "integer"},
                "end_line": {"type": "integer"},
            },
            "required": ["path"],
        },
    },
    {
        "name": "edit_file",
        "description": "Replace an exact target substring in an existing file.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "target": {"type": "string"},
                "replacement": {"type": "string"},
            },
            "required": ["path", "target", "replacement"],
        },
    },
    {
        "name": "write_file",
        "description": "Create or overwrite a file in the workspace.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string"},
                "content": {"type": "string"},
            },
            "required": ["path", "content"],
        },
    },
    {
        "name": "run_command",
        "description": "Execute a shell command in the workspace root (e.g., rg, git diff, unittest).",
        "parameters": {
            "type": "object",
            "properties": {
                "command": {"type": "string"},
            },
            "required": ["command"],
        },
    },
    {
        "name": "update_steps",
        "description": "Update the explicit multi-step checklist.",
        "parameters": {
            "type": "object",
            "properties": {
                "steps": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "title": {"type": "string"},
                            "status": {"type": "string"},
                        },
                        "required": ["title", "status"],
                    },
                }
            },
            "required": ["steps"],
        },
    },
]


@dataclass
class TurnRecord:
    turn: int
    active_harness: str
    prose_tokens: int
    input_tokens: int
    output_tokens: int
    tool_names: List[str] = field(default_factory=list)
    files_read: List[str] = field(default_factory=list)
    files_edited: List[str] = field(default_factory=list)
    ran_verify_cmd: bool = False
    verify_passed: Optional[bool] = None
    dirty_after_turn: bool = False
    stop_gate_triggered: bool = False
    harness_switched_to: Optional[str] = None
    injected_kernel_tokens: int = 0


@dataclass
class TrialResult:
    task_id: str
    condition_id: str
    target_harness: str
    model_name: str
    passed: bool
    hidden_test_output: str
    changed_files: List[str]
    gold_changed_files: List[str]
    diff_lines: int
    gold_diff_lines: int
    total_turns: int
    total_tool_calls: int
    total_input_tokens: int
    total_output_tokens: int
    wall_seconds: float
    stop_gate_nudges: int
    harness_transitions: List[str]
    turns: List[TurnRecord]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "TrialResult":
        turns_raw = data.get("turns") or []
        turns = [TurnRecord(**t) for t in turns_raw]
        return cls(
            task_id=str(data["task_id"]),
            condition_id=str(data["condition_id"]),
            target_harness=str(data["target_harness"]),
            model_name=str(data.get("model_name", "unknown")),
            passed=bool(data["passed"]),
            hidden_test_output=str(data.get("hidden_test_output", "")),
            changed_files=list(data.get("changed_files") or []),
            gold_changed_files=list(data.get("gold_changed_files") or []),
            diff_lines=int(data.get("diff_lines", 0)),
            gold_diff_lines=int(data.get("gold_diff_lines", 1)),
            total_turns=int(data.get("total_turns", len(turns))),
            total_tool_calls=int(data.get("total_tool_calls", 0)),
            total_input_tokens=int(data.get("total_input_tokens", 0)),
            total_output_tokens=int(data.get("total_output_tokens", 0)),
            wall_seconds=float(data.get("wall_seconds", 0.0)),
            stop_gate_nudges=int(data.get("stop_gate_nudges", 0)),
            harness_transitions=list(data.get("harness_transitions") or []),
            turns=turns,
        )


def run_trial(
    task: EvalTask,
    condition_id: str,
    target_harness: str,
    backend: ModelBackend,
    max_turns: int = 24,
    temperature: float = 0.0,
    explore_cap_turns: int = 5,
) -> TrialResult:
    """Execute one controlled trial of (task, condition, harness) in an isolated git sandbox."""
    cfg: ConditionConfig = build_condition(condition_id, target_harness)
    if task.metadata.get("source") == "swebench":
        from .swebench_loader import SWEBenchSandbox

        sandbox: TrialSandbox = SWEBenchSandbox(task)
    else:
        sandbox = TrialSandbox(task)
    start_ts = time.time()

    active_harness = cfg.target_harness
    dirty_since_verify = False
    modified_files: List[str] = []
    continuation_used = False
    initial_tool_nudge_used = False
    consecutive_verify_failures = 0
    stop_gate_nudges = 0
    harness_transitions: List[str] = []
    pending_transition_msg: Optional[str] = None
    turn_records: List[TurnRecord] = []

    messages: List[Dict[str, Any]] = [
        {"role": "system", "content": cfg.initial_system_prompt},
        {"role": "user", "content": task.prompt},
    ]

    try:
        for turn_idx in range(1, max_turns + 1):
            # --- PreInvocation hook simulation (C1b_persona_hook / C4_full / C5_adaptive) ---
            call_messages = list(messages)
            injected_chars = 0
            if cfg.use_pre_invocation_kernel and active_harness != "native":
                if cfg.condition_id == "C1b_persona_hook":
                    spec = common.resolve_harness_spec(active_harness)
                    dname = spec["display_name"] if spec else active_harness
                    kernel_msg = f"[REMINDER] Act like {dname} when solving this coding task."
                elif pending_transition_msg:
                    kernel_msg = pending_transition_msg
                    pending_transition_msg = None
                else:
                    kernel_msg = load_harness_kernel(active_harness)
                injected_chars = len(kernel_msg)
                # Inject at the recency edge to counteract attention decay
                call_messages.append({"role": "system", "content": kernel_msg})

            resp = backend.generate(call_messages, TOOL_DECLARATIONS, temperature=temperature)
            prose_tokens = max(0, len(resp.content) // 4) if resp.content else 0

            # Append assistant message to persistent trajectory
            assistant_msg: Dict[str, Any] = {"role": "assistant", "content": resp.content}
            if resp.tool_calls:
                assistant_msg["tool_calls"] = [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {"name": tc.name, "arguments": json.dumps(tc.arguments)},
                        **(
                            {"thought_signature": tc.thought_signature}
                            if tc.thought_signature
                            else {}
                        ),
                    }
                    for tc in resp.tool_calls
                ]
            messages.append(assistant_msg)

            rec = TurnRecord(
                turn=turn_idx,
                active_harness=active_harness,
                prose_tokens=prose_tokens,
                input_tokens=resp.input_tokens,
                output_tokens=resp.output_tokens,
                injected_kernel_tokens=(max(1, injected_chars // 4) if injected_chars else 0),
            )

            # --- No tool calls -> Turn-1 zero-action guard + Stop hook check ---
            if not resp.tool_calls:
                total_tools_so_far = sum(len(t.tool_names) for t in turn_records)
                if total_tools_so_far == 0 and not initial_tool_nudge_used:
                    initial_tool_nudge_used = True
                    rec.dirty_after_turn = dirty_since_verify
                    turn_records.append(rec)
                    messages.append(
                        {
                            "role": "user",
                            "content": (
                                "Proceed now by calling the workspace tools (`read_file`, "
                                "`run_command`, `edit_file`, `write_file`) to inspect the files, "
                                "apply the fix, and run the tests."
                            ),
                        }
                    )
                    continue

                should_nudge = (
                    cfg.use_stop_verification_gate
                    and cfg.strictness == "strict"
                    and dirty_since_verify
                    and not continuation_used
                )
                if should_nudge:
                    continuation_used = True
                    stop_gate_nudges += 1
                    rec.stop_gate_triggered = True
                    rec.dirty_after_turn = dirty_since_verify
                    turn_records.append(rec)
                    sample = ", ".join(Path(f).name for f in modified_files[-5:])
                    messages.append(
                        {
                            "role": "user",
                            "content": (
                                f"[harness-shift:{active_harness} verification gate] Code files "
                                f"were modified ({sample}) with no subsequent test, lint, or "
                                "typecheck command detected. Run the relevant verification "
                                "command before finishing."
                            ),
                        }
                    )
                    continue

                rec.dirty_after_turn = dirty_since_verify
                turn_records.append(rec)
                break

            # --- Execute tool calls + PostToolUse taint tracking ---
            for tc in resp.tool_calls:
                tname = tc.name.lower()
                args = tc.arguments
                rec.tool_names.append(tname)

                if tname == "read_file":
                    path = str(args.get("path") or args.get("Path") or args.get("file_path") or "")
                    res = sandbox.read_file(
                        path,
                        args.get("start_line") or args.get("StartLine"),
                        args.get("end_line") or args.get("EndLine"),
                    )
                    if res.ok and path:
                        rec.files_read.append(path)
                elif tname == "edit_file":
                    path = str(args.get("path") or args.get("Path") or args.get("file_path") or "")
                    target_val = args.get("target")
                    if target_val is None:
                        target_val = args.get("Target", args.get("old_string", ""))
                    repl_val = args.get("replacement")
                    if repl_val is None:
                        repl_val = args.get("Replacement", args.get("new_string", ""))
                    res = sandbox.edit_file(path, str(target_val), str(repl_val))
                    if res.ok and path:
                        rec.files_edited.append(path)
                        dirty_since_verify = True
                        if path not in modified_files:
                            modified_files.append(path)
                elif tname == "write_file":
                    path = str(args.get("path") or args.get("Path") or args.get("file_path") or "")
                    content_val = args.get("content")
                    if content_val is None:
                        content_val = args.get("Content", "")
                    res = sandbox.write_file(path, str(content_val))
                    if res.ok and path:
                        rec.files_edited.append(path)
                        dirty_since_verify = True
                        if path not in modified_files:
                            modified_files.append(path)
                elif tname == "run_command":
                    cmd = str(
                        args.get("command")
                        or args.get("CommandLine")
                        or args.get("cmd")
                        or ""
                    )
                    res = sandbox.run_command(cmd)
                    if common.is_verification_command(cmd):
                        rec.ran_verify_cmd = True
                        rec.verify_passed = res.ok
                        if res.ok:
                            dirty_since_verify = False
                            consecutive_verify_failures = 0
                        else:
                            consecutive_verify_failures += 1
                elif tname == "update_steps":
                    res = type("R", (), {"ok": True, "output": "Steps updated.", "error": ""})()
                else:
                    res = type("R", (), {"ok": False, "output": "", "error": f"Unknown tool: {tname}"})()

                tool_payload = res.output if res.ok else f"ERROR: {res.error}\n{res.output}".strip()
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "name": tc.name,
                        "content": tool_payload,
                    }
                )

            # --- Phase-Adaptive Mid-Trajectory Harness Switching (C5_adaptive) ---
            if cfg.adaptive_switching:
                explore_cap_hit = (
                    active_harness == "claude-code"
                    and explore_cap_turns > 0
                    and turn_idx >= explore_cap_turns
                )
                if active_harness == "claude-code" and (rec.files_edited or explore_cap_hit):
                    prev = active_harness
                    active_harness = "codex-cli"
                    rec.harness_switched_to = active_harness
                    trigger_tag = "edit" if rec.files_edited else f"cap{explore_cap_turns}"
                    harness_transitions.append(f"t{turn_idx}:{prev}->{active_harness}({trigger_tag})")
                    trans_reason = (
                        "Entered implementation phase (first code edit)"
                        if rec.files_edited
                        else (
                            f"Bounded exploration cap reached (turn {turn_idx}/{explore_cap_turns}): "
                            "begin applying targeted code edits and running tests now"
                        )
                    )
                    pending_transition_msg = build_handoff_injection(
                        from_harness=prev,
                        to_harness=active_harness,
                        reason=trans_reason,
                        modified_files=modified_files,
                        dirty_since_verify=dirty_since_verify,
                    )
                elif active_harness != "devin-swe" and consecutive_verify_failures >= 2:
                    prev = active_harness
                    active_harness = "devin-swe"
                    rec.harness_switched_to = active_harness
                    harness_transitions.append(f"t{turn_idx}:{prev}->{active_harness}")
                    pending_transition_msg = build_handoff_injection(
                        from_harness=prev,
                        to_harness=active_harness,
                        reason="2 consecutive verification failures — escalating to repro-first root-cause mode",
                        modified_files=modified_files,
                        dirty_since_verify=dirty_since_verify,
                    )

            rec.dirty_after_turn = dirty_since_verify
            turn_records.append(rec)

        changed_files, diff_lines = sandbox.git_diff_stats()
        passed, hidden_output = sandbox.evaluate_hidden_tests()
        wall_seconds = round(time.time() - start_ts, 3)

        reported_harness = (
            "native"
            if cfg.condition_id == "C0_native"
            else ("adaptive" if cfg.adaptive_switching else target_harness)
        )
        return TrialResult(
            task_id=task.task_id,
            condition_id=cfg.condition_id,
            target_harness=reported_harness,
            model_name=backend.model_name,
            passed=passed,
            hidden_test_output=hidden_output[:2000],
            changed_files=changed_files,
            gold_changed_files=list(task.gold_changed_files),
            diff_lines=diff_lines,
            gold_diff_lines=task.gold_diff_lines,
            total_turns=len(turn_records),
            total_tool_calls=sum(len(t.tool_names) for t in turn_records),
            total_input_tokens=sum(t.input_tokens for t in turn_records),
            total_output_tokens=sum(t.output_tokens for t in turn_records),
            wall_seconds=wall_seconds,
            stop_gate_nudges=stop_gate_nudges,
            harness_transitions=harness_transitions,
            turns=turn_records,
        )
    finally:
        sandbox.cleanup()
