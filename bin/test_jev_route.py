"""Unit tests for ~/.claude/bin/jev-route.py."""
import importlib.util
import json
import unittest
from pathlib import Path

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


if __name__ == "__main__":
    unittest.main()
