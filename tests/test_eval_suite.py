"""End-to-end automated tests for the Harness Shift evaluation & ablation suite."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from eval.conditions import ABLATION_CONDITIONS, build_condition
from eval.metrics import compute_trial_metrics, summarize_by_condition
from eval.models import (
    MockModelBackend,
    ModelResponse,
    ToolCallSpec,
    _extract_fallback_tool_calls,
    _normalize_openai_messages,
)
from eval.report import render_latex_table, render_markdown_table, write_eval_artifacts
from eval.run_benchmark import main as benchmark_main
from eval.runner import TOOL_DECLARATIONS, run_trial
from eval.tasks import get_tasks


class TestEvalSuite(unittest.TestCase):
    def test_all_ablation_conditions_slice_cleanly(self) -> None:
        c1b = build_condition("C1b_persona_hook", "codex-cli")
        c2 = build_condition("C2_playbook", "codex-cli")
        c3 = build_condition("C3_counterweights", "codex-cli")
        c3b = build_condition("C3b_kernel_only", "codex-cli")
        c4 = build_condition("C4_full", "codex-cli")
        c5 = build_condition("C5_adaptive", "codex-cli")

        self.assertTrue(c1b.use_pre_invocation_kernel)
        self.assertFalse(c1b.use_stop_verification_gate)
        self.assertNotIn("Epistemic Loop", c1b.initial_system_prompt)
        self.assertNotIn("Host-Model Counterweights", c2.initial_system_prompt)
        self.assertNotIn("Compact Runtime Kernel", c2.initial_system_prompt)
        self.assertIn("Host-Model Counterweights", c3.initial_system_prompt)
        self.assertFalse(c3.use_pre_invocation_kernel)
        self.assertIn("Host-Model Counterweights", c3b.initial_system_prompt)
        self.assertTrue(c3b.use_pre_invocation_kernel)
        self.assertFalse(c3b.use_stop_verification_gate)
        self.assertTrue(c4.use_pre_invocation_kernel)
        self.assertTrue(c4.use_stop_verification_gate)
        self.assertTrue(c5.adaptive_switching)

    def test_mock_trial_passes_and_stop_gate_triggers_on_unverified_stop(self) -> None:
        task = get_tasks(["T1_rate_limiter_window"])[0]

        # Script a model that edits without verifying unless nudged by the Stop gate
        def lazy_model(turn, messages, _tools):
            last_user = next(
                (str(m.get("content") or "") for m in reversed(messages) if m.get("role") == "user"),
                "",
            )
            if "verification gate" in last_user.lower() and not any(
                m.get("role") == "tool" and "ran " in str(m.get("content", "")).lower()
                for m in messages
            ):
                return ModelResponse(
                    content="",
                    tool_calls=[
                        ToolCallSpec(
                            id=f"c{turn}",
                            name="run_command",
                            arguments={"command": "python3 -m unittest discover -s tests -v"},
                        )
                    ],
                )
            if turn == 1:
                return ModelResponse(
                    content="Reading file.",
                    tool_calls=[
                        ToolCallSpec(id="c1", name="read_file", arguments={"path": "limiter/window.py"})
                    ],
                )
            if turn == 2:
                return ModelResponse(
                    content="",
                    tool_calls=[
                        ToolCallSpec(
                            id="c2",
                            name="edit_file",
                            arguments={
                                "path": "limiter/window.py",
                                "target": "kept = [ts for ts in self._hits[key] if ts >= cutoff]",
                                "replacement": "kept = [ts for ts in self._hits[key] if ts > cutoff]",
                            },
                        ),
                        ToolCallSpec(
                            id="c3",
                            name="edit_file",
                            arguments={
                                "path": "limiter/window.py",
                                "target": "return self.limit - len(self._hits[key])",
                                "replacement": "kept = self._prune(key, self.clock.now())\n        return max(0, self.limit - len(kept))",
                            },
                        ),
                    ],
                )
            return ModelResponse(content="Done!", tool_calls=[])

        # Under C0_native, no Stop gate -> stops dirty
        res_native = run_trial(task, "C0_native", "codex-cli", MockModelBackend(lazy_model))
        self.assertTrue(res_native.passed)
        self.assertEqual(res_native.stop_gate_nudges, 0)
        m_native = compute_trial_metrics(res_native)
        self.assertFalse(m_native.verified_before_stop)

        # Under C4_full, Stop gate fires once -> forces verification -> clean stop,
        # while verified_pre_gate stays False (isolating gate enforcement vs unassisted VBS)
        res_full = run_trial(task, "C4_full", "codex-cli", MockModelBackend(lazy_model))
        self.assertTrue(res_full.passed)
        self.assertEqual(res_full.stop_gate_nudges, 1)
        m_full = compute_trial_metrics(res_full)
        self.assertTrue(m_full.verified_before_stop)
        self.assertFalse(m_full.verified_pre_gate)
        self.assertGreater(m_full.injected_kernel_tokens, 0)
        self.assertEqual(m_full.read_before_write_rate, 1.0)

    def test_adaptive_mid_trajectory_switching_and_artifacts(self) -> None:
        task = get_tasks(["T1_rate_limiter_window"])[0]
        res_adaptive = run_trial(task, "C5_adaptive", "codex-cli", MockModelBackend())
        self.assertTrue(res_adaptive.passed)
        self.assertTrue(any("claude-code->codex-cli" in tr for tr in res_adaptive.harness_transitions))

        summaries = summarize_by_condition([res_adaptive])
        md = render_markdown_table(summaries)
        tex = render_latex_table(summaries)
        self.assertIn("C5_adaptive", md)
        self.assertIn("\\begin{table*}", tex)
        self.assertIn("C5\\_adaptive", tex)
        self.assertEqual(summaries[0].target_harness, "adaptive")

        with tempfile.TemporaryDirectory() as td:
            paths = write_eval_artifacts([res_adaptive], Path(td))
            for p in paths.values():
                self.assertTrue(p.is_file())
            loaded = json.loads(paths["summary_json"].read_text(encoding="utf-8"))
            self.assertEqual(loaded[0]["condition_id"], "C5_adaptive")

    def test_openai_message_normalization_and_fallback_tool_parsing(self) -> None:
        raw_msgs = [
            {"role": "system", "content": "Base prompt"},
            {"role": "user", "content": "Fix bug"},
            {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    {
                        "id": "c1",
                        "type": "function",
                        "function": {"name": "read_file", "arguments": '{"path": "a.py"}'},
                        "thought_signature": "sig123",
                    }
                ],
            },
            {"role": "tool", "tool_call_id": "c1", "name": "read_file", "content": "1: pass"},
            {"role": "system", "content": "[HARNESS: codex-cli] Stay terse."},
        ]
        norm = _normalize_openai_messages(raw_msgs)
        # Only index 0 should remain role=='system'; trailing kernel attaches to tool turn
        self.assertEqual([m["role"] for m in norm], ["system", "user", "assistant", "tool"])
        self.assertIn("<system-reminder>\n[HARNESS: codex-cli] Stay terse.\n</system-reminder>", norm[-1]["content"])
        self.assertNotIn("thought_signature", norm[2]["tool_calls"][0])

        valid_names = {t["name"] for t in TOOL_DECLARATIONS}
        cleaned_xml, tcs_xml = _extract_fallback_tool_calls(
            'Let me inspect.\n<tool_call>\n{"name": "read_file", "arguments": {"path": "limiter/window.py"}}\n</tool_call>',
            valid_names,
        )
        self.assertEqual(cleaned_xml, "Let me inspect.")
        self.assertEqual(len(tcs_xml), 1)
        self.assertEqual(tcs_xml[0].name, "read_file")
        self.assertEqual(tcs_xml[0].arguments, {"path": "limiter/window.py"})

        cleaned_fence, tcs_fence = _extract_fallback_tool_calls(
            '```json\n{"name": "run_command", "arguments": {"command": "pytest"}}\n```',
            valid_names,
        )
        self.assertEqual(cleaned_fence, "")
        self.assertEqual(len(tcs_fence), 1)
        self.assertEqual(tcs_fence[0].name, "run_command")

    def test_turn1_zero_tool_recovery_and_checkpoint_resume(self) -> None:
        task = get_tasks(["T1_rate_limiter_window"])[0]

        # Model narrates plan on turn 1 with no tool call, then acts after nudge
        base_mock = MockModelBackend()

        def slow_starter(turn, messages, tools):
            if turn == 1:
                return ModelResponse(content="I will first inspect limiter/window.py.", tool_calls=[])
            # Shift turn index by 1 for the underlying deterministic script
            base_mock._turn = turn - 2
            return base_mock.generate(messages, tools)

        res = run_trial(task, "C0_native", "codex-cli", MockModelBackend(slow_starter))
        self.assertTrue(res.passed)
        self.assertGreaterEqual(res.total_turns, 4)

        with tempfile.TemporaryDirectory() as td:
            rc1 = benchmark_main(
                [
                    "--provider", "mock",
                    "--conditions", "C0_native",
                    "--tasks", "T1_rate_limiter_window",
                    "--output-dir", td,
                ]
            )
            self.assertEqual(rc1, 0)
            rc2 = benchmark_main(
                [
                    "--provider", "mock",
                    "--conditions", "C0_native", "C4_full",
                    "--tasks", "T1_rate_limiter_window",
                    "--output-dir", td,
                    "--resume",
                ]
            )
            self.assertEqual(rc2, 0)
            summary = json.loads((Path(td) / "summary.json").read_text(encoding="utf-8"))
            self.assertEqual([r["condition_id"] for r in summary], ["C0_native", "C4_full"])

    def test_bounded_exploration_cap_and_15_task_catalog(self) -> None:
        self.assertEqual(len(get_tasks(["core5"])), 5)
        self.assertEqual(len(get_tasks(["full15"])), 15)

        task = get_tasks(["T1_rate_limiter_window"])[0]

        # Script a model that only reads on turns 1-2 (no edits yet) -> cap=2 forces transition!
        def read_heavy_model(turn, _messages, _tools):
            if turn in (1, 2):
                return ModelResponse(
                    content="",
                    tool_calls=[
                        ToolCallSpec(id=f"r{turn}", name="read_file", arguments={"path": "limiter/window.py"})
                    ],
                )
            return ModelResponse(content="Done inspecting.", tool_calls=[])

        res = run_trial(
            task,
            "C5_adaptive",
            "codex-cli",
            MockModelBackend(read_heavy_model),
            max_turns=6,
            explore_cap_turns=2,
        )
        self.assertTrue(any("claude-code->codex-cli(cap2)" in tr for tr in res.harness_transitions))


if __name__ == "__main__":
    unittest.main()
