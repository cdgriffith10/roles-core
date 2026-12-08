"""agent-perms hook: only builder pushes; no subagent writes to GitHub; the main session passes."""
import json, subprocess, sys, unittest
from pathlib import Path

HOOK = Path(__file__).with_name("agent-perms.py")


def run(cmd, agent_type=None):
    inp = {"tool_name": "Bash", "tool_input": {"command": cmd}, "session_id": "test"}
    if agent_type:
        inp.update(agent_id="a1", agent_type=agent_type)
    out = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(inp), capture_output=True,
                         text=True, check=True, env={"HOME": "/nonexistent"}).stdout
    return json.loads(out)["hookSpecificOutput"]["permissionDecision"] if out.strip() else "pass"


class Push(unittest.TestCase):
    def test_pushers_push(self):
        self.assertEqual(run("git push -u origin t12-fix", "builder"), "pass")

    def test_others_denied(self):
        for who in ("pr-tests", "scout", "recon", "verify", "pr-review", "general-purpose", "claude", "Explore"):
            self.assertEqual(run("git push -u origin t12-fix", who), "deny", who)

    def test_main_session_passes(self):
        self.assertEqual(run("git push -u origin t12-fix"), "pass")

    def test_hidden_forms(self):
        for cmd in ("cd /x && git push", "git -C /x push", "git -c a=b --no-pager push",
                    "FOO=1 env -u X git push", "bash -lc 'git push origin x'", "eval git push",
                    "echo hi; git push", "echo `git push`", "x=$(git push)", "true\ngit push",
                    "timeout 30 git push", "git subtree push --prefix d origin b"):
            self.assertEqual(run(cmd, "scout"), "deny", cmd)

    def test_reads_pass(self):
        for cmd in ("git log --grep push", "grep -rn 'git push' docs", "git status", "git fetch origin",
                    "cat <<'EOF' > notes.md\ngit push\nEOF", "git commit -m 'push fix'"):
            self.assertEqual(run(cmd, "scout"), "pass", cmd)


class GitHubWrites(unittest.TestCase):
    def test_writes_denied_for_every_subagent(self):
        for cmd in ("gh pr create --fill", "gh pr merge 5", "gh issue close 3", "gh pr comment 5 -b hi",
                    "gh -R o/r issue create -t x", "gh api -X POST repos/o/r/issues", "gh api repos/o/r/labels -f name=x",
                    "gh api --method=DELETE repos/o/r", "gh api graphql -f query='mutation { x }'",
                    "gh release create v1", "gh label delete queue"):
            for who in ("builder", "pr-tests", "scout"):
                self.assertEqual(run(cmd, who), "deny", f"{who}: {cmd}")

    def test_reads_pass(self):
        for cmd in ("gh pr view 5 --json headRefOid", "gh issue list --label ticket", "gh pr diff 5",
                    "gh api repos/o/r/pulls/5", "gh api -X GET repos/o/r/issues -f state=open", "gh pr checks 5"):
            self.assertEqual(run(cmd, "scout"), "pass", cmd)

    def test_main_session_passes(self):
        self.assertEqual(run("gh pr create --fill"), "pass")


def launch(sub, agent_type=None, tool="Agent", home="/nonexistent", model=None, prompt="x", agent_id=None):
    inp = {"tool_name": tool, "tool_input": {"prompt": prompt}, "session_id": "test"}
    if sub:
        inp["tool_input"]["subagent_type"] = sub
    if model:
        inp["tool_input"]["model"] = model
    if agent_type:
        inp.update(agent_id=agent_id or f"a-{agent_type}", agent_type=agent_type)
    out = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(inp), capture_output=True,
                         text=True, check=True, env={"HOME": home}).stdout
    return json.loads(out)["hookSpecificOutput"]["permissionDecision"] if out.strip() else "pass"


