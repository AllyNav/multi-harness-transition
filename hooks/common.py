#!/usr/bin/env python3
"""Shared state, harness resolution, and kernel parsing for harness-shift.

Zero external dependencies (Python 3.9+ stdlib only).
"""

from __future__ import annotations

import json
import os
import re
import tempfile
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

_HERE = Path(__file__).resolve().parent
if (_HERE.parent / "references").is_dir():
    REPO_ROOT = _HERE.parent
    REFERENCES_DIR = _HERE.parent / "references"
else:
    REPO_ROOT = _HERE.parent
    REFERENCES_DIR = REPO_ROOT / "skills" / "harness-shift" / "references"

BUILTIN_HARNESSES: Dict[str, Dict[str, str]] = {
    "claude-code": {
        "display_name": "Claude Code",
        "file": str(REFERENCES_DIR / "claude-code.md"),
        "strictness": "strict",
    },
    "codex-cli": {
        "display_name": "OpenAI Codex CLI",
        "file": str(REFERENCES_DIR / "codex-cli.md"),
        "strictness": "strict",
    },
    "cursor-agent": {
        "display_name": "Cursor Agent",
        "file": str(REFERENCES_DIR / "cursor-agent.md"),
        "strictness": "standard",
    },
    "aider": {
        "display_name": "Aider (Architect/Editor)",
        "file": str(REFERENCES_DIR / "aider.md"),
        "strictness": "strict",
    },
    "devin-swe": {
        "display_name": "Devin / Autonomous SWE-Agent",
        "file": str(REFERENCES_DIR / "devin-swe.md"),
        "strictness": "strict",
    },
}

ALIASES: Dict[str, str] = {
    "claude": "claude-code",
    "claudecode": "claude-code",
    "claude_code": "claude-code",
    "anthropic": "claude-code",
    "codex": "codex-cli",
    "codexcli": "codex-cli",
    "codex_cli": "codex-cli",
    "openai-codex": "codex-cli",
    "cursor": "cursor-agent",
    "cursor_agent": "cursor-agent",
    "composer": "cursor-agent",
    "aider-architect": "aider",
    "devin": "devin-swe",
    "swe-agent": "devin-swe",
    "sweagent": "devin-swe",
    "default": "native",
    "off": "native",
    "none": "native",
    "antigravity": "native",
    "agy": "native",
    "auto": "adaptive",
    "phase-pipeline": "adaptive",
    "auto-route": "adaptive",
}

DEFAULT_ADAPTIVE_PIPELINE: Tuple[str, str, str] = (
    "claude-code",
    "codex-cli",
    "devin-swe",
)

VERIFY_CMD_PATTERNS: Tuple[re.Pattern[str], ...] = tuple(
    re.compile(pat, re.IGNORECASE)
    for pat in (
        r"\bpytest\b",
        r"\bpython3?\s+-m\s+(unittest|pytest|mypy|ruff|flake8|py_compile)\b",
        r"\b(npm|pnpm|yarn|bun)\s+(run\s+)?(test|lint|typecheck|check|build|verify)\b",
        r"\b(npx|pnpm\s+exec|bunx)\s+(tsc|eslint|vitest|jest|playwright|biome)\b",
        r"\b(tsc|eslint|ruff|mypy|pyright|flake8|biome|vitest|jest|mocha|rspec|phpunit)\b",
        r"\bgo\s+(test|vet|build)\b",
        r"\bcargo\s+(test|check|clippy|build)\b",
        r"\b(make|just)\s+(test|check|lint|build|verify)\b",
        r"\b(bazel|blaze)\s+(test|build)\b",
        r"\b(mvn|gradle|\./gradlew)\s+(test|check|verify|build)\b",
        r"\bdotnet\s+(test|build)\b",
        r"\bgit\s+diff\s+--check\b",
    )
)

MUTATING_SHELL_PATTERNS: Tuple[re.Pattern[str], ...] = tuple(
    re.compile(pat)
    for pat in (
        r"(^|[;&|]\s*)(rm|mv|cp|mkdir|rmdir|touch|chmod|chown|truncate|tee)\b",
        r"(^|[;&|]\s*)sed\s+-i\b",
        r"(^|[;&|]\s*)perl\s+-i\b",
        r"(^|[;&|]\s*)git\s+(commit|reset|checkout|switch|rebase|merge|cherry-pick|apply|am|push|clean|stash\s+(drop|pop|apply))\b",
        r"(^|[^0-9&])>(?!\s*/dev/null)",
    )
)


