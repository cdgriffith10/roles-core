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


if __name__ == "__main__":
    unittest.main()
