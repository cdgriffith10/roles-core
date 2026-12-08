#!/usr/bin/env python3
"""PreToolUse / PreInvocation folder-as-environment guard (Claude Code + Antigravity).

Reads `.agent-env.json` from $PWD (or nearest parent up to .git / $HOME) with 3 axes:
  - fs_scope: "cwd" (default), "unrestricted", or list of extra allowed directory paths
  - vaults:   [] (default), list of plain-markdown vault paths (read-only by default; no intra-vault ACLs)
  - network:  "finder-only" (default), "none", or "open"

If `.agent-env.json` is missing, passes through `fs_scope` while still enforcing role rules
(`finder` zero-disk web-only; `reviewer-*` and read-only helpers read-only) and
`network: "finder-only"`, and emits a single first-run guidance message per session+root.
Scratch/artifact control-plane dirs and standard temp/testing dirs are exempt from `fs_scope`.
Subagents inherit the folder manifest and may only narrow permissions.
"""
import hashlib
import json
import os
import re
import shlex
import sys
import tempfile
from pathlib import Path

MANIFEST_NAME = ".agent-env.json"
DEFAULT_MANIFEST = {"fs_scope": "cwd", "vaults": [], "network": "finder-only"}
TEMP_EXEMPT_DIRS = ("/tmp", "/private/tmp", "/var/folders", "/private/var/folders")

FILE_READ_TOOLS = {"Read", "Glob", "Grep", "read_file"}
FILE_WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit", "write_file", "edit_file"}
WEB_TOOLS = {"WebSearch", "WebFetch", "search_web", "read_url_content"}
SHELL_TOOLS = {"Bash", "run_command"}

READ_ONLY_HELPER_ROLES = {"recon", "scout", "verify", "librarian"}
OUTBOUND_NET_CMDS = {"curl", "wget", "nc", "ncat", "ssh", "scp", "rsync"}
LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1", "[::1]")
SAFE_SYSTEM_PREFIXES = (
    "/bin/",
    "/usr/bin/",
    "/usr/local/bin/",
    "/opt/homebrew/",
    "/dev/null",
    "/dev/zero",
    "/dev/urandom",
    "/dev/stdin",
    "/dev/stdout",
    "/dev/stderr",
    "/dev/fd/",
)
PATH_KEYS = ("file_path", "path", "Path", "directory", "TargetFile", "SearchPath", "notebook_path")
URL_HOST_RX = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*://([^/:]+)")


def detect_runtime(payload: dict) -> str:
    agy_keys = ("hookEventName", "conversationId", "toolCall", "artifactDirectoryPath", "lastUserInput")
    if any(k in payload for k in agy_keys):
        return "antigravity"
    return "claude_code"


def _is_under(path: Path, parent: Path) -> bool:
    return path == parent or parent in path.parents


def _state_dir() -> Path:
    override = os.environ.get("FOLDER_ENV_STATE_DIR", "").strip()
    if override:
        return Path(override).expanduser()
    return Path(tempfile.gettempdir()) / "folder-env-guard"


def _mark_first_run_once(session_id: str, root_dir: Path) -> bool:
    """Return True only on the first call for (session_id, root_dir)."""
    raw_key = f"{session_id or 'default'}\0{root_dir}"
    digest = hashlib.sha256(raw_key.encode("utf-8")).hexdigest()[:24]
    try:
        d = _state_dir()
        d.mkdir(parents=True, exist_ok=True)
        marker = d / f"{digest}.seen"
        if marker.exists():
            return False
        marker.write_text("1\n", encoding="utf-8")
        return True
    except OSError:
        return False


def _first_run_guidance(root_dir: Path) -> str:
    return (
        f"[folder-env-guard] No {MANIFEST_NAME} found in {root_dir} or its project root. "
        f"Passing through fs_scope while enforcing role rules and network=\"finder-only\". "
        f"Add {root_dir / MANIFEST_NAME} (fs_scope, vaults, network) to enable per-folder "
        f"fs_scope and vaults isolation."
    )


def _real_path(raw: str | Path) -> Path:
    return Path(os.path.realpath(os.path.expanduser(str(raw))))