def normalize_id(raw: str) -> str:
    cleaned = re.sub(r"[^a-z0-9_-]+", "-", raw.strip().lower()).strip("-")
    return ALIASES.get(cleaned, cleaned)


def canonical_path(path_str: Optional[str]) -> Optional[str]:
    if not path_str:
        return None
    try:
        return str(Path(path_str).expanduser().resolve())
    except OSError:
        return str(Path(path_str).expanduser())


def _tmp_state_dir() -> Path:
    uid = os.getuid() if hasattr(os, "getuid") else 0
    return Path(tempfile.gettempdir()) / f"antigravity-harness-shift-{uid}"


def candidate_state_dirs() -> List[Path]:
    env_home = os.environ.get("HARNESS_SHIFT_HOME")
    if env_home:
        return [Path(env_home).expanduser()]
    return [
        Path.home() / ".gemini" / "antigravity" / "harness-shift",
        _tmp_state_dir(),
    ]


def writable_state_dir() -> Path:
    for d in candidate_state_dirs():
        try:
            d.mkdir(parents=True, exist_ok=True)
            probe = d / ".write_probe"
            probe.write_text("", encoding="utf-8")
            probe.unlink(missing_ok=True)
            return d
        except OSError:
            continue
    fallback = _tmp_state_dir()
    fallback.mkdir(parents=True, exist_ok=True)
    return fallback


def _empty_state() -> Dict[str, Any]:
    return {
        "version": 1,
        "global": None,
        "workspaces": {},
        "conversations": {},
        "custom_harnesses": {},
        "telemetry": {},
    }


def _read_json_file(path: Path) -> Optional[Dict[str, Any]]:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return data
    except (OSError, json.JSONDecodeError):
        return None
    return None


def _merge_bindings(target: Dict[str, Any], incoming: Dict[str, Any]) -> None:
    for key, val in incoming.items():
        if not isinstance(val, dict):
            continue
        existing = target.get(key)
        if not isinstance(existing, dict) or float(val.get("updated_at", 0)) >= float(
            existing.get("updated_at", 0)
        ):
            target[key] = val


def load_state() -> Dict[str, Any]:
    """Load merged state across candidate state directories (newest timestamp wins)."""
    merged = _empty_state()
    best_global_ts = -1.0

    for d in candidate_state_dirs():
        data = _read_json_file(d / "state.json")
        if not data:
            continue

        g = data.get("global")
        if isinstance(g, dict):
            ts = float(g.get("updated_at", 0))
            if ts >= best_global_ts:
                best_global_ts = ts
                merged["global"] = g

        for section in ("workspaces", "conversations", "custom_harnesses", "telemetry"):
            sec_data = data.get(section)
            if isinstance(sec_data, dict):
                _merge_bindings(merged[section], sec_data)

    return merged


def save_state(state: Dict[str, Any]) -> Path:
    """Atomically persist state JSON to the best writable state directory."""
    d = writable_state_dir()
    target = d / "state.json"
    fd, tmp_name = tempfile.mkstemp(prefix=".state-", suffix=".json", dir=str(d))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(state, fh, indent=2, sort_keys=True)
            fh.write("\n")
        os.replace(tmp_name, target)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
    return target


def extract_kernel_from_markdown(md_path: Path) -> Tuple[Optional[str], Optional[str]]:
    """Extract Compact Runtime Kernel and Verification Strictness from a playbook."""
    if not md_path.is_file():
        return None, None
    try:
        text = md_path.read_text(encoding="utf-8")
    except OSError:
        return None, None

    strictness: Optional[str] = None
    strict_match = re.search(
        r"\*\*Verification Strictness:\*\*\s*`?(strict|standard|light)`?",
        text,
        re.IGNORECASE,
    )
    if strict_match:
        strictness = strict_match.group(1).lower()

    kernel: Optional[str] = None
    kernel_match = re.search(
        r"##\s*(?:\d+\.\s*)?Compact Runtime Kernel\s*\n+(.*?)(?:\n##\s|\Z)",
        text,
        re.DOTALL | re.IGNORECASE,
    )
    if kernel_match:
        block = kernel_match.group(1).strip()
        lines = [re.sub(r"^>\s?", "", ln).strip() for ln in block.splitlines()]
        cleaned = " ".join(ln for ln in lines if ln)
        if cleaned:
            kernel = cleaned

    return kernel, strictness


