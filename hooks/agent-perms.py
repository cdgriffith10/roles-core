#!/usr/bin/env python3
"""PreToolUse(Bash|Agent|Task) hook: which subagent may run which outward command or launch which agent.

Drake's rule, 2026-10-15: "I don't want all of my agents having the ability to push PRs."
  git push     only the agent types in PUSHERS (builder); every other subagent is denied. pr-tests
               pushed too until Drake retired it the same day.
  gh writes    no subagent: gh pr/issue create, edit, close, comment, gh api with a write method...
               The main session runs them, through pr-flow.py.
  omnisocials  only the agent types in POSTERS (social-poster) run the OmniSocials CLI, its wrapper
               social-post, the batch scheduler social-schedule (which calls social-post), or read
               its key from the Keychain (Drake, 2026-11-11: one agent holds the social accounts;
               the rest read Post ToGo).
  messages     only the agent types in TEXTERS (messenger) text Drake (text-drake.py, the Hermes
               notify-telegram.sh, the Telegram API, daily_summary.py --text) or use the MeshD room
               (roles/messenger/room). Drake, 2026-11-13: "not all agents should have access to
               the Hermes or being able to text"; one role holds the comms. Scripts that launchd
               runs (todos-run.py, daily_summary.py) are not tool calls and are not checked.
  launches     a subagent type in LAUNCHES starts only the agents listed for it (Drake, 2026-11-11:
               analyst and ml call the librarian; 2026-11-12: experimenter, database-architect,
               finance, scribe and builder too). `tools: Agent(librarian)` in a subagent's
               frontmatter grants Agent but does not limit the type (tested on 2.1.322).
               Drake, 2026-11-25: analyst, ml and experimenter also launch the finder (web search
               and fetch, no Bash, no Read), at most FINDER_MAX times per run of the role, and
               the experimenter starts the analyst and ml ("Yes for the role starts").
               Drake, 2026-11-27: the experimenter also launches recon, only with model sonnet, at
               most RECON_MAX times per run of the role. It cannot open roles/experimenter/repo-bin
               itself (repo-bin-guard.py); a recon subagent reads the bin and returns options.
The main session is not checked here; pr-flow.py and merge-queue-enforce.sh gate it. Pushes to a
base branch and merges stay blocked by those hooks for every caller.

Claude Code puts agent_id and agent_type in the hook input for a subagent's calls; the main
session's calls carry neither. Agent frontmatter cannot do this: `disallowedTools: Bash(x:*)`
removes Bash entirely (tested 2026-10-15). This hook stops mistakes, not a determined agent:
a git alias or a push inside a script file passes unseen.
Log: ~/.claude/state/agent-perms/log, one line per deny.
"""
import json, os, re, shlex, sys, time
from pathlib import Path

PUSHERS = {"builder"}
POSTERS = {"social-poster"}
TEXTERS = {"messenger"}
TEXT_SCRIPTS = ("text-drake.py", "notify-telegram.sh")
RUNNERS = {"python", "python3", "python3.14", "uv", "ssh"} | {"bash", "sh", "zsh"}
LIBRARIAN_CALLERS = ("analyst", "ml", "experimenter", "finance", "scribe", "builder", "database-architect")
CORE_ROLES = ("analyst", "ml", "experimenter", "engineer", "builder", "reviewer")
ANALYST_SUBROLES = {"analyst-objective", "analyst-measure", "analyst-fit-check", "analyst-attribution"}
BUILDER_SUBROLES = ("builder-model", "builder-core", "builder-edge", "builder-verify")
REVIEWER_SUBROLES = ("reviewer-model", "reviewer-core", "reviewer-edge", "reviewer-verify", "reviewer-spec")
EXPERIMENTER_SUBROLES = {
    "experimenter-design",
    "experimenter-instrument",
    "experimenter-readout",
    "experimenter-postmortem",
}
READ_ONLY_TOOLS_DENIED = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
GIT_WRITES = {
    "add", "am", "apply", "checkout", "cherry-pick", "clean", "commit", "merge",
    "mv", "rebase", "reset", "restore", "revert", "rm", "stash", "switch", "tag",
}
READ_ONLY_HELPERS = {"librarian", "finder", "recon", "scout", "verify"}
DELEGATION_TARGETS = READ_ONLY_HELPERS | set(CORE_ROLES) | {"general-purpose"}
LAUNCHES = {
    **{who: {"librarian"} for who in LIBRARIAN_CALLERS},
    **{who: DELEGATION_TARGETS for who in CORE_ROLES},
    "analyst": DELEGATION_TARGETS | ANALYST_SUBROLES,
    "analyst-attribution": {"librarian", "recon"},
    "experimenter": DELEGATION_TARGETS | EXPERIMENTER_SUBROLES,
    "experimenter-design": {"librarian", "recon"},
    "experimenter-instrument": {"librarian", "finder", "recon"},
    "experimenter-readout": {"librarian", "recon"},
    "experimenter-postmortem": {"librarian", "recon"},
    "builder": DELEGATION_TARGETS | set(BUILDER_SUBROLES),
    "reviewer": DELEGATION_TARGETS | set(REVIEWER_SUBROLES),
    **{who: set() for who in REVIEWER_SUBROLES},
    "scout": {"librarian", "finder", "recon", "verify"},
    "social": {"social-poster"},
}
FINDER_MAX = 3
RECON_MAX = 3
SUBAGENT_MAX = 6
RECON_MODEL = "sonnet"
STATE = Path.home() / ".claude" / "state" / "agent-perms"