def _exempt_roots(artifact_dir: str = "") -> tuple[Path, ...]:
    raw_roots: list[str | Path] = [
        *TEMP_EXEMPT_DIRS,
        tempfile.gettempdir(),
        Path.home() / ".gemini" / "antigravity" / "brain",
    ]
    if artifact_dir.strip():
        raw_roots.append(artifact_dir.strip())
    roots: list[Path] = []
    seen: set[Path] = set()
    for item in raw_roots:
        resolved = _real_path(item)
        if resolved not in seen:
            seen.add(resolved)
            roots.append(resolved)
    return tuple(roots)


def _is_exempt_path(target: Path, artifact_dir: str = "") -> bool:
    real_target = _real_path(target)
    return any(_is_under(real_target, root) for root in _exempt_roots(artifact_dir))


def find_manifest(cwd: Path) -> tuple[Path, dict, bool, str | None]:
    """Return (root_dir, raw_manifest, found, parse_error)."""
    cur = _real_path(cwd)
    home = _real_path(Path.home())
    while True:
        candidate = cur / MANIFEST_NAME
        if candidate.is_file():
            try:
                data = json.loads(candidate.read_text(encoding="utf-8"))
                if not isinstance(data, dict):
                    return cur, dict(DEFAULT_MANIFEST), True, f"{candidate} must contain a JSON object"
                return cur, data, True, None
            except (OSError, ValueError) as exc:
                return cur, dict(DEFAULT_MANIFEST), True, f"invalid {candidate}: {exc}"
        if (cur / ".git").exists() or cur == home or cur.parent == cur:
            break
        cur = cur.parent
    return _real_path(cwd), dict(DEFAULT_MANIFEST), False, None


def _resolve_path(raw: str, base: Path) -> Path:
    expanded = os.path.expanduser(raw)
    p = Path(expanded)
    if not p.is_absolute():
        p = base / p
    return Path(os.path.realpath(str(p)))


def normalize_manifest(
    root_dir: Path,
    raw: dict,
    *,
    found: bool = True,
    artifact_dir: str = "",
) -> dict:
    fs_raw = raw.get("fs_scope", "cwd")
    unrestricted = fs_raw == "unrestricted"
    extra_dirs: list[Path] = []
    if isinstance(fs_raw, list):
        extra_dirs = [_resolve_path(str(x), root_dir) for x in fs_raw if str(x).strip()]

    vaults: list[dict] = []
    for entry in raw.get("vaults") or []:
        if isinstance(entry, str) and entry.strip():
            vaults.append({"path": _resolve_path(entry.strip(), root_dir), "mode": "ro"})
        elif isinstance(entry, dict) and str(entry.get("path", "")).strip():
            mode = "rw" if str(entry.get("mode", "ro")).lower() == "rw" else "ro"
            vaults.append({"path": _resolve_path(str(entry["path"]).strip(), root_dir), "mode": mode})

    net_raw = str(raw.get("network", "finder-only")).strip().lower()
    network = net_raw if net_raw in ("finder-only", "none", "open") else "finder-only"
    return {
        "root_dir": root_dir,
        "found": found,
        "artifact_dir": artifact_dir,
        "unrestricted": unrestricted,
        "extra_dirs": extra_dirs,
        "vaults": vaults,
        "network": network,
    }


def _agent_role(payload: dict) -> tuple[str, bool]:
    role = (
        payload.get("agent_type")
        or payload.get("agentRole")
        or payload.get("subagentRole")
        or os.environ.get("DRAKE_OS_ROLE")
        or ""
    )
    cleaned = str(role).strip().lower()
    is_subagent = bool(payload.get("agent_id") or cleaned)
    return cleaned, is_subagent


def _is_read_only_role(role: str) -> bool:
    return role in READ_ONLY_HELPER_ROLES or role.startswith("reviewer-")


def _out_allow(runtime: str, context: str | None = None) -> dict | None:
    if runtime == "antigravity":
        return {"decision": "allow"}
    if context:
        return {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "allow",
                "additionalContext": context,
            }
        }
    return None


def _out_block(runtime: str, decision: str, reason: str) -> dict:
    if runtime == "antigravity":
        return {"decision": "deny", "reason": reason}
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": decision,
            "permissionDecisionReason": reason,
        }
    }


def _out_prompt_guidance(runtime: str, message: str) -> dict:
    if runtime == "antigravity":
        return {"injectSteps": [{"systemMessage": {"systemMessage": message}}]}
    return {
        "hookSpecificOutput": {
            "hookEventName": "UserPromptSubmit",
            "additionalContext": message,
        }
    }


