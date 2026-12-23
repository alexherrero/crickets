#!/usr/bin/env python3
"""Tests for scripts/agy_hook_adapter.py.

The payloads are the ones agy 1.4.x documents for hooks (camelCase keys, the
`toolCall` / `lastUserInput` / `executionNum` fields), and the answers are the
JSON shapes it documents. The hook scripts under test are the real ones from
src/, not stand-ins, so a change to what kill-switch prints fails here.
"""
from __future__ import annotations

import importlib.util
import json
import os
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

_HERE = Path(__file__).resolve().parent
_ROOT = _HERE.parent
_ADAPTER = _HERE / "agy_hook_adapter.py"

_spec = importlib.util.spec_from_file_location("agy_hook_adapter", _ADAPTER)
adapter = importlib.util.module_from_spec(_spec)
sys.modules["agy_hook_adapter"] = adapter
_spec.loader.exec_module(adapter)


class TranslateTests(unittest.TestCase):
    """The mapping from a Claude hook's result to agy's answer."""

    def test_exit_2_on_a_tool_call_is_a_deny_with_the_reason(self):
        out = adapter.translate("PreToolUse", 2, "", "halted by operator\n")
        self.assertEqual(out, {"decision": "deny", "reason": "halted by operator"})

    def test_exit_0_with_no_output_prints_nothing(self):
        # Measured on agy 1.4.11: a bare {} from a PreToolUse hook is read as a
        # DENY (the tool call is refused with an empty reason), and "allow"
        # would switch agy's permission prompts off for every tool call. Empty
        # output is what leaves the tool running under agy's normal flow.
        self.assertIsNone(adapter.translate("PreToolUse", 0, "", ""))

    def test_other_nonzero_exit_is_not_a_block(self):
        self.assertIsNone(adapter.translate("PreToolUse", 1, "", "oops"))

    def test_only_a_tool_hook_prints_nothing_for_no_opinion(self):
        self.assertIsNone(adapter.no_opinion("PreToolUse"))
        for event in ("PostToolUse", "SessionStart", "UserPromptSubmit", "Stop"):
            self.assertEqual(adapter.no_opinion(event), {}, event)

    def test_claude_permission_decision_json_is_passed_on(self):
        stdout = json.dumps({"hookSpecificOutput": {
            "permissionDecision": "ask", "permissionDecisionReason": "check this"}})
        self.assertEqual(adapter.translate("PreToolUse", 0, stdout, ""),
                         {"decision": "ask", "reason": "check this"})

    def test_post_tool_use_answers_empty_because_agy_rejects_anything_else(self):
        for code, out, err in ((0, "", ""), (2, "text", "err"), (1, "", "")):
            self.assertEqual(adapter.translate("PostToolUse", code, out, err), {})

    def test_post_tool_use_text_names_a_silent_failure(self):
        self.assertEqual(adapter.feedback_text(0, "", "  \n"), "")
        self.assertEqual(adapter.feedback_text(2, "text", "err"), "text\nerr")
        self.assertEqual(adapter.feedback_text(1, "", ""), "hook exited with status 1")

    def test_session_start_stdout_becomes_a_system_message(self):
        out = adapter.translate("SessionStart", 0, "brief for the agent\n", "")
        self.assertEqual(out, {"injectSteps": [{"systemMessage": {"systemMessage": "brief for the agent"}}]})

    def test_session_start_with_nothing_to_say_answers_empty(self):
        self.assertEqual(adapter.translate("SessionStart", 0, "  \n", ""), {})

    def test_additional_context_json_is_unwrapped(self):
        stdout = json.dumps({"hookSpecificOutput": {"additionalContext": "from json"}})
        out = adapter.translate("SessionStart", 0, stdout, "")
        self.assertEqual(out["injectSteps"][0]["systemMessage"]["systemMessage"], "from json")

    def test_json_without_context_adds_nothing(self):
        self.assertEqual(adapter.translate("SessionStart", 0, '{"continue": true}', ""), {})

    def test_prompt_hook_context_is_a_one_turn_message(self):
        out = adapter.translate("UserPromptSubmit", 0, '{"additionalContext": "note"}', "")
        self.assertEqual(out, {"injectSteps": [{"ephemeralMessage": "note"}]})

    def test_prompt_hook_exit_2_stops_the_turn_and_shows_the_user_why(self):
        out = adapter.translate("UserPromptSubmit", 2, "", "contains a secret")
        self.assertEqual(out["terminationBehavior"], "terminate")
        self.assertEqual(out["injectSteps"], [{"errorMessage": {"userMessage": "contains a secret"}}])

    def test_stop_exit_2_keeps_the_agent_going(self):
        out = adapter.translate("Stop", 2, "", "tests still failing")
        self.assertEqual(out, {"decision": "continue", "reason": "tests still failing"})

    def test_stop_exit_0_lets_the_agent_stop(self):
        self.assertEqual(adapter.translate("Stop", 0, "", ""), {})