GH_WRITES = {
    "pr": {"create", "new", "edit", "close", "reopen", "merge", "comment", "review", "ready", "lock",
           "unlock", "update-branch", "revert"},
    "issue": {"create", "new", "edit", "close", "reopen", "comment", "delete", "transfer", "pin",
              "unpin", "lock", "unlock", "develop"},
    "release": {"create", "edit", "delete", "upload", "delete-asset"},
    "repo": {"create", "new", "edit", "delete", "rename", "archive", "unarchive", "fork", "sync"},
    "label": {"create", "edit", "delete", "clone"},
    "workflow": {"run", "enable", "disable"},
    "run": {"cancel", "rerun", "delete"},
    "secret": {"set", "delete", "remove"},
    "variable": {"set", "delete", "remove"},
    "gist": {"create", "new", "edit", "delete", "rename"},
    "cache": {"delete"},
}
SHELLS = {"bash", "sh", "zsh", "dash", "ksh"}
WRAPPERS = {"env", "command", "builtin", "exec", "nohup", "time", "nice", "sudo", "timeout",
            "gtimeout", "xargs", "caffeinate", "noglob"}
WRAPPER_ARGS = {"-u", "-n", "-I", "-L", "-P", "-d", "-E", "-s", "-C", "-S", "-k"}  # flags that take a value
GIT_ARGS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env", "--exec-path"}
HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1[^\n]*\n.*?\n\s*\2\s*(?=\n|$)", re.S)


def segments(cmd):
    """Each simple command in cmd as an argv list; bash -c and eval bodies are opened up."""
    cmd = HEREDOC.sub("", cmd).replace("`", " ; ").replace("\n", " ; ")
    lex = shlex.shlex(cmd, posix=True, punctuation_chars=True)
    lex.whitespace_split = True
    argv = []
    for tok in lex:
        if tok and set(tok) <= set("();<>|&"):
            if argv:
                yield from opened(argv)
            argv = []
        else:
            argv.append(tok)
    if argv:
        yield from opened(argv)


def opened(argv):
    while argv and re.match(r"^[A-Za-z_]\w*=", argv[0]):
        argv = argv[1:]
    while argv and os.path.basename(argv[0]) in WRAPPERS:
        argv = argv[1:]
        while argv and (argv[0].startswith("-") or re.match(r"^[A-Za-z_]\w*=", argv[0])
                        or re.match(r"^\d+[smhd]?$", argv[0])):
            argv = argv[2:] if argv[0] in WRAPPER_ARGS else argv[1:]
    if not argv:
        return
    name = os.path.basename(argv[0])
    if name in SHELLS:
        for i, a in enumerate(argv[1:-1], 1):
            if re.match(r"^-[a-z]*c[a-z]*$", a):
                yield from segments(argv[i + 1])
                return
    if name == "eval":
        yield from segments(" ".join(argv[1:]))
        return
    yield argv


def words(argv, takes_value):
    """argv[1:] without its leading options, so words(...)[0] is the subcommand."""
    i = 1
    while i < len(argv) and argv[i].startswith("-"):
        i += 2 if argv[i] in takes_value else 1
    return argv[i:]


def is_push(argv):
    if os.path.basename(argv[0]) != "git":
        return False
    w = words(argv, GIT_ARGS)
    return w[:1] in (["push"], ["send-pack"]) or w[:2] == ["subtree", "push"]


def git_write(argv):
    """Return the mutating git subcommand name if argv mutates git/worktree state, else None."""
    if os.path.basename(argv[0]) != "git":
        return None
    w = words(argv, GIT_ARGS)
    if not w:
        return None
    if w[0] in GIT_WRITES:
        return f"git {w[0]}"
    if w[0] == "branch" and any(a in ("-d", "-D", "-m", "-M", "-c", "-C", "--delete", "--move", "--copy") for a in w[1:]):
        return "git branch"
    return None


