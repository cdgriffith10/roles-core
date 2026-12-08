#!/usr/bin/env python3
"""Comprehensive stdlib unittest suite for bin/grill-panel.py."""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

BIN_SCRIPT = Path(__file__).resolve().parent / "grill-panel.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("grill_panel_tested", str(BIN_SCRIPT))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


gp = _load_module()


def run_cli(*args: str, stdin_text: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(BIN_SCRIPT), *args],
        input=stdin_text,
        capture_output=True,
        text=True,
        check=False,
    )


class TestDetectGrillMode(unittest.TestCase):
    def test_non_grill_prompts(self) -> None:
        for text in (
            "Fix the bug in src/parser.py",
            "Run the microlab benchmark readout on study.toml",
            "Design an A/B test with CUPED and SRM checks",
            "Let's check the barbecue grill temperature",
        ):
            res = gp.detect_grill_mode(text)
            self.assertFalse(res["is_grill"], msg=text)
            self.assertEqual(res["mode"], "none", msg=text)
            self.assertEqual(res["study_dir"], "")

    def test_general_grill_triggers(self) -> None:
        for text in (
            "/grill-me on this architecture RFC",
            "/grilling the onboarding flow",
            "Please grill me on the database migration plan",
            "Let's start grilling the pricing page spec",
        ):
            res = gp.detect_grill_mode(text)
            self.assertTrue(res["is_grill"], msg=text)
            self.assertEqual(res["mode"], "general", msg=text)

        wf_res = gp.detect_grill_mode("walk through the auth design", workflow={"mode": "grill"})
        self.assertTrue(wf_res["is_grill"])
        self.assertEqual(wf_res["mode"], "general")

    def test_microlab_grill_triggers(self) -> None:
        p1 = gp.detect_grill_mode("/grill-me on ~/Desktop/Microlab/prompt-eval-v2 before launch")
        self.assertTrue(p1["is_grill"])
        self.assertEqual(p1["mode"], "microlab")
        self.assertEqual(p1["study_dir"], "~/Desktop/Microlab/prompt-eval-v2")

        p2 = gp.detect_grill_mode("grill me on /Users/drake/Desktop/experiments/cache-ab")
        self.assertTrue(p2["is_grill"])
        self.assertEqual(p2["mode"], "microlab")
        self.assertEqual(p2["study_dir"], "/Users/drake/Desktop/experiments/cache-ab")

        p3 = gp.detect_grill_mode(
            "grill me before we start",
            workflow={"mode": "grill", "study_dir": "/Users/drake/Desktop/Microlab/s1"},
        )
        self.assertTrue(p3["is_grill"])
        self.assertEqual(p3["mode"], "microlab")
        self.assertEqual(p3["study_dir"], "/Users/drake/Desktop/Microlab/s1")

        for kw_prompt in (
            "grill me on the microlab study",
            "/grill-me about our experimenter readout",
            "grilling the A/B trial MDE and CUPED sizing",
            "grill me on the benchmark scorer and label set",
            "grill me on SRM checks for this experiment",
            "grill me on study.toml",
        ):
            res = gp.detect_grill_mode(kw_prompt)
            self.assertTrue(res["is_grill"], msg=kw_prompt)
            self.assertEqual(res["mode"], "microlab", msg=kw_prompt)

        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "study.toml").write_text("[study]\nname = 'demo'\n", encoding="utf-8")
            res = gp.detect_grill_mode("/grill-me before running", cwd=td)
            self.assertTrue(res["is_grill"])
            self.assertEqual(res["mode"], "microlab")
            self.assertEqual(res["study_dir"], td)

    def test_study_dir_captures_only_study_segment(self) -> None:
        cases = [
            (
                "/grill-me /Users/drake/Desktop/Microlab/2026-11-25-build-decision-gates/spec.final.md",
                "/Users/drake/Desktop/Microlab/2026-11-25-build-decision-gates",
            ),
            (
                "/grill-me ~/Desktop/Microlab/2026-12-07-gate-policy-quantity/spec.v1.md",
                "~/Desktop/Microlab/2026-12-07-gate-policy-quantity",
            ),
            (
                "grill me on (/Users/drake/Desktop/experiments/2026-11-01-cache.v2/notes/draft.md)",
                "/Users/drake/Desktop/experiments/2026-11-01-cache.v2",
            ),
            (
                "grill me on '~/Desktop/Microlab/study-alpha/study.toml'",
                "~/Desktop/Microlab/study-alpha",
            ),
            (
                "Can you grill me on ~/Desktop/Microlab/study-beta?",
                "~/Desktop/Microlab/study-beta",
            ),
            (
                "/grill-me [spec](file:///Users/drake/Desktop/Microlab/2026-11-25-build-decision-gates/spec.final.md)",
                "/Users/drake/Desktop/Microlab/2026-11-25-build-decision-gates",
            ),
        ]
        for text, expected_dir in cases:
            res = gp.detect_grill_mode(text)
            self.assertTrue(res["is_grill"], msg=text)
            self.assertEqual(res["mode"], "microlab", msg=text)
            self.assertEqual(res["study_dir"], expected_dir, msg=text)
            self.assertNotIn("/spec", res["study_dir"], msg=text)

    def test_meta_engineering_prompts_do_not_falsely_activate(self) -> None:
        meta_prompts = (
            "When grilling about an experimenter inside of microlab, I want this done as a hook, or script, with a note in the README.",
            "fix the grill hook",
            "add tests for grilling",
            "edit the grill-panel.py script and update the README",
            "build a grilling skill for claude code",
            "refactor the grill panel hook",
            "update the README to document grilling mode",
            "Another agent caught that NONE of the grilling subagents from my request were actually working",
            "I want to confirm that grilling sessions are auto-invoking another agent to funnel more questions in, that's occuring right?",
            "Verify whether the grill hook is broken or false-triggering on status checks",
            "Wait, is grilling still active?",
            "is the grill hook working?",
            "were the grilling subagents working?",
            "I didn't ask for a grilling session",
            "No grilling needed here, just fix the typo",
            "Skip grilling for now",
            "Don't do a grill session right now",
        )
        for text in meta_prompts:
            res = gp.detect_grill_mode(text)
            self.assertFalse(res["is_grill"], msg=text)
            self.assertEqual(res["mode"], "none", msg=text)

        # Explicit slash command or workflow.mode == "grill" still activates
        slash_res = gp.detect_grill_mode("/grill-me on the hook and README design")
        self.assertTrue(slash_res["is_grill"])
        self.assertEqual(slash_res["mode"], "general")

        wf_res = gp.detect_grill_mode("fix the grill hook", workflow={"mode": "grill"})
        self.assertTrue(wf_res["is_grill"])
        self.assertEqual(wf_res["mode"], "general")

    def test_explicit_and_natural_language_grill_invocations(self) -> None:
        microlab_cases = (
            "Grill me about this experimenter spec in microlab",
            "Grill me on this microlab study spec",
            "Let's grill about the gate-policy experiment",
            "/grill-me ~/Desktop/Microlab/2026-12-07-gate-policy-quantity/spec.v1.md",
            "Grilling session on running the experiment at scale",
        )
        for text in microlab_cases:
            res = gp.detect_grill_mode(text)
            self.assertTrue(res["is_grill"], msg=text)
            self.assertEqual(res["mode"], "microlab", msg=text)

        general_cases = (
            "/grill-me on this rollout",
            "/grilling our pricing model",
            "grill me",
            "grill us on the rollout plan",
            "grill this architecture RFC",
            "grill my onboarding spec",
            "grill on the database schema",
            "open to grill",
            "I'm open to grill on the API design",
            "run a grill on the launch checklist",
            "start a grill on the auth flow",
            "start grilling the pricing page",
            "start a grilling session on the auth migration",
            "design-tree interview on our API boundaries",
            "do a grill session",
            "do a grilling session",
            "Let's do a grill session on the API",
            "Are we ready for a grilling session",
            "Do we want a grilling session",
            "A grilling session on how our agents coordinate",
            "Grilling session on production bugs",
            "A grilling session on the broken checkout flow",
            "Grilling session on whether this caching design works",
            "Check our architecture in a grilling session",
            "Audit the rollout plan in a grilling session",
            "Validate this caching design in a grilling session",
            "Fix the checkout flow in a grilling session",
        )
        for text in general_cases:
            res = gp.detect_grill_mode(text)
            self.assertTrue(res["is_grill"], msg=text)
            self.assertEqual(res["mode"], "general", msg=text)

    def test_non_user_wrappers_and_non_intent_stripping(self) -> None:
        rejected = (
            "This session is being continued from a previous conversation.\n/grill-me",
            '{"isCompactSummary": true, "prompt": "/grill-me"}',
            "<task-notification><task-id>t1</task-id>/grill-me on auth</task-notification>",
            "SUB-GOAL (SG-12) | role=builder\n/grill-me on auth",
            "[Message] timestamp=2026-12-08T19:00:00Z sender=parent content=/grill-me",
            "Review this snippet:\n```\n/grill-me on auth\n```",
            "Check the `/grill-me` command in docs",
            "See https://example.com/grilled-chicken-recipe and https://example.com/grill-me",
            'Payload: {"command": "/grill-me", "mode": "general"}',
        )
        for text in rejected:
            res = gp.detect_grill_mode(text)
            self.assertFalse(res["is_grill"], msg=text)
            self.assertEqual(res["mode"], "none", msg=text)

    def test_meta_and_negation_reject_both_soft_and_explicit(self) -> None:
        rejected = (
            "I want to confirm that grilling sessions are auto-invoking another agent, right?",
            "fix the grill hook",
            "Another agent caught that NONE of the grilling subagents were working",
            "don't ask clarifying questions, just build",
            "don't ask clarifying questions before coding, just build",
            "There aren't further 'grilling' steps",
            "There aren't further 'grilling' sessions",
            "Update the Grilling Board layout",
            "Onboarding interview flow",
            "Refactor src/interview/machine.ts",
            "Do not grill me on this, just implement the fix",
            "Skip the grilling session and fix the bug",
        )
        for text in rejected:
            res = gp.detect_grill_mode(text)
            self.assertFalse(res["is_grill"], msg=text)
            self.assertEqual(res["mode"], "none", msg=text)

    def test_positive_drake_and_general_user_phrases(self) -> None:
        positives = (
            "Run the grilling skill",
            "Let's grill about the rollout architecture",
            "I am ready to grill on this spec",
            "Can we *grill* on this design?",
            "Let's do a grill-me on the schema",
            "<command-name>/grilling</command-name>",
            "/grilltest2 on this change",
            "interview me about the rollout architecture",
            "ask me clarifying questions before coding",
            "poke holes in this spec",
            "stress-test my plan",
            "play devil's advocate on this proposal",
        )
        for text in positives:
            res = gp.detect_grill_mode(text)
            self.assertTrue(res["is_grill"], msg=text)
            self.assertEqual(res["mode"], "general", msg=text)


