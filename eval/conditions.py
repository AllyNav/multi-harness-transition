"""Ablation condition builder backed directly by real harness-shift playbooks."""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

REPO_ROOT = Path(__file__).resolve().parents[1]
HOOKS_DIR = REPO_ROOT / "hooks"
if str(HOOKS_DIR) not in sys.path:
    sys.path.insert(0, str(HOOKS_DIR))

import common  # noqa: E402

BASE_HOST_SYSTEM_PROMPT = (
    "You are an AI software engineering agent operating inside a local workspace sandbox. "
    "Use the provided tools (`read_file`, `edit_file`, `write_file`, `run_command`, `update_steps`) "
    "to inspect the repository, implement fixes, and verify your changes."
)

ABLATION_CONDITIONS = (
    "C0_native",
    "C1_persona",
    "C1b_persona_hook",
    "C2_playbook",
    "C3_counterweights",
    "C3b_kernel_only",
    "C4_full",
    "C5_adaptive",
)


@dataclass(frozen=True)
class ConditionConfig:
    condition_id: str
    target_harness: str
    initial_system_prompt: str
    use_pre_invocation_kernel: bool
    use_stop_verification_gate: bool
    adaptive_switching: bool
    strictness: str


def _slice_playbook(md_text: str, include_counterweights: bool) -> str:
    """Slice a 7-Axis playbook for controlled ablation studies."""
    # Always strip Section 9 (Compact Runtime Kernel) from the initial system prompt
    # because Section 9 is reserved for per-turn PreInvocation hook injection.
    no_kernel = re.split(r"\n##\s*9\.\s*Compact Runtime Kernel", md_text, maxsplit=1)[0].strip()
    if include_counterweights:
        return no_kernel
    no_cw = re.split(r"\n##\s*8\.\s*Host-Model Counterweights", no_kernel, maxsplit=1)[0].strip()
    return no_cw


def load_harness_kernel(harness_id: str) -> str:
    spec = common.resolve_harness_spec(harness_id)
    if spec and spec.get("kernel"):
        return str(spec["kernel"])
    return f"[HARNESS: {harness_id}] Follow the {harness_id} control loop."


def build_handoff_injection(
    from_harness: str,
    to_harness: str,
    reason: str,
    modified_files: list[str],
    dirty_since_verify: bool,
) -> str:
    """Build a stateful Context Handoff Boundary when switching harnesses mid-trajectory."""
    kernel = load_harness_kernel(to_harness)
    files_str = ", ".join(modified_files) if modified_files else "none"
    verify_status = "DIRTY (unverified edits pending)" if dirty_since_verify else "CLEAN"
    return (
        f"[HARNESS TRANSITION: {from_harness} -> {to_harness}] Reason: {reason}. "
        f"Flush conflicting style/pacing habits from `{from_harness}`. "
        f"Carried state — modified_files: [{files_str}], verify_state: {verify_status}.\n"
        f"{kernel}"
    )