class Launches(unittest.TestCase):
    def test_role_agents_call_the_librarian(self):
        import tempfile
        with tempfile.TemporaryDirectory() as home:
            for who in ("analyst", "ml", "experimenter", "engineer", "builder", "reviewer", "scout", "finance", "scribe", "database-architect"):
                self.assertEqual(launch("librarian", who, home=home), "pass", who)

    def test_core_roles_cross_delegate_and_block_channel_seats(self):
        import tempfile
        with tempfile.TemporaryDirectory() as home:
            for who in ("analyst", "ml", "experimenter", "engineer", "builder", "reviewer"):
                self.assertEqual(launch("analyst", who, home=home, prompt=f"{who}-a"), "pass", who)
                self.assertEqual(launch("ml", who, home=home, prompt=f"{who}-m"), "pass", who)
                self.assertEqual(launch("experimenter", who, home=home, prompt=f"{who}-e"), "pass", who)
                self.assertEqual(launch("scout", who, home=home, prompt=f"{who}-s"), "pass", who)
                self.assertEqual(launch("recon", who, home=home, model="sonnet", prompt=f"{who}-r"), "pass", who)
                for blocked in ("messenger", "social-poster", "crm", "fork"):
                    self.assertEqual(launch(blocked, who, home=home), "deny", f"{who}: {blocked}")
                    self.assertEqual(launch(blocked, who, tool="Task", home=home), "deny", f"{who}: {blocked}")
            self.assertEqual(launch("recon", "scout", home=home, model="sonnet", prompt="sc-r"), "pass")
            self.assertEqual(launch("builder", "scout", home=home), "deny")

    def test_non_core_librarian_callers_launch_nothing_else(self):
        for who in ("finance", "scribe", "database-architect"):
            for sub in ("general-purpose", None, "builder", "fork", "analyst"):
                self.assertEqual(launch(sub, who), "deny", f"{who}: {sub}")
            self.assertEqual(launch("builder", who, tool="Task"), "deny", who)

    def test_subagent_total_cap_stops_reckless_spawning(self):
        import tempfile
        with tempfile.TemporaryDirectory() as home:
            got = [launch("analyst", "experimenter", home=home, prompt=f"p{i}") for i in range(7)]
        self.assertEqual(got, ["pass"] * 6 + ["deny"])

    def test_unlisted_callers_pass(self):
        self.assertEqual(launch("general-purpose"), "pass")
        self.assertEqual(launch("verify", "general-purpose"), "pass")


class Social(unittest.TestCase):
    CMDS = ("omnisocials accounts:list", "~/.local/bin/omnisocials posts:create --text hi",
            "node ~/code/omnisocials-cli/skills/omnisocials/scripts/omnisocials.js accounts:list",
            "social-post accounts:list", "~/.claude/bin/social-post posts:create --text x",
            "cd /x && omnisocials posts:list", "bash -lc 'omnisocials accounts:list'",
            "security find-generic-password -s omnisocials-api-key -w",
            'OMNISOCIALS_API_KEY="$(security find-generic-password -s omnisocials-api-key -w)" omnisocials accounts:list',
            "echo $OMNISOCIALS_API_KEY",
            "~/.claude/bin/social-schedule plan.json --go", "social-schedule plan.json",
            "/usr/bin/python3 -I ~/.claude/bin/social-schedule plan.json --draft --go",
            "cd /x && SOCIAL_POST_BIN=/tmp/fake ~/.claude/bin/social-schedule p.json")

    def test_only_the_poster_runs_omnisocials(self):
        for cmd in self.CMDS:
            self.assertEqual(run(cmd, "social-poster"), "pass", cmd)
            for who in ("social", "video", "analyst", "general-purpose", "scribe"):
                self.assertEqual(run(cmd, who), "deny", f"{who}: {cmd}")

    def test_unrelated_commands_pass(self):
        for cmd in ("ls ~/code/omnisocials-cli", "grep -rn posts:create docs", "git status",
                    "/usr/bin/python3 -I ~/.claude/bin/social-schedule-test.py"):
            self.assertEqual(run(cmd, "social"), "pass", cmd)

    def test_main_session_passes(self):
        self.assertEqual(run("omnisocials accounts:list"), "pass")

    def test_social_launches_only_the_poster(self):
        self.assertEqual(launch("social-poster", "social"), "pass")
        for sub in ("general-purpose", None, "video"):
            self.assertEqual(launch(sub, "social"), "deny", str(sub))