class DeadlineTests(unittest.TestCase):
    """agy's own limit runs from when it starts the adapter, not the script."""

    def setUp(self):
        # These run in the test process, long after the adapter was imported:
        # start its clock now, and leave this process's signal handlers alone.
        for p in (mock.patch.object(adapter, "STARTED", adapter.time.monotonic()),
                  mock.patch.object(adapter.signal, "signal")):
            p.start()
            self.addCleanup(p.stop)

    def test_the_script_is_stopped_a_second_before_its_own_limit(self):
        # (limit, seconds gone when the script is started, and once it has started)
        for limit, before, after in ((5, 0, 0), (10, 0, 0), (30, 0, 0), (10, 3, 3), (5, 0, 2.5)):
            with self.subTest(limit=limit, before=before, after=after), \
                    mock.patch.object(adapter.time, "monotonic", side_effect=[100.0 + before, 100.0 + after]), \
                    mock.patch.object(adapter, "STARTED", 100.0), \
                    mock.patch.object(adapter.subprocess, "Popen") as popen:
                popen.return_value.communicate.return_value = ("", "")
                adapter.run_child(["true"], {}, ".", ".", limit)
                self.assertEqual(popen.return_value.communicate.call_args.kwargs["timeout"],
                                 limit - after - 1)

    def test_with_no_time_left_the_script_is_not_started(self):
        with mock.patch.object(adapter, "STARTED", adapter.time.monotonic() - 4), \
                mock.patch.object(adapter.subprocess, "Popen") as popen:
            with self.assertRaises(subprocess.TimeoutExpired):
                adapter.run_child(["true"], {}, ".", ".", 5)
            popen.assert_not_called()

    def test_any_failure_while_waiting_stops_the_script(self):
        with mock.patch.object(adapter.subprocess, "Popen") as popen, \
                mock.patch.object(adapter, "_stop") as stop:
            popen.return_value.communicate.side_effect = ValueError("bad output")
            with self.assertRaises(ValueError):
                adapter.run_child(["true"], {}, ".", ".", 5)
            stop.assert_called_once_with(popen.return_value)

    def test_options_are_read_off_the_front_only(self):
        cmd = ["bash", "./hooks/x.sh", "--limit", "9"]
        self.assertEqual(adapter.split_options(["--limit", "5", "--refuse-on-timeout", "x", *cmd]), (5, "x", cmd))
        self.assertEqual(adapter.split_options(cmd), (adapter.DEFAULT_LIMIT_SECONDS, "", cmd))