def resolve_harness_spec(
    harness_id: str, state: Optional[Dict[str, Any]] = None
) -> Optional[Dict[str, Any]]:
    """Return metadata + runtime kernel for a built-in or custom harness."""
    hid = normalize_id(harness_id)
    if hid == "native":
        return {
            "id": "native",
            "display_name": "Native Antigravity",
            "strictness": "native",
            "kernel": "",
            "source": "builtin",
        }

    st = state if state is not None else load_state()

    custom = st.get("custom_harnesses", {}).get(hid)
    if isinstance(custom, dict):
        kernel = custom.get("kernel", "")
        strictness = custom.get("strictness", "standard")
        md_file = custom.get("file")
        if md_file and not kernel:
            extracted_kernel, extracted_strict = extract_kernel_from_markdown(
                Path(md_file)
            )
            if extracted_kernel:
                kernel = extracted_kernel
            if extracted_strict:
                strictness = extracted_strict
        return {
            "id": hid,
            "display_name": custom.get("display_name", hid),
            "strictness": strictness,
            "kernel": kernel,
            "file": md_file,
            "source": "custom",
        }

    builtin = BUILTIN_HARNESSES.get(hid)
    if builtin:
        md_path = Path(builtin["file"])
        kernel, strictness = extract_kernel_from_markdown(md_path)
        return {
            "id": hid,
            "display_name": builtin["display_name"],
            "strictness": strictness or builtin["strictness"],
            "kernel": kernel
            or f"[HARNESS: {hid}] Follow the {builtin['display_name']} playbook in {md_path}.",
            "file": str(md_path),
            "source": "builtin",
        }

    return None


def resolve_active_binding_with_ref(
    state: Dict[str, Any],
    conversation_id: Optional[str] = None,
    workspace_paths: Optional[List[str]] = None,
    cwd: Optional[str] = None,
) -> Tuple[Dict[str, Any], str, Optional[str]]:
    """Resolve active binding plus its mutable location (scope_type, scope_key)."""
    if conversation_id:
        conv = state.get("conversations", {}).get(conversation_id)
        if isinstance(conv, dict) and conv.get("harness"):
            return conv, "conversation", conversation_id

    ws_candidates: List[str] = []
    if cwd:
        c = canonical_path(cwd)
        if c:
            ws_candidates.append(c)
    for wp in workspace_paths or []:
        c = canonical_path(wp)
        if c and c not in ws_candidates:
            ws_candidates.append(c)

    workspaces = state.get("workspaces", {})
    for candidate in ws_candidates:
        if candidate in workspaces and isinstance(workspaces[candidate], dict):
            return workspaces[candidate], "workspace", candidate
        # Walk up ancestor directories so subdirectories inherit repo-root harness bindings
        p = Path(candidate)
        for parent in p.parents:
            p_str = str(parent)
            if p_str in workspaces and isinstance(workspaces[p_str], dict):
                return workspaces[p_str], "workspace", p_str

    glob = state.get("global")
    if isinstance(glob, dict) and glob.get("harness"):
        return glob, "global", "global"

    return {"harness": "native", "plan_mode": False, "updated_at": 0}, "none", None


def resolve_active_binding(
    state: Dict[str, Any],
    conversation_id: Optional[str] = None,
    workspace_paths: Optional[List[str]] = None,
    cwd: Optional[str] = None,
) -> Dict[str, Any]:
    """Resolve active harness binding with precedence: conversation > workspace > global > native."""
    binding, _, _ = resolve_active_binding_with_ref(
        state,
        conversation_id=conversation_id,
        workspace_paths=workspace_paths,
        cwd=cwd,
    )
    return binding


def write_binding_to_state(
    state: Dict[str, Any],
    scope: str,
    scope_key: Optional[str],
    binding: Dict[str, Any],
) -> None:
    """Persist an updated binding dictionary back into the appropriate scope slot."""
    if scope == "conversation" and scope_key:
        state.setdefault("conversations", {})[scope_key] = binding
    elif scope == "workspace" and scope_key:
        state.setdefault("workspaces", {})[scope_key] = binding
    elif scope == "global":
        state["global"] = binding


def ensure_telemetry_entry(state: Dict[str, Any], tkey: str) -> Dict[str, Any]:
    """Return (and initialize if missing) the mutable telemetry entry for tkey."""
    telemetry = state.setdefault("telemetry", {})
    entry = telemetry.get(tkey)
    if not isinstance(entry, dict):
        entry = {
            "dirty_since_verify": False,
            "modified_files": [],
            "last_verify_cmd": "",
            "consecutive_verify_failures": 0,
            "explore_tool_calls": 0,
            "transitions": [],
            "updated_at": 0,
        }
        telemetry[tkey] = entry
    entry.setdefault("consecutive_verify_failures", 0)
    entry.setdefault("explore_tool_calls", 0)
    entry.setdefault("transitions", [])
    entry.setdefault("modified_files", [])
    entry.setdefault("dirty_since_verify", False)
    return entry