class TestQuestionerAndPanelRouting(unittest.TestCase):
    def test_select_questioner_subroles(self) -> None:
        s_inst = gp.select_questioner_subroles(
            "Build a new scorer rubric, label set, mutant benchmark, and holdout contamination check",
            experimenter_n=2,
        )
        self.assertEqual(len(s_inst), 2)
        self.assertIn("experimenter-instrument", s_inst)

        s_read = gp.select_questioner_subroles(
            "Audit SRM, leakage, TOST verdict, Holm FDR, and CUPED variance readout",
            experimenter_n=2,
        )
        self.assertEqual(len(s_read), 2)
        self.assertIn("experimenter-readout", s_read)

        s_all = gp.select_questioner_subroles("anything", experimenter_n=3)
        self.assertEqual(
            s_all,
            ["experimenter-design", "experimenter-instrument", "experimenter-readout"],
        )

    def test_classify_and_route_all_four_types(self) -> None:
        cases = [
            (
                "What should the null arm, loss scoring formula, MDE, and stopping rule be for the treatment decision?",
                "objective_and_design",
                ["experimenter-design", "experimenter-readout"],
                ["analyst-objective", "analyst-measure"],
            ),
            (
                "How should we build the scorer rubric, ground truth label set, mutant checks, and repo source contamination holdout?",
                "instrument_and_labels",
                ["experimenter-design", "experimenter-instrument"],
                ["analyst-objective", "analyst-measure"],
            ),
            (
                "What is the baseline variance, A/A noise band, base rate prior, cost ratio, clustering dependence, and sample size sizing?",
                "measurement_and_noise",
                ["experimenter-design", "experimenter-readout"],
                ["analyst-measure", "analyst-fit-check"],
            ),
            (
                "How do we guard against confounds, leakage, SRM, env-review drift, anchor failure, TOST, Holm FDR, and spillover bias?",
                "validity_and_audit",
                ["experimenter-instrument", "experimenter-readout"],
                ["analyst-measure", "analyst-fit-check"],
            ),
        ]
        for qtext, expected_type, exp_subs, ana_subs in cases:
            self.assertEqual(gp.classify_question_type(qtext), expected_type, msg=qtext)
            routed = gp.route_question_panel(qtext, experimenter_n=2)
            self.assertEqual(routed["question_type"], expected_type)
            self.assertEqual(routed["experimenter_subroles"], exp_subs)
            self.assertEqual(routed["analyst_subroles"], ana_subs)

            routed3 = gp.route_question_panel(qtext, experimenter_n=3)
            self.assertEqual(
                routed3["experimenter_subroles"],
                ["experimenter-design", "experimenter-instrument", "experimenter-readout"],
            )
            self.assertEqual(routed3["analyst_subroles"], ana_subs)