class Messages(unittest.TestCase):
    CMDS = ('~/.claude/bin/text-drake.py send "Form fixed"', "python3 ~/.claude/bin/text-drake.py flush morning",
            "~/code/hermes-claude-bridge/bin/notify-telegram.sh hello", "bash ~/code/hermes-claude-bridge/bin/notify-telegram.sh hi",
            "curl -s https://api.telegram.org/botX/sendMessage -d text=hi", "cd /x && ~/.claude/bin/text-drake.py test",
            "ssh studio '~/.claude/bin/text-drake.py send hi'", "python3.14 ~/.claude/bin/daily_summary.py yesterday --text",
            '~/.claude/roles/messenger/room say "starting"', "~/.claude/roles/messenger/room read",
            "bash -lc '~/.claude/bin/text-drake.py send hi'")

    def test_only_the_messenger_sends(self):
        for cmd in self.CMDS:
            self.assertEqual(run(cmd, "messenger"), "pass", cmd)
            for who in ("scribe", "general-purpose", "builder", "daily-brief", "social-poster"):
                self.assertEqual(run(cmd, who), "deny", f"{who}: {cmd}")

    def test_reading_about_it_passes(self):
        for cmd in ("grep -n send ~/.claude/bin/text-drake.py", "cat ~/.claude/bin/text-drake.py", "ls ~/.claude/roles/messenger",
                    "python3.14 ~/.claude/bin/daily_summary.py yesterday --sort", "python3 -m pytest bin/test_text_drake.py",
                    "git log --grep notify-telegram"):
            self.assertEqual(run(cmd, "scribe"), "pass", cmd)

    def test_main_session_passes(self):
        self.assertEqual(run('~/.claude/bin/text-drake.py send "hi"'), "pass")


class FinderCap(unittest.TestCase):
    def launch(self, home, brief):
        inp = {"tool_name": "Agent", "tool_input": {"subagent_type": "finder", "prompt": brief},
               "session_id": "test", "agent_id": "cap1", "agent_type": "experimenter"}
        out = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(inp), capture_output=True,
                             text=True, check=True, env={"HOME": home}).stdout
        return json.loads(out)["hookSpecificOutput"]["permissionDecision"] if out.strip() else "pass"

    def test_a_brief_sent_again_is_not_counted_twice(self):
        import tempfile
        with tempfile.TemporaryDirectory() as home:
            got = [self.launch(home, b) for b in ("q1", "q1", "q1", "q2", "q3", "q3", "q4")]
        self.assertEqual(got, ["pass"] * 6 + ["deny"])