def gh_write(argv):
    if os.path.basename(argv[0]) != "gh":
        return None
    w = words(argv, {"-R", "--repo", "--hostname"})
    w = [w[0]] + [a for a in w[1:] if not a.startswith("-")] if w else []
    if w[:1] == ["api"]:
        rest = argv[argv.index("api") + 1:]
        method = next((rest[i + 1].upper() for i, a in enumerate(rest[:-1]) if a in ("-X", "--method")),
                      next((a.split("=", 1)[1].upper() for a in rest if a.startswith("--method=")), None))
        fields = any(a in ("-f", "-F", "--field", "--raw-field", "--input") or
                     a.startswith(("--field=", "--raw-field=", "--input=")) for a in rest)
        if method in ("POST", "PUT", "PATCH", "DELETE") or (fields and method != "GET") \
                or re.search(r"\bmutation\b", " ".join(rest)):
            return "gh api " + (method or "POST")
        return None
    if len(w) >= 2 and w[1] in GH_WRITES.get(w[0], ()):
        return f"gh {w[0]} {w[1]}"
    return None


def is_omnisocials(argv):
    """True when argv runs the OmniSocials CLI or the social-post wrapper, or reads its Keychain key."""
    if os.path.basename(argv[0]) in ("omnisocials", "omnisocials.js", "social-post", "social-schedule"):
        return True
    return any("omnisocials.js" in a or "omnisocials-api-key" in a or a.endswith(("/social-post", "/social-schedule"))
               or a in ("social-post", "social-schedule") or "OMNISOCIALS_API_KEY" in a for a in argv[1:])


def is_message(argv):
    """True when argv texts Drake or uses the MeshD room: the script itself, a runner given the script, or the Telegram API."""
    name = os.path.basename(argv[0])
    rest = " ".join(argv[1:])
    if any("api.telegram.org" in a for a in argv):
        return True
    if name in TEXT_SCRIPTS or argv[0].endswith("roles/messenger/room"):
        return True
    if name not in RUNNERS:
        return False
    if re.search(r"(text-drake\.py|notify-telegram\.sh|roles/messenger/room)(\s|$|['\"])", rest):
        return True
    return bool(re.search(r"daily_summary\.py\b.*(^|\s)--text\b", rest))


def check(cmd, agent_type):
    """The deny reason for this subagent running cmd, or None."""
    try:
        argvs = list(segments(cmd))
    except ValueError:  # unbalanced quotes: read the raw text
        if agent_type not in POSTERS and re.search(r"omnisocials|social-post|social-schedule", cmd, re.I):
            return f"agent-perms: cannot parse this command, and it looks like an OmniSocials call by {agent_type}."
        if agent_type not in PUSHERS and re.search(r"\bgit\b[^;&|\n]*\bpush\b", cmd):
            return f"agent-perms: cannot parse this command, and it looks like a git push by {agent_type}."
        if agent_type not in TEXTERS and re.search(r"text-drake|notify-telegram|api\.telegram\.org|roles/messenger/room", cmd):
            return f"agent-perms: cannot parse this command, and it looks like a message sent by {agent_type}."
        return None
    if agent_type not in POSTERS and re.search(r"OMNISOCIALS_API_KEY|omnisocials-api-key", cmd):
        return (f"agent-perms: {agent_type} may not touch the OmniSocials key. Only "
                f"{' and '.join(sorted(POSTERS))} holds the social accounts (Drake's rule, 2026-11-11).")
    for argv in argvs:
        if is_omnisocials(argv) and agent_type not in POSTERS:
            return (f"agent-perms: {agent_type} may not run OmniSocials. Only {' and '.join(sorted(POSTERS))} "
                    f"does (Drake's rule, 2026-11-11). Read Post ToGo for data, or hand the post back.")
        if is_message(argv) and agent_type not in TEXTERS:
            return (f"agent-perms: {agent_type} may not text Drake or use the MeshD room. Only "
                    f"{' and '.join(sorted(TEXTERS))} does (Drake's rule, 2026-11-13). Hand the words back "
                    f"to the main session, which sends them through the messenger.")
        if is_push(argv) and agent_type not in PUSHERS:
            return (f"agent-perms: {agent_type} may not git push. Only {' and '.join(sorted(PUSHERS))} push "
                    f"(Drake's rule, 2026-10-15). Commit, then hand the branch back to the main session.")
        if agent_type in REVIEWER_SUBROLES:
            gw = git_write(argv)
            if gw:
                return (f"agent-perms: read-only reviewer sub-role {agent_type} may not run {gw}. "
                        f"Report findings without changing git or worktree state.")
        what = gh_write(argv)
        if what:
            return (f"agent-perms: subagents do not write to GitHub ({what} by {agent_type}). Hand it back "
                    f"to the main session, which runs it through the PR flow.")
    return None


