"""Offline unit tests for ~/code/roles-core/hooks/pillar1-shadow-trigger.py."""
from __future__ import annotations

import importlib.util
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

SPEC = importlib.util.spec_from_file_location(
    "pillar1_shadow_trigger",
    Path(__file__).with_name("pillar1-shadow-trigger.py"),
)
trigger = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(trigger)


def _write_shadow_lines(
    path: Path,
    count: int,
    *,
    caller: str = "user_cli",
    phases: tuple[str, ...] = ("grill", "execute", "direct_qa"),
    append: bool = False,
) -> None:
    mode = "a" if append else "w"
    with open(path, mode, encoding="utf-8") as fh:
        for idx in range(count):
            row = {
                "timestamp_utc": "2026-12-08T23:00:00Z",
                "prompt_sha256": f"sha-{idx}",
                "prompt_preview": f"prompt {idx}",
                "prompt_len": 10,
                "session_phase": phases[idx % len(phases)],
                "role": "builder",
                "subroles": ["builder"],
                "mode": "single",
                "n": 1,
                "model": "jev-1.14.0",
                "latency_ms": 50,
                "source": "jev",
                "caller": caller,
            }
            fh.write(json.dumps(row) + "\n")


class TestPillar1ShadowTrigger(unittest.TestCase):
    def _env_for(self, td: str, *, no_browser: str = "0", threshold: str = "100") -> dict[str, str]:
        root = Path(td)
        return {
            "PILLAR1_SHADOW_LOG": str(root / "jev5q_shadow.jsonl"),
            "PILLAR1_SHADOW_STATE": str(root / "trigger_state.json"),
            "PILLAR1_SHADOW_HTML": str(root / "reminder_100.html"),
            "PILLAR1_SHADOW_THRESHOLD": threshold,
            "PILLAR1_NO_BROWSER": no_browser,
        }

    def test_missing_empty_and_99_lines_return_noop_and_zero_browser(self):
        with tempfile.TemporaryDirectory() as td:
            env = self._env_for(td)
            log_path = Path(env["PILLAR1_SHADOW_LOG"])
            with mock.patch.dict(os.environ, env, clear=False):
                with mock.patch.object(trigger.subprocess, "Popen") as popen_mock:
                    # Missing log
                    self.assertEqual(trigger.run_hook("antigravity"), {})
                    # Empty log
                    log_path.write_text("", encoding="utf-8")
                    self.assertEqual(trigger.run_hook("claude_code"), {})
                    # 99 eligible lines
                    _write_shadow_lines(log_path, 99)
                    self.assertEqual(trigger.run_hook("antigravity"), {})
                    self.assertEqual(trigger.run_hook("claude_code"), {})
                    popen_mock.assert_not_called()
            self.assertFalse(Path(env["PILLAR1_SHADOW_HTML"]).exists())

    def test_subagent_hook_lines_excluded_from_eligible_count(self):
        with tempfile.TemporaryDirectory() as td:
            env = self._env_for(td)
            log_path = Path(env["PILLAR1_SHADOW_LOG"])
            _write_shadow_lines(log_path, 99, caller="user_cli")
            _write_shadow_lines(log_path, 50, caller="subagent_hook", append=True)
            with mock.patch.dict(os.environ, env, clear=False):
                with mock.patch.object(trigger.subprocess, "Popen") as popen_mock:
                    self.assertEqual(trigger.run_hook("antigravity"), {})
                    popen_mock.assert_not_called()
                eligible, total, _ = trigger.count_shadow_log(log_path)
            self.assertEqual(eligible, 99)
            self.assertEqual(total, 149)

    def test_triggers_at_100_both_runtimes_html_and_opens_chrome_once_only(self):
        with tempfile.TemporaryDirectory() as td:
            env = self._env_for(td, no_browser="0")
            log_path = Path(env["PILLAR1_SHADOW_LOG"])
            html_path = Path(env["PILLAR1_SHADOW_HTML"])
            state_path = Path(env["PILLAR1_SHADOW_STATE"])
            _write_shadow_lines(log_path, 100, caller="user_cli")

            with (
                mock.patch.dict(os.environ, env, clear=False),
                mock.patch.object(trigger.sys, "platform", "darwin"),
                mock.patch.object(trigger.subprocess, "Popen") as popen_mock,
            ):
                ag_out = trigger.run_hook("antigravity")
                self.assertIn("injectSteps", ag_out)
                ag_msg = ag_out["injectSteps"][0]["systemMessage"]["systemMessage"]
                self.assertIn("**[PILLAR 1 — JEV 5Q SHADOW LOG HIT 100/100 PROMPTS — ACTION REQUIRED]**", ag_msg)
                self.assertIn("**TELL DRAKE IN BOLD AT THE TOP OF YOUR RESPONSE", ag_msg)
                self.assertIn("grill=34, execute=33, direct_qa=33", ag_msg)
                self.assertEqual(popen_mock.call_count, 1)
                cmd = popen_mock.call_args[0][0]
                self.assertEqual(cmd[:3], ["open", "-a", "Google Chrome"])
                self.assertTrue(cmd[3].startswith("file://"))

                # HTML generated with bold reminder & exact file paths
                self.assertTrue(html_path.is_file())
                html_text = html_path.read_text(encoding="utf-8")
                self.assertIn("PILLAR 1 (JEV 5Q) SHADOW LOG HIT 100 PROMPTS", html_text)
                self.assertIn("<strong>", html_text)
                self.assertIn("SUMMARY.md", html_text)
                self.assertIn("SPEC.md", html_text)
                self.assertIn("--ack", html_text)

                # At 101 lines on Claude Code: still injects bold reminder, does NOT reopen Chrome
                _write_shadow_lines(log_path, 1, caller="user_cli", append=True)
                cc_out = trigger.run_hook("claude_code")
                self.assertIn("hookSpecificOutput", cc_out)
                self.assertEqual(cc_out["hookSpecificOutput"]["hookEventName"], "UserPromptSubmit")
                cc_msg = cc_out["hookSpecificOutput"]["additionalContext"]
                self.assertIn("**[PILLAR 1 — JEV 5Q SHADOW LOG HIT 101/100 PROMPTS — ACTION REQUIRED]**", cc_msg)
                self.assertEqual(popen_mock.call_count, 1)

                state = json.loads(state_path.read_text(encoding="utf-8"))
                self.assertEqual(state["status"], "triggered")
                self.assertTrue(state["chrome_opened_at"])
                self.assertEqual(state["triggered_at_count"], 100)

    def test_no_browser_flag_suppresses_chrome_launch(self):
        with tempfile.TemporaryDirectory() as td:
            env = self._env_for(td, no_browser="1")
            log_path = Path(env["PILLAR1_SHADOW_LOG"])
            _write_shadow_lines(log_path, 100)
            with (
                mock.patch.dict(os.environ, env, clear=False),
                mock.patch.object(trigger.sys, "platform", "darwin"),
                mock.patch.object(trigger.subprocess, "Popen") as popen_mock,
            ):
                out = trigger.run_hook("claude_code")
                self.assertIn("hookSpecificOutput", out)
                popen_mock.assert_not_called()

    def test_ack_silences_and_reset_rearms(self):
        with tempfile.TemporaryDirectory() as td:
            env = self._env_for(td)
            log_path = Path(env["PILLAR1_SHADOW_LOG"])
            _write_shadow_lines(log_path, 100)
            with (
                mock.patch.dict(os.environ, env, clear=False),
                mock.patch.object(trigger.subprocess, "Popen") as popen_mock,
            ):
                buf = io.StringIO()
                with mock.patch("sys.stdout", buf):
                    rc = trigger.main(["--ack"])
                self.assertEqual(rc, 0)
                self.assertEqual(trigger.run_hook("antigravity"), {})
                self.assertEqual(trigger.run_hook("claude_code"), {})
                popen_mock.assert_not_called()

                buf2 = io.StringIO()
                with mock.patch("sys.stdout", buf2):
                    rc2 = trigger.main(["--reset"])
                self.assertEqual(rc2, 0)
                self.assertFalse(Path(env["PILLAR1_SHADOW_STATE"]).exists())

    def test_snooze_25_silences_100_to_124_and_retriggers_at_125_with_chrome(self):
        with tempfile.TemporaryDirectory() as td:
            env = self._env_for(td, no_browser="0")
            log_path = Path(env["PILLAR1_SHADOW_LOG"])
            _write_shadow_lines(log_path, 100)

            with (
                mock.patch.dict(os.environ, env, clear=False),
                mock.patch.object(trigger.sys, "platform", "darwin"),
                mock.patch.object(trigger.subprocess, "Popen") as popen_mock,
            ):
                # Initial trigger at 100
                out100 = trigger.run_hook("antigravity")
                self.assertIn("injectSteps", out100)
                self.assertEqual(popen_mock.call_count, 1)

                # Snooze 25 -> snoozed_until = 125, resets chrome_opened_at
                with mock.patch("sys.stdout", io.StringIO()):
                    rc = trigger.main(["--snooze", "25"])
                self.assertEqual(rc, 0)

                # At 100 and 124 -> silenced
                self.assertEqual(trigger.run_hook("antigravity"), {})
                _write_shadow_lines(log_path, 24, append=True)
                self.assertEqual(trigger.run_hook("claude_code"), {})
                self.assertEqual(popen_mock.call_count, 1)

                # At 125 -> re-triggers AND reopens Chrome once
                _write_shadow_lines(log_path, 1, append=True)
                out125 = trigger.run_hook("claude_code")
                self.assertIn("hookSpecificOutput", out125)
                self.assertIn("125/100", out125["hookSpecificOutput"]["additionalContext"])
                self.assertEqual(popen_mock.call_count, 2)

                # At 126 -> reminder stays active, Chrome not launched a 3rd time
                _write_shadow_lines(log_path, 1, append=True)
                out126 = trigger.run_hook("antigravity")
                self.assertIn("injectSteps", out126)
                self.assertEqual(popen_mock.call_count, 2)

    def test_status_and_malformed_jsonl_lines_handled_safely(self):
        with tempfile.TemporaryDirectory() as td:
            env = self._env_for(td)
            log_path = Path(env["PILLAR1_SHADOW_LOG"])
            with open(log_path, "w", encoding="utf-8") as fh:
                fh.write("{not valid json\n")
                fh.write("\n")
                fh.write("[1, 2, 3]\n")
                fh.write(json.dumps({"caller": "user_cli", "session_phase": "grill"}) + "\n")
                fh.write(json.dumps({"caller": "user_cli", "session_phase": "execute"}) + "\n")
                fh.write(json.dumps({"caller": "user_cli", "session_phase": None}) + "\n")
                fh.write(json.dumps({"caller": "subagent_hook", "session_phase": "direct_qa"}) + "\n")

            with mock.patch.dict(os.environ, env, clear=False):
                buf = io.StringIO()
                with mock.patch("sys.stdout", buf):
                    rc = trigger.main(["--status"])
                self.assertEqual(rc, 0)
                status = json.loads(buf.getvalue())
            self.assertEqual(status["eligible_count"], 2)
            self.assertEqual(status["total_lines"], 4)
            self.assertEqual(status["threshold"], 100)
            self.assertEqual(status["remaining"], 98)
            self.assertEqual(status["phase_counts"], {"grill": 1, "execute": 1, "direct_qa": 0})
            self.assertEqual(status["status"], "armed")

    def test_runtime_detection_from_stdin_payload(self):
        self.assertEqual(trigger.detect_runtime({"hookEventName": "PreInvocation", "conversationId": "c1"}), "antigravity")
        self.assertEqual(trigger.detect_runtime({"hook_event_name": "UserPromptSubmit", "prompt": "hi"}), "claude_code")
        self.assertEqual(trigger.detect_runtime({"hookEventName": "PreInvocation"}, override="claude_code"), "claude_code")


if __name__ == "__main__":
    unittest.main()