class ReviewerSubroles(unittest.TestCase):
    SUBROLES = ("reviewer-model", "reviewer-core", "reviewer-edge", "reviewer-verify", "reviewer-spec")

    def test_reviewer_launches_its_set_b_plus_and_spec_subroles(self):
        import tempfile
        with tempfile.TemporaryDirectory() as home:
            for i, sub in enumerate(self.SUBROLES):
                self.assertEqual(launch(sub, "reviewer", home=home, prompt=f"rev-{i}"), "pass", sub)
            # 6th distinct launch (e.g., 2nd cross-model reviewer-edge) fits SUBAGENT_MAX=6; 7th is denied
            self.assertEqual(launch("reviewer-edge", "reviewer", home=home, prompt="rev-cross-model"), "pass")
            self.assertEqual(launch("reviewer-edge", "reviewer", home=home, prompt="rev-7th"), "deny")

    def test_reviewer_subroles_are_read_only_leaf_seats(self):
        for who in self.SUBROLES:
            for sub in ("recon", "librarian", "verify", "reviewer-edge", "general-purpose"):
                self.assertEqual(launch(sub, who), "deny", f"{who} -> {sub}")
            for cmd in ("git push origin main", "git commit -m x", "git add .", "git checkout main",
                        "git reset --hard", "git apply patch.diff", "git branch -D feat",
                        "gh pr comment 1 -b hi"):
                self.assertEqual(run(cmd, who), "deny", f"{who}: {cmd}")
            for cmd in ("git diff origin/main...HEAD", "git log -n 5 --oneline", "git show HEAD:README.md",
                        "git status -sb", "git rev-parse HEAD", "gh pr diff 1"):
                self.assertEqual(run(cmd, who), "pass", f"{who}: {cmd}")
            for tool in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
                inp = {"tool_name": tool, "tool_input": {"file_path": "/tmp/a.py"},
                       "session_id": "test", "agent_id": "a1", "agent_type": who}
                out = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(inp), capture_output=True,
                                     text=True, check=True, env={"HOME": "/nonexistent"}).stdout
                self.assertEqual(json.loads(out)["hookSpecificOutput"]["permissionDecision"], "deny", f"{who}: {tool}")


class ExperimenterSubroles(unittest.TestCase):
    SUBROLES = (
        "experimenter-design",
        "experimenter-instrument",
        "experimenter-readout",
        "experimenter-postmortem",
    )

    def test_experimenter_launches_epistemic_subroles_and_respects_cap(self):
        import tempfile
        with tempfile.TemporaryDirectory() as home:
            for i, sub in enumerate(self.SUBROLES):
                self.assertEqual(launch(sub, "experimenter", home=home, prompt=f"exp-{i}"), "pass", sub)
            # 2 more distinct launches reach SUBAGENT_MAX=6; 7th is denied
            for i in range(2):
                self.assertEqual(launch("experimenter-readout", "experimenter", home=home, prompt=f"exp-extra-{i}"), "pass")
            self.assertEqual(launch("experimenter-design", "experimenter", home=home, prompt="exp-7th"), "deny")

    def test_experimenter_subroles_launch_boundaries(self):
        import tempfile
        with tempfile.TemporaryDirectory() as home:
            for who in self.SUBROLES:
                self.assertEqual(launch("librarian", who, home=home, prompt=f"{who}-lib"), "pass", who)
                self.assertEqual(launch("recon", who, home=home, model="sonnet", prompt=f"{who}-rec"), "pass", who)
                self.assertEqual(launch("recon", who, home=home, prompt=f"{who}-rec-nomodel"), "deny", f"{who} recon no model")
                self.assertEqual(launch("recon", who, home=home, model="opus", prompt=f"{who}-rec-opus"), "deny", f"{who} recon opus")
                for blocked in (
                    "experimenter", "experimenter-design", "experimenter-instrument", "experimenter-readout",
                    "experimenter-postmortem", "analyst", "analyst-attribution", "ml", "builder", "reviewer",
                    "verify", "scout", "general-purpose", None, "messenger", "social-poster", "crm", "fork",
                ):
                    self.assertEqual(launch(blocked, who, home=home), "deny", f"{who} -> {blocked}")
                    self.assertEqual(launch(blocked, who, tool="Task", home=home), "deny", f"{who} Task -> {blocked}")

            # Only experimenter-instrument may launch finder, capped at FINDER_MAX=3
            self.assertEqual(launch("finder", "experimenter-design", home=home, prompt="f-d"), "deny")
            self.assertEqual(launch("finder", "experimenter-readout", home=home, prompt="f-r"), "deny")
            self.assertEqual(launch("finder", "experimenter-postmortem", home=home, prompt="f-p"), "deny")
            got = [launch("finder", "experimenter-instrument", home=home, prompt=f"f-{i}") for i in range(4)]
            self.assertEqual(got, ["pass", "pass", "pass", "deny"])

    def test_experimenter_subroles_bash_and_file_boundaries(self):
        for who in self.SUBROLES:
            for cmd in ("git push -u origin feat", "gh pr create --fill", "omnisocials accounts:list",
                        '~/.claude/bin/text-drake.py send "hi"'):
                self.assertEqual(run(cmd, who), "deny", f"{who}: {cmd}")
            self.assertEqual(run("git status", who), "pass", who)
            for tool in ("Edit", "Write"):
                inp = {"tool_name": tool, "tool_input": {"file_path": "/tmp/plan.md"},
                       "session_id": "test", "agent_id": "a1", "agent_type": who}
                out = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(inp), capture_output=True,
                                     text=True, check=True, env={"HOME": "/nonexistent"}).stdout
                self.assertEqual(out.strip(), "", f"{who} should be allowed {tool}")