class TestSanitizationAndLeakDetection(unittest.TestCase):
    def test_sanitize_question_blind_strips_all_leaks(self) -> None:
        dirty = (
            "What stopping rule should govern the rollout? (Recommended)\n"
            "My recommendation is to use fixed-horizon testing. I recommend Option A.\n"
            "➡️ Recommend fixed horizon with alpha=0.05\n"
            "Options:\n"
            "A) Fixed horizon (Recommended)\n"
            "B) Sequential O'Brien-Fleming\n"
            "1. Always stop at 500 samples\n"
            "2. Stop early on futility\n"
            "- Option C: Never stop early\n"
            "Drake's answer: Fixed horizon.\n"
        )
        clean = gp.sanitize_question_blind(dirty)
        self.assertEqual(clean, "What stopping rule should govern the rollout?")
        self.assertEqual(gp.detect_blind_leak(clean), [])

    def test_sanitize_preserves_multi_sentence_bare_stem(self) -> None:
        bare = (
            "How should we handle cluster dependence across repositories?\n"
            "Should the randomization unit be repo-level or task-level?"
        )
        self.assertEqual(gp.sanitize_question_blind(bare), bare)
        self.assertEqual(gp.detect_blind_leak(bare), [])

    def test_detect_blind_leak_catches_every_pattern(self) -> None:
        bad_prompts = [
            ("recommended_label", "Pick an approach (Recommended) for SRM."),
            ("recommendation_arrow", "➡️ Use TOST with delta=0.02"),
            ("options_or_recommendation_header", "Question?\nOptions:\n- fast\n- slow"),
            ("explicit_option_item", "Question?\nOption A: Use CUPED"),
            ("lettered_choice_list", "Question?\nA) Repo split\nB) Task split"),
            ("numbered_choice_list", "Question?\n1. Repo split\n2. Task split"),
            ("recommendation_prose", "Question? I recommend using repo-level clustering."),
            ("drake_answer_leak", "Question? Drake answered repo-level clustering."),
        ]
        for expected_tag, prompt in bad_prompts:
            leaks = gp.detect_blind_leak(prompt)
            self.assertIn(expected_tag, leaks, msg=f"prompt={prompt!r}, leaks={leaks}")

    def test_detect_panel_leak_to_user(self) -> None:
        clean_ask = {
            "questions": [
                {
                    "header": "Null Arm",
                    "question": "What should the null arm be for this experiment?",
                    "options": [
                        {"label": "Current prod prompt (Recommended)", "description": "Baseline"},
                        {"label": "Zero-shot baseline", "description": "Simpler"},
                    ],
                }
            ]
        }
        self.assertEqual(gp.detect_panel_leak_to_user(clean_ask), [])

        leaked_cases = [
            {"question": "experimenter-design answered that we should use current prod. What do you think?"},
            {"question": "analyst-measure: noise band is 4%. Do you agree?"},
            {"question": "The blind panel converged on repo-level clustering. Confirm?"},
            {"question": "Drake vs Experimenter 1 vs Experimenter 2 comparison"},
        ]
        for payload in leaked_cases:
            self.assertTrue(gp.detect_panel_leak_to_user(payload), msg=f"Missed leak: {payload}")


