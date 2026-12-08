#!/usr/bin/env python3
"""Comprehensive stdlib unittest suite for dual-runtime hooks/grill-panel-hook.py."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
HOOK_SCRIPT = REPO_ROOT / "hooks" / "grill-panel-hook.py"
CLI_SCRIPT = REPO_ROOT / "bin" / "grill-panel.py"


def run_hook(
    payload: dict[str, Any],
    *,
    state_path: Path,
    extra_env: dict[str, str] | None = None,
) -> tuple[int, dict[str, Any] | None, str]:
    env = os.environ.copy()
    env["GRILL_PANEL_STATE"] = str(state_path)
    env["GRILL_PANEL_SCRIPT"] = str(CLI_SCRIPT)
    env.pop("GRILL_PANEL_BYPASS", None)
    if extra_env:
        env.update(extra_env)
    proc = subprocess.run(
        [sys.executable, str(HOOK_SCRIPT)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    out_str = proc.stdout.strip()
    parsed = json.loads(out_str) if out_str else None
    return proc.returncode, parsed, proc.stderr


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(CLI_SCRIPT), *args],
        capture_output=True,
        text=True,
        check=False,
    )


class TestAntigravityHook(unittest.TestCase):
    def test_non_grill_ask_question_allows_immediately(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            st = Path(td) / "grill_state.json"
            rc, out, err = run_hook(
                {
                    "hookEventName": "PreToolUse",
                    "conversationId": "c1",
                    "toolCall": {"name": "ask_question", "args": {"questions": [{"question": "Pick DB?"}]}},
                },
                state_path=st,
            )
            self.assertEqual(rc, 0, msg=err)
            self.assertEqual(out, {"decision": "allow"})

    def test_general_grill_lifecycle_and_neon_enforcement(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            st = Path(td) / "grill_state.json"
            # 1. PreInvocation activates general grill
            rc, out, err = run_hook(
                {
                    "hookEventName": "PreInvocation",
                    "conversationId": "c-gen",
                    "artifactDirectoryPath": td,
                    "lastUserInput": "/grill-me on the new billing API architecture",
                },
                state_path=st,
            )
            self.assertEqual(rc, 0, msg=err)
            assert out is not None
            self.assertIn("injectSteps", out)
            step = out["injectSteps"][0]
            self.assertNotIn("metadata", step)
            msg = step["systemMessage"]["systemMessage"]
            self.assertIn("mode=`general`", msg)
            self.assertLessEqual(len(msg), 3500)

            # 2. ask_question blocked before Neon questioner dispatched
            _, out, _ = run_hook(
                {
                    "hookEventName": "PreToolUse",
                    "conversationId": "c-gen",
                    "toolCall": {"name": "ask_question", "args": {"questions": [{"question": "Rate limits?"}]}},
                },
                state_path=st,
            )
            assert out is not None
            self.assertEqual(out["decision"], "deny")
            self.assertIn("Phase 1 questioner", out["reason"])

            # 3. Flash / flash_lite rejected for grill questioner
            for bad_model in ("flash", "flash_lite"):
                _, out, _ = run_hook(
                    {
                        "hookEventName": "PreToolUse",
                        "conversationId": "c-gen",
                        "toolCall": {
                            "name": "invoke_subagent",
                            "args": {
                                "TypeName": "analyst",
                                "Model": bad_model,
                                "Prompt": "[grill-questioner: round=1 role=analyst subrole=analyst-objective]\nRead RFC.",
                            },
                        },
                    },
                    state_path=st,
                )
                assert out is not None
                self.assertEqual(out["decision"], "deny")
                self.assertIn("Non-Neon model", out["reason"])

            # 4. Neon (inherit) questioner allowed & recorded
            _, out, _ = run_hook(
                {
                    "hookEventName": "PreToolUse",
                    "conversationId": "c-gen",
                    "toolCall": {
                        "name": "invoke_subagent",
                        "args": {
                            "TypeName": "analyst",
                            "Model": "inherit",
                            "Prompt": "[grill-questioner: round=1 role=analyst subrole=analyst-objective]\nRead RFC.",
                        },
                    },
                },
                state_path=st,
            )
            self.assertEqual(out, {"decision": "allow"})

            # 5. ask_question now allowed in general mode (no blind answerers required!)
            _, out, _ = run_hook(
                {
                    "hookEventName": "PreToolUse",
                    "conversationId": "c-gen",
                    "toolCall": {"name": "ask_question", "args": {"questions": [{"question": "Rate limits?"}]}},
                },
                state_path=st,
            )
            self.assertEqual(out, {"decision": "allow"})

    def test_microlab_full_gate_blindness_multibatch_and_next_round(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            st = Path(td) / "grill_state.json"

            # 1. Activate microlab grill
            _, out, _ = run_hook(
                {
                    "hookEventName": "PreInvocation",
                    "conversationId": "c-ml",
                    "artifactDirectoryPath": td,
                    "lastUserInput": "/grill-me on ~/Desktop/Microlab/prompt-ab study.toml before launch",
                },
                state_path=st,
            )
            assert out is not None
            self.assertIn("mode=`microlab`", out["injectSteps"][0]["systemMessage"]["systemMessage"])

            # 2. ask_question denied (missing questioners & blind seats)
            _, out, _ = run_hook(
                {
                    "hookEventName": "PreToolUse",
                    "conversationId": "c-ml",
                    "toolCall": {"name": "ask_question", "args": {"questions": [{"question": "Null arm?"}]}},
                },
                state_path=st,
            )
            assert out is not None
            self.assertEqual(out["decision"], "deny")
            self.assertIn("Phase 1 questioners", out["reason"])
            self.assertIn("Phase 2 blind experimenters", out["reason"])
            self.assertIn("Phase 2 blind analysts", out["reason"])

            # 3. Dispatch 2 Neon experimenter questioners
            for sr in ("experimenter-design", "experimenter-instrument"):
                _, out, _ = run_hook(
                    {
                        "hookEventName": "PreToolUse",
                        "conversationId": "c-ml",
                        "toolCall": {
                            "name": "invoke_subagent",
                            "args": {
                                "TypeName": "experimenter",
                                "Model": "inherit",
                                "Prompt": f"[grill-questioner: round=1 role=experimenter subrole={sr}]\nInspect study.toml.",
                            },
                        },
                    },
                    state_path=st,
                )
                self.assertEqual(out, {"decision": "allow"})

            # 4. Blindness guard DENIES dirty blind prompts
            dirty_prompts = [
                "[grill-blind: round=1 role=experimenter subrole=experimenter-design qids=Q1]\nPick option (Recommended)",
                "[grill-blind: round=1 role=experimenter subrole=experimenter-design qids=Q1]\n➡️ Use CUPED",
                "[grill-blind: round=1 role=experimenter subrole=experimenter-design qids=Q1]\nQ1?\nOptions:\n- A\n- B",
                "[grill-blind: round=1 role=experimenter subrole=experimenter-design qids=Q1]\nQ1? Drake answered Option A.",
            ]
            for dp in dirty_prompts:
                _, out, _ = run_hook(
                    {
                        "hookEventName": "PreToolUse",
                        "conversationId": "c-ml",
                        "toolCall": {
                            "name": "invoke_subagent",
                            "args": {"TypeName": "experimenter", "Model": "inherit", "Prompt": dp},
                        },
                    },
                    state_path=st,
                )
                assert out is not None
                self.assertEqual(out["decision"], "deny", msg=dp)
                self.assertIn("Double-blind leak", out["reason"])

            # 5. Dispatch 2 experimenter + 2 analyst clean blind Neon panelists
            clean_seats = [
                ("experimenter", "experimenter-design"),
                ("experimenter", "experimenter-readout"),
                ("analyst", "analyst-objective"),
                ("analyst", "analyst-measure"),
            ]
            for role, sr in clean_seats:
                _, out, _ = run_hook(
                    {
                        "hookEventName": "PreToolUse",
                        "conversationId": "c-ml",
                        "toolCall": {
                            "name": "invoke_subagent",
                            "args": {
                                "TypeName": role,
                                "Model": "inherit",
                                "Prompt": (
                                    f"[grill-blind: round=1 role={role} subrole={sr} qids=Q1,Q2]\n"
                                    "### Q1\nWhat should the null arm and MDE be for this study?"
                                ),
                            },
                        },
                    },
                    state_path=st,
                )
                self.assertEqual(out, {"decision": "allow"})

            # 6. Double-blind user-side leak check DENIES leaking blind answers to Drake
            _, out, _ = run_hook(
                {
                    "hookEventName": "PreToolUse",
                    "conversationId": "c-ml",
                    "toolCall": {
                        "name": "ask_question",
                        "args": {
                            "questions": [
                                {"question": "experimenter-design answered 3% MDE. What MDE do you want?"}
                            ]
                        },
                    },
                },
                state_path=st,
            )
            assert out is not None
            self.assertEqual(out["decision"], "deny")
            self.assertIn("Double-blind violation", out["reason"])

            # 7. Clean ask_question ALLOWED (batch 1 AND batch 2 of round 1 multi-batch frontier!)
            for batch_idx in (1, 2):
                _, out, _ = run_hook(
                    {
                        "hookEventName": "PreToolUse",
                        "conversationId": "c-ml",
                        "toolCall": {
                            "name": "ask_question",
                            "args": {
                                "questions": [
                                    {"question": f"Batch {batch_idx}: What should the null arm be?"}
                                ]
                            },
                        },
                    },
                    state_path=st,
                )
                self.assertEqual(out, {"decision": "allow"})

            # 8. PreInvocation after asked_user == True and revealed == False emits high-priority reveal reminder
            _, out, _ = run_hook(
                {
                    "hookEventName": "PreInvocation",
                    "conversationId": "c-ml",
                    "artifactDirectoryPath": td,
                    "lastUserInput": "Here are my answers: Q1=prod null arm",
                },
                state_path=st,
            )
            assert out is not None
            msg = out["injectSteps"][0]["systemMessage"]["systemMessage"]
            self.assertIn("DOUBLE-BLIND REVEAL PENDING", msg)

            # 9. Advancing to round 2 via next-round RE-ARMS the hook gate!
            r_next = run_cli("next-round", "--state", str(st), "--topic", "Round 2 follow-up")
            self.assertEqual(r_next.returncode, 0, msg=r_next.stderr)

            _, out, _ = run_hook(
                {
                    "hookEventName": "PreToolUse",
                    "conversationId": "c-ml",
                    "toolCall": {
                        "name": "ask_question",
                        "args": {"questions": [{"question": "Round 2 deeper question?"}]},
                    },
                },
                state_path=st,
            )
            assert out is not None
            self.assertEqual(out["decision"], "deny")
            self.assertIn("Round 2", out["reason"])

    def test_subagent_ignored_and_opt_out_deactivates(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            st = Path(td) / "grill_state.json"
            tp = Path(td) / "transcript.jsonl"
            tp.write_text(
                json.dumps({"source": "SYSTEM_SDK", "type": "SYSTEM_MESSAGE", "content": "hook"}) + "\n"
                + json.dumps({"source": "SYSTEM", "type": "SYSTEM_MESSAGE", "content": "[Message] sender=parent /grill-me"}) + "\n",
                encoding="utf-8",
            )
            # Subagent PreInvocation is a no-op
            _, out, _ = run_hook(
                {
                    "hookEventName": "PreInvocation",
                    "conversationId": "sub-1",
                    "transcriptPath": str(tp),
                    "lastUserInput": "[Message] timestamp=2026-12-08 sender=parent /grill-me",
                },
                state_path=st,
            )
            self.assertEqual(out, {})
            self.assertFalse(st.exists())

            # Activate, then opt out
            run_hook(
                {
                    "hookEventName": "PreInvocation",
                    "conversationId": "main-1",
                    "lastUserInput": "/grill-me on this design",
                },
                state_path=st,
            )
            self.assertTrue(st.exists())

            _, out, _ = run_hook(
                {
                    "hookEventName": "PreInvocation",
                    "conversationId": "main-1",
                    "lastUserInput": "Please skip grill panel for this session",
                },
                state_path=st,
            )
            self.assertEqual(out, {})

            # ask_question now allowed immediately
            _, out, _ = run_hook(
                {
                    "hookEventName": "PreToolUse",
                    "conversationId": "main-1",
                    "toolCall": {"name": "ask_question", "args": {"questions": [{"question": "Proceed?"}]}},
                },
                state_path=st,
            )
            self.assertEqual(out, {"decision": "allow"})

    def test_transcript_full_upgrade_and_fail_open(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            st = Path(td) / "grill_state.json"
            tp = Path(td) / "transcript.jsonl"
            tp_full = Path(td) / "transcript_full.jsonl"
            tp.write_text(
                json.dumps({"source": "USER_EXPLICIT", "type": "USER_INPUT", "content": "truncated..."}) + "\n",
                encoding="utf-8",
            )
            tp_full.write_text(
                json.dumps({"source": "USER_EXPLICIT", "type": "USER_INPUT", "content": "/grill-me on this roadmap"}) + "\n",
                encoding="utf-8",
            )

            # Turn 1 reads transcript_full.jsonl -> general mode
            _, out, _ = run_hook(
                {
                    "hookEventName": "PreInvocation",
                    "conversationId": "c-upg",
                    "transcriptPath": str(tp),
                    "lastUserInput": "truncated...",
                },
                state_path=st,
            )
            assert out is not None
            self.assertIn("mode=`general`", out["injectSteps"][0]["systemMessage"]["systemMessage"])

            # Turn 2 mentions study.toml + /grill-me -> upgrades active session to microlab
            with open(tp_full, "a", encoding="utf-8") as f:
                f.write(
                    json.dumps(
                        {
                            "source": "USER_EXPLICIT",
                            "type": "USER_INPUT",
                            "content": "Actually let's keep grilling on ~/Desktop/Microlab/s2 study.toml",
                        }
                    )
                    + "\n"
                )
            _, out, _ = run_hook(
                {
                    "hookEventName": "PreInvocation",
                    "conversationId": "c-upg",
                    "transcriptPath": str(tp),
                },
                state_path=st,
            )
            assert out is not None
            self.assertIn("mode=`microlab`", out["injectSteps"][0]["systemMessage"]["systemMessage"])

            # Fail-open on malformed JSON stdin
            proc = subprocess.run(
                [sys.executable, str(HOOK_SCRIPT)],
                input="{not valid json",
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0)

    def test_additional_metadata_stripped_and_does_not_bleed_microlab(self) -> None:
        wrapped = (
            "<USER_SETTINGS_CHANGE>model=neon</USER_SETTINGS_CHANGE>\n"
            "<USER_REQUEST>/grill-me our pricing plan</USER_REQUEST>\n"
            "<ADDITIONAL_METADATA>Other open documents: - "
            "/Users/x/Desktop/Microlab/2026-11-25-foo/spec.v1.md</ADDITIONAL_METADATA>"
        )
        with tempfile.TemporaryDirectory() as td:
            # 1. Via lastUserInput
            st1 = Path(td) / "state_last.json"
            rc, out, err = run_hook(
                {
                    "hookEventName": "PreInvocation",
                    "conversationId": "c-meta-1",
                    "artifactDirectoryPath": td,
                    "lastUserInput": wrapped,
                },
                state_path=st1,
            )
            self.assertEqual(rc, 0, msg=err)
            assert out is not None
            msg = out["injectSteps"][0]["systemMessage"]["systemMessage"]
            self.assertIn("mode=`general`", msg)
            self.assertNotIn("mode=`microlab`", msg)
            st1_data = json.loads(st1.read_text(encoding="utf-8"))
            self.assertEqual(st1_data["mode"], "general")
            self.assertEqual(st1_data["study_dir"], "")
            self.assertEqual(st1_data["topic"], "/grill-me our pricing plan")

            # 2. Via transcript_full.jsonl
            st2 = Path(td) / "state_tr.json"
            tp = Path(td) / "transcript.jsonl"
            tp_full = Path(td) / "transcript_full.jsonl"
            tp.write_text("", encoding="utf-8")
            tp_full.write_text(
                json.dumps({"source": "USER_EXPLICIT", "type": "USER_INPUT", "content": wrapped}) + "\n",
                encoding="utf-8",
            )
            rc, out, err = run_hook(
                {
                    "hookEventName": "PreInvocation",
                    "conversationId": "c-meta-2",
                    "transcriptPath": str(tp),
                    "lastUserInput": "fallback",
                },
                state_path=st2,
            )
            self.assertEqual(rc, 0, msg=err)
            assert out is not None
            msg2 = out["injectSteps"][0]["systemMessage"]["systemMessage"]
            self.assertIn("mode=`general`", msg2)
            st2_data = json.loads(st2.read_text(encoding="utf-8"))
            self.assertEqual(st2_data["mode"], "general")
            self.assertEqual(st2_data["study_dir"], "")

    def test_meta_engineering_prompt_ignored_and_real_study_dir_exact(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            st = Path(td) / "grill_state.json"
            # Meta-engineering prompt with Microlab open tab in ADDITIONAL_METADATA -> must NOT activate
            meta_wrapped = (
                "<USER_REQUEST>When grilling about an experimenter inside of microlab, "
                "I want this done as a hook, or script, with a note in the README.</USER_REQUEST>\n"
                "<ADDITIONAL_METADATA>Other open documents: - "
                "/Users/x/Desktop/Microlab/2026-11-25-build-decision-gates/spec.final.md</ADDITIONAL_METADATA>"
            )
            rc, out, err = run_hook(
                {
                    "hookEventName": "PreInvocation",
                    "conversationId": "c-meta-false",
                    "lastUserInput": meta_wrapped,
                },
                state_path=st,
            )
            self.assertEqual(rc, 0, msg=err)
            self.assertEqual(out, {})
            self.assertFalse(st.exists())

            # Real grill request activates microlab with exact study_dir (no /spec suffix)
            real_wrapped = (
                "<USER_REQUEST>Grill me about this experimenter spec in microlab: "
                "/Users/x/Desktop/Microlab/2026-11-25-build-decision-gates/spec.final.md</USER_REQUEST>"
            )
            rc, out, err = run_hook(
                {
                    "hookEventName": "PreInvocation",
                    "conversationId": "c-meta-true",
                    "lastUserInput": real_wrapped,
                },
                state_path=st,
            )
            self.assertEqual(rc, 0, msg=err)
            assert out is not None
            msg = out["injectSteps"][0]["systemMessage"]["systemMessage"]
            self.assertIn("mode=`microlab`", msg)
            st_data = json.loads(st.read_text(encoding="utf-8"))
            self.assertEqual(st_data["mode"], "microlab")
            self.assertEqual(
                st_data["study_dir"],
                "/Users/x/Desktop/Microlab/2026-11-25-build-decision-gates",
            )

    def test_antigravity_pretooluse_fails_open_when_script_missing_or_exception(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            st = Path(td) / "grill_state.json"
            # 1. Missing grill-panel.py on Antigravity PreToolUse must fail-open with {"decision": "allow"}
            # (never {}, which Antigravity CLI treats as a PreToolUse deny).
            for tool_call in (
                {"name": "invoke_subagent", "args": {"TypeName": "recon", "Prompt": "Scan files"}},
                {"name": "ask_question", "args": {"questions": [{"question": "Continue?"}]}},
            ):
                rc, out, err = run_hook(
                    {
                        "hookEventName": "PreToolUse",
                        "conversationId": "c-missing-gp",
                        "toolCall": tool_call,
                    },
                    state_path=st,
                    extra_env={"GRILL_PANEL_SCRIPT": str(Path(td) / "nonexistent-grill-panel.py")},
                )
                self.assertEqual(rc, 0, msg=err)
                self.assertEqual(out, {"decision": "allow"})

            # Non-PreToolUse with missing script still returns {} noop
            for ev in ("PreInvocation", "PostToolUse"):
                rc, out, err = run_hook(
                    {"hookEventName": ev, "conversationId": "c-missing-gp"},
                    state_path=st,
                    extra_env={"GRILL_PANEL_SCRIPT": str(Path(td) / "nonexistent-grill-panel.py")},
                )
                self.assertEqual(rc, 0, msg=err)
                self.assertEqual(out, {})

            # 2. Uncaught exception in handle() during Antigravity PreToolUse fails open with {"decision": "allow"}
            import importlib.util
            import io
            from unittest import mock

            spec = importlib.util.spec_from_file_location("grill_panel_hook_mod", HOOK_SCRIPT)
            assert spec is not None and spec.loader is not None
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)

            pre_payload = json.dumps(
                {
                    "hookEventName": "PreToolUse",
                    "conversationId": "c-exc",
                    "toolCall": {"name": "invoke_subagent", "args": {"TypeName": "recon"}},
                }
            )
            stdout_buf = io.StringIO()
            with (
                mock.patch.object(mod, "handle", side_effect=RuntimeError("boom")),
                mock.patch.object(sys, "stdin", io.StringIO(pre_payload)),
                mock.patch.object(sys, "stdout", stdout_buf),
            ):
                rc = mod.main()
            self.assertEqual(rc, 0)
            self.assertEqual(json.loads(stdout_buf.getvalue()), {"decision": "allow"})

            # Non-PreToolUse exception still outputs {}
            inv_payload = json.dumps({"hookEventName": "PreInvocation", "conversationId": "c-exc"})
            stdout_buf2 = io.StringIO()
            with (
                mock.patch.object(mod, "handle", side_effect=RuntimeError("boom")),
                mock.patch.object(sys, "stdin", io.StringIO(inv_payload)),
                mock.patch.object(sys, "stdout", stdout_buf2),
            ):
                rc2 = mod.main()
            self.assertEqual(rc2, 0)
            self.assertEqual(json.loads(stdout_buf2.getvalue()), {})

    def test_antigravity_state_path_supports_antigravity_cli_and_ide(self) -> None:
        import importlib.util
        from unittest import mock

        spec = importlib.util.spec_from_file_location("grill_panel_hook_mod2", HOOK_SCRIPT)
        assert spec is not None and spec.loader is not None
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        with tempfile.TemporaryDirectory() as td:
            home = Path(td)
            (home / ".gemini" / "antigravity").mkdir(parents=True)
            with (
                mock.patch.dict(os.environ, {"GRILL_PANEL_STATE": ""}, clear=False),
                mock.patch.object(Path, "home", return_value=home),
            ):
                p_ide = mod.resolve_state_path({"conversationId": "c1"}, "antigravity")
                self.assertEqual(p_ide, home / ".gemini" / "antigravity" / "scratch" / "grill" / "c1.json")

                (home / ".gemini" / "antigravity-cli").mkdir(parents=True)
                p_cli = mod.resolve_state_path({"conversationId": "c1"}, "antigravity")
                self.assertEqual(p_cli, home / ".gemini" / "antigravity-cli" / "scratch" / "grill" / "c1.json")

                # Respects existing IDE state file even when antigravity-cli dir exists
                p_ide.parent.mkdir(parents=True)
                p_ide.write_text("{}", encoding="utf-8")
                p_existing = mod.resolve_state_path({"conversationId": "c1"}, "antigravity")
                self.assertEqual(p_existing, p_ide)

    def test_antigravity_post_tool_use_ask_question_marks_drake_answered(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            st = Path(td) / "grill_state.json"
            run_cli("init", "--state", str(st), "--mode", "microlab", "--topic", "PostToolUse test")
            st_before = json.loads(st.read_text(encoding="utf-8"))
            self.assertFalse(st_before["rounds"]["1"]["drake_answered"])

            rc, out, err = run_hook(
                {
                    "hookEventName": "PostToolUse",
                    "conversationId": "c-agy-post",
                    "artifactDirectoryPath": td,
                    "toolCall": {
                        "name": "ask_question",
                        "args": {"questions": [{"question": "What MDE should we target?"}]},
                    },
                    "toolResult": "5% MDE",
                },
                state_path=st,
            )
            self.assertEqual(rc, 0, msg=err)
            self.assertEqual(out, {})
            st_after = json.loads(st.read_text(encoding="utf-8"))
            self.assertTrue(st_after["rounds"]["1"]["drake_answered"])

    def test_antigravity_meta_verification_prompts_do_not_activate(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            st = Path(td) / "grill_state.json"
            for idx, prompt in enumerate(
                (
                    "Another agent caught that NONE of the grilling subagents from my request were actually working",
                    "I want to confirm that grilling sessions are auto-invoking another agent to funnel more questions in, that's occuring right?",
                )
            ):
                rc, out, err = run_hook(
                    {
                        "hookEventName": "PreInvocation",
                        "conversationId": f"c-false-{idx}",
                        "artifactDirectoryPath": td,
                        "lastUserInput": prompt,
                    },
                    state_path=st,
                )
                self.assertEqual(rc, 0, msg=err)
                self.assertEqual(out, {}, msg=prompt)
                self.assertFalse(st.exists(), msg=prompt)

    def test_subagent_wrappers_and_compaction_ignored(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            st = Path(td) / "grill_state.json"
            wrappers = (
                "SUB-GOAL (SG-42) | role=builder\n/grill-me on auth",
                "[Message] timestamp=2026-12-08T19:00:00Z sender=parent content=/grill-me",
                "This session is being continued from a previous conversation.\n/grill-me",
                "<task-notification><task-id>t9</task-id>/grill-me</task-notification>",
            )
            for idx, prompt in enumerate(wrappers):
                rc, out, err = run_hook(
                    {
                        "hookEventName": "PreInvocation",
                        "conversationId": f"c-wrap-{idx}",
                        "artifactDirectoryPath": td,
                        "lastUserInput": prompt,
                    },
                    state_path=st,
                    extra_env={"GRILL_JEV_DISABLED": "1"},
                )
                self.assertEqual(rc, 0, msg=err)
                self.assertEqual(out, {}, msg=prompt)
                self.assertFalse(st.exists(), msg=prompt)

    def test_prompt_hash_dedup_and_general_round2_auto_advance(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            st = Path(td) / "grill_state.json"
            env = {"GRILL_JEV_DISABLED": "1"}
            p1 = "Run the grilling skill on my auth plan"
            rc, out, err = run_hook(
                {
                    "hookEventName": "PreInvocation",
                    "conversationId": "c-r2",
                    "artifactDirectoryPath": td,
                    "lastUserInput": p1,
                },
                state_path=st,
                extra_env=env,
            )
            self.assertEqual(rc, 0, msg=err)
            self.assertIn("injectSteps", (out or {}))

            _, out, _ = run_hook(
                {
                    "hookEventName": "PreToolUse",
                    "conversationId": "c-r2",
                    "toolCall": {
                        "name": "invoke_subagent",
                        "args": {
                            "TypeName": "analyst",
                            "Model": "inherit",
                            "Prompt": "[grill-questioner: round=1 role=analyst subrole=analyst-objective]\nAnalyze auth.",
                        },
                    },
                },
                state_path=st,
                extra_env=env,
            )
            self.assertEqual(out, {"decision": "allow"})

            _, out, _ = run_hook(
                {
                    "hookEventName": "PreToolUse",
                    "conversationId": "c-r2",
                    "toolCall": {"name": "ask_question", "args": {"questions": [{"question": "Q1?"}]}},
                },
                state_path=st,
                extra_env=env,
            )
            self.assertEqual(out, {"decision": "allow"})

            # Same prompt hash after asked_user=True stays Round 1
            run_hook(
                {
                    "hookEventName": "PreInvocation",
                    "conversationId": "c-r2",
                    "artifactDirectoryPath": td,
                    "lastUserInput": p1,
                },
                state_path=st,
                extra_env=env,
            )
            self.assertEqual(json.loads(st.read_text(encoding="utf-8"))["current_round"], 1)

            # New user turn advances to Round 2 and requires fresh Round 2 questioner
            run_hook(
                {
                    "hookEventName": "PreInvocation",
                    "conversationId": "c-r2",
                    "artifactDirectoryPath": td,
                    "lastUserInput": "Use JWT rotation, what next?",
                },
                state_path=st,
                extra_env=env,
            )
            self.assertEqual(json.loads(st.read_text(encoding="utf-8"))["current_round"], 2)

            _, out, _ = run_hook(
                {
                    "hookEventName": "PreToolUse",
                    "conversationId": "c-r2",
                    "toolCall": {"name": "ask_question", "args": {"questions": [{"question": "Q2?"}]}},
                },
                state_path=st,
                extra_env=env,
            )
            assert out is not None
            self.assertEqual(out["decision"], "deny")
            self.assertIn("Round 2 (general) gate unmet", out["reason"])

            run_hook(
                {
                    "hookEventName": "PreToolUse",
                    "conversationId": "c-r2",
                    "toolCall": {
                        "name": "invoke_subagent",
                        "args": {
                            "TypeName": "analyst",
                            "Model": "inherit",
                            "Prompt": "[grill-questioner: round=2 role=analyst subrole=analyst-objective]\nDeepen auth.",
                        },
                    },
                },
                state_path=st,
                extra_env=env,
            )
            _, out, _ = run_hook(
                {
                    "hookEventName": "PreToolUse",
                    "conversationId": "c-r2",
                    "toolCall": {"name": "ask_question", "args": {"questions": [{"question": "Q2?"}]}},
                },
                state_path=st,
                extra_env=env,
            )
            self.assertEqual(out, {"decision": "allow"})

    def test_antigravity_stop_blocks_plain_text_grill_with_one_retry_valve(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            st = Path(td) / "grill_state.json"
            env = {"GRILL_JEV_DISABLED": "1"}
            run_hook(
                {
                    "hookEventName": "PreInvocation",
                    "conversationId": "c-stop",
                    "artifactDirectoryPath": td,
                    "lastUserInput": "poke holes in this spec",
                },
                state_path=st,
                extra_env=env,
            )

            stop_payload = {
                "hookEventName": "Stop",
                "conversationId": "c-stop",
                "artifactDirectoryPath": td,
                "terminationReason": "NO_TOOL_CALL",
                "lastAssistantMessage": "1. What is the cache TTL?\n2. What is the eviction policy?",
            }
            rc, out, err = run_hook(stop_payload, state_path=st, extra_env=env)
            self.assertEqual(rc, 0, msg=err)
            assert out is not None
            self.assertEqual(out["decision"], "continue")
            self.assertIn("ask_question", out["reason"])

            # 1-retry safety valve: second Stop in same round allows
            rc2, out2, _ = run_hook(stop_payload, state_path=st, extra_env=env)
            self.assertEqual(rc2, 0)
            self.assertEqual(out2, {})

            # continuationActive=True or non-NO_TOOL_CALL always allows
            data = json.loads(st.read_text(encoding="utf-8"))
            data["rounds"]["1"]["stop_block_count"] = 0
            st.write_text(json.dumps(data), encoding="utf-8")
            _, out_cont, _ = run_hook(
                {**stop_payload, "continuationActive": True},
                state_path=st,
                extra_env=env,
            )
            self.assertEqual(out_cont, {})
            _, out_max, _ = run_hook(
                {**stop_payload, "terminationReason": "MAX_TOKENS"},
                state_path=st,
                extra_env=env,
            )
            self.assertEqual(out_max, {})


class TestClaudeCodeHook(unittest.TestCase):
    def test_non_grill_ask_user_question_allows_silently(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            st = Path(td) / "grill_state.json"
            rc, out, err = run_hook(
                {
                    "hook_event_name": "PreToolUse",
                    "session_id": "s1",
                    "tool_name": "AskUserQuestion",
                    "tool_input": {"questions": [{"question": "Which branch?"}]},
                },
                state_path=st,
            )
            self.assertEqual(rc, 0, msg=err)
            self.assertIsNone(out)

    def test_claude_code_general_and_model_rejection(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            st = Path(td) / "grill_state.json"
            # UserPromptSubmit activates general grill
            rc, out, err = run_hook(
                {
                    "hook_event_name": "UserPromptSubmit",
                    "session_id": "s-gen",
                    "cwd": td,
                    "prompt": "grill me on the caching architecture",
                },
                state_path=st,
            )
            self.assertEqual(rc, 0, msg=err)
            assert out is not None
            hso = out["hookSpecificOutput"]
            self.assertEqual(hso["hookEventName"], "UserPromptSubmit")
            self.assertIn("mode=`general`", hso["additionalContext"])

            # AskUserQuestion denied before Neon questioner
            _, out, _ = run_hook(
                {
                    "hook_event_name": "PreToolUse",
                    "session_id": "s-gen",
                    "tool_name": "AskUserQuestion",
                    "tool_input": {"questions": [{"question": "TTL?"}]},
                },
                state_path=st,
            )
            assert out is not None
            self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")

            # haiku & sonnet rejected
            for bad in ("haiku", "sonnet"):
                _, out, _ = run_hook(
                    {
                        "hook_event_name": "PreToolUse",
                        "session_id": "s-gen",
                        "tool_name": "Agent",
                        "tool_input": {
                            "subagent_type": "analyst",
                            "model": bad,
                            "prompt": "[grill-questioner: round=1 role=analyst subrole=analyst-objective]\nAnalyze cache.",
                        },
                    },
                    state_path=st,
                )
                assert out is not None
                self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")
                self.assertIn("Non-Neon model", out["hookSpecificOutput"]["permissionDecisionReason"])

            # opus allowed & recorded
            _, out, _ = run_hook(
                {
                    "hook_event_name": "PreToolUse",
                    "session_id": "s-gen",
                    "tool_name": "Agent",
                    "tool_input": {
                        "subagent_type": "analyst",
                        "model": "opus",
                        "prompt": "[grill-questioner: round=1 role=analyst subrole=analyst-objective]\nAnalyze cache.",
                    },
                },
                state_path=st,
            )
            self.assertIsNone(out)

            # AskUserQuestion now allowed silently
            _, out, _ = run_hook(
                {
                    "hook_event_name": "PreToolUse",
                    "session_id": "s-gen",
                    "tool_name": "AskUserQuestion",
                    "tool_input": {"questions": [{"question": "TTL?"}]},
                },
                state_path=st,
            )
            self.assertIsNone(out)

    def test_claude_code_microlab_post_tool_use_and_subagent_ignore(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            st = Path(td) / "grill_state.json"

            # Subagent UserPromptSubmit ignored (agent_id present)
            _, out, _ = run_hook(
                {
                    "hook_event_name": "UserPromptSubmit",
                    "session_id": "s-ml",
                    "agent_id": "sub-agent-99",
                    "prompt": "/grill-me on microlab study.toml",
                },
                state_path=st,
            )
            self.assertIsNone(out)
            self.assertFalse(st.exists())

            # Main session activates microlab
            _, out, _ = run_hook(
                {
                    "hook_event_name": "UserPromptSubmit",
                    "session_id": "s-ml",
                    "cwd": td,
                    "prompt": "/grill-me on this microlab A/B experiment and CUPED readout",
                },
                state_path=st,
            )
            assert out is not None
            self.assertIn("mode=`microlab`", out["hookSpecificOutput"]["additionalContext"])

            # Dispatch 2 experimenter questioners + 2 experimenter + 2 analyst blind panelists
            for sr in ("experimenter-design", "experimenter-readout"):
                _, out, _ = run_hook(
                    {
                        "hook_event_name": "PreToolUse",
                        "session_id": "s-ml",
                        "tool_name": "Task",
                        "tool_input": {
                            "subagent_type": "experimenter",
                            "model": "opus",
                            "prompt": f"[grill-questioner: round=1 role=experimenter subrole={sr}]\nInspect study.",
                        },
                    },
                    state_path=st,
                )
                self.assertIsNone(out)

            for role, sr in (
                ("experimenter", "experimenter-design"),
                ("experimenter", "experimenter-readout"),
                ("analyst", "analyst-objective"),
                ("analyst", "analyst-measure"),
            ):
                _, out, _ = run_hook(
                    {
                        "hook_event_name": "PreToolUse",
                        "session_id": "s-ml",
                        "tool_name": "Agent",
                        "tool_input": {
                            "subagent_type": role,
                            "model": "fable",
                            "prompt": f"[grill-blind: round=1 role={role} subrole={sr} qids=Q1]\n### Q1\nWhat is the MDE?",
                        },
                    },
                    state_path=st,
                )
                self.assertIsNone(out)

            # AskUserQuestion leaks blind answer -> denied
            _, out, _ = run_hook(
                {
                    "hook_event_name": "PreToolUse",
                    "session_id": "s-ml",
                    "tool_name": "AskUserQuestion",
                    "tool_input": {"questions": [{"question": "analyst-objective said dollar loss. Confirm?"}]},
                },
                state_path=st,
            )
            assert out is not None
            self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")

            # Clean AskUserQuestion -> allowed
            _, out, _ = run_hook(
                {
                    "hook_event_name": "PreToolUse",
                    "session_id": "s-ml",
                    "tool_name": "AskUserQuestion",
                    "tool_input": {"questions": [{"question": "What MDE should we target?"}]},
                },
                state_path=st,
            )
            self.assertIsNone(out)

            # PostToolUse(AskUserQuestion) emits double-blind reveal instruction & sets drake_answered
            rc, out, err = run_hook(
                {
                    "hook_event_name": "PostToolUse",
                    "session_id": "s-ml",
                    "tool_name": "AskUserQuestion",
                    "tool_input": {"questions": [{"question": "What MDE should we target?"}]},
                },
                state_path=st,
            )
            self.assertEqual(rc, 0, msg=err)
            assert out is not None
            hso = out["hookSpecificOutput"]
            self.assertEqual(hso["hookEventName"], "PostToolUse")
            self.assertIn("reveal", hso["additionalContext"].lower())
            self.assertIn("Drake vs Experimenter 1 vs Experimenter 2 vs Analyst 1 vs Analyst 2", hso["additionalContext"])

            st_data = json.loads(st.read_text(encoding="utf-8"))
            self.assertTrue(st_data["rounds"]["1"]["drake_answered"])

    def test_compiled_blind_seats_required_and_bypass(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            st = Path(td) / "grill_state.json"
            q_file = Path(td) / "qs.json"
            run_cli("init", "--state", str(st), "--mode", "microlab", "--topic", "Scorer & SRM audit")
            # Compile 2 questions that together require 3 distinct experimenter seats + 3 distinct analyst seats
            q_file.write_text(
                json.dumps(
                    [
                        {"question": "How should we build the scorer rubric and ground truth label set?"},
                        {"question": "How do we audit SRM, leakage, and anchor failure verdict?"},
                    ]
                ),
                encoding="utf-8",
            )
            run_cli("compile", "--state", str(st), "--questions-json", str(q_file))

            # Dispatch 2 experimenter questioners + only 2 experimenter & 2 analyst blind seats (missing experimenter-design & analyst-objective or fit-check)
            for sr in ("experimenter-design", "experimenter-instrument"):
                run_hook(
                    {
                        "hook_event_name": "PreToolUse",
                        "session_id": "s-comp",
                        "tool_name": "Agent",
                        "tool_input": {
                            "subagent_type": "experimenter",
                            "prompt": f"[grill-questioner: round=1 role=experimenter subrole={sr}]\nInspect.",
                        },
                    },
                    state_path=st,
                )
            for role, sr in (
                ("experimenter", "experimenter-instrument"),
                ("experimenter", "experimenter-readout"),
                ("analyst", "analyst-measure"),
                ("analyst", "analyst-fit-check"),
            ):
                run_hook(
                    {
                        "hook_event_name": "PreToolUse",
                        "session_id": "s-comp",
                        "tool_name": "Agent",
                        "tool_input": {
                            "subagent_type": role,
                            "prompt": f"[grill-blind: round=1 role={role} subrole={sr} qids=Q1]\n### Q1\nBare stem?",
                        },
                    },
                    state_path=st,
                )

            # Should deny because compiled blind_seats_required includes experimenter-design & analyst-objective
            _, out, _ = run_hook(
                {
                    "hook_event_name": "PreToolUse",
                    "session_id": "s-comp",
                    "tool_name": "AskUserQuestion",
                    "tool_input": {"questions": [{"question": "Q1?"}]},
                },
                state_path=st,
            )
            assert out is not None
            self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")
            reason = out["hookSpecificOutput"]["permissionDecisionReason"]
            self.assertIn("experimenter-design", reason)
            self.assertIn("analyst-objective", reason)

            # GRILL_PANEL_BYPASS=1 allows immediately
            _, out, _ = run_hook(
                {
                    "hook_event_name": "PreToolUse",
                    "session_id": "s-comp",
                    "tool_name": "AskUserQuestion",
                    "tool_input": {"questions": [{"question": "Q1?"}]},
                },
                state_path=st,
                extra_env={"GRILL_PANEL_BYPASS": "1"},
            )
            self.assertIsNone(out)

    def test_backticked_doc_tag_mention_does_not_trip_blind_guard(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            st = Path(td) / "grill_state.json"
            # Verifier / builder prompt mentioning `[grill-blind: ...]` and `(Recommended)` in prose
            _, out, _ = run_hook(
                {
                    "hookEventName": "PreToolUse",
                    "conversationId": "c-doc",
                    "toolCall": {
                        "name": "invoke_subagent",
                        "args": {
                            "TypeName": "verify",
                            "Role": "Independent Verifier",
                            "Model": "inherit",
                            "Prompt": (
                                "Verify that a) `(Recommended)` or `➡️` in `[grill-blind: ...]` is DENIED, "
                                "and b) `[grill-blind: round=<k> role=<role>]` docs do not trip."
                            ),
                        },
                    },
                },
                state_path=st,
            )
            self.assertEqual(out, {"decision": "allow"})
            self.assertFalse(st.exists())

    def test_claude_code_microlab_round2_auto_advance_only_after_reveal(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            st = Path(td) / "grill_state.json"
            env = {"GRILL_JEV_DISABLED": "1"}
            run_hook(
                {
                    "hook_event_name": "UserPromptSubmit",
                    "session_id": "s-r2",
                    "cwd": td,
                    "prompt": "/grill-me on this microlab A/B experiment",
                },
                state_path=st,
                extra_env=env,
            )
            state = json.loads(st.read_text(encoding="utf-8"))
            state["rounds"]["1"]["asked_user"] = True
            state["rounds"]["1"]["drake_answered"] = True
            state["rounds"]["1"]["revealed"] = False
            st.write_text(json.dumps(state), encoding="utf-8")

            # Before reveal: stays Round 1
            run_hook(
                {
                    "hook_event_name": "UserPromptSubmit",
                    "session_id": "s-r2",
                    "cwd": td,
                    "prompt": "My answer is 5% MDE.",
                },
                state_path=st,
                extra_env=env,
            )
            self.assertEqual(json.loads(st.read_text(encoding="utf-8"))["current_round"], 1)

            # After reveal: next turn advances to Round 2 and requires Round 2 questioners
            state = json.loads(st.read_text(encoding="utf-8"))
            state["rounds"]["1"]["revealed"] = True
            st.write_text(json.dumps(state), encoding="utf-8")
            run_hook(
                {
                    "hook_event_name": "UserPromptSubmit",
                    "session_id": "s-r2",
                    "cwd": td,
                    "prompt": "Proceed to deeper follow-ups.",
                },
                state_path=st,
                extra_env=env,
            )
            self.assertEqual(json.loads(st.read_text(encoding="utf-8"))["current_round"], 2)

            _, out, _ = run_hook(
                {
                    "hook_event_name": "PreToolUse",
                    "session_id": "s-r2",
                    "tool_name": "AskUserQuestion",
                    "tool_input": {"questions": [{"question": "Round 2 Q?"}]},
                },
                state_path=st,
                extra_env=env,
            )
            assert out is not None
            self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")
            self.assertIn("Round 2 (microlab)", out["hookSpecificOutput"]["permissionDecisionReason"])

    def test_claude_code_stop_blocks_plain_text_grill_and_allows_retry(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            st = Path(td) / "grill_state.json"
            env = {"GRILL_JEV_DISABLED": "1"}
            run_hook(
                {
                    "hook_event_name": "UserPromptSubmit",
                    "session_id": "s-stop",
                    "cwd": td,
                    "prompt": "stress-test my plan",
                },
                state_path=st,
                extra_env=env,
            )
            stop_payload = {
                "hook_event_name": "Stop",
                "session_id": "s-stop",
                "last_assistant_message": "❓ Q1: Which DB engine?\n- Postgres\n- SQLite",
            }
            rc, out, err = run_hook(stop_payload, state_path=st, extra_env=env)
            self.assertEqual(rc, 0, msg=err)
            assert out is not None
            self.assertEqual(out["decision"], "block")
            self.assertIn("AskUserQuestion", out["reason"])

            # stop_hook_active=True allows cleanly
            _, out_active, _ = run_hook(
                {**stop_payload, "stop_hook_active": True},
                state_path=st,
                extra_env=env,
            )
            self.assertIsNone(out_active)

            # asked_user=True also allows cleanly even with stop_block_count reset
            state = json.loads(st.read_text(encoding="utf-8"))
            state["rounds"]["1"]["stop_block_count"] = 0
            state["rounds"]["1"]["asked_user"] = True
            st.write_text(json.dumps(state), encoding="utf-8")
            _, out_asked, _ = run_hook(stop_payload, state_path=st, extra_env=env)
            self.assertIsNone(out_asked)

    def test_protocol_reminder_injects_handoff_skill_pointer_for_main_only(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            st = Path(td) / "grill_state.json"
            handoff_skill = Path(td) / "grill-handoff" / "SKILL.md"
            handoff_skill.parent.mkdir(parents=True)
            handoff_skill.write_text("# Grill Handoff\n", encoding="utf-8")
            env = {
                "GRILL_JEV_DISABLED": "1",
                "GRILL_HANDOFF_SKILL": str(handoff_skill),
            }
            rc, out_main, err = run_hook(
                {
                    "hookEventName": "PreInvocation",
                    "conversationId": "c-handoff-main",
                    "artifactDirectoryPath": td,
                    "lastUserInput": "/grill-me on the architecture",
                },
                state_path=st,
                extra_env=env,
            )
            self.assertEqual(rc, 0, msg=err)
            assert out_main is not None
            msg = out_main["injectSteps"][0]["systemMessage"]["systemMessage"]
            self.assertIn(str(handoff_skill), msg)
            self.assertLessEqual(len(msg), 3500)

            # Subagent stays noop and receives no reminder
            rc, out_sub, err = run_hook(
                {
                    "hookEventName": "PreInvocation",
                    "conversationId": "c-handoff-sub",
                    "artifactDirectoryPath": td,
                    "lastUserInput": "[Message] timestamp=2026-12-08T23:00:00Z sender=c-handoff-main content=/grill-me on the architecture",
                },
                state_path=st,
                extra_env=env,
            )
            self.assertEqual(rc, 0, msg=err)
            self.assertEqual(out_sub, {})


if __name__ == "__main__":
    unittest.main()