def finder_count(agent_id, brief=""):
    return launch_count(agent_id, "finder", FINDER_MAX, brief)


def launch_count(agent_id, kind, cap, brief=""):
    """Count this launch of `kind` against the caller's run and return the new total.

    A launch is counted by its brief, so a brief sent again after a launch that never ran
    (auto mode gave no verdict) costs nothing more (Drake, 2026-12-03: "you can make the edits
    to the hooks"). Fails closed: when the state cannot be read, locked or written, return
    cap + 1 so the launch is denied (Drake, 2026-11-27: "For the finder fixes: go for it").
    The lock makes parallel launches count one at a time."""
    import fcntl, hashlib
    try:
        d = STATE / kind
        d.mkdir(parents=True, exist_ok=True)
        f = d / re.sub(r"[^\w-]", "_", agent_id)[:80]
        key = hashlib.sha256(brief.encode()).hexdigest()[:16] if brief else f"n{time.time_ns()}"
        with open(f, "a+") as fh:
            fcntl.flock(fh, fcntl.LOCK_EX)
            fh.seek(0)
            seen = fh.read().split()
            if key not in seen:
                seen.append(key)
                fh.write(key + "\n")
                fh.flush()
        return len(seen)
    except (OSError, ValueError):
        return cap + 1


def main():
    inp = json.load(sys.stdin)
    if not inp.get("agent_id"):
        return
    who = inp.get("agent_type") or "unknown"
    tool, ti = inp.get("tool_name"), inp.get("tool_input") or {}
    if tool == "Bash":
        why, what = check(ti.get("command") or "", who), ti.get("command") or ""
    elif tool in READ_ONLY_TOOLS_DENIED and who in REVIEWER_SUBROLES:
        what = ti.get("file_path") or ti.get("path") or tool
        why = (f"agent-perms: read-only reviewer sub-role {who} may not use {tool}. "
               f"Findings go back to the reviewer or builder.")
    elif tool in ("Agent", "Task") and who in LAUNCHES:
        what = ti.get("subagent_type") or "general-purpose"
        allowed = LAUNCHES[who]
        if what in allowed:
            why = None
        elif not allowed:
            why = (f"agent-perms: leaf sub-role {who} may not launch subagents ({what}). "
                   f"Return findings directly to the parent reviewer.")
        else:
            why = (f"agent-perms: {who} may launch only {' and '.join(sorted(allowed))}, not {what}. "
                   f"Hand other work back to the main session.")
        if not why and what == "finder" and finder_count(inp["agent_id"], ti.get("prompt") or "") > FINDER_MAX:
            why = (f"agent-perms: {who} has used its {FINDER_MAX} finder launches for this run (Drake, "
                   f"2026-11-25: no searching the internet when not necessary). Work from what you have.")
        if not why and what == "recon":
            if ti.get("model") != RECON_MODEL:
                why = (f"agent-perms: {who} may launch recon only with model \"{RECON_MODEL}\" (Drake, "
                       f"2026-11-27); got {ti.get('model')!r}. Set model: \"{RECON_MODEL}\" on the launch.")
            elif launch_count(inp["agent_id"], "recon", RECON_MAX, ti.get("prompt") or "") > RECON_MAX:
                why = (f"agent-perms: {who} has used its {RECON_MAX} recon launches for this run (Drake, "
                       f"2026-11-27). Work from what the recon agents returned.")
        if not why and who in CORE_ROLES + ("scout",):
            brief_key = f"{what}\0{ti.get('prompt') or ''}"
            if launch_count(inp["agent_id"], "subagent_total", SUBAGENT_MAX, brief_key) > SUBAGENT_MAX:
                why = (f"agent-perms: {who} has reached the {SUBAGENT_MAX}-subagent cap for this run "
                       f"(preventing reckless delegation). Work from the subagents already called.")
    else:
        return
    if not why:
        return
    try:
        STATE.mkdir(parents=True, exist_ok=True)
        with open(STATE / "log", "a") as f:
            f.write(f"{time.strftime('%F %T')} {(inp.get('session_id') or '-')[:8]} {who} deny "
                    f"{why.split('(')[0].strip()} :: {what[:200]!r}\n")
    except OSError:
        pass
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                             "permissionDecisionReason": why}}))


if __name__ == "__main__":
    main()
