"""Unit tests for hooks/folder-env-guard.py."""
import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path

SPEC = importlib.util.spec_from_file_location("folder_env_guard", Path(__file__).with_name("folder-env-guard.py"))
guard = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(guard)


def _cc_pre(tool_name, tool_input, cwd, *, agent_type="", agent_id="", session_id="s1"):
    payload = {
        "hook_event_name": "PreToolUse",
        "tool_name": tool_name,
        "tool_input": tool_input,
        "cwd": str(cwd),
        "session_id": session_id,
    }
    if agent_type:
        payload["agent_type"] = agent_type
    if agent_id:
        payload["agent_id"] = agent_id
    return payload


def _agy_pre(tool_name, arguments, cwd, *, agent_role="", conv_id="c1"):
    payload = {
        "hookEventName": "PreToolUse",
        "toolCall": {"name": tool_name, "arguments": arguments},
        "workspaceRoot": str(cwd),
        "conversationId": conv_id,
    }
    if agent_role:
        payload["agentRole"] = agent_role
    return payload


class TestFolderEnvGuard(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.base = Path(self._tmp.name).resolve()
        self.state_dir = self.base / "state"
        self.proj = self.base / "project"
        self.proj.mkdir()
        self._prev_state = os.environ.get("FOLDER_ENV_STATE_DIR")
        os.environ["FOLDER_ENV_STATE_DIR"] = str(self.state_dir)

    def tearDown(self):
        if self._prev_state is None:
            os.environ.pop("FOLDER_ENV_STATE_DIR", None)
        else:
            os.environ["FOLDER_ENV_STATE_DIR"] = self._prev_state
        self._tmp.cleanup()

    def test_missing_manifest_enforces_defaults_and_emits_single_first_run_guidance(self):
        # fails if missing .agent-env.json does not emit once or fails to enforce cwd + finder-only defaults
        _, out1 = guard.handle(_cc_pre("Read", {"file_path": str(self.proj / "a.txt")}, self.proj))
        hso1 = out1["hookSpecificOutput"]
        self.assertEqual(hso1["permissionDecision"], "allow")
        self.assertIn("fs_scope", hso1["additionalContext"])
        self.assertIn("vaults", hso1["additionalContext"])
        self.assertIn("network", hso1["additionalContext"])

        # Second in-scope call in same session should pass silently without repeating guidance
        _, out2 = guard.handle(_cc_pre("Read", {"file_path": str(self.proj / "b.txt")}, self.proj))
        self.assertIsNone(out2)

        # Out-of-cwd read triggers ask for main session
        outside = self.base / "other" / "secret.md"
        _, out3 = guard.handle(_cc_pre("Read", {"file_path": str(outside)}, self.proj))
        self.assertEqual(out3["hookSpecificOutput"]["permissionDecision"], "ask")
        self.assertIn("outside fs_scope", out3["hookSpecificOutput"]["permissionDecisionReason"])

    def test_mounted_vault_shared_across_builder_and_reviewer_no_subrole_acls(self):
        # fails if mounted vault rejects builder/reviewer reads or allows writes to ro vault
        vault = self.base / "builder-vault"
        vault.mkdir()
        unmounted = self.base / "private-vault"
        unmounted.mkdir()
        (self.proj / ".agent-env.json").write_text(
            json.dumps({"fs_scope": "cwd", "vaults": [str(vault)], "network": "finder-only"})
        )

        # Both builder and reviewer-core read mounted builder-vault (no intra-vault subrole ACLs)
        for seat in ("builder", "builder-core", "reviewer", "reviewer-core"):
            _, out_r = guard.handle(
                _cc_pre("Read", {"file_path": str(vault / "conventions.md")}, self.proj, agent_type=seat, agent_id="id1")
            )
            self.assertIsNone(out_r, f"expected allow for {seat}")

        # Default vault mount is read-only
        _, out_w = guard.handle(
            _cc_pre("Write", {"file_path": str(vault / "new.md")}, self.proj, agent_type="builder", agent_id="id1")
        )
        self.assertEqual(out_w["hookSpecificOutput"]["permissionDecision"], "deny")
        self.assertIn("read-only", out_w["hookSpecificOutput"]["permissionDecisionReason"])

        # Unmounted vault is denied for subagents
        _, out_unmounted = guard.handle(
            _cc_pre("Read", {"file_path": str(unmounted / "x.md")}, self.proj, agent_type="builder", agent_id="id1")
        )
        self.assertEqual(out_unmounted["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_subagent_can_only_narrow_finder_zero_disk_and_reviewer_readonly(self):
        # fails if finder touches disk or reviewer-* writes even when manifest is unrestricted/rw
        vault = self.base / "rw-vault"
        vault.mkdir()
        (self.proj / ".agent-env.json").write_text(
            json.dumps({
                "fs_scope": "unrestricted",
                "vaults": [{"path": str(vault), "mode": "rw"}],
                "network": "open",
            })
        )

        # finder is strictly zero-disk even inside cwd and unrestricted manifest
        for tool, args in (("Read", {"file_path": str(self.proj / "a.py")}), ("Bash", {"command": "ls"})):
            _, out = guard.handle(_cc_pre(tool, args, self.proj, agent_type="finder", agent_id="f1"))
            self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")
            self.assertIn("zero-disk", out["hookSpecificOutput"]["permissionDecisionReason"])

        # finder is allowed WebSearch
        _, out_web = guard.handle(_cc_pre("WebSearch", {"query": "pep 723"}, self.proj, agent_type="finder", agent_id="f1"))
        self.assertIsNone(out_web)

        # reviewer-* narrows to read-only even inside cwd and rw vault
        _, out_rev_cwd = guard.handle(
            _cc_pre("Edit", {"file_path": str(self.proj / "a.py")}, self.proj, agent_type="reviewer-core", agent_id="r1")
        )
        self.assertEqual(out_rev_cwd["hookSpecificOutput"]["permissionDecision"], "deny")
        _, out_rev_vault = guard.handle(
            _cc_pre("Write", {"file_path": str(vault / "note.md")}, self.proj, agent_type="reviewer-edge", agent_id="r2")
        )
        self.assertEqual(out_rev_vault["hookSpecificOutput"]["permissionDecision"], "deny")

        # builder CAN write to explicitly rw vault
        _, out_bld = guard.handle(
            _cc_pre("Write", {"file_path": str(vault / "note.md")}, self.proj, agent_type="builder", agent_id="b1")
        )
        self.assertIsNone(out_bld)

    def test_network_finder_only_and_none_across_runtimes(self):
        # fails if non-finder calls web tools under finder-only or finder passes under network=none
        (self.proj / ".agent-env.json").write_text(
            json.dumps({"fs_scope": "cwd", "vaults": [], "network": "finder-only"})
        )

        # Non-finder WebFetch denied in Claude Code and Antigravity
        _, cc_out = guard.handle(_cc_pre("WebFetch", {"url": "https://example.com"}, self.proj, agent_type="builder", agent_id="b1"))
        self.assertEqual(cc_out["hookSpecificOutput"]["permissionDecision"], "deny")

        _, agy_out = guard.handle(_agy_pre("search_web", {"query": "docs"}, self.proj, agent_role="analyst"))
        self.assertEqual(agy_out["decision"], "deny")

        # Antigravity finder allowed
        _, agy_finder = guard.handle(_agy_pre("search_web", {"query": "docs"}, self.proj, agent_role="finder"))
        self.assertEqual(agy_finder, {"decision": "allow"})

        # Outbound curl blocked while localhost curl allowed
        _, curl_ext = guard.handle(_cc_pre("Bash", {"command": "curl https://example.com"}, self.proj, agent_type="builder", agent_id="b1"))
        self.assertEqual(curl_ext["hookSpecificOutput"]["permissionDecision"], "deny")
        _, curl_local = guard.handle(_cc_pre("Bash", {"command": "curl http://localhost:8000/health"}, self.proj, agent_type="builder", agent_id="b1"))
        self.assertIsNone(curl_local)

        # network=none blocks even finder
        (self.proj / ".agent-env.json").write_text(
            json.dumps({"fs_scope": "cwd", "vaults": [], "network": "none"})
        )
        _, finder_none = guard.handle(_cc_pre("WebSearch", {"query": "x"}, self.proj, agent_type="finder", agent_id="f1"))
        self.assertEqual(finder_none["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_path_traversal_and_shell_escape_blocked(self):
        # fails if ../ traversal or shell cat outside cwd bypasses guard
        (self.proj / ".agent-env.json").write_text(
            json.dumps({"fs_scope": "cwd", "vaults": [], "network": "finder-only"})
        )
        _, trav = guard.handle(
            _agy_pre("read_file", {"Path": str(self.proj / ".." / "secret.txt")}, self.proj, agent_role="builder")
        )
        self.assertEqual(trav["decision"], "deny")

        _, bash_esc = guard.handle(
            _cc_pre("Bash", {"command": f"cat {self.base / 'outside.txt'}"}, self.proj, agent_type="recon", agent_id="rc1")
        )
        self.assertEqual(bash_esc["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_antigravity_tool_call_args_denies_out_of_scope_path(self):
        # fails if Antigravity toolCall.args (real payload key) is ignored and silently allows outside paths
        (self.proj / ".agent-env.json").write_text(
            json.dumps({"fs_scope": "cwd", "vaults": [], "network": "finder-only"})
        )
        outside = str(self.base / "outside" / "path")
        payload_main = {
            "hookEventName": "PreToolUse",
            "conversationId": "c-agy-args-main",
            "workspaceRoot": str(self.proj),
            "toolCall": {"name": "read_file", "args": {"Path": outside}},
        }
        rt, out_main = guard.handle(payload_main)
        self.assertEqual(rt, "antigravity")
        self.assertEqual(out_main["decision"], "deny")
        self.assertIn("outside fs_scope", out_main["reason"])

        payload_sub = {
            "hookEventName": "PreToolUse",
            "conversationId": "c-agy-args-sub",
            "workspaceRoot": str(self.proj),
            "agentRole": "builder",
            "toolCall": {"name": "read_file", "args": {"Path": "/outside/path"}},
        }
        _, out_sub = guard.handle(payload_sub)
        self.assertEqual(out_sub["decision"], "deny")

        # JSON-string args also enforced cleanly
        payload_str = {
            "hookEventName": "PreToolUse",
            "conversationId": "c-agy-args-str",
            "workspaceRoot": str(self.proj),
            "toolCall": {"name": "read_file", "args": json.dumps({"Path": outside})},
        }
        _, out_str = guard.handle(payload_str)
        self.assertEqual(out_str["decision"], "deny")

        # In-scope toolCall.args.Path is allowed
        payload_in = {
            "hookEventName": "PreToolUse",
            "conversationId": "c-agy-args-in",
            "workspaceRoot": str(self.proj),
            "toolCall": {"name": "read_file", "args": {"Path": str(self.proj / "ok.py")}},
        }
        _, out_in = guard.handle(payload_in)
        self.assertEqual(out_in, {"decision": "allow"})

        # Top-level toolName fallback when toolCall.name is omitted
        payload_fallback = {
            "hookEventName": "PreToolUse",
            "conversationId": "c-agy-toolname-fallback",
            "workspaceRoot": str(self.proj),
            "toolName": "read_file",
            "toolCall": {"args": {"Path": outside}},
        }
        _, out_fb = guard.handle(payload_fallback)
        self.assertEqual(out_fb["decision"], "deny")
        self.assertIn("outside fs_scope", out_fb["reason"])


if __name__ == "__main__":
    unittest.main()
