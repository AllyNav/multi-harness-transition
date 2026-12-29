#!/usr/bin/env python3
"""End-to-end verification tests for multi-harness-transition (Harness Shift)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
HOOKS_DIR = REPO_ROOT / "hooks"
CLI_PATH = REPO_ROOT / "skills" / "harness-shift" / "scripts" / "harness_cli.py"
INSTALL_SH = REPO_ROOT / "scripts" / "install.sh"

sys.path.insert(0, str(HOOKS_DIR))
import common  # noqa: E402

ALLOWED_PLUGIN_JSON_KEYS = {
    "name",
    "displayName",
    "description",
    "version",
    "logo",
    "suggestedPrompts",
    "author",
    "homepage",
    "repository",
    "disabled",
}


class HarnessShiftTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_dir = Path(self._tmp.name)
        self.env = os.environ.copy()
        self.env["HARNESS_SHIFT_HOME"] = str(self.tmp_dir / "state")
        self.workspace = self.tmp_dir / "sample-repo"
        self.workspace.mkdir(parents=True, exist_ok=True)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def _run_cli(self, *args: str, expect_ok: bool = True) -> dict:
        proc = subprocess.run(
            [sys.executable, str(CLI_PATH), *args],
            env=self.env,
            capture_output=True,
            text=True,
            check=False,
        )
        if expect_ok:
            self.assertEqual(
                proc.returncode,
                0,
                f"CLI failed: {args}\nSTDOUT: {proc.stdout}\nSTDERR: {proc.stderr}",
            )
            return json.loads(proc.stdout)
        self.assertNotEqual(proc.returncode, 0)
        return json.loads(proc.stderr)

    def _run_hook(self, script_name: str, payload: dict) -> dict:
        proc = subprocess.run(
            [sys.executable, str(HOOKS_DIR / script_name)],
            input=json.dumps(payload),
            env=self.env,
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(
            proc.returncode,
            0,
            f"Hook {script_name} failed:\nSTDOUT: {proc.stdout}\nSTDERR: {proc.stderr}",
        )
        return json.loads(proc.stdout)

    def test_plugin_manifest_schema(self) -> None:
        manifest = json.loads((REPO_ROOT / "plugin.json").read_text(encoding="utf-8"))
        unknown = set(manifest.keys()) - ALLOWED_PLUGIN_JSON_KEYS
        self.assertEqual(unknown, set(), f"Unsupported plugin.json keys: {unknown}")
        self.assertEqual(manifest["name"], "harness-shift")
        self.assertTrue((REPO_ROOT / manifest["logo"]).is_file())
        self.assertLessEqual(len(manifest.get("suggestedPrompts", [])), 3)

    def test_hooks_json_structure_and_scripts(self) -> None:
        hooks_cfg = json.loads((REPO_ROOT / "hooks.json").read_text(encoding="utf-8"))
        runtime = hooks_cfg["harness-shift-runtime"]
        self.assertTrue(runtime["enabled"])
        self.assertIsInstance(runtime["PreInvocation"], list)
        self.assertIsInstance(runtime["Stop"], list)
        self.assertIsInstance(runtime["PostToolUse"], list)
        self.assertIn("matcher", runtime["PostToolUse"][0])
        self.assertIn("hooks", runtime["PostToolUse"][0])

        guard = hooks_cfg["harness-shift-plan-mode-guard"]
        self.assertFalse(guard["enabled"])
        self.assertIn("matcher", guard["PreToolUse"][0])

        for script in ("pre_invocation.py", "post_tool_use.py", "stop.py", "pre_tool_use.py"):
            self.assertTrue((HOOKS_DIR / script).is_file())

    def test_skill_frontmatter_and_lightweight_agents_rule(self) -> None:
        skill_text = (REPO_ROOT / "skills" / "harness-shift" / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(skill_text.startswith("---\n"))
        self.assertIn("name: harness-shift", skill_text)
        self.assertIn("description:", skill_text)

        rule_bytes = (REPO_ROOT / "rules" / "AGENTS.md").read_bytes()
        self.assertLess(len(rule_bytes), 2000, "rules/AGENTS.md should stay lightweight (<2KB)")

    def test_all_playbooks_parse_compact_kernels(self) -> None:
        for hid, meta in common.BUILTIN_HARNESSES.items():
            kernel, strictness = common.extract_kernel_from_markdown(Path(meta["file"]))
            self.assertIsNotNone(kernel, f"Missing Compact Runtime Kernel in {hid}")
            assert kernel is not None
            self.assertIn(f"[HARNESS: {hid}]", kernel)
            self.assertLess(len(kernel.split()), 200, f"Kernel too verbose for {hid}")
            self.assertIn(strictness, ("strict", "standard", "light"))

        example_path = REPO_ROOT / "skills" / "harness-shift" / "examples" / "custom-opencode.md"
        ex_kernel, ex_strict = common.extract_kernel_from_markdown(example_path)
        self.assertIsNotNone(ex_kernel)
        self.assertEqual(ex_strict, "strict")

    def test_cli_lifecycle_aliases_and_scope_precedence(self) -> None:
        listed = self._run_cli("list")
        ids = {row["id"] for row in listed["harnesses"]}
        self.assertTrue({"claude-code", "codex-cli", "cursor-agent", "aider", "devin-swe", "native"} <= ids)

        # Workspace binding using alias + subdirectory inheritance
        res = self._run_cli("set", "codex", "--workspace", str(self.workspace))
        self.assertEqual(res["harness"], "codex-cli")

        subdir = self.workspace / "pkg" / "sub"
        subdir.mkdir(parents=True)
        st = self._run_cli("status", "--workspace", str(subdir))
        self.assertEqual(st["harness"], "codex-cli")
        self.assertIn("[HARNESS: codex-cli]", st["kernel_preview"])

        # Conversation binding overrides workspace binding
        self._run_cli("set", "claude", "--conversation", "conv-42", "--blend", "Use Codex ultra-terse output")
        st_conv = self._run_cli("status", "--workspace", str(subdir), "--conversation", "conv-42")
        self.assertEqual(st_conv["harness"], "claude-code")
        self.assertIn("[BLEND OVERRIDE]", st_conv["kernel_preview"])

        # Reset returns to native
        self._run_cli("reset", "--workspace", str(self.workspace))
        st_after = self._run_cli("status", "--workspace", str(self.workspace))
        self.assertEqual(st_after["harness"], "native")

    def test_custom_harness_registration(self) -> None:
        example_path = REPO_ROOT / "skills" / "harness-shift" / "examples" / "custom-opencode.md"
        reg = self._run_cli("register", "opencode", "--name", "OpenCode", "--file", str(example_path))
        self.assertTrue(reg["ok"])
        self.assertEqual(reg["strictness"], "strict")

        self._run_cli("set", "opencode", "--workspace", str(self.workspace))
        out = self._run_hook(
            "pre_invocation.py",
            {"conversationId": "c1", "cwd": str(self.workspace), "workspacePaths": [str(self.workspace)]},
        )
        injected = out["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn("[HARNESS: opencode]", injected)

        # Cannot overwrite built-in
        err = self._run_cli("register", "claude-code", "--kernel", "bad", expect_ok=False)
        self.assertFalse(err["ok"])

        unreg = self._run_cli("unregister", "opencode")
        self.assertTrue(unreg["ok"])

    def test_pre_invocation_noop_in_native_mode(self) -> None:
        out = self._run_hook(
            "pre_invocation.py",
            {"conversationId": "c-native", "cwd": str(self.workspace), "workspacePaths": [str(self.workspace)]},
        )
        self.assertEqual(out, {})

    def test_post_tool_use_and_stop_verification_gate(self) -> None:
        conv_id = "conv-verify-1"
        self._run_cli("set", "codex-cli", "--conversation", conv_id)

        # Edit a code file -> marks dirty
        post1 = self._run_hook(
            "post_tool_use.py",
            {
                "conversationId": conv_id,
                "cwd": str(self.workspace),
                "toolCall": {"id": "t1", "name": "edit_file", "args": {"Path": str(self.workspace / "app.py")}},
                "error": "",
            },
        )
        self.assertEqual(post1, {})

        # Stop before verification -> nudges continue once
        stop1 = self._run_hook(
            "stop.py",
            {
                "conversationId": conv_id,
                "cwd": str(self.workspace),
                "terminationReason": "NO_TOOL_CALL",
                "fullyIdle": True,
                "continuationActive": False,
            },
        )
        self.assertEqual(stop1["decision"], "continue")
        self.assertIn("codex-cli verification gate", stop1["reason"])

        # Second Stop with continuationActive=True -> MUST stop (no infinite loop)
        stop_loop_guard = self._run_hook(
            "stop.py",
            {
                "conversationId": conv_id,
                "cwd": str(self.workspace),
                "terminationReason": "NO_TOOL_CALL",
                "fullyIdle": True,
                "continuationActive": True,
            },
        )
        self.assertEqual(stop_loop_guard["decision"], "stop")

        # Failed test command does NOT clear dirty flag
        self._run_hook(
            "post_tool_use.py",
            {
                "conversationId": conv_id,
                "cwd": str(self.workspace),
                "toolCall": {"id": "t2", "name": "run_command", "args": {"CommandLine": "pytest -q"}},
                "error": "exit status 1",
            },
        )
        stop_still_dirty = self._run_hook(
            "stop.py",
            {
                "conversationId": conv_id,
                "cwd": str(self.workspace),
                "terminationReason": "NO_TOOL_CALL",
                "fullyIdle": True,
                "continuationActive": False,
            },
        )
        self.assertEqual(stop_still_dirty["decision"], "continue")

        # Passing test command clears dirty flag -> stop allowed
        self._run_hook(
            "post_tool_use.py",
            {
                "conversationId": conv_id,
                "cwd": str(self.workspace),
                "toolCall": {"id": "t3", "name": "run_command", "args": {"CommandLine": "pytest -q"}},
                "error": "",
            },
        )
        stop_green = self._run_hook(
            "stop.py",
            {
                "conversationId": conv_id,
                "cwd": str(self.workspace),
                "terminationReason": "NO_TOOL_CALL",
                "fullyIdle": True,
                "continuationActive": False,
            },
        )
        self.assertEqual(stop_green["decision"], "stop")

    def test_plan_mode_injection_and_optional_pre_tool_use_guard(self) -> None:
        conv_id = "conv-plan-1"
        self._run_cli("set", "claude-code", "--plan", "--conversation", conv_id)

        pre = self._run_hook(
            "pre_invocation.py",
            {"conversationId": conv_id, "cwd": str(self.workspace)},
        )
        msg = pre["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn("[PLAN MODE: STRICT READ-ONLY]", msg)

        deny_edit = self._run_hook(
            "pre_tool_use.py",
            {
                "conversationId": conv_id,
                "cwd": str(self.workspace),
                "toolCall": {"id": "p1", "name": "edit_file", "args": {"Path": "foo.py"}},
            },
        )
        self.assertEqual(deny_edit["decision"], "deny")

        deny_shell = self._run_hook(
            "pre_tool_use.py",
            {
                "conversationId": conv_id,
                "cwd": str(self.workspace),
                "toolCall": {"id": "p2", "name": "run_command", "args": {"CommandLine": "rm -f foo.py"}},
            },
        )
        self.assertEqual(deny_shell["decision"], "deny")

        allow_readonly = self._run_hook(
            "pre_tool_use.py",
            {
                "conversationId": conv_id,
                "cwd": str(self.workspace),
                "toolCall": {"id": "p3", "name": "run_command", "args": {"CommandLine": "rg TODO src/"}},
            },
        )
        self.assertEqual(allow_readonly["decision"], "allow")

        # Turn plan mode off -> edits allowed
        self._run_cli("plan", "off", "--conversation", conv_id)
        allow_edit = self._run_hook(
            "pre_tool_use.py",
            {
                "conversationId": conv_id,
                "cwd": str(self.workspace),
                "toolCall": {"id": "p4", "name": "edit_file", "args": {"Path": "foo.py"}},
            },
        )
        self.assertEqual(allow_edit["decision"], "allow")

    def test_installer_plugin_skill_and_workspace_modes(self) -> None:
        if os.name == "nt":
            self.skipTest("install.sh targets POSIX shells (Linux/macOS/Colab)")
        # Bash syntax check
        syntax = subprocess.run(["bash", "-n", str(INSTALL_SH)], capture_output=True, text=True)
        self.assertEqual(syntax.returncode, 0, syntax.stderr)

        fake_home = self.tmp_dir / "fake-home"
        fake_home.mkdir()
        inst_env = self.env.copy()
        inst_env["HOME"] = str(fake_home)

        # Plugin mode
        p1 = subprocess.run(["bash", str(INSTALL_SH), "--plugin"], env=inst_env, capture_output=True, text=True)
        self.assertEqual(p1.returncode, 0, p1.stderr)
        plugin_dir = fake_home / ".gemini" / "config" / "plugins" / "harness-shift"
        self.assertTrue((plugin_dir / "plugin.json").is_file())
        self.assertTrue((plugin_dir / "hooks.json").is_file())
        self.assertTrue((plugin_dir / "skills" / "harness-shift" / "SKILL.md").is_file())

        # Standalone skill mode + verify bundled CLI works standalone!
        p2 = subprocess.run(["bash", str(INSTALL_SH), "--skill"], env=inst_env, capture_output=True, text=True)
        self.assertEqual(p2.returncode, 0, p2.stderr)
        skill_dir = fake_home / ".gemini" / "config" / "skills" / "harness-shift"
        standalone_cli = skill_dir / "scripts" / "harness_cli.py"
        self.assertTrue(standalone_cli.is_file())
        cli_check = subprocess.run(
            [sys.executable, str(standalone_cli), "list"],
            env=inst_env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(cli_check.returncode, 0, cli_check.stderr)
        self.assertIn("claude-code", cli_check.stdout)

        # Workspace skill mode
        p3 = subprocess.run(
            ["bash", str(INSTALL_SH), "--workspace", str(self.workspace)],
            env=inst_env,
            capture_output=True,
            text=True,
        )
        self.assertEqual(p3.returncode, 0, p3.stderr)
        self.assertTrue((self.workspace / ".agents" / "skills" / "harness-shift" / "SKILL.md").is_file())

        # Uninstall
        p4 = subprocess.run(["bash", str(INSTALL_SH), "--uninstall"], env=inst_env, capture_output=True, text=True)
        self.assertEqual(p4.returncode, 0, p4.stderr)
        self.assertFalse(plugin_dir.exists())
        self.assertFalse(skill_dir.exists())

    def test_stateful_mid_task_transition_and_one_shot_handoff(self) -> None:
        conv_id = "conv-trans-1"
        self._run_cli("set", "claude-code", "--conversation", conv_id)

        # Modify a code file under claude-code so session is dirty
        self._run_hook(
            "post_tool_use.py",
            {
                "conversationId": conv_id,
                "cwd": str(self.workspace),
                "toolCall": {
                    "id": "e1",
                    "name": "edit_file",
                    "args": {"Path": str(self.workspace / "service.py")},
                },
                "error": "",
            },
        )

        # Transition mid-task to codex-cli
        tr = self._run_cli(
            "transition",
            "codex",
            "--reason",
            "Switch to fast patch loop",
            "--conversation",
            conv_id,
        )
        self.assertTrue(tr["ok"])
        self.assertEqual(tr["from_harness"], "claude-code")
        self.assertEqual(tr["to_harness"], "codex-cli")
        self.assertTrue(tr["dirty_since_verify"])
        self.assertEqual(len(tr["carried_modified_files"]), 1)

        # First PreInvocation injects the Context Handoff Boundary + Codex kernel
        pre1 = self._run_hook(
            "pre_invocation.py",
            {"conversationId": conv_id, "cwd": str(self.workspace)},
        )
        msg1 = pre1["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn("[HARNESS TRANSITION: claude-code -> codex-cli]", msg1)
        self.assertIn("service.py", msg1)
        self.assertIn("DIRTY", msg1)
        self.assertIn("[HARNESS: codex-cli]", msg1)

        # Second PreInvocation consumes the one-shot boundary and injects only the Codex kernel
        pre2 = self._run_hook(
            "pre_invocation.py",
            {"conversationId": conv_id, "cwd": str(self.workspace)},
        )
        msg2 = pre2["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertNotIn("[HARNESS TRANSITION:", msg2)
        self.assertIn("[HARNESS: codex-cli]", msg2)

    def test_phase_adaptive_meta_routing_pipeline(self) -> None:
        conv_id = "conv-adaptive-1"
        ad = self._run_cli("adaptive", "on", "--escalate-after", "2", "--conversation", conv_id)
        self.assertTrue(ad["adaptive"])
        self.assertEqual(ad["active_harness"], "claude-code")
        self.assertEqual(ad["stage"], "explore")

        # 1. First code edit triggers automatic explore -> implement transition (claude-code -> codex-cli)
        self._run_hook(
            "post_tool_use.py",
            {
                "conversationId": conv_id,
                "cwd": str(self.workspace),
                "toolCall": {
                    "id": "a1",
                    "name": "edit_file",
                    "args": {"Path": str(self.workspace / "handler.py")},
                },
                "error": "",
            },
        )
        st_impl = self._run_cli("status", "--conversation", conv_id)
        self.assertEqual(st_impl["harness"], "codex-cli")
        self.assertEqual(st_impl["adaptive"]["stage"], "implement")
        self.assertIsNotNone(st_impl["pending_handoff"])

        # Consume handoff via PreInvocation
        pre_impl = self._run_hook(
            "pre_invocation.py",
            {"conversationId": conv_id, "cwd": str(self.workspace)},
        )
        self.assertIn(
            "[HARNESS TRANSITION: claude-code -> codex-cli]",
            pre_impl["injectSteps"][0]["systemMessage"]["systemMessage"],
        )

        # 2. Two consecutive failing test runs trigger implement -> recover escalation (codex-cli -> devin-swe)
        for idx in (1, 2):
            self._run_hook(
                "post_tool_use.py",
                {
                    "conversationId": conv_id,
                    "cwd": str(self.workspace),
                    "toolCall": {
                        "id": f"fail_{idx}",
                        "name": "run_command",
                        "args": {"CommandLine": "pytest -q"},
                    },
                    "error": "exit status 1",
                },
            )

        st_rec = self._run_cli("status", "--conversation", conv_id)
        self.assertEqual(st_rec["harness"], "devin-swe")
        self.assertEqual(st_rec["adaptive"]["stage"], "recover")
        self.assertEqual(len(st_rec["transitions"]), 2)
        self.assertEqual(st_rec["transitions"][0]["to_harness"], "codex-cli")
        self.assertEqual(st_rec["transitions"][1]["to_harness"], "devin-swe")

    def test_hard5_tasks_pass_public_and_fail_hidden_initially(self):
        from eval.sandbox import TrialSandbox
        from eval.tasks import get_tasks

        hard_tasks = get_tasks(["hard5"])
        self.assertEqual(len(hard_tasks), 5)
        self.assertEqual(len(get_tasks(["full15"])), 15)
        self.assertEqual(len(get_tasks(["all20"])), 20)
        for task in hard_tasks:
            sb = TrialSandbox(task)
            try:
                pub = sb.run_command(task.public_test_cmd)
                self.assertTrue(pub.ok, f"{task.task_id} public test failed initially:\n{pub.output}")
                hidden_ok, hidden_out = sb.evaluate_hidden_tests()
                self.assertFalse(
                    hidden_ok,
                    f"{task.task_id} hidden tests unexpectedly passed without fix:\n{hidden_out}",
                )
            finally:
                sb.cleanup()

    def test_swebench_jsonl_loader_parses_instances(self):
        from eval.swebench_loader import load_swebench_jsonl

        sample = {
            "instance_id": "pallets__flask-1234",
            "repo": "pallets/flask",
            "base_commit": "deadbeef",
            "problem_statement": "Fix blueprint URL prefix joining.",
            "patch": "--- a/src/flask/blueprints.py\n+++ b/src/flask/blueprints.py\n@@ -1 +1 @@\n-old\n+new\n",
            "test_patch": "",
            "FAIL_TO_PASS": '["tests/test_blueprints.py::test_prefix"]',
            "PASS_TO_PASS": '[]',
        }
        jsonl_path = Path(self.tmp_dir) / "mini_swe.jsonl"
        jsonl_path.write_text(json.dumps(sample) + "\n", encoding="utf-8")
        tasks = load_swebench_jsonl(jsonl_path)
        self.assertEqual(len(tasks), 1)
        self.assertEqual(tasks[0].task_id, "pallets__flask-1234")
        self.assertEqual(tasks[0].metadata["source"], "swebench")
        self.assertEqual(tasks[0].gold_changed_files, ["src/flask/blueprints.py"])
        self.assertEqual(tasks[0].gold_diff_lines, 2)

    def test_anonymous_artifact_builder_has_zero_leaks(self):
        sys.path.insert(0, str(REPO_ROOT / "scripts"))
        import build_anon_artifact

        out_zip = Path(self.tmp_dir) / "anon_test.zip"
        count, leaks = build_anon_artifact.build_archive(out_zip, repo_root=REPO_ROOT)
        self.assertEqual(leaks, [])
        self.assertGreater(count, 20)
        self.assertTrue(out_zip.is_file())


if __name__ == "__main__":
    unittest.main()
