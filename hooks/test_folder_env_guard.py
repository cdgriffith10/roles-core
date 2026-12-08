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

    def test_missing_manifest_passes_through_fs_scope_and_enforces_role_and_network(self):
        # fails if missing .agent-env.json blocks out-of-cwd, repeats guidance, or drops role/network rules
        outside_cc = "/outside/secret.md"
        outside_agy = "/outside/other.md"

        # PreInvocation emits one-time first-run guidance explaining .agent-env.json
        _, pre_inv = guard.handle({
            "hookEventName": "PreInvocation",
            "conversationId": "c-guidance",
            "workspaceRoot": str(self.proj),
        })
        msg = pre_inv["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertIn("fs_scope", msg)
        self.assertIn("vaults", msg)
        self.assertIn("network", msg)

        # Second PreInvocation in same session is silent
        _, pre_inv2 = guard.handle({
            "hookEventName": "PreInvocation",
            "conversationId": "c-guidance",
            "workspaceRoot": str(self.proj),
        })
        self.assertEqual(pre_inv2, {})

        # Claude Code: first call in session s1 emits guidance once; out-of-cwd read/write pass through
        _, out1 = guard.handle(_cc_pre("Read", {"file_path": outside_cc}, self.proj))
        hso1 = out1["hookSpecificOutput"]
        self.assertEqual(hso1["permissionDecision"], "allow")
        self.assertIn("fs_scope", hso1["additionalContext"])

        _, out2 = guard.handle(_cc_pre("Write", {"file_path": outside_cc}, self.proj))
        self.assertIsNone(out2)

        # Antigravity: out-of-cwd read/write pass through
        _, agy_read = guard.handle(_agy_pre("read_file", {"Path": outside_agy}, self.proj))
        self.assertEqual(agy_read, {"decision": "allow"})
        _, agy_write = guard.handle(_agy_pre("write_file", {"TargetFile": outside_agy}, self.proj))
        self.assertEqual(agy_write, {"decision": "allow"})

        # STILL denies WebSearch / search_web for non-finder
        _, cc_web = guard.handle(_cc_pre("WebSearch", {"query": "docs"}, self.proj, agent_type="builder", agent_id="b1"))
        self.assertEqual(cc_web["hookSpecificOutput"]["permissionDecision"], "deny")
        _, agy_web = guard.handle(_agy_pre("search_web", {"query": "docs"}, self.proj, agent_role="builder"))
        self.assertEqual(agy_web["decision"], "deny")

        # STILL allows finder web search, denies finder file read
        _, agy_finder_web = guard.handle(_agy_pre("search_web", {"query": "docs"}, self.proj, agent_role="finder"))
        self.assertEqual(agy_finder_web, {"decision": "allow"})
        _, cc_finder_read = guard.handle(_cc_pre("Read", {"file_path": str(self.proj / "a.txt")}, self.proj, agent_type="finder", agent_id="f1"))
        self.assertEqual(cc_finder_read["hookSpecificOutput"]["permissionDecision"], "deny")

        # STILL denies verify / recon file writes
        _, verify_w = guard.handle(_cc_pre("Write", {"file_path": outside_cc}, self.proj, agent_type="verify", agent_id="v1"))
        self.assertEqual(verify_w["hookSpecificOutput"]["permissionDecision"], "deny")
        _, recon_w = guard.handle(_agy_pre("edit_file", {"Path": outside_agy}, self.proj, agent_role="recon"))
        self.assertEqual(recon_w["decision"], "deny")

    def test_mounted_vault_shared_across_builder_and_reviewer_no_subrole_acls(self):
        # fails if mounted vault rejects builder/reviewer reads or allows writes to ro vault
        vault = self.base / "builder-vault"
        vault.mkdir()
        unmounted = Path("/nonexistent-private-vault")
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
        traversal = Path(*([".."] * 12), "outside", "secret.txt")
        _, trav = guard.handle(
            _agy_pre("read_file", {"Path": str(self.proj / traversal)}, self.proj, agent_role="builder")
        )
        self.assertEqual(trav["decision"], "deny")

        _, bash_esc = guard.handle(
            _cc_pre("Bash", {"command": "cat /outside/secret.txt"}, self.proj, agent_type="recon", agent_id="rc1")
        )
        self.assertEqual(bash_esc["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_antigravity_tool_call_args_denies_out_of_scope_path(self):
        # fails if Antigravity toolCall.args (real payload key) is ignored and silently allows outside paths
        (self.proj / ".agent-env.json").write_text(
            json.dumps({"fs_scope": "cwd", "vaults": [], "network": "finder-only"})
        )
        outside = "/outside/path"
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

        # Non-dict toolCall must not crash tool_name extraction
        payload_bad_tc = {
            "hookEventName": "PreToolUse",
            "conversationId": "c-agy-bad-tc",
            "workspaceRoot": str(self.proj),
            "toolName": "read_file",
            "toolCall": "not-a-dict",
        }
        _, out_bad_tc = guard.handle(payload_bad_tc)
        self.assertEqual(out_bad_tc, {"decision": "allow"})

    def test_manifest_exempts_scratch_and_temp_while_keeping_role_blocks(self):
        # fails if scratch/temp paths are blocked under fs_scope=cwd or finder/read-only role blocks break
        (self.proj / ".agent-env.json").write_text(
            json.dumps({"fs_scope": "cwd", "vaults": [], "network": "finder-only"})
        )
        artifact_dir = "/custom-artifacts/conv-123"

        # Out-of-cwd is denied; in-cwd is allowed
        _, out_denied = guard.handle(
            _agy_pre("read_file", {"Path": "/outside/secret.txt"}, self.proj)
        )
        self.assertEqual(out_denied["decision"], "deny")
        _, out_in = guard.handle(
            _agy_pre("read_file", {"Path": str(self.proj / "ok.py")}, self.proj)
        )
        self.assertEqual(out_in, {"decision": "allow"})

        # artifactDirectoryPath scratch path is allowed for read and write (file + shell)
        scratch_payload = _agy_pre(
            "write_file",
            {"TargetFile": f"{artifact_dir}/scratch/note.md"},
            self.proj,
            agent_role="builder",
        )
        scratch_payload["artifactDirectoryPath"] = artifact_dir
        _, out_art_w = guard.handle(scratch_payload)
        self.assertEqual(out_art_w, {"decision": "allow"})

        # ~/.gemini/antigravity/brain/<cid>/scratch is exempt even without artifactDirectoryPath
        brain_scratch = str(Path.home() / ".gemini" / "antigravity" / "brain" / "cid-xyz" / "scratch" / "GOAL.md")
        _, out_brain = guard.handle(_agy_pre("read_file", {"Path": brain_scratch}, self.proj, agent_role="verify"))
        self.assertEqual(out_brain, {"decision": "allow"})

        # /tmp, /var/folders, and tempfile.gettempdir() are exempt for file tools and shell
        temp_paths = [
            "/tmp/test-folder-env.txt",
            "/private/tmp/test-folder-env.txt",
            "/var/folders/xx/yy/T/test-folder-env.txt",
            str(Path(tempfile.gettempdir()) / "test-folder-env.txt"),
        ]
        for tp in temp_paths:
            _, out_t = guard.handle(_agy_pre("read_file", {"Path": tp}, self.proj, agent_role="builder"))
            self.assertEqual(out_t, {"decision": "allow"}, f"expected allow for {tp}")

        _, out_sh = guard.handle(_cc_pre("Bash", {"command": "cat /tmp/test-folder-env.txt"}, self.proj))
        self.assertIsNone(out_sh)

        # finder is STILL denied even on /tmp and artifactDirectoryPath
        _, out_finder_tmp = guard.handle(
            _cc_pre("Read", {"file_path": "/tmp/test-folder-env.txt"}, self.proj, agent_type="finder", agent_id="f1")
        )
        self.assertEqual(out_finder_tmp["hookSpecificOutput"]["permissionDecision"], "deny")
        finder_art = _agy_pre("read_file", {"Path": f"{artifact_dir}/scratch/note.md"}, self.proj, agent_role="finder")
        finder_art["artifactDirectoryPath"] = artifact_dir
        _, out_finder_art = guard.handle(finder_art)
        self.assertEqual(out_finder_art["decision"], "deny")

        # Read-only roles are STILL denied on writes to /tmp and artifactDirectoryPath
        for ro_role in ("recon", "scout", "verify", "librarian", "reviewer-core"):
            _, ro_tmp = guard.handle(
                _cc_pre("Write", {"file_path": "/tmp/ro-write.txt"}, self.proj, agent_type=ro_role, agent_id="r1")
            )
            self.assertEqual(ro_tmp["hookSpecificOutput"]["permissionDecision"], "deny", f"expected deny for {ro_role}")
            ro_art = _agy_pre("edit_file", {"Path": f"{artifact_dir}/scratch/note.md"}, self.proj, agent_role=ro_role)
            ro_art["artifactDirectoryPath"] = artifact_dir
            _, ro_art_out = guard.handle(ro_art)
            self.assertEqual(ro_art_out["decision"], "deny", f"expected deny for {ro_role}")


if __name__ == "__main__":
    unittest.main()
