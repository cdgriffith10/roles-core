#!/usr/bin/env python3
"""Stdlib unittest suite for hooks/grounding_guard.py."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HOOKS_DIR = Path(__file__).resolve().parent
if str(HOOKS_DIR) not in sys.path:
    sys.path.insert(0, str(HOOKS_DIR))

import grounding_guard

SCRIPT_PATH = HOOKS_DIR / "grounding_guard.py"


def _run_cli(*args: str, stdin_text: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT_PATH), *args],
        input=stdin_text,
        capture_output=True,
        text=True,
        check=False,
    )


class TestGroundingGuardCore(unittest.TestCase):
    def test_exact_grounding_and_ungrounded_detection(self) -> None:
        self.assertEqual(grounding_guard.ungrounded_tokens("", "anything 123"), [])
        self.assertEqual(grounding_guard.ungrounded_tokens("plain words only", "source"), [])

        # Numbers & thousands-only commas
        self.assertEqual(grounding_guard.norm("1,234,567"), "1234567")
        self.assertEqual(grounding_guard.norm("1,2,3"), "1,2,3")
        self.assertEqual(grounding_guard.ungrounded_tokens("1234", "1,234"), [])
        self.assertEqual(grounding_guard.ungrounded_tokens("1234567", "1,234,567"), [])
        self.assertEqual(grounding_guard.ungrounded_tokens("1,2,3", "123"), ["1,2,3"])
        self.assertEqual(grounding_guard.ungrounded_tokens("Found 12", "Found 1234"), ["12"])
        self.assertEqual(grounding_guard.ungrounded_tokens("Val 3.1", "Val 3.14"), ["3.1"])
        self.assertEqual(grounding_guard.ungrounded_tokens("42 and 9999", "42"), ["9999"])

        # Versions
        self.assertEqual(grounding_guard.ungrounded_tokens("Release v1.2.3", "Release 1.2.3"), [])
        self.assertEqual(grounding_guard.ungrounded_tokens("Release 1.2.3", "Release v1.2.3"), [])
        self.assertEqual(grounding_guard.ungrounded_tokens("Release v1.2.3", "Release v1.2"), ["v1.2.3"])
        self.assertEqual(grounding_guard.ungrounded_tokens("v1.2.3", "v1.2.30"), ["v1.2.3"])
        self.assertEqual(grounding_guard.ungrounded_tokens("Upgraded to 1.2.3 today.", "version 1.2, 3 items"), ["1.2.3"])

        # Paths & suffix matching
        self.assertEqual(grounding_guard.ungrounded_tokens("foo/bar.py", "/repo/foo/bar.py"), [])
        self.assertEqual(grounding_guard.ungrounded_tokens("src/app/main.py", "/workspace/src/app/main.py"), [])
        self.assertEqual(grounding_guard.ungrounded_tokens("foo/baz.py", "/repo/foo/bar.py"), ["foo/baz.py"])

        # Trailing punctuation
        self.assertEqual(grounding_guard.ungrounded_tokens("42,", "42"), [])
        self.assertEqual(grounding_guard.ungrounded_tokens("Score 39/9.", "Score 39/9"), [])
        self.assertEqual(grounding_guard.ungrounded_tokens("Score 39/9", "39 passed and 9 failed"), ["39/9"])

        # Units
        self.assertEqual(grounding_guard.ungrounded_tokens("Latency 100ms", "Latency 100"), ["100"])
        self.assertEqual(grounding_guard.ungrounded_tokens("Latency 100ms", "Latency 100."), ["100"])
        self.assertEqual(grounding_guard.ungrounded_tokens("Latency 100ms", "Latency 100s"), ["100"])
        self.assertEqual(grounding_guard.ungrounded_tokens("Latency 100ms", "Latency 100ms"), [])

    def test_sign_dot_and_prefix_sensitivity(self) -> None:
        self.assertEqual(grounding_guard.ungrounded_tokens("Delta -5", "Delta +5"), ["-5"])
        self.assertEqual(grounding_guard.ungrounded_tokens("Delta -5", "Delta 5"), ["-5"])
        self.assertEqual(grounding_guard.ungrounded_tokens("Delta 5", "Delta -5"), ["5"])
        self.assertEqual(grounding_guard.ungrounded_tokens("0.5", "-0.5"), ["0.5"])
        self.assertEqual(grounding_guard.ungrounded_tokens("-5", "foo-5"), ["-5"])
        self.assertEqual(grounding_guard.ungrounded_tokens("Frac .5", "Frac 5"), [".5"])
        self.assertEqual(grounding_guard.ungrounded_tokens("Frac .5", "Frac 0.5"), [".5"])
        self.assertEqual(grounding_guard.ungrounded_tokens("Frac 5", "Frac .5"), ["5"])
        self.assertEqual(grounding_guard.ungrounded_tokens("Delta -$5", "Cost $5"), ["-$5"])
        self.assertEqual(grounding_guard.ungrounded_tokens("Cost $5", "Delta -$5"), ["$5"])
        self.assertEqual(grounding_guard.ungrounded_tokens("Issue #2", "Issue #20"), ["#2"])
        self.assertEqual(grounding_guard.ungrounded_tokens("Issue #2", "org/repo#20"), ["#2"])
        self.assertEqual(grounding_guard.ungrounded_tokens("x-5", "x 5"), ["x-5"])
        self.assertEqual(grounding_guard.ungrounded_tokens("SG-01", "SG-02"), ["sg-01"])

    def test_self_grounding_edge_cases(self) -> None:
        sha64 = "abcdef" + ("0123456789abcdef" * 3) + "0123456789"
        self.assertEqual(grounding_guard.ungrounded_tokens(f"sha {sha64}", "sha nothing"), [sha64])

        edge_cases = (
            "hle@5a81a4c7271a.toml",
            "a56e5c50-8863-492e-b316-14eb79a8d948.jsonl",
            "mobile-390.png",
            "#1783/6726/6638",
            "1.a",
            "a-1.b",
            "-abc1234",
            "--abc1234",
            "x -abc1234",
            "+abc1234",
            "-/a/b",
            "x -/a/b",
            "Merged at 2026-12-08T20:28:08Z and 2026-12-08T22:58:00.123Z.",
            "Sessions 2ab8f333-78f1-4876-b831-8447f7b165a3 and 68468063-e0e4-4a02-9b1c-1234567890ab.",
            f"SPEC.md sha256 {sha64}.",
            "Links https://example.com/org/repo/issues/123 and [app.py](file:///repo/app.py#L10-L20).",
            "Refs org/repo#123, vitejs/vite#23794, and #23/#25/#28.",
            "Dirs ~/.agents/skills/, cache/gh_api/, apps/desktop/src-tauri/gen/.",
            "Version 1.41.10-agy.e64c31cb in cli-20261208_145413.log.",
            "p99 python3 sha256 v2 h100 bfloat16 utf8 SG-01 phase2 tier1 D1 Q1 k8s s3.",
        )
        for sample in edge_cases:
            self.assertEqual(grounding_guard.ungrounded_tokens(sample, sample), [], msg=sample)
            self.assertEqual(
                grounding_guard.ungrounded_tokens(sample, f"prefix {sample} suffix"),
                [],
                msg=sample,
            )

        # Direct _is_token_grounded checks
        self.assertTrue(grounding_guard._is_token_grounded("5a81a4c7271a", "hle@5a81a4c7271a.toml"))
        self.assertTrue(grounding_guard._is_token_grounded("100", "latency 100ms", unit_suffix="ms"))
        self.assertFalse(grounding_guard._is_token_grounded("100", "latency 100s", unit_suffix="ms"))
        self.assertFalse(grounding_guard._is_token_grounded("12", "found 1234"))
        self.assertFalse(grounding_guard._is_token_grounded("-5", "foo-5"))

    def test_p2_grounding_bypasses(self) -> None:
        self.assertTrue(grounding_guard.ungrounded_tokens("50%", "50"))
        self.assertEqual(grounding_guard.ungrounded_tokens("50%", "50%"), [])

        self.assertTrue(grounding_guard.ungrounded_tokens("$50/hr", "$50/mo"))
        self.assertEqual(grounding_guard.ungrounded_tokens("$50/hr", "$50/hr"), [])

        self.assertTrue(grounding_guard.ungrounded_tokens("1e5", "2e5"))
        self.assertEqual(grounding_guard.ungrounded_tokens("1e5", "1e5"), [])

        self.assertTrue(grounding_guard.ungrounded_tokens("100m2", "200m2"))
        self.assertEqual(grounding_guard.ungrounded_tokens("100m2", "100m2"), [])

        self.assertEqual(grounding_guard.ungrounded_tokens("foo-bar-1", "step 1"), ["foo-bar-1"])
        self.assertEqual(grounding_guard.ungrounded_tokens("5", "SG-5"), ["5"])
        self.assertEqual(grounding_guard.ungrounded_tokens("a/b", "a and b"), ["a/b"])
        self.assertEqual(grounding_guard.ungrounded_tokens("Dev/held-out", "dev and held-out"), [])

    def test_linear_time_ascii(self) -> None:
        payload = "a-1." * 15000
        t0 = time.perf_counter()
        res = grounding_guard.ungrounded_tokens(payload, payload)
        elapsed = time.perf_counter() - t0
        self.assertEqual(res, [])
        self.assertLess(elapsed, 0.2)

    def test_linear_time_unicode(self) -> None:
        for payload in (
            "中" * 16384,
            "é" * 16384,
            ("é" + ("a" * 20)) * 800,
            "٠" * 16384,
        ):
            t0 = time.perf_counter()
            res = grounding_guard.ungrounded_tokens(payload, payload)
            elapsed = time.perf_counter() - t0
            self.assertEqual(res, [])
            self.assertLess(elapsed, 0.2)

        t0 = time.perf_counter()
        asym = grounding_guard.ungrounded_tokens("foo 123", "中" * 16384)
        elapsed = time.perf_counter() - t0
        self.assertEqual(asym, ["123"])
        self.assertLess(elapsed, 0.2)


class TestGroundingGuardCLI(unittest.TestCase):
    def test_cli_inline_text_grounded_and_ungrounded(self) -> None:
        ok = _run_cli("--text", "Latency 100ms on v1.2.3", "--source-text", "Latency 100ms on 1.2.3")
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertEqual(json.loads(ok.stdout), {"grounded": True, "ungrounded": []})

        bad = _run_cli("--text", "Latency 200ms and 50%", "--source-text", "Latency 100ms and 50")
        self.assertEqual(bad.returncode, 1, bad.stderr)
        self.assertEqual(json.loads(bad.stdout), {"grounded": False, "ungrounded": ["200", "50"]})

    def test_cli_files_and_stdin(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cand_path = root / "cand.txt"
            src_path = root / "src.txt"
            cand_path.write_text("Merged foo/bar.py with 1234 rows in 250ms.", encoding="utf-8")
            src_path.write_text("Merged /repo/foo/bar.py with 1,234 rows in 250ms.", encoding="utf-8")

            proc_files = _run_cli("--candidate", str(cand_path), "--source", str(src_path))
            self.assertEqual(proc_files.returncode, 0, proc_files.stderr)
            self.assertEqual(json.loads(proc_files.stdout), {"grounded": True, "ungrounded": []})

            proc_stdin_ok = _run_cli("--candidate", "-", "--source", str(src_path), stdin_text="1234 rows")
            self.assertEqual(proc_stdin_ok.returncode, 0, proc_stdin_ok.stderr)
            self.assertEqual(json.loads(proc_stdin_ok.stdout), {"grounded": True, "ungrounded": []})

            proc_stdin_bad = _run_cli("--candidate", "-", "--source", str(src_path), stdin_text="9999 rows")
            self.assertEqual(proc_stdin_bad.returncode, 1, proc_stdin_bad.stderr)
            self.assertEqual(json.loads(proc_stdin_bad.stdout), {"grounded": False, "ungrounded": ["9999"]})

    def test_cli_invalid_flags_exit_2(self) -> None:
        both_stdin = _run_cli("--candidate", "-", "--source", "-")
        self.assertEqual(both_stdin.returncode, 2)

        missing = _run_cli("--text", "hello")
        self.assertEqual(missing.returncode, 2)


if __name__ == "__main__":
    unittest.main()