class PayloadTests(unittest.TestCase):
    def test_run_command_becomes_a_bash_call(self):
        p = {"conversationId": "c", "toolCall": {"name": "run_command", "args": {"CommandLine": "ls -la"}}}
        c = adapter.claude_payload("PreToolUse", p, "/ws")
        self.assertEqual((c["tool_name"], c["tool_input"], c["cwd"]), ("Bash", {"command": "ls -la"}, "/ws"))
        self.assertEqual(c["hook_event_name"], "PreToolUse")

    def test_other_tools_keep_their_name_and_args(self):
        p = {"toolCall": {"name": "browser_click", "args": {"x": 1}}}
        c = adapter.claude_payload("PostToolUse", p, "/ws")
        self.assertEqual((c["tool_name"], c["tool_input"]), ("browser_click", {"x": 1}))

    def test_read_file_and_view_file_become_read_with_file_path(self):
        p_read = {"toolCall": {"name": "read_file", "args": {"Path": "/ws/a.md"}}}
        c_read = adapter.claude_payload("PreToolUse", p_read, "/ws")
        self.assertEqual(c_read["tool_name"], "Read")
        self.assertEqual(c_read["tool_input"]["file_path"], "/ws/a.md")

        p_view = {"toolCall": {"name": "view_file", "args": {"AbsolutePath": "/ws/b.md"}}}
        c_view = adapter.claude_payload("PreToolUse", p_view, "/ws")
        self.assertEqual(c_view["tool_name"], "Read")
        self.assertEqual(c_view["tool_input"]["file_path"], "/ws/b.md")

    def test_write_and_edit_tools_become_write_or_edit_with_file_path(self):
        for agy_name, claude_name, key in (
            ("write_file", "Write", "Path"),
            ("write_to_file", "Write", "TargetFile"),
            ("edit_file", "Edit", "Path"),
            ("replace_file_content", "Edit", "TargetFile"),
            ("multi_replace_file_content", "Edit", "TargetFile"),
        ):
            p = {"toolCall": {"name": agy_name, "args": {key: "/ws/x.py"}}}
            c = adapter.claude_payload("PostToolUse", p, "/ws")
            self.assertEqual(c["tool_name"], claude_name, agy_name)
            self.assertEqual(c["tool_input"]["file_path"], "/ws/x.py", agy_name)

    def test_last_user_input_becomes_the_prompt(self):
        c = adapter.claude_payload("UserPromptSubmit", {"lastUserInput": "fix it"}, "/ws")
        self.assertEqual(c["prompt"], "fix it")

    def test_stop_hook_active_tracks_the_execution_number(self):
        self.assertFalse(adapter.claude_payload("Stop", {"executionNum": 1}, "/w")["stop_hook_active"])
        self.assertTrue(adapter.claude_payload("Stop", {"executionNum": 2}, "/w")["stop_hook_active"])


@unittest.skipIf(os.name == "nt", "the hooks are bash scripts run through python3; "
                 "they are wired for agy on macOS and Linux only (Antigravity-Limitations)")