class AnalystAttributionSubrole(unittest.TestCase):
    ANALYST_SUBROLES = (
        "analyst-objective",
        "analyst-measure",
        "analyst-fit-check",
        "analyst-attribution",
    )

    def test_analyst_launches_subroles_and_respects_cap(self):
        import tempfile
        with tempfile.TemporaryDirectory() as home:
            for i, sub in enumerate(self.ANALYST_SUBROLES):
                self.assertEqual(launch(sub, "analyst", home=home, prompt=f"ana-{i}"), "pass", sub)
            for i in range(2):
                self.assertEqual(launch("analyst-attribution", "analyst", home=home, prompt=f"ana-extra-{i}"), "pass")
            self.assertEqual(launch("analyst-attribution", "analyst", home=home, prompt="ana-7th"), "deny")

    def test_analyst_attribution_launch_and_bash_boundaries(self):
        import tempfile
        who = "analyst-attribution"
        with tempfile.TemporaryDirectory() as home:
            self.assertEqual(launch("librarian", who, home=home, prompt="attr-lib"), "pass")
            # recon allowed with model="sonnet" up to RECON_MAX=3
            got_recon = [launch("recon", who, home=home, model="sonnet", prompt=f"attr-rec-{i}") for i in range(4)]
            self.assertEqual(got_recon, ["pass", "pass", "pass", "deny"])
            self.assertEqual(launch("recon", who, home=home, prompt="attr-rec-nomodel"), "deny")
            self.assertEqual(launch("recon", who, home=home, model="opus", prompt="attr-rec-opus"), "deny")
            for blocked in (
                "finder", "analyst", "analyst-objective", "analyst-measure", "analyst-fit-check",
                "analyst-attribution", "experimenter", "experimenter-postmortem", "ml", "builder",
                "reviewer", "verify", "scout", "general-purpose", None, "messenger", "social-poster",
                "crm", "fork",
            ):
                self.assertEqual(launch(blocked, who, home=home), "deny", f"{who} -> {blocked}")
                self.assertEqual(launch(blocked, who, tool="Task", home=home), "deny", f"{who} Task -> {blocked}")

        for cmd in ("git push -u origin feat", "gh pr create --fill", "omnisocials accounts:list",
                    '~/.claude/bin/text-drake.py send "hi"'):
            self.assertEqual(run(cmd, who), "deny", f"{who}: {cmd}")
        self.assertEqual(run("git status", who), "pass")
        for tool in ("Edit", "Write"):
            inp = {"tool_name": tool, "tool_input": {"file_path": "/tmp/attribution.md"},
                   "session_id": "test", "agent_id": "a1", "agent_type": who}
            out = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(inp), capture_output=True,
                                 text=True, check=True, env={"HOME": "/nonexistent"}).stdout
            self.assertEqual(out.strip(), "", f"{who} should be allowed {tool}")


if __name__ == "__main__":
    unittest.main()