class TestCliLifecycle(unittest.TestCase):
    def test_full_microlab_cli_lifecycle(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            state_path = Path(td) / "grill_state.json"
            q_path = Path(td) / "raw_questions.json"

            # 1. init (microlab)
            r_init = run_cli(
                "init",
                "--state", str(state_path),
                "--mode", "microlab",
                "--topic", "Eval scorer rubric and SRM readout for prompt A/B trial",
                "--materials", "/tmp/study.toml", "/tmp/rubric.md",
                "--study-dir", "/Users/drake/Desktop/Microlab/prompt-ab",
            )
            self.assertEqual(r_init.returncode, 0, msg=r_init.stderr)
            init_data = json.loads(r_init.stdout)
            self.assertEqual(init_data["mode"], "microlab")
            self.assertEqual(init_data["current_round"], 1)
            self.assertEqual(len(init_data["questioner_briefs"]), 2)
            for b in init_data["questioner_briefs"]:
                self.assertIn("[jev-routed:", b["prompt"])
                self.assertIn("[grill-questioner: round=1", b["prompt"])
                self.assertEqual(b["model_antigravity"], "inherit")
                self.assertTrue(b["spec_path"].endswith(".md"))

            # 2. compile (with near-duplicate + dirty options/recommendations)
            raw_qs = [
                {
                    "title": "Null Arm & MDE",
                    "question": (
                        "What should the null arm, loss scoring formula, and MDE be?\n"
                        "Options:\n"
                        "A) Current prod (Recommended)\n"
                        "B) Empty baseline\n"
                        "➡️ I recommend Option A."
                    ),
                    "source": "main",
                    "options": ["Current prod (Recommended)", "Empty baseline"],
                    "recommendation": "Current prod",
                },
                {
                    "title": "Duplicate Null Arm",
                    "question": "What should the null arm, loss scoring formula, and MDE be?",
                    "source": "experimenter-design",
                },
                {
                    "title": "Scorer Contamination",
                    "question": "How should we prevent repo source contamination in the scorer rubric and holdout label set?",
                    "source": "experimenter-instrument",
                },
                {
                    "title": "Noise & Sizing",
                    "question": "What is the A/A noise band, variance, clustering dependence, and sample size sizing?",
                    "source": "experimenter-readout",
                },
                {
                    "title": "Audit & Validity",
                    "question": "Which SRM, leakage, env-review drift, and TOST/Holm audit gates should trigger an anchor failure verdict?",
                    "source": "experimenter-readout",
                },
            ]
            q_path.write_text(json.dumps(raw_qs), encoding="utf-8")
            r_comp = run_cli("compile", "--state", str(state_path), "--questions-json", str(q_path))
            self.assertEqual(r_comp.returncode, 0, msg=r_comp.stderr)
            comp_data = json.loads(r_comp.stdout)
            self.assertEqual(comp_data["input_count"], 5)
            self.assertEqual(comp_data["compiled_count"], 4)
            self.assertEqual(comp_data["deduplicated_count"], 1)
            self.assertTrue((Path(td) / "GRILL_QUEUE.md").is_file())
            self.assertEqual(
                [q["question_type"] for q in comp_data["questions"]],
                ["objective_and_design", "instrument_and_labels", "measurement_and_noise", "validity_and_audit"],
            )
            # Q1 merged sources from main + experimenter-design
            self.assertEqual(comp_data["questions"][0]["sources"], ["main", "experimenter-design"])
            # All 6 seats required across the 4 question types
            self.assertEqual(
                comp_data["blind_seats_required"],
                [
                    "experimenter-design",
                    "experimenter-instrument",
                    "experimenter-readout",
                    "analyst-objective",
                    "analyst-measure",
                    "analyst-fit-check",
                ],
            )

            # 3. blind-packets
            r_bp = run_cli("blind-packets", "--state", str(state_path))
            self.assertEqual(r_bp.returncode, 0, msg=r_bp.stderr)
            bp_data = json.loads(r_bp.stdout)
            self.assertTrue(bp_data["verified_leak_free"])
            self.assertEqual(bp_data["seat_count"], 6)
            for pkt in bp_data["packets"]:
                self.assertEqual(gp.detect_blind_leak(pkt["prompt"]), [], msg=pkt["seat"])
                self.assertIn(f"[grill-blind: round=1 role={pkt['role']} subrole={pkt['subrole']}", pkt["prompt"])
                self.assertNotIn("Recommended", pkt["prompt"])
                self.assertNotIn("➡️", pkt["prompt"])
                self.assertNotIn("Empty baseline", pkt["prompt"])

            # 4. record blind answers via batch JSON
            batch = [
                {"qid": "Q1", "seat": "experimenter-design", "answer": "Use current prod as null arm; 3% MDE."},
                {"qid": "Q1", "seat": "experimenter-readout", "answer": "Null arm = prod; loss = cost-weighted pass rate."},
                {"qid": "Q1", "seat": "analyst-objective", "answer": "Define explicit dollar loss before sizing."},
                {"qid": "Q1", "seat": "analyst-measure", "answer": "Measure baseline variance first before locking MDE."},
            ]
            r_rec = run_cli("record-answer", "--state", str(state_path), "--answers-json", "-", stdin_text=json.dumps(batch))
            self.assertEqual(r_rec.returncode, 0, msg=r_rec.stderr)
            self.assertFalse(json.loads(r_rec.stdout)["drake_answered"])

            # 5. reveal BEFORE Drake answers -> MUST REFUSE (non-zero)
            r_rev_fail = run_cli("reveal", "--state", str(state_path))
            self.assertNotEqual(r_rev_fail.returncode, 0)
            self.assertIn("double-blind invariant", r_rev_fail.stderr.lower())

            # 6. record Drake's answers
            r_drake = run_cli(
                "record-answer",
                "--state", str(state_path),
                "--qid", "Q1",
                "--seat", "drake",
                "--answer", "Use current prod as null arm with 5% MDE and dollar loss.",
            )
            self.assertEqual(r_drake.returncode, 0, msg=r_drake.stderr)
            self.assertTrue(json.loads(r_drake.stdout)["drake_answered"])

            # 7. reveal AFTER Drake answers -> SUCCEEDS
            r_rev_ok = run_cli("reveal", "--state", str(state_path))
            self.assertEqual(r_rev_ok.returncode, 0, msg=r_rev_ok.stderr)
            self.assertIn("| QID | Question | Drake | Experimenter 1 | Experimenter 2 | Analyst 1 | Analyst 2 |", r_rev_ok.stdout)
            self.assertIn("**experimenter-design**:", r_rev_ok.stdout)
            self.assertIn("## Divergence Summary", r_rev_ok.stdout)
            self.assertTrue((Path(td) / "GRILL_REVEAL_R1.md").is_file())

            # 8. status check
            r_st = run_cli("status", "--state", str(state_path))
            self.assertEqual(r_st.returncode, 0)
            st = json.loads(r_st.stdout)
            self.assertTrue(st["active"])
            self.assertTrue(st["revealed"])
            self.assertEqual(st["current_round"], 1)
            self.assertEqual(st["compiled_questions"], 4)

            # 9. next-round -> advances to round 2
            r_next = run_cli("next-round", "--state", str(state_path), "--topic", "Deep follow-up on SRM thresholds")
            self.assertEqual(r_next.returncode, 0, msg=r_next.stderr)
            nxt = json.loads(r_next.stdout)
            self.assertEqual(nxt["current_round"], 2)
            self.assertEqual(len(nxt["questioner_briefs"]), 2)
            self.assertIn("[grill-questioner: round=2", nxt["questioner_briefs"][0]["prompt"])

            st2 = json.loads(run_cli("status", "--state", str(state_path)).stdout)
            self.assertEqual(st2["current_round"], 2)
            self.assertFalse(st2["revealed"])
            self.assertEqual(st2["compiled_questions"], 0)

            # 10. reset
            r_rst = run_cli("reset", "--state", str(state_path))
            self.assertEqual(r_rst.returncode, 0)
            st3 = json.loads(run_cli("status", "--state", str(state_path)).stdout)
            self.assertFalse(st3["active"])

    def test_general_mode_and_experimenter_n_3(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            gen_state = Path(td) / "gen.json"
            r = run_cli("init", "--state", str(gen_state), "--mode", "general", "--topic", "API refactor")
            self.assertEqual(r.returncode, 0)
            data = json.loads(r.stdout)
            self.assertEqual(len(data["questioner_briefs"]), 1)

            bp = json.loads(run_cli("blind-packets", "--state", str(gen_state)).stdout)
            self.assertEqual(bp["packets"], [])

            m3_state = Path(td) / "m3.json"
            r3 = run_cli(
                "init",
                "--state", str(m3_state),
                "--mode", "microlab",
                "--experimenter-n", "3",
                "--topic", "Full 3-experimenter panel",
            )
            self.assertEqual(r3.returncode, 0)
            d3 = json.loads(r3.stdout)
            self.assertEqual(len(d3["questioner_briefs"]), 3)
            for b in d3["questioner_briefs"]:
                self.assertTrue(Path(b["spec_path"]).is_file(), msg=b["spec_path"])

            # Compile + reveal --force with 3 experimenter columns
            q3 = Path(td) / "q3.json"
            q3.write_text(json.dumps([{"question": "What should the null arm and MDE be?"}]), encoding="utf-8")
            self.assertEqual(run_cli("compile", "--state", str(m3_state), "--questions-json", str(q3)).returncode, 0)
            bp_md = run_cli("blind-packets", "--state", str(m3_state), "--format", "markdown")
            self.assertEqual(bp_md.returncode, 0)
            self.assertIn("Double-Blind Panel Packets", bp_md.stdout)

            rev_force = run_cli("reveal", "--state", str(m3_state), "--force")
            self.assertEqual(rev_force.returncode, 0, msg=rev_force.stderr)
            self.assertIn("Experimenter 3", rev_force.stdout)


class TestRoundAdvanceAndJevClassifier(unittest.TestCase):
    def test_advance_round_if_answered_general_and_microlab(self) -> None:
        gen = gp.make_initial_state(mode="general", topic="Auth plan")
        self.assertFalse(gp.advance_round_if_answered(gen))
        self.assertEqual(gen["current_round"], 1)

        gen["rounds"]["1"]["asked_user"] = True
        self.assertTrue(gp.advance_round_if_answered(gen))
        self.assertEqual(gen["current_round"], 2)
        self.assertEqual(gen["rounds"]["2"]["questioner_seats_required"], ["analyst-objective"])

        ml = gp.make_initial_state(mode="microlab", topic="MDE and CUPED readout")
        ml["rounds"]["1"]["asked_user"] = True
        ml["rounds"]["1"]["drake_answered"] = True
        self.assertFalse(gp.advance_round_if_answered(ml))
        self.assertEqual(ml["current_round"], 1)

        ml["rounds"]["1"]["revealed"] = True
        self.assertTrue(gp.advance_round_if_answered(ml))
        self.assertEqual(ml["current_round"], 2)
        self.assertEqual(len(ml["rounds"]["2"]["questioner_seats_required"]), 2)

    def test_classify_grill_with_jev_disabled_and_missing_key(self) -> None:
        with mock.patch.dict(os.environ, {"GRILL_JEV_DISABLED": "1"}, clear=False):
            res = gp.classify_grill_with_jev("poke holes in this spec")
        self.assertTrue(res["is_grill"])
        self.assertEqual(res["mode"], "general")
        self.assertEqual(res["source"], "offline_fallback")
        self.assertEqual(res["reason"], "jev_disabled")

        clean_env = {k: v for k, v in os.environ.items() if k not in {"GRILL_JEV_DISABLED", "TYPESAFE_API_KEY"}}
        with (
            mock.patch.dict(os.environ, clean_env, clear=True),
            mock.patch.object(gp, "load_typesafe_api_key", return_value=""),
        ):
            res_nokey = gp.classify_grill_with_jev("fix the grill hook")
        self.assertFalse(res_nokey["is_grill"])
        self.assertEqual(res_nokey["source"], "offline_fallback")
        self.assertEqual(res_nokey["reason"], "missing_api_key")

    def test_classify_grill_with_jev_mocked_responses_and_error_fallback(self) -> None:
        class _FakeResp:
            status = 200

            def __init__(self, choice: str) -> None:
                self._payload = json.dumps({"answers": {"grill_intent": {"choice": choice}}}).encode("utf-8")

            def read(self) -> bytes:
                return self._payload

            def __enter__(self) -> "_FakeResp":
                return self

            def __exit__(self, *_args: object) -> None:
                return None

        clean_env = {k: v for k, v in os.environ.items() if k != "GRILL_JEV_DISABLED"}
        with (
            mock.patch.dict(os.environ, clean_env, clear=True),
            mock.patch.object(gp, "load_typesafe_api_key", return_value="test-key"),
        ):
            with mock.patch.object(gp.urllib.request, "urlopen", return_value=_FakeResp("grill_general")):
                r1 = gp.classify_grill_with_jev("Walk me through risks on ~/Desktop/Microlab/demo-study")
            self.assertTrue(r1["is_grill"])
            self.assertEqual(r1["mode"], "microlab")
            self.assertEqual(r1["study_dir"], "~/Desktop/Microlab/demo-study")
            self.assertEqual(r1["source"], "jev")

            with mock.patch.object(gp.urllib.request, "urlopen", return_value=_FakeResp("not_grill")):
                r2 = gp.classify_grill_with_jev("Let's grill about nothing")
            self.assertFalse(r2["is_grill"])
            self.assertEqual(r2["mode"], "none")
            self.assertEqual(r2["source"], "jev")

            with mock.patch.object(
                gp.urllib.request,
                "urlopen",
                side_effect=urllib.error.URLError("offline"),
            ):
                r3 = gp.classify_grill_with_jev("stress-test my plan")
            self.assertTrue(r3["is_grill"])
            self.assertEqual(r3["mode"], "general")
            self.assertEqual(r3["source"], "offline_fallback")
            self.assertEqual(r3["reason"], "http_error:URLError")


if __name__ == "__main__":
    unittest.main()