class EndToEndTests(unittest.TestCase):
    """Run the adapter as agy does: a process, JSON on stdin, JSON on stdout."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ws = Path(self.tmp.name) / "workspace"
        (self.ws / ".harness").mkdir(parents=True)
        # A plugin dir laid out like the emitted one: hooks/<name>/<script> beside the adapter.
        self.plugin = Path(self.tmp.name) / "plugin"
        (self.plugin / "hooks").mkdir(parents=True)
        (self.plugin / "hooks" / "_agy_hook_adapter.py").write_text(_ADAPTER.read_text(encoding="utf-8"))
        for name in ("kill-switch",):
            src = _ROOT / "src" / "developer-safety" / "hooks" / name
            dst = self.plugin / "hooks" / name
            dst.mkdir()
            for f in src.glob("*.sh"):
                (dst / f.name).write_text(f.read_text(encoding="utf-8"))
        self.env = dict(os.environ, TMPDIR=self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _run(self, event, payload, *cmd):
        """The adapter's JSON answer, or None when it printed nothing."""
        proc = subprocess.run(
            [sys.executable, "./hooks/_agy_hook_adapter.py", event, *cmd],
            input=json.dumps(payload), capture_output=True, text=True,
            cwd=self.plugin, env=self.env, timeout=30)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout) if proc.stdout.strip() else None

    def _tool_payload(self):
        return {"conversationId": "c1", "workspacePaths": [str(self.ws)],
                "toolCall": {"name": "run_command", "args": {"CommandLine": "ls"}}}

    def test_kill_switch_passes_through_without_a_stop_file(self):
        out = self._run("PreToolUse", self._tool_payload(), "bash", "./hooks/kill-switch/kill-switch.sh")
        self.assertIsNone(out)  # printed nothing; {} would have been a deny

    def test_kill_switch_denies_when_stop_file_exists(self):
        (self.ws / ".harness" / "STOP").write_text("", encoding="utf-8")
        out = self._run("PreToolUse", self._tool_payload(), "bash", "./hooks/kill-switch/kill-switch.sh")
        self.assertEqual(out["decision"], "deny")
        self.assertIn(".harness/STOP", out["reason"])

    def _slow_hook(self, event, *options):
        """Run a hook that sleeps for longer than the 2 seconds it is given."""
        d = self.plugin / "hooks" / "slow"
        d.mkdir(exist_ok=True)
        (d / "slow.sh").write_text("#!/usr/bin/env bash\nsleep 6\necho late\n", encoding="utf-8")
        return self._run(event, {**self._tool_payload(), "lastUserInput": "hello"},
                         "--limit", "2", *options, "bash", "./hooks/slow/slow.sh")

    def test_a_guard_that_runs_out_of_time_refuses_with_a_reason(self):
        # agy lets a call through when a PreToolUse hook times out, so a guard
        # has to answer before agy's own limit or it guards nothing.
        out = self._slow_hook("PreToolUse", "--refuse-on-timeout", "push-guard")
        self.assertEqual(out["decision"], "deny")
        self.assertIn("push-guard", out["reason"])
        self.assertIn("ran out of time", out["reason"])

    def _assert_child_stops(self):
        """The process whose id the slow hook wrote down is gone soon."""
        pid = (self.plugin / "pid").read_text(encoding="utf-8").strip()
        for _ in range(50):  # init may take a moment to clear the stopped process away
            state = subprocess.run(["ps", "-o", "stat=", "-p", pid], capture_output=True, text=True).stdout.strip()
            if state[:1] in ("", "Z"):
                return
            time.sleep(0.1)
        self.fail(f"the hook's own child is still running (state {state})")

    def test_a_cancelled_adapter_takes_the_script_with_it(self):
        d = self.plugin / "hooks" / "slow"
        d.mkdir()
        (d / "slow.sh").write_text('sleep 20 &\necho $! > "$CLAUDE_PLUGIN_ROOT/pid.tmp"\n'
                                   'mv "$CLAUDE_PLUGIN_ROOT/pid.tmp" "$CLAUDE_PLUGIN_ROOT/pid"\nwait\n', encoding="utf-8")
        proc = subprocess.Popen([sys.executable, "./hooks/_agy_hook_adapter.py", "PreToolUse", "--limit", "30",
                                 "bash", "./hooks/slow/slow.sh"], cwd=self.plugin, env=self.env,
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        proc.stdin.write(json.dumps(self._tool_payload()))
        proc.stdin.close()
        for _ in range(200):
            if (self.plugin / "pid").exists():
                break
            time.sleep(0.1)
        proc.terminate()
        proc.wait(timeout=30)
        proc.stdout.close()
        self._assert_child_stops()

    def test_nothing_a_slow_hook_started_is_left_running(self):
        d = self.plugin / "hooks" / "slow"
        d.mkdir()
        (d / "slow.sh").write_text('sleep 20 &\necho $! > "$CLAUDE_PLUGIN_ROOT/pid"\nwait\n', encoding="utf-8")
        self._run("PreToolUse", self._tool_payload(), "--limit", "5", "bash", "./hooks/slow/slow.sh")
        self._assert_child_stops()

    def test_any_other_hook_that_runs_out_of_time_has_no_opinion(self):
        self.assertIsNone(self._slow_hook("PreToolUse"))
        for event in ("PostToolUse", "SessionStart", "UserPromptSubmit", "Stop"):
            with self.subTest(event=event):
                self.assertEqual(self._slow_hook(event), {})

    def test_a_guard_that_answers_in_time_is_passed_on_unchanged(self):
        guard = ("--limit", "20", "--refuse-on-timeout", "kill-switch",
                 "bash", "./hooks/kill-switch/kill-switch.sh")
        self.assertIsNone(self._run("PreToolUse", self._tool_payload(), *guard))
        (self.ws / ".harness" / "STOP").write_text("", encoding="utf-8")
        out = self._run("PreToolUse", self._tool_payload(), *guard)
        self.assertEqual(out["decision"], "deny")
        self.assertIn(".harness/STOP", out["reason"])

    def test_a_context_note_reaches_the_model_once_per_message(self):
        # The adapter turns a hook's `additionalContext` into an injected step, once per
        # user message. (steer, the hook this used to run, retired in plan 223; a stub
        # stands in for any UserPromptSubmit hook that emits the key.)
        script = self.plugin / "hooks" / "note.sh"
        script.write_text('#!/usr/bin/env bash\necho \'{"additionalContext":"use approach B"}\'\n', encoding="utf-8")
        script.chmod(script.stat().st_mode | stat.S_IXUSR)
        payload = {"conversationId": "c-note", "workspacePaths": [str(self.ws)],
                   "lastUserInput": "go", "invocationNum": 1}
        first = self._run("UserPromptSubmit", payload, "bash", "./hooks/note.sh")
        self.assertEqual(first, {"injectSteps": [{"ephemeralMessage": "use approach B"}]})
        # The same message again (agy's next model call in the turn) is let through untouched.
        self.assertEqual(self._run("UserPromptSubmit", payload, "bash", "./hooks/note.sh"), {})

    def test_a_new_message_in_the_same_conversation_runs_the_hook_again(self):
        script = self.plugin / "hooks" / "echo.sh"
        script.write_text("#!/usr/bin/env bash\necho ran\n", encoding="utf-8")
        script.chmod(script.stat().st_mode | stat.S_IXUSR)
        base = {"conversationId": "c-two", "workspacePaths": [str(self.ws)]}
        a = self._run("UserPromptSubmit", {**base, "lastUserInput": "one"}, "bash", "./hooks/echo.sh")
        b = self._run("UserPromptSubmit", {**base, "lastUserInput": "one"}, "bash", "./hooks/echo.sh")
        c = self._run("UserPromptSubmit", {**base, "lastUserInput": "two"}, "bash", "./hooks/echo.sh")
        self.assertEqual(a, {"injectSteps": [{"ephemeralMessage": "ran"}]})
        self.assertEqual(b, {})
        self.assertEqual(c, {"injectSteps": [{"ephemeralMessage": "ran"}]})

    def test_two_hooks_on_the_same_event_each_answer_the_same_message(self):
        """Every UserPromptSubmit hook runs on PreInvocation. The record that
        says a message was handed over is kept per hook, so the first hook to
        run cannot mark it seen for the rest."""
        for name, word in (("one", "first"), ("two", "second")):
            script = self.plugin / "hooks" / f"{name}.sh"
            script.write_text(f"#!/usr/bin/env bash\necho {word}\n", encoding="utf-8")
            script.chmod(script.stat().st_mode | stat.S_IXUSR)
        payload = {"conversationId": "c-many", "workspacePaths": [str(self.ws)],
                   "lastUserInput": "same words"}
        one = self._run("UserPromptSubmit", payload, "bash", "./hooks/one.sh")
        two = self._run("UserPromptSubmit", payload, "bash", "./hooks/two.sh")
        self.assertEqual(one, {"injectSteps": [{"ephemeralMessage": "first"}]})
        self.assertEqual(two, {"injectSteps": [{"ephemeralMessage": "second"}]})
        # Each is still held to once per message.
        self.assertEqual(self._run("UserPromptSubmit", payload, "bash", "./hooks/one.sh"), {})
        self.assertEqual(self._run("UserPromptSubmit", payload, "bash", "./hooks/two.sh"), {})

    def test_the_same_hook_in_two_plugins_keeps_separate_records(self):
        other = Path(self.tmp.name) / "other-plugin"
        (other / "hooks").mkdir(parents=True)
        (other / "hooks" / "_agy_hook_adapter.py").write_text(
            _ADAPTER.read_text(encoding="utf-8"))
        script = other / "hooks" / "echo.sh"
        script.write_text("#!/usr/bin/env bash\necho other\n", encoding="utf-8")
        script.chmod(script.stat().st_mode | stat.S_IXUSR)
        mine = self.plugin / "hooks" / "echo.sh"
        mine.write_text("#!/usr/bin/env bash\necho mine\n", encoding="utf-8")
        mine.chmod(mine.stat().st_mode | stat.S_IXUSR)
        payload = {"conversationId": "c-plug", "workspacePaths": [str(self.ws)],
                   "lastUserInput": "hello"}
        a = self._run("UserPromptSubmit", payload, "bash", "./hooks/echo.sh")
        proc = subprocess.run(
            [sys.executable, "./hooks/_agy_hook_adapter.py", "UserPromptSubmit",
             "bash", "./hooks/echo.sh"],
            input=json.dumps(payload), capture_output=True, text=True,
            cwd=other, env=self.env, timeout=30)
        self.assertEqual(a, {"injectSteps": [{"ephemeralMessage": "mine"}]})
        self.assertEqual(json.loads(proc.stdout),
                         {"injectSteps": [{"ephemeralMessage": "other"}]})

    def _post_tool(self, conversation, message, code=1):
        script = self.plugin / "hooks" / "check.sh"
        script.write_text(f'#!/usr/bin/env bash\necho "{message}" >&2\nexit {code}\n', encoding="utf-8")
        return self._run("PostToolUse", {
            "conversationId": conversation, "workspacePaths": [str(self.ws)],
            "toolCall": {"name": "write_file", "args": {"Path": "/ws/a"}}}, "bash", "./hooks/check.sh")

    def _feedback(self, conversation):
        return self._run(adapter.FEEDBACK_EVENT, {"conversationId": conversation, "invocationNum": 2})

    def test_post_tool_use_text_reaches_the_next_model_call_once(self):
        # The answer itself is empty: agy rejects any field on PostToolUse.
        self.assertEqual(self._post_tool("c-post", "first failed"), {})
        self.assertEqual(self._post_tool("c-post", "second failed"), {})
        self.assertEqual(self._feedback("c-post"),
                         {"injectSteps": [{"ephemeralMessage": "first failed\nsecond failed"}]})
        self.assertEqual(self._feedback("c-post"), {})

    def test_post_tool_use_text_stays_in_its_conversation(self):
        self._post_tool("c-a", "for a")
        self.assertEqual(self._feedback("c-b"), {})
        self.assertEqual(self._feedback(""), {})
        self.assertEqual(self._feedback("c-a"), {"injectSteps": [{"ephemeralMessage": "for a"}]})

    def test_post_tool_use_without_a_conversation_is_not_queued(self):
        self.assertEqual(self._post_tool("", "nobody's"), {})
        self.assertEqual(self._feedback(""), {})

    def test_a_silent_post_tool_use_hook_queues_nothing(self):
        script = self.plugin / "hooks" / "quiet.sh"
        script.write_text("#!/usr/bin/env bash\nexit 0\n", encoding="utf-8")
        self._run("PostToolUse", {"conversationId": "c-q", "workspacePaths": [str(self.ws)]},
                  "bash", "./hooks/quiet.sh")
        self.assertEqual(self._feedback("c-q"), {})

    def test_long_post_tool_use_text_keeps_its_end(self):
        self._post_tool("c-long", "x" * 9000 + " VERDICT")
        text = self._feedback("c-long")["injectSteps"][0]["ephemeralMessage"]
        self.assertTrue(text.endswith("VERDICT"))
        self.assertLess(len(text), adapter.FEEDBACK_MAX_CHARS + 100)

    def test_a_queue_others_can_write_to_is_not_read(self):
        self._post_tool("c-open", "kept")
        base = Path(self.tmp.name) / f"crickets-agy-feedback-{os.getuid()}"
        base.chmod(0o777)
        self.assertEqual(self._feedback("c-open"), {})

    def test_the_script_runs_from_the_workspace_with_claude_env(self):
        script = self.plugin / "hooks" / "where.sh"
        script.write_text('#!/usr/bin/env bash\necho "$PWD|$CLAUDE_PROJECT_DIR"\n', encoding="utf-8")
        out = self._run("SessionStart", {"workspacePaths": [str(self.ws)]}, "bash", "./hooks/where.sh")
        said = out["injectSteps"][0]["systemMessage"]["systemMessage"]
        real = os.path.realpath(self.ws)
        self.assertEqual(said, f"{real}|{self.ws}")

    def test_a_crashing_adapter_fails_open_the_way_each_event_expects(self):
        def run(event):
            return subprocess.run([sys.executable, "./hooks/_agy_hook_adapter.py", event,
                                   "bash", "./hooks/does-not-exist.sh"],
                                  input="not json at all", capture_output=True, text=True,
                                  cwd=self.plugin, env=self.env, timeout=30)
        tool = run("PreToolUse")
        self.assertEqual((tool.returncode, tool.stdout), (0, ""))  # NOT {} — that denies the call
        unreadable = self._run("PreToolUse", self._tool_payload(), "--limit", "soon", "true")
        self.assertIsNone(unreadable)
        stop = run("Stop")
        self.assertEqual((stop.returncode, json.loads(stop.stdout)), (0, {}))


if __name__ == "__main__":
    unittest.main()
