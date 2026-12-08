"""Unit tests for ~/.claude/bin/jev-route.py."""
import hashlib
import importlib.util
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SPEC = importlib.util.spec_from_file_location("jev_route", Path(__file__).with_name("jev-route.py"))
jev_route = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(jev_route)


def fake_post(role="analyst", subrole="analyst-measure", mode="single", team_size="1", status=200):
    def _post(url, key, body, timeout_s):
        assert url.endswith("/v1/systemone")
        assert key == "test-key"
        assert set(body["questions"]) == {"role", "subrole", "mode", "team_size"}
        return status, json.dumps({
            "model": "jev-1.14.0",
            "answers": {
                "role": {"choice": role},
                "subrole": {"choice": subrole},
                "mode": {"choice": mode},
                "team_size": {"choice": team_size},
            },
        })
    return _post


class TestJevRoute(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.dict(
            os.environ,
            {"PYTEST_CURRENT_TEST": self.id()},
            clear=False,
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_single_subrole_from_jev(self):
        # fails if Jev single-agent routing drops role, subrole, or comms_protocol
        res = jev_route.route_request(
            "Estimate s2 and w2 with a 95% confidence interval",
            api_key="test-key",
            post=fake_post("analyst", "analyst-measure", "single", "1"),
        )
        self.assertEqual(res["source"], "jev")
        self.assertEqual(res["role"], "analyst")
        self.assertEqual(res["subroles"], ["analyst-measure"])
        self.assertEqual(res["mode"], "single")
        self.assertEqual(res["n"], 1)
        self.assertEqual(res["comms_protocol"], "direct")

    def test_homogeneous_three_experimenters_parallel_synthesis(self):
        # fails if homogeneous panel mode fails to preserve 3x blind-parallel-then-synthesize
        res = jev_route.route_request(
            "Run three experimenters in parallel to audit this study spec",
            api_key="test-key",
            post=fake_post("experimenter", "none", "homogeneous", "3"),
        )
        self.assertEqual(res["source"], "jev")
        self.assertEqual(res["role"], "experimenter")
        self.assertEqual(res["subroles"], ["experimenter"])
        self.assertEqual(res["mode"], "homogeneous")
        self.assertEqual(res["n"], 3)
        self.assertEqual(res["comms_protocol"], "blind-parallel-then-synthesize")

    def test_heterogeneous_analyst_panel_expands_three_subroles(self):
        # fails if heterogeneous analyst panel fails to emit all 3 epistemic sub-roles
        res = jev_route.route_request(
            "Assemble 3 different analysts to define the loss, measure noise, and check fit",
            api_key="test-key",
            post=fake_post("analyst", "analyst-objective", "heterogeneous", "3"),
        )
        self.assertEqual(res["source"], "jev")
        self.assertEqual(res["subroles"], ["analyst-objective", "analyst-measure", "analyst-fit-check"])
        self.assertEqual(res["mode"], "heterogeneous")
        self.assertEqual(res["n"], 3)
        self.assertEqual(res["comms_protocol"], "blind-commit-then-1-round-comms")

    def test_explicit_n_overrides_jev_size(self):
        # fails if --n override is ignored
        res = jev_route.route_request(
            "Audit PR diff",
            explicit_n=3,
            api_key="test-key",
            post=fake_post("reviewer", "none", "homogeneous", "1"),
        )
        self.assertEqual(res["n"], 3)
        self.assertEqual(res["mode"], "homogeneous")

    def test_secret_in_prompt_is_withheld_and_never_sent(self):
        # fails if a prompt containing an API token shape is transmitted to Jev
        called = []
        def _boom(*args):
            called.append(True)
            raise AssertionError("network must not be called when secret present")
        res = jev_route.route_request(
            "Check sk-abcdefghijklmnopqrstuvwxyz123456 for analyst regression",
            api_key="test-key",
            post=_boom,
        )
        self.assertEqual(called, [])
        self.assertEqual(res["source"], "fallback")
        self.assertEqual(res["reason"], "secret_withheld")

    def test_timeout_or_missing_key_falls_back_cleanly(self):
        # fails if timeout or missing API key raises instead of returning deterministic fallback
        def _timeout(*args):
            raise TimeoutError("timed out")
        res_to = jev_route.route_request("Fit MLE and check IID on this dataset", api_key="test-key", post=_timeout)
        self.assertEqual(res_to["source"], "fallback")
        self.assertEqual(res_to["role"], "analyst")
        self.assertEqual(res_to["reason"], "call_failed:TimeoutError")

        res_nk = jev_route.route_request("Design an A/B test with a null arm", api_key="")
        self.assertEqual(res_nk["source"], "fallback")
        self.assertEqual(res_nk["role"], "experimenter")
        self.assertEqual(res_nk["reason"], "not_configured")

    def test_heterogeneous_builder_set_b_plus_panel_expands_four_subroles(self):
        # fails if Set B+ heterogeneous builder panel fails to emit all 4 seats
        res = jev_route.route_request(
            "Build a heterogeneous Set B+ builder team to model, implement core, wire edge, and verify",
            api_key="test-key",
            post=fake_post("builder", "builder-model", "heterogeneous", "4"),
        )
        self.assertEqual(res["source"], "jev")
        self.assertEqual(res["role"], "builder")
        self.assertEqual(
            res["subroles"],
            ["builder-model", "builder-core", "builder-edge", "builder-verify"],
        )
        self.assertEqual(res["mode"], "heterogeneous")
        self.assertEqual(res["n"], 4)
        self.assertEqual(res["comms_protocol"], "blind-commit-then-1-round-comms")

        fb = jev_route.route_request(
            "Assemble a heterogeneous builder team for this ticket",
            api_key="",
        )
        self.assertEqual(fb["source"], "fallback")
        self.assertEqual(fb["role"], "builder")
        self.assertEqual(
            fb["subroles"],
            ["builder-model", "builder-core", "builder-edge", "builder-verify"],
        )
        self.assertEqual(fb["n"], 4)
        self.assertEqual(fb["mode"], "heterogeneous")

    def test_single_language_builder_fallback_routing(self):
        # fails if fallback drops Tier 2 language routing or Set B+ single-seat routing
        rs = jev_route.route_request("Implement this Rust ticket in .rs", api_key="")
        self.assertEqual(rs["role"], "builder")
        self.assertEqual(rs["subroles"], ["builder-rust"])
        self.assertEqual(rs["mode"], "single")

        py = jev_route.route_request("Refactor the Python parser", api_key="")
        self.assertEqual(py["role"], "builder")
        self.assertEqual(py["subroles"], ["builder-python"])
        self.assertEqual(py["mode"], "single")

        ts = jev_route.route_request("Build a TypeScript handler", api_key="")
        self.assertEqual(ts["role"], "builder")
        self.assertEqual(ts["subroles"], ["builder-ts-js"])
        self.assertEqual(ts["mode"], "single")

        model = jev_route.route_request("Implement closed ADT and smart constructor for ticket", api_key="")
        self.assertEqual(model["role"], "builder")
        self.assertEqual(model["subroles"], ["builder-model"])
        self.assertEqual(model["mode"], "single")

    def test_heterogeneous_builder_preserves_verify_when_language_overlay_named(self):
        # fails if a Tier 2 language overlay evicts builder-verify from the 4-seat Set B+ panel
        res = jev_route.route_request(
            "Build a heterogeneous 4-seat Set B+ Rust builder panel for src/lib.rs",
            api_key="test-key",
            post=fake_post("builder", "builder-rust", "heterogeneous", "4"),
        )
        self.assertEqual(
            res["subroles"],
            ["builder-model", "builder-core", "builder-edge", "builder-verify"],
        )
        self.assertEqual(res["n"], 4)
        self.assertEqual(res["overlays"], ["builder-rust"])

        fb = jev_route.route_request(
            "Run a 4-seat heterogeneous Rust builder team on src/lib.rs",
            api_key="",
        )
        self.assertEqual(
            fb["subroles"],
            ["builder-model", "builder-core", "builder-edge", "builder-verify"],
        )
        self.assertEqual(fb["n"], 4)
        self.assertEqual(fb["overlays"], ["builder-rust"])

    def test_role_subrole_ownership_mismatch_is_normalized(self):
        # fails if an independent Jev subrole from another role leaks into output
        res = jev_route.route_request(
            "Design an experiment",
            api_key="test-key",
            post=fake_post("experimenter", "analyst-objective", "single", "1"),
        )
        self.assertEqual(res["role"], "experimenter")
        self.assertEqual(res["subroles"], ["experimenter"])

    def test_homogeneous_same_subtype_and_pair_fallback(self):
        # fails if homogeneous same-subtype analyst panel or 2-agent fallback breaks
        hom = jev_route.route_request(
            "Run 3 identical blind analyst-measure agents to estimate noise s2",
            api_key="test-key",
            post=fake_post("analyst", "analyst-measure", "homogeneous", "3"),
        )
        self.assertEqual(hom["subroles"], ["analyst-measure"])
        self.assertEqual(hom["mode"], "homogeneous")
        self.assertEqual(hom["n"], 3)

        pair = jev_route.route_request(
            "Pair 2-agent different analyst and ml review of this loss formula",
            api_key="",
        )
        self.assertEqual(pair["mode"], "heterogeneous")
        self.assertEqual(pair["n"], 2)

    def test_heterogeneous_reviewer_set_b_plus_and_spec_panel(self):
        # fails if Set B+ reviewer panel fails to emit all 4-5 seats or drops evidence-gated protocol
        res4 = jev_route.route_request(
            "Run a 4-seat heterogeneous Set B+ reviewer panel on this PR",
            api_key="test-key",
            post=fake_post("reviewer", "reviewer-model", "heterogeneous", "4"),
        )
        self.assertEqual(res4["role"], "reviewer")
        self.assertEqual(
            res4["subroles"],
            ["reviewer-model", "reviewer-core", "reviewer-edge", "reviewer-verify"],
        )
        self.assertEqual(res4["n"], 4)
        self.assertEqual(res4["comms_protocol"], "blind-commit-then-evidence-gated-union")

        res5 = jev_route.route_request(
            "Run a 5-seat heterogeneous reviewer panel with spec audit",
            api_key="test-key",
            post=fake_post("reviewer", "reviewer-spec", "heterogeneous", "5"),
        )
        self.assertEqual(
            res5["subroles"],
            ["reviewer-model", "reviewer-core", "reviewer-edge", "reviewer-verify", "reviewer-spec"],
        )
        self.assertEqual(res5["n"], 5)

    def test_reviewer_pr_adaptive_surface_routing_and_overlays(self):
        # fails if PR-adaptive reviewer fallback fails to select touched surfaces or drops alphabetical overlays
        edge_pr = jev_route.route_request(
            "Review PR touching Rust and Python FFI boundary persistence, tests, and blueprint Done when boxes",
            api_key="",
        )
        self.assertEqual(edge_pr["role"], "reviewer")
        self.assertEqual(edge_pr["mode"], "heterogeneous")
        self.assertEqual(edge_pr["subroles"], ["reviewer-edge", "reviewer-verify", "reviewer-spec"])
        self.assertEqual(edge_pr["n"], 3)
        self.assertEqual(edge_pr["overlays"], ["reviewer-python", "reviewer-rust"])
        self.assertEqual(edge_pr["comms_protocol"], "blind-commit-then-evidence-gated-union")

        jev_overlay = jev_route.route_request(
            "Run a 4-seat heterogeneous TypeScript PR review",
            api_key="test-key",
            post=fake_post("reviewer", "reviewer-ts-js", "heterogeneous", "4"),
        )
        self.assertEqual(
            jev_overlay["subroles"],
            ["reviewer-model", "reviewer-core", "reviewer-edge", "reviewer-verify"],
        )
        self.assertEqual(jev_overlay["overlays"], ["reviewer-ts-js"])

        single_spec = jev_route.route_request(
            "Code review strictly for blueprint scope creep",
            api_key="",
        )
        self.assertEqual(single_spec["role"], "reviewer")
        self.assertEqual(single_spec["subroles"], ["reviewer-spec"])
        self.assertEqual(single_spec["mode"], "single")

    def test_heterogeneous_experimenter_panel_expands_three_subroles(self):
        # fails if heterogeneous experimenter panel does not emit design, instrument, readout
        expected = ["experimenter-design", "experimenter-instrument", "experimenter-readout"]
        self.assertEqual(jev_route.HETEROGENEOUS_SETS["experimenter"], expected)
        for sub in expected:
            self.assertIn(sub, jev_route.SUBROLE_CRITERIA)

        res = jev_route.route_request(
            "Assemble a heterogeneous 3-agent experimenter panel for this trial",
            api_key="test-key",
            post=fake_post("experimenter", "experimenter-design", "heterogeneous", "3"),
        )
        self.assertEqual(res["source"], "jev")
        self.assertEqual(res["role"], "experimenter")
        self.assertEqual(res["subroles"], expected)
        self.assertEqual(res["mode"], "heterogeneous")
        self.assertEqual(res["n"], 3)
        self.assertEqual(res["comms_protocol"], "blind-commit-then-1-round-comms")

        fb_generic = jev_route.route_request(
            "Assemble a 3-agent heterogeneous experimenter team",
            api_key="",
        )
        self.assertEqual(fb_generic["source"], "fallback")
        self.assertEqual(fb_generic["role"], "experimenter")
        self.assertEqual(fb_generic["subroles"], expected)
        self.assertEqual(fb_generic["mode"], "heterogeneous")
        self.assertEqual(fb_generic["n"], 3)

        fb_multi = jev_route.route_request(
            "Design an A/B test with a null arm and MDE, build a mutant-checked scorer with contamination audit, and run the SRM and TOST readout",
            api_key="",
        )
        self.assertEqual(fb_multi["role"], "experimenter")
        self.assertEqual(fb_multi["subroles"], expected)
        self.assertEqual(fb_multi["mode"], "heterogeneous")
        self.assertEqual(fb_multi["n"], 3)
        self.assertEqual(fb_multi["comms_protocol"], "blind-commit-then-1-round-comms")

    def test_experimenter_single_subrole_and_subset_fallback_routing(self):
        # fails if experimenter fallback misroutes design, instrument, readout, or 2-seat subsets
        design = jev_route.route_request(
            "Design an A/B test with arms, null arm, MDE, power, CUPED, stopping rule, and verdict rule",
            api_key="",
        )
        self.assertEqual(design["role"], "experimenter")
        self.assertEqual(design["subroles"], ["experimenter-design"])
        self.assertEqual(design["mode"], "single")
        self.assertEqual(design["n"], 1)
        self.assertEqual(design["comms_protocol"], "direct")

        instrument = jev_route.route_request(
            "Audit benchmark contamination and cutoff dates, build an audited label set with kappa and mutant-checked scorer",
            api_key="",
        )
        self.assertEqual(instrument["role"], "experimenter")
        self.assertEqual(instrument["subroles"], ["experimenter-instrument"])
        self.assertEqual(instrument["mode"], "single")
        self.assertEqual(instrument["n"], 1)

        readout = jev_route.route_request(
            "Run env-review.json preflight audit, check SRM p < 0.001, TOST equivalence, IID, p-value, and anchor failure",
            api_key="",
        )
        self.assertEqual(readout["role"], "experimenter")
        self.assertEqual(readout["subroles"], ["experimenter-readout"])
        self.assertEqual(readout["mode"], "single")
        self.assertEqual(readout["n"], 1)

        subset = jev_route.route_request(
            "Build a mutant-checked scorer for this benchmark and run the SRM/TOST verdict readout",
            api_key="",
        )
        self.assertEqual(subset["role"], "experimenter")
        self.assertEqual(subset["subroles"], ["experimenter-instrument", "experimenter-readout"])
        self.assertEqual(subset["mode"], "heterogeneous")
        self.assertEqual(subset["n"], 2)
        self.assertEqual(subset["comms_protocol"], "blind-commit-then-1-round-comms")

        for sub in ("experimenter-design", "experimenter-instrument", "experimenter-readout"):
            jev_single = jev_route.route_request(
                f"Run {sub}",
                api_key="test-key",
                post=fake_post("experimenter", sub, "single", "1"),
            )
            self.assertEqual(jev_single["role"], "experimenter")
            self.assertEqual(jev_single["subroles"], [sub])
            self.assertEqual(jev_single["mode"], "single")

    def test_homogeneous_experimenter_fallback_and_same_subtype(self):
        # fails if homogeneous 3x experimenter or same-subtype experimenter-readout fallback breaks
        hom_parent = jev_route.route_request(
            "Run three experimenters in parallel to audit this study spec",
            api_key="",
        )
        self.assertEqual(hom_parent["role"], "experimenter")
        self.assertEqual(hom_parent["subroles"], ["experimenter"])
        self.assertEqual(hom_parent["mode"], "homogeneous")
        self.assertEqual(hom_parent["n"], 3)
        self.assertEqual(hom_parent["comms_protocol"], "blind-parallel-then-synthesize")

        hom_sub = jev_route.route_request(
            "Run 3 identical blind experimenter-readout agents to check SRM and TOST",
            api_key="",
        )
        self.assertEqual(hom_sub["role"], "experimenter")
        self.assertEqual(hom_sub["subroles"], ["experimenter-readout"])
        self.assertEqual(hom_sub["mode"], "homogeneous")
        self.assertEqual(hom_sub["n"], 3)
        self.assertEqual(hom_sub["comms_protocol"], "blind-parallel-then-synthesize")

    def test_post_close_subroles_registered_and_single_routing(self):
        # fails if analyst-attribution or experimenter-postmortem are missing or misrouted
        self.assertIn("analyst-attribution", jev_route.SUBROLE_CRITERIA)
        self.assertIn("experimenter-postmortem", jev_route.SUBROLE_CRITERIA)
        self.assertEqual(
            jev_route.HETEROGENEOUS_SETS["post-close"],
            ["analyst-attribution", "experimenter-postmortem", "verify"],
        )

        # Jev single-seat routing
        jev_attr = jev_route.route_request(
            "Run post-close causal attribution on this closed Microlab experiment using the 16 ledger taxonomy codes",
            api_key="test-key",
            post=fake_post("analyst", "analyst-attribution", "single", "1"),
        )
        self.assertEqual(jev_attr["source"], "jev")
        self.assertEqual(jev_attr["role"], "analyst")
        self.assertEqual(jev_attr["subroles"], ["analyst-attribution"])
        self.assertEqual(jev_attr["mode"], "single")
        self.assertEqual(jev_attr["n"], 1)
        self.assertEqual(jev_attr["comms_protocol"], "direct")

        jev_pm = jev_route.route_request(
            "Run a post-close methodology postmortem on this archived Microlab study",
            api_key="test-key",
            post=fake_post("experimenter", "experimenter-postmortem", "single", "1"),
        )
        self.assertEqual(jev_pm["source"], "jev")
        self.assertEqual(jev_pm["role"], "experimenter")
        self.assertEqual(jev_pm["subroles"], ["experimenter-postmortem"])
        self.assertEqual(jev_pm["mode"], "single")
        self.assertEqual(jev_pm["n"], 1)
        self.assertEqual(jev_pm["comms_protocol"], "direct")

        # Cross-role post-close single-mode picks align role to the post-close subrole's parent
        cross_attr = jev_route.route_request(
            "Post-close causal attribution",
            api_key="test-key",
            post=fake_post("experimenter", "analyst-attribution", "single", "1"),
        )
        self.assertEqual(cross_attr["role"], "analyst")
        self.assertEqual(cross_attr["subroles"], ["analyst-attribution"])

        cross_pm = jev_route.route_request(
            "Post-close postmortem",
            api_key="test-key",
            post=fake_post("analyst", "experimenter-postmortem", "single", "1"),
        )
        self.assertEqual(cross_pm["role"], "experimenter")
        self.assertEqual(cross_pm["subroles"], ["experimenter-postmortem"])

        # Role ownership normalization still protects against unrelated role mismatches
        mismatch = jev_route.route_request(
            "Build ticket",
            api_key="test-key",
            post=fake_post("builder", "analyst-attribution", "single", "1"),
        )
        self.assertEqual(mismatch["role"], "builder")
        self.assertEqual(mismatch["subroles"], ["builder"])

    def test_post_close_fallback_single_and_homogeneous_routing(self):
        # fails if fallback misroutes post-close attribution/postmortem or leaks pre-CP-3 seats
        fb_attr = jev_route.route_request(
            "Run post-close causal attribution on this closed Microlab experiment to explain why it failed using the 16 ledger taxonomy codes and loss/noise evidence",
            api_key="",
        )
        self.assertEqual(fb_attr["source"], "fallback")
        self.assertEqual(fb_attr["role"], "analyst")
        self.assertEqual(fb_attr["subroles"], ["analyst-attribution"])
        self.assertEqual(fb_attr["mode"], "single")
        self.assertEqual(fb_attr["n"], 1)
        self.assertEqual(fb_attr["comms_protocol"], "direct")

        fb_pm = jev_route.route_request(
            "Run a post-close experimental-design postmortem on this cut Microlab study: audit whether the design, power/MDE sizing, instrumentation, scorer, and decision rule held up in hindsight",
            api_key="",
        )
        self.assertEqual(fb_pm["source"], "fallback")
        self.assertEqual(fb_pm["role"], "experimenter")
        self.assertEqual(fb_pm["subroles"], ["experimenter-postmortem"])
        self.assertEqual(fb_pm["mode"], "single")
        self.assertEqual(fb_pm["n"], 1)
        self.assertEqual(fb_pm["comms_protocol"], "direct")

        hom_attr = jev_route.route_request(
            "Run 3 identical blind analyst-attribution panelists to classify why this superseded Microlab experiment failed",
            api_key="",
        )
        self.assertEqual(hom_attr["role"], "analyst")
        self.assertEqual(hom_attr["subroles"], ["analyst-attribution"])
        self.assertEqual(hom_attr["mode"], "homogeneous")
        self.assertEqual(hom_attr["n"], 3)
        self.assertEqual(hom_attr["comms_protocol"], "blind-parallel-then-synthesize")

        hom_pm = jev_route.route_request(
            "Run 3 blind experimenter-postmortem agents to extract reusable design lessons from this archived study",
            api_key="",
        )
        self.assertEqual(hom_pm["role"], "experimenter")
        self.assertEqual(hom_pm["subroles"], ["experimenter-postmortem"])
        self.assertEqual(hom_pm["mode"], "homogeneous")
        self.assertEqual(hom_pm["n"], 3)
        self.assertEqual(hom_pm["comms_protocol"], "blind-parallel-then-synthesize")

    def test_post_close_heterogeneous_panel_routing(self):
        # fails if post-close heterogeneous panels leak pre-CP-3 subroles instead of using HETEROGENEOUS_SETS["post-close"]
        jev_2 = jev_route.route_request(
            "Run a 2-agent heterogeneous post-close review panel for this closed Microlab study",
            api_key="test-key",
            post=fake_post("analyst", "analyst-attribution", "heterogeneous", "2"),
        )
        self.assertEqual(jev_2["subroles"], ["analyst-attribution", "experimenter-postmortem"])
        self.assertEqual(jev_2["mode"], "heterogeneous")
        self.assertEqual(jev_2["n"], 2)
        self.assertEqual(jev_2["comms_protocol"], "blind-commit-then-1-round-comms")

        jev_3 = jev_route.route_request(
            "Run a 3-agent heterogeneous post-close review panel for this closed Microlab study",
            api_key="test-key",
            post=fake_post("experimenter", "experimenter-postmortem", "heterogeneous", "3"),
        )
        self.assertEqual(jev_3["subroles"], ["analyst-attribution", "experimenter-postmortem", "verify"])
        self.assertEqual(jev_3["mode"], "heterogeneous")
        self.assertEqual(jev_3["n"], 3)
        self.assertEqual(jev_3["comms_protocol"], "blind-commit-then-1-round-comms")

        fb_pair = jev_route.route_request(
            "Run post-close causal attribution and methodology postmortem on this closed Microlab experiment",
            api_key="",
        )
        self.assertEqual(fb_pair["subroles"], ["analyst-attribution", "experimenter-postmortem"])
        self.assertEqual(fb_pair["mode"], "heterogeneous")
        self.assertEqual(fb_pair["n"], 2)
        self.assertEqual(fb_pair["comms_protocol"], "blind-commit-then-1-round-comms")

        fb_trio = jev_route.route_request(
            "Run a 3-agent post-close causal attribution and methodology postmortem panel on this closed Microlab experiment",
            api_key="",
        )
        self.assertEqual(fb_trio["subroles"], ["analyst-attribution", "experimenter-postmortem", "verify"])
        self.assertEqual(fb_trio["mode"], "heterogeneous")
        self.assertEqual(fb_trio["n"], 3)
        self.assertEqual(fb_trio["comms_protocol"], "blind-commit-then-1-round-comms")

    def test_post_close_cross_role_and_subrole_none_heterogeneous_regression(self):
        # fails if cross-role post-close subroles or subrole="none" on post-close prompts leak pre-CP-3 seats
        cross_3 = jev_route.route_request(
            "Run a blind post-close attribution and methodology postmortem panel on our closed Microlab study with analyst-attribution and experimenter-postmortem",
            api_key="test-key",
            post=fake_post("experimenter", "analyst-attribution", "heterogeneous", "3"),
        )
        self.assertEqual(cross_3["subroles"], ["analyst-attribution", "experimenter-postmortem", "verify"])
        self.assertEqual(cross_3["mode"], "heterogeneous")
        self.assertEqual(cross_3["n"], 3)

        cross_2 = jev_route.route_request(
            "Run a post-close experiment postmortem and causal attribution review panel on our closed Microlab study",
            api_key="test-key",
            post=fake_post("analyst", "experimenter-postmortem", "heterogeneous", "2"),
        )
        self.assertEqual(cross_2["subroles"], ["analyst-attribution", "experimenter-postmortem"])
        self.assertEqual(cross_2["mode"], "heterogeneous")
        self.assertEqual(cross_2["n"], 2)

        none_post_close = jev_route.route_request(
            "Run a post-close experiment postmortem and causal attribution review panel on our closed Microlab study",
            api_key="test-key",
            post=fake_post("experimenter", "none", "heterogeneous", "2"),
        )
        self.assertEqual(none_post_close["subroles"], ["analyst-attribution", "experimenter-postmortem"])
        self.assertEqual(none_post_close["mode"], "heterogeneous")
        self.assertEqual(none_post_close["n"], 2)

        leaked_subrole_post_close = jev_route.route_request(
            "Run a post-close experiment postmortem and causal attribution review panel on our closed Microlab study",
            api_key="test-key",
            post=fake_post("experimenter", "experimenter-design", "heterogeneous", "3"),
        )
        self.assertEqual(
            leaked_subrole_post_close["subroles"],
            ["analyst-attribution", "experimenter-postmortem", "verify"],
        )
        self.assertEqual(leaked_subrole_post_close["n"], 3)

        # Positive controls: pre-run experimenter and normal analyst prompts stay unchanged
        pre_run_single = jev_route.route_request(
            "Design a new pre-run Microlab experiment with power analysis and randomization",
            api_key="test-key",
            post=fake_post("experimenter", "experimenter-design", "single", "1"),
        )
        self.assertEqual(pre_run_single["role"], "experimenter")
        self.assertEqual(pre_run_single["subroles"], ["experimenter-design"])
        self.assertEqual(pre_run_single["mode"], "single")
        self.assertEqual(pre_run_single["n"], 1)

        pre_run_panel = jev_route.route_request(
            "Design a new pre-run Microlab experiment with power analysis, contamination check, and readout plan",
            api_key="test-key",
            post=fake_post("experimenter", "none", "heterogeneous", "3"),
        )
        self.assertEqual(
            pre_run_panel["subroles"],
            ["experimenter-design", "experimenter-instrument", "experimenter-readout"],
        )

        normal_analyst_panel = jev_route.route_request(
            "Assemble 3 different analysts to define the loss, measure noise, and check fit",
            api_key="test-key",
            post=fake_post("analyst", "none", "heterogeneous", "3"),
        )
        self.assertEqual(
            normal_analyst_panel["subroles"],
            ["analyst-objective", "analyst-measure", "analyst-fit-check"],
        )

    def test_finder_routing_and_wrapper_without_withkeys(self):
        # fails if finder is missing from ROLE_CRITERIA or bin/jev-route requires withkeys on fresh machines
        self.assertIn("finder", jev_route.ROLE_CRITERIA)
        res = jev_route.route_request(
            "Search the web for current Python 3.14 release notes",
            api_key="test-key",
            post=fake_post("finder", "none", "single", "1"),
        )
        self.assertEqual(res["source"], "jev")
        self.assertEqual(res["role"], "finder")
        self.assertEqual(res["subroles"], ["finder"])
        self.assertEqual(res["mode"], "single")
        self.assertEqual(res["n"], 1)
        self.assertEqual(res["comms_protocol"], "direct")

        fb = jev_route.route_request(
            "Use finder to look up online docs for SQLite WAL checkpoints",
            api_key="",
        )
        self.assertEqual(fb["source"], "fallback")
        self.assertEqual(fb["role"], "finder")
        self.assertEqual(fb["subroles"], ["finder"])
        self.assertEqual(fb["mode"], "single")
        self.assertEqual(fb["n"], 1)

        wrapper = Path(__file__).with_name("jev-route")
        with tempfile.TemporaryDirectory() as home:
            env = {k: v for k, v in os.environ.items() if k != "TYPESAFE_API_KEY"}
            env["HOME"] = home
            proc = subprocess.run(
                [str(wrapper), "Search the web for PEP 723"],
                env=env,
                capture_output=True,
                text=True,
                check=True,
            )
            payload = json.loads(proc.stdout)
            self.assertEqual(payload["source"], "fallback")
            self.assertEqual(payload["role"], "finder")

    def test_wrapper_symlink_resolves_real_script_dir(self):
        # fails if invoking bin/jev-route via a symlink in another dir cannot locate jev-route.py
        wrapper = Path(__file__).with_name("jev-route")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            sym_dir = root / "isolated" / ".claude" / "bin"
            sym_dir.mkdir(parents=True)
            sym = sym_dir / "jev-route"
            sym.symlink_to(wrapper)

            env = {k: v for k, v in os.environ.items() if k != "TYPESAFE_API_KEY"}
            env["HOME"] = str(root / "isolated")
            proc = subprocess.run(
                [str(sym), "Search the web for PEP 723"],
                env=env,
                capture_output=True,
                text=True,
                check=True,
            )
            payload = json.loads(proc.stdout)
            self.assertEqual(payload["source"], "fallback")
            self.assertEqual(payload["role"], "finder")

    def test_shadow_5q_sends_fifth_question_logs_jsonl_and_keeps_output_schema(self):
        # fails if shadow-log mode alters stdout schema, skips 5th question, or drops log fields
        self.assertEqual(len(jev_route.QUESTIONS), 4)
        expected_keys = {
            "source",
            "model",
            "latency_ms",
            "role",
            "subroles",
            "mode",
            "n",
            "comms_protocol",
            "reason",
        }
        seen_questions = []

        def _post_5q(url, key, body, timeout_s):
            seen_questions.append(body["questions"])
            return 200, json.dumps({
                "model": "jev-1.14.0",
                "answers": {
                    "role": {"choice": "builder"},
                    "subrole": {"choice": "builder-python"},
                    "mode": {"choice": "single"},
                    "team_size": {"choice": "1"},
                    "session_phase": {"choice": "grill"},
                },
            })

        with tempfile.TemporaryDirectory() as td:
            log_path = Path(td) / "sub" / "jev5q_shadow.jsonl"
            prompt = "Let us plan\nand design\n  a new cache layer for Python"
            with mock.patch.dict(
                os.environ,
                {"JEV_SHADOW_5Q": "1", "JEV_SHADOW_LOG_PATH": str(log_path)},
                clear=False,
            ):
                res = jev_route.route_request(prompt, api_key="test-key", post=_post_5q)

            self.assertEqual(set(res.keys()), expected_keys)
            self.assertNotIn("session_phase", res)
            self.assertEqual(res["source"], "jev")
            self.assertEqual(res["role"], "builder")
            self.assertEqual(res["subroles"], ["builder-python"])
            self.assertEqual(len(seen_questions), 1)
            self.assertEqual(
                set(seen_questions[0].keys()),
                {"role", "subrole", "mode", "team_size", "session_phase"},
            )
            self.assertEqual(seen_questions[0]["session_phase"], jev_route.SESSION_PHASE_QUESTION)

            lines = log_path.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 1)
            row = json.loads(lines[0])
            self.assertEqual(row["session_phase"], "grill")
            self.assertEqual(row["prompt_sha256"], hashlib.sha256(prompt.encode("utf-8")).hexdigest())
            self.assertEqual(row["prompt_len"], len(prompt))
            self.assertNotIn("\n", row["prompt_preview"])
            self.assertEqual(row["prompt_preview"], "Let us plan and design a new cache layer for Python")
            self.assertEqual(row["role"], "builder")
            self.assertEqual(row["subroles"], ["builder-python"])
            self.assertEqual(row["mode"], "single")
            self.assertEqual(row["n"], 1)
            self.assertEqual(row["model"], "jev-1.14.0")
            self.assertEqual(row["source"], "jev")
            self.assertEqual(row["caller"], "user_cli")
            self.assertIn("timestamp_utc", row)
            self.assertIsInstance(row["latency_ms"], int)

    def test_shadow_5q_default_enabled_outside_pytest_and_opt_out(self):
        # fails if real CLI defaults shadow mode off or JEV_SHADOW_5Q=0 fails to disable it
        clean_env = {
            k: v for k, v in os.environ.items() if k not in {"PYTEST_CURRENT_TEST", "JEV_SHADOW_5Q"}
        }
        with mock.patch.dict(os.environ, clean_env, clear=True):
            self.assertTrue(jev_route._shadow_5q_enabled())

        with mock.patch.dict(os.environ, {"JEV_SHADOW_5Q": "0"}, clear=False):
            self.assertFalse(jev_route._shadow_5q_enabled())
            with tempfile.TemporaryDirectory() as td:
                log_path = Path(td) / "shadow.jsonl"
                with mock.patch.dict(os.environ, {"JEV_SHADOW_LOG_PATH": str(log_path)}, clear=False):
                    res = jev_route.route_request(
                        "Estimate s2",
                        api_key="test-key",
                        post=fake_post("analyst", "analyst-measure", "single", "1"),
                    )
                self.assertEqual(res["role"], "analyst")
                self.assertFalse(log_path.exists())

    def test_shadow_5q_four_choice_backwards_compat_and_invalid_fifth_choice(self):
        # fails if 4-choice Jev response or invalid session_phase breaks Q1-Q4 routing
        def _post_invalid_5th(url, key, body, timeout_s):
            return 200, json.dumps({
                "model": "jev-1.14.0",
                "answers": {
                    "role": {"choice": "analyst"},
                    "subrole": {"choice": "analyst-measure"},
                    "mode": {"choice": "single"},
                    "team_size": {"choice": "1"},
                    "session_phase": {"choice": "invalid_phase"},
                },
            })

        def _post_4_only(url, key, body, timeout_s):
            return 200, json.dumps({
                "model": "jev-1.14.0",
                "answers": {
                    "role": {"choice": "finder"},
                    "subrole": {"choice": "none"},
                    "mode": {"choice": "single"},
                    "team_size": {"choice": "1"},
                },
            })

        with tempfile.TemporaryDirectory() as td:
            log_path = Path(td) / "shadow.jsonl"
            with mock.patch.dict(
                os.environ,
                {"JEV_SHADOW_5Q": "1", "JEV_SHADOW_LOG_PATH": str(log_path)},
                clear=False,
            ):
                res4 = jev_route.route_request("Search web", api_key="test-key", post=_post_4_only)
                res_bad = jev_route.route_request("Estimate noise", api_key="test-key", post=_post_invalid_5th)

            self.assertEqual(res4["role"], "finder")
            self.assertEqual(res_bad["role"], "analyst")
            rows = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(len(rows), 2)
            self.assertIsNone(rows[0]["session_phase"])
            self.assertIsNone(rows[1]["session_phase"])

    def test_shadow_5q_secret_withholding_fallback_and_unwritable_path(self):
        # fails if secrets/fallbacks are logged or unwritable shadow path breaks routing
        with tempfile.TemporaryDirectory() as td:
            log_path = Path(td) / "shadow.jsonl"
            with mock.patch.dict(
                os.environ,
                {"JEV_SHADOW_5Q": "1", "JEV_SHADOW_LOG_PATH": str(log_path)},
                clear=False,
            ):
                sec = jev_route.route_request(
                    "Use sk-abcdefghijklmnopqrstuvwxyz123456 for analyst task",
                    api_key="test-key",
                )
                self.assertEqual(sec["reason"], "secret_withheld")
                fb = jev_route.route_request("Build ticket", api_key="")
                self.assertEqual(fb["source"], "fallback")
                # Direct guard check
                jev_route._append_shadow_log(
                    request_text="token sk-abcdefghijklmnopqrstuvwxyz123456",
                    out={"source": "jev", "role": "builder", "subroles": ["builder"], "mode": "single", "n": 1, "model": "x", "latency_ms": 1},
                    session_phase="execute",
                )
            self.assertFalse(log_path.exists())

        def _post_ok(url, key, body, timeout_s):
            return 200, json.dumps({
                "model": "jev-1.14.0",
                "answers": {
                    "role": {"choice": "builder"},
                    "subrole": {"choice": "none"},
                    "mode": {"choice": "single"},
                    "team_size": {"choice": "1"},
                    "session_phase": {"choice": "execute"},
                },
            })

        with mock.patch.dict(
            os.environ,
            {"JEV_SHADOW_5Q": "1", "JEV_SHADOW_LOG_PATH": "/dev/null/impossible_dir/shadow.jsonl"},
            clear=False,
        ):
            res = jev_route.route_request("Fix typo in README", api_key="test-key", post=_post_ok)
        self.assertEqual(res["source"], "jev")
        self.assertEqual(res["role"], "builder")

    def test_shadow_5q_caller_detection_for_subagent_hook(self):
        # fails if subagent_hook caller tag is not detected from env or parent process
        with mock.patch.dict(os.environ, {"JEV_CALLER": "subagent_hook"}, clear=False):
            self.assertEqual(jev_route._detect_caller("anything"), "subagent_hook")

        clean_env = {k: v for k, v in os.environ.items() if k != "JEV_CALLER"}
        fake_ps = mock.Mock(returncode=0, stdout="python3 ./scripts/jev_router_hook.py")
        with mock.patch.dict(os.environ, clean_env, clear=True):
            with mock.patch.object(jev_route.subprocess, "run", return_value=fake_ps):
                self.assertEqual(jev_route._detect_caller("Codebase Researcher: sweep files"), "subagent_hook")


if __name__ == "__main__":
    unittest.main()