def build_condition(condition_id: str, target_harness: str = "codex-cli") -> ConditionConfig:
    if condition_id not in ABLATION_CONDITIONS:
        raise ValueError(f"Unknown condition '{condition_id}'. Valid: {ABLATION_CONDITIONS}")

    hid = common.normalize_id(target_harness)
    if condition_id == "C0_native" or hid == "native":
        return ConditionConfig(
            condition_id="C0_native",
            target_harness="native",
            initial_system_prompt=BASE_HOST_SYSTEM_PROMPT,
            use_pre_invocation_kernel=False,
            use_stop_verification_gate=False,
            adaptive_switching=False,
            strictness="native",
        )

    spec = common.resolve_harness_spec(hid)
    if not spec or not spec.get("file"):
        raise ValueError(f"Could not resolve built-in harness spec for '{target_harness}'")

    md_text = Path(spec["file"]).read_text(encoding="utf-8")
    display_name = spec["display_name"]
    strictness = str(spec.get("strictness", "strict"))

    if condition_id == "C1_persona":
        prompt = (
            f"{BASE_HOST_SYSTEM_PROMPT}\n\n"
            f"Act like {display_name} when solving this coding task."
        )
        return ConditionConfig(
            condition_id=condition_id,
            target_harness=hid,
            initial_system_prompt=prompt,
            use_pre_invocation_kernel=False,
            use_stop_verification_gate=False,
            adaptive_switching=False,
            strictness=strictness,
        )

    if condition_id == "C1b_persona_hook":
        # Minimal recency-edge placement control: naive 1-sentence persona at turn 1
        # PLUS naive 1-sentence reminder re-injected every turn (NO 7-Axis playbook,
        # NO counterweights, NO Stop verification gate).
        prompt = (
            f"{BASE_HOST_SYSTEM_PROMPT}\n\n"
            f"Act like {display_name} when solving this coding task."
        )
        return ConditionConfig(
            condition_id=condition_id,
            target_harness=hid,
            initial_system_prompt=prompt,
            use_pre_invocation_kernel=True,
            use_stop_verification_gate=False,
            adaptive_switching=False,
            strictness=strictness,
        )

    if condition_id == "C2_playbook":
        sliced = _slice_playbook(md_text, include_counterweights=False)
        return ConditionConfig(
            condition_id=condition_id,
            target_harness=hid,
            initial_system_prompt=f"{BASE_HOST_SYSTEM_PROMPT}\n\n{sliced}",
            use_pre_invocation_kernel=False,
            use_stop_verification_gate=False,
            adaptive_switching=False,
            strictness=strictness,
        )

    if condition_id == "C3_counterweights":
        sliced = _slice_playbook(md_text, include_counterweights=True)
        return ConditionConfig(
            condition_id=condition_id,
            target_harness=hid,
            initial_system_prompt=f"{BASE_HOST_SYSTEM_PROMPT}\n\n{sliced}",
            use_pre_invocation_kernel=False,
            use_stop_verification_gate=False,
            adaptive_switching=False,
            strictness=strictness,
        )

    if condition_id == "C3b_kernel_only":
        # Isolates PreInvocation kernel injection on top of 7-Axis playbook + counterweights
        # WITHOUT Stop verification gate enforcement.
        sliced = _slice_playbook(md_text, include_counterweights=True)
        return ConditionConfig(
            condition_id=condition_id,
            target_harness=hid,
            initial_system_prompt=f"{BASE_HOST_SYSTEM_PROMPT}\n\n{sliced}",
            use_pre_invocation_kernel=True,
            use_stop_verification_gate=False,
            adaptive_switching=False,
            strictness=strictness,
        )

    if condition_id == "C4_full":
        sliced = _slice_playbook(md_text, include_counterweights=True)
        return ConditionConfig(
            condition_id=condition_id,
            target_harness=hid,
            initial_system_prompt=f"{BASE_HOST_SYSTEM_PROMPT}\n\n{sliced}",
            use_pre_invocation_kernel=True,
            use_stop_verification_gate=True,
            adaptive_switching=False,
            strictness=strictness,
        )

    # C5_adaptive: Start in claude-code (read-first exploration), transition to codex-cli
    # (atomic patch & test loop) upon first edit, and escalate to devin-swe (repro-first)
    # if 2 consecutive verification commands fail.
    cc_spec = common.resolve_harness_spec("claude-code")
    assert cc_spec and cc_spec.get("file")
    cc_md = _slice_playbook(Path(cc_spec["file"]).read_text(encoding="utf-8"), include_counterweights=True)
    adaptive_preamble = (
        f"{BASE_HOST_SYSTEM_PROMPT}\n\n"
        "You are running under Adaptive Meta-Harness mode. Your active harness will transition "
        "by engineering phase: `claude-code` (explore) -> `codex-cli` (patch & verify) -> "
        "`devin-swe` (repro-first recovery on repeated test failures). Follow the active kernel.\n\n"
        f"{cc_md}"
    )
    return ConditionConfig(
        condition_id="C5_adaptive",
        target_harness="claude-code",
        initial_system_prompt=adaptive_preamble,
        use_pre_invocation_kernel=True,
        use_stop_verification_gate=True,
        adaptive_switching=True,
        strictness="strict",
    )
