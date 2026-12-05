"""End-to-end automated tests for the Harness Shift evaluation & ablation suite."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from eval.conditions import ABLATION_CONDITIONS, build_condition
from eval.metrics import compute_trial_metrics, summarize_by_condition
from eval.models import MockModelBackend, ModelResponse, ToolCallSpec
from eval.report import render_latex_table, render_markdown_table, write_eval_artifacts
from eval.runner import run_trial
from eval.tasks import get_tasks


class TestEvalSuite(unittest.TestCase):
    def test_all_ablation_conditions_slice_cleanly(self) -> None:
        c2 = build_condition("C2_playbook", "codex-cli")
        c3 = build_condition("C3_counterweights", "codex-cli")
        c4 = build_condition("C4_full", "codex-cli")
        c5 = build_condition("C5_adaptive", "codex-cli")

        self.assertNotIn("Host-Model Counterweights", c2.initial_system_prompt)
        self.assertNotIn("Compact Runtime Kernel", c2.initial_system_prompt)
        self.assertIn("Host-Model Counterweights", c3.initial_system_prompt)
        self.assertFalse(c3.use_pre_invocation_kernel)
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

        # Under C4_full, Stop gate fires once -> forces verification -> clean stop
        res_full = run_trial(task, "C4_full", "codex-cli", MockModelBackend(lazy_model))
        self.assertTrue(res_full.passed)
        self.assertEqual(res_full.stop_gate_nudges, 1)
        m_full = compute_trial_metrics(res_full)
        self.assertTrue(m_full.verified_before_stop)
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


if __name__ == "__main__":
    unittest.main()