def _check_path_access(
    target: Path,
    *,
    is_write: bool,
    policy: dict,
    role: str,
) -> tuple[str | None, str | None]:
    """Return (decision, reason) or (None, None) if allowed."""
    for vault in policy["vaults"]:
        if _is_under(target, vault["path"]):
            if is_write and (vault["mode"] != "rw" or _is_read_only_role(role)):
                return (
                    "deny",
                    f"folder-env-guard: mounted vault {vault['path']} is read-only for {role or 'agent'}; "
                    f"writes are denied (target: {target}).",
                )
            return None, None

    if not policy["found"] or policy["unrestricted"]:
        return None, None

    if _is_exempt_path(target, policy["artifact_dir"]):
        return None, None

    if _is_under(target, policy["root_dir"]) or any(_is_under(target, d) for d in policy["extra_dirs"]):
        return None, None

    return (
        "ask",
        f"folder-env-guard: path {target} is outside fs_scope ({policy['root_dir']}) and not in mounted "
        f"vaults ({[str(v['path']) for v in policy['vaults']]}). Configure .agent-env.json "
        f"(fs_scope, vaults, network) to grant access.",
    )


def _check_web_tool(policy: dict, role: str) -> tuple[str | None, str | None]:
    net = policy["network"]
    if net == "none":
        return "deny", "folder-env-guard: network is 'none' in .agent-env.json; web access is disabled."
    if net == "finder-only" and role != "finder":
        return (
            "deny",
            f"folder-env-guard: network is 'finder-only' in .agent-env.json; {role or 'main session'} "
            f"must delegate web lookups to the finder subagent.",
        )
    return None, None


def _is_local_target(token: str) -> bool:
    match = URL_HOST_RX.match(token)
    if match:
        return match.group(1).lower() in LOCAL_HOSTS
    host = token.split("@", 1)[-1].split(":", 1)[0].lower()
    return host in LOCAL_HOSTS


def _extract_shell_paths(cmd: str) -> list[str]:
    try:
        tokens = shlex.split(cmd)
    except ValueError:
        tokens = cmd.split()
    paths: list[str] = []
    for idx, tok in enumerate(tokens):
        candidate = tok.split("=", 1)[1] if ("=" in tok and not tok.startswith("=")) else tok
        if not candidate or "://" in candidate:
            continue
        is_path_like = (
            candidate.startswith(("/", "~/", "../"))
            or candidate == "~"
        )
        if not is_path_like:
            continue
        if idx == 0 and candidate.startswith(("/bin/", "/usr/", "/opt/")):
            continue
        if candidate.startswith(SAFE_SYSTEM_PREFIXES):
            continue
        paths.append(candidate)
    return paths


def _check_shell(
    cmd: str,
    *,
    cwd: Path,
    policy: dict,
    role: str,
) -> tuple[str | None, str | None]:
    net = policy["network"]
    if net in ("finder-only", "none") and role != "finder":
        try:
            tokens = shlex.split(cmd)
        except ValueError:
            tokens = cmd.split()
        if tokens and os.path.basename(tokens[0]) in OUTBOUND_NET_CMDS:
            non_flag = [t for t in tokens[1:] if not t.startswith("-")]
            if any(not _is_local_target(t) for t in non_flag):
                return (
                    "deny" if net == "none" else "ask",
                    f"folder-env-guard: outbound network command '{os.path.basename(tokens[0])}' is blocked "
                    f"under network='{net}' in .agent-env.json; delegate public web lookups to finder.",
                )

    for raw_path in _extract_shell_paths(cmd):
        resolved = _resolve_path(raw_path, cwd)
        decision, reason = _check_path_access(resolved, is_write=False, policy=policy, role=role)
        if decision:
            return decision, reason
    return None, None


def _check_file_tool(
    tool_name: str,
    tool_input: dict,
    *,
    cwd: Path,
    policy: dict,
    role: str,
) -> tuple[str | None, str | None]:
    is_write = tool_name in FILE_WRITE_TOOLS
    if is_write and _is_read_only_role(role):
        return "deny", f"folder-env-guard: read-only seat {role} cannot use {tool_name}."
    for key in PATH_KEYS:
        val = tool_input.get(key)
        if isinstance(val, str) and val.strip():
            resolved = _resolve_path(val.strip(), cwd)
            decision, reason = _check_path_access(resolved, is_write=is_write, policy=policy, role=role)
            if decision:
                return decision, reason
    return None, None


