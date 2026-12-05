#!/usr/bin/env python3
"""Antigravity PostToolUse hook: tracks code edits vs verification + phase-adaptive auto-routing."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402

NON_CODE_EXTENSIONS = {".md", ".txt", ".rst", ".svg", ".png", ".jpg", ".jpeg", ".webp"}


def _is_code_path(path_str: str) -> bool:
    if not path_str:
        return False
    p = Path(path_str)
    parts_lower = {part.lower() for part in p.parts}
    if "brain" in parts_lower or "harness-shift" in str(p).lower():
        if p.name == "state.json":
            return False
    if p.suffix.lower() in NON_CODE_EXTENSIONS:
        return False
    return True


def main() -> None:
    try:
        raw = sys.stdin.read().strip()
        payload = json.loads(raw) if raw else {}
    except Exception:
        print("{}")
        return

    try:
        state = common.load_state()
        conv_id = payload.get("conversationId")
        cwd = payload.get("cwd")
        binding, scope, scope_key = common.resolve_active_binding_with_ref(
            state,
            conversation_id=conv_id,
            workspace_paths=payload.get("workspacePaths"),
            cwd=cwd,
        )
        active_hid = common.normalize_id(str(binding.get("harness", "native")))
        if active_hid == "native":
            print("{}")
            return

        tool_call = payload.get("toolCall") or {}
        tool_name = str(tool_call.get("name", "")).lower()
        args = tool_call.get("args") or {}
        error = str(payload.get("error") or "").strip()

        tkey = common.telemetry_key(conv_id, cwd)
        entry = common.ensure_telemetry_entry(state, tkey)

        changed = False
        code_mutated = False
        if tool_name in ("edit_file", "write_file") and not error:
            target_path = str(args.get("Path", ""))
            if _is_code_path(target_path):
                entry["dirty_since_verify"] = True
                files = list(entry.get("modified_files", []))
                if target_path and target_path not in files:
                    files.append(target_path)
                entry["modified_files"] = files[-20:]
                code_mutated = True
                changed = True

        elif tool_name == "run_command":
            cmd = str(args.get("CommandLine", ""))
            if common.is_verification_command(cmd):
                if not error:
                    entry["dirty_since_verify"] = False
                    entry["consecutive_verify_failures"] = 0
                    entry["last_verify_cmd"] = cmd[:200]
                else:
                    entry["consecutive_verify_failures"] = (
                        int(entry.get("consecutive_verify_failures", 0)) + 1
                    )
                    entry["last_verify_cmd"] = cmd[:200]
                changed = True

        # --- Phase-Adaptive Meta-Routing ---
        adaptive_cfg = binding.get("adaptive")
        if isinstance(adaptive_cfg, dict) and adaptive_cfg.get("enabled") and scope != "none":
            pipeline = list(adaptive_cfg.get("pipeline") or common.DEFAULT_ADAPTIVE_PIPELINE)
            while len(pipeline) < 3:
                pipeline.append(common.DEFAULT_ADAPTIVE_PIPELINE[len(pipeline)])
            explore_h, implement_h, recover_h = (
                common.normalize_id(pipeline[0]),
                common.normalize_id(pipeline[1]),
                common.normalize_id(pipeline[2]),
            )
            escalate_after = max(1, int(adaptive_cfg.get("escalate_after", 2)))
            explore_cap = int(adaptive_cfg.get("explore_cap", 5))
            stage = str(adaptive_cfg.get("stage", "explore"))
            failures = int(entry.get("consecutive_verify_failures", 0))

            if stage == "explore" and not code_mutated:
                entry["explore_tool_calls"] = int(entry.get("explore_tool_calls", 0)) + 1
                changed = True

            explore_calls = int(entry.get("explore_tool_calls", 0))
            hit_explore_cap = explore_cap > 0 and explore_calls >= explore_cap

            if (code_mutated or hit_explore_cap) and stage == "explore" and active_hid != implement_h:
                binding = dict(binding)
                adaptive_next = dict(adaptive_cfg)
                adaptive_next["stage"] = "implement"
                binding["adaptive"] = adaptive_next
                trans_reason = (
                    "Entered implementation phase (first code edit)"
                    if code_mutated
                    else f"Bounded exploration cap reached ({explore_calls} steps): transitioning to implementation phase"
                )
                common.record_transition(
                    state,
                    binding,
                    tkey,
                    from_harness=active_hid,
                    to_harness=implement_h,
                    reason=trans_reason,
                )
                common.write_binding_to_state(state, scope, scope_key, binding)
                changed = True

            elif failures >= escalate_after and active_hid != recover_h:
                binding = dict(binding)
                adaptive_next = dict(adaptive_cfg)
                adaptive_next["stage"] = "recover"
                binding["adaptive"] = adaptive_next
                common.record_transition(
                    state,
                    binding,
                    tkey,
                    from_harness=active_hid,
                    to_harness=recover_h,
                    reason=(
                        f"{failures} consecutive verification failures — "
                        "escalating to repro-first root-cause mode"
                    ),
                )
                common.write_binding_to_state(state, scope, scope_key, binding)
                changed = True

        if changed:
            entry["updated_at"] = common.now_ts()
            state["telemetry"][tkey] = entry
            common.save_state(state)
    except Exception:
        pass

    print("{}")


if __name__ == "__main__":
    main()