def record_transition(
    state: Dict[str, Any],
    binding: Dict[str, Any],
    tkey: str,
    from_harness: str,
    to_harness: str,
    reason: str,
) -> Dict[str, Any]:
    """Record a stateful Harness A -> Harness B mid-trajectory transition."""
    ts = now_ts()
    handoff = {
        "from_harness": from_harness,
        "to_harness": to_harness,
        "reason": reason,
        "ts": ts,
    }
    binding["previous_harness"] = from_harness
    binding["harness"] = to_harness
    binding["pending_handoff"] = handoff
    binding["updated_at"] = ts

    entry = ensure_telemetry_entry(state, tkey)
    transitions = list(entry.get("transitions", []))
    transitions.append(handoff)
    entry["transitions"] = transitions[-20:]
    entry["updated_at"] = ts
    return handoff


def format_handoff_boundary(
    handoff: Dict[str, Any],
    telemetry_entry: Optional[Dict[str, Any]] = None,
) -> str:
    """Render a one-shot Context Handoff Boundary injected on the next PreInvocation."""
    src = handoff.get("from_harness", "previous")
    dst = handoff.get("to_harness", "next")
    reason = handoff.get("reason", "Mid-trajectory harness switch")
    files = (telemetry_entry or {}).get("modified_files") or []
    dirty = bool((telemetry_entry or {}).get("dirty_since_verify", False))
    files_str = ", ".join(Path(f).name for f in files[-5:]) if files else "none"
    verify_str = "DIRTY (unverified edits pending)" if dirty else "CLEAN"
    return (
        f"[HARNESS TRANSITION: {src} -> {dst}] Reason: {reason}. "
        f"Flush conflicting style, pacing, and verbosity habits from `{src}` and adopt `{dst}` immediately. "
        f"Carried session state — modified_files: [{files_str}], verify_state: {verify_str}."
    )


def build_runtime_injection(
    binding: Dict[str, Any],
    state: Dict[str, Any],
    telemetry_entry: Optional[Dict[str, Any]] = None,
) -> Optional[str]:
    """Build compact anti-drift system message for PreInvocation, or None if native."""
    hid = normalize_id(str(binding.get("harness", "native")))
    plan_mode = bool(binding.get("plan_mode", False))
    handoff = binding.get("pending_handoff")

    if hid == "native" and not plan_mode and not isinstance(handoff, dict):
        return None

    parts: List[str] = []
    if isinstance(handoff, dict):
        parts.append(format_handoff_boundary(handoff, telemetry_entry))

    adaptive_cfg = binding.get("adaptive")
    if isinstance(adaptive_cfg, dict) and adaptive_cfg.get("enabled") and hid != "native":
        pipeline = adaptive_cfg.get("pipeline") or list(DEFAULT_ADAPTIVE_PIPELINE)
        stage = adaptive_cfg.get("stage", "explore")
        parts.append(
            f"[ADAPTIVE META-HARNESS: stage={stage} | pipeline={' -> '.join(pipeline)}]"
        )

    if hid != "native":
        spec = resolve_harness_spec(hid, state)
        if spec and spec.get("kernel"):
            parts.append(spec["kernel"])
        else:
            parts.append(f"[HARNESS: {hid}] Follow active harness profile `{hid}`.")

        blend_note = binding.get("blend_note")
        if blend_note:
            parts.append(f"[BLEND OVERRIDE] {blend_note}")

    if plan_mode:
        parts.append(
            "[PLAN MODE: STRICT READ-ONLY] Do NOT call edit_file, write_file, or "
            "state-mutating shell commands. Inspect the codebase, present a concrete "
            "file-grounded plan, and wait for explicit user approval before mutating."
        )

    return "\n".join(parts) if parts else None


def is_verification_command(cmd: str) -> bool:
    if not cmd:
        return False
    return any(pat.search(cmd) for pat in VERIFY_CMD_PATTERNS)


def is_mutating_shell_command(cmd: str) -> bool:
    if not cmd:
        return False
    return any(pat.search(cmd) for pat in MUTATING_SHELL_PATTERNS)


def telemetry_key(conversation_id: Optional[str], cwd: Optional[str]) -> str:
    if conversation_id:
        return f"conv:{conversation_id}"
    c = canonical_path(cwd)
    if c:
        return f"ws:{c}"
    return "default"


def now_ts() -> float:
    return round(time.time(), 3)