def _evaluate_pre_tool(
    tool_name: str,
    tool_input: dict,
    *,
    cwd: Path,
    policy: dict,
    role: str,
) -> tuple[str | None, str | None]:
    if role == "finder":
        if tool_name in FILE_READ_TOOLS | FILE_WRITE_TOOLS | SHELL_TOOLS:
            return "deny", "folder-env-guard: finder is zero-disk web-only; file and shell tools are denied."
        return _check_web_tool(policy, role) if tool_name in WEB_TOOLS else (None, None)

    if tool_name in WEB_TOOLS:
        return _check_web_tool(policy, role)
    if tool_name in FILE_READ_TOOLS | FILE_WRITE_TOOLS:
        return _check_file_tool(tool_name, tool_input, cwd=cwd, policy=policy, role=role)
    if tool_name in SHELL_TOOLS:
        cmd = str(tool_input.get("command") or tool_input.get("CommandLine") or "")
        return _check_shell(cmd, cwd=cwd, policy=policy, role=role)
    return None, None


def _extract_tool_input(payload: dict, runtime: str) -> dict:
    if runtime == "antigravity":
        tc = payload.get("toolCall")
        if not isinstance(tc, dict):
            return {}
        raw = tc.get("args")
        if raw in (None, {}, ""):
            raw = tc.get("arguments")
    else:
        raw = payload.get("tool_input")
    if isinstance(raw, str) and raw.strip():
        try:
            raw = json.loads(raw)
        except ValueError:
            return {}
    return raw if isinstance(raw, dict) else {}


def handle(payload: dict) -> tuple[str, dict | None]:
    runtime = detect_runtime(payload)
    event = str(
        payload.get("hookEventName") if runtime == "antigravity" else (payload.get("hook_event_name") or "")
    )
    cwd = Path(str(payload.get("cwd") or payload.get("workspaceRoot") or os.getcwd())).expanduser()
    session_id = str(payload.get("session_id") or payload.get("conversationId") or "default")
    root_dir, raw_manifest, found, parse_err = find_manifest(cwd)

    if event in ("PreInvocation", "UserPromptSubmit"):
        if not found and _mark_first_run_once(session_id, root_dir):
            return runtime, _out_prompt_guidance(runtime, _first_run_guidance(root_dir))
        return runtime, ({} if runtime == "antigravity" else None)

    if event != "PreToolUse":
        return runtime, ({} if runtime == "antigravity" else None)

    if parse_err:
        return runtime, _out_block(runtime, "deny", f"folder-env-guard: {parse_err}")

    if runtime == "antigravity":
        tc = payload.get("toolCall")
        tc_name = tc.get("name") if isinstance(tc, dict) else None
        tool_name = str(tc_name or payload.get("toolName") or "")
    else:
        tool_name = str(payload.get("tool_name") or "")
    tool_input = _extract_tool_input(payload, runtime)

    artifact_dir = str(payload.get("artifactDirectoryPath") or "")
    policy = normalize_manifest(root_dir, raw_manifest, found=found, artifact_dir=artifact_dir)
    role, is_subagent = _agent_role(payload)
    decision, reason = _evaluate_pre_tool(
        tool_name,
        tool_input,
        cwd=cwd,
        policy=policy,
        role=role,
    )
    if decision and is_subagent:
        decision = "deny"
    first_run_msg = (
        _first_run_guidance(root_dir)
        if (not found and _mark_first_run_once(session_id, root_dir))
        else None
    )
    if decision and reason:
        full_reason = f"{reason} | {first_run_msg}" if first_run_msg else reason
        return runtime, _out_block(runtime, decision, full_reason)
    return runtime, _out_allow(runtime, first_run_msg)


def main() -> int:
    runtime = "claude_code"
    try:
        raw = sys.stdin.read()
        if not raw.strip():
            return 0
        payload = json.loads(raw)
        if not isinstance(payload, dict):
            return 0
        runtime, out = handle(payload)
        if out is not None:
            sys.stdout.write(json.dumps(out))
        return 0
    except ValueError:
        if runtime == "antigravity":
            sys.stdout.write("{}")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
