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
from urllib.parse import urlsplit

MANIFEST_NAME = ".agent-env.json"
DEFAULT_MANIFEST = {"fs_scope": "cwd", "vaults": [], "network": "finder-only"}
TEMP_EXEMPT_DIRS = ("/tmp", "/private/tmp", "/var/folders", "/private/var/folders")

FILE_READ_TOOLS = {"Read", "Glob", "Grep", "read_file"}
FILE_WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit", "write_file", "edit_file"}
WEB_TOOLS = {"WebSearch", "WebFetch", "search_web", "read_url_content"}
SHELL_TOOLS = {"Bash", "run_command"}

READ_ONLY_HELPER_ROLES = {"recon", "scout", "verify", "librarian"}
OUTBOUND_NET_CMDS = {"curl", "wget", "nc", "ncat", "ssh", "scp", "rsync"}
SSH_NET_CMDS = {"ssh", "scp", "rsync"}
LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1", "[::1]")
STUDIO_HOSTS = ("studio", "christophers-mac-studio", "christophers-mac-studio.local")
SSH_ARG_FLAGS = {
    "-B", "-b", "-c", "-D", "-E", "-e", "-F", "-I", "-i", "-J",
    "-L", "-l", "-m", "-O", "-o", "-p", "-Q", "-R", "-S", "-W", "-w",
}
SCP_ARG_FLAGS = {"-c", "-F", "-i", "-J", "-l", "-o", "-P", "-S"}
RSYNC_ARG_FLAGS = {
    "-e", "--rsh", "--config", "--password-file", "--bwlimit",
    "--exclude", "--exclude-from", "--include", "--include-from", "--files-from",
    "--log-file", "--out-format", "--port", "--address", "--sockopts", "--iconv",
    "--chmod", "--chown", "--usermap", "--groupmap", "--compare-dest",
    "--copy-dest", "--link-dest", "--backup-dir", "--suffix", "--partial-dir",
    "--temp-dir", "--delay-updates", "--max-size", "--min-size",
    "--modify-window", "--timeout", "--contimeout", "--info", "--debug",
    "--filter", "-f", "-T",
}
SHELL_SEPARATORS = {";", "&", "&&", "|", "||", "\n"}
SHELL_WRAPPERS = {"command", "exec", "nohup", "time"}
SHELL_INTERPRETERS = {"sh", "bash", "zsh", "dash", "ksh"}
ENV_ASSIGN_RX = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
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
_SYS_MSG_WRAPPER_RX = re.compile(r"<SYSTEM_MESSAGE>\s*(.*?)\s*</SYSTEM_MESSAGE>", re.S)
_MSG_CONTENT_RX = re.compile(r"\[Message\][^\n]*?\bcontent=(.*)", re.S)
_SENDER_RX = re.compile(r"\bsender=([A-Za-z0-9_.-]+)")
_SUBGOAL_TAG_RX = re.compile(r"\[subgoal:\s*(SG-\d+[a-z]?)\s*\]", re.IGNORECASE)
_GOAL_ROLE_RX = re.compile(r"^Role:\s*([A-Za-z0-9_-]+)\s*(?:\||$)", re.IGNORECASE)
_SUBAGENT_MSG_RX = re.compile(
    r"(?is)(?:^\s*(?:<SYSTEM_MESSAGE>\s*)?\[Message\]|\[Message\]\s+timestamp=|\[Message\][^\n]*\bsender=|\bSUB-GOAL\s*\(SG-\d+\))"
)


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


def _safe_cid(cid: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", cid or "unknown")
    return cleaned[:96] or "unknown"


def _drake_os_state_dir() -> Path:
    override = os.environ.get("DRAKE_OS_STATE_DIR", "").strip()
    if override:
        return Path(override).expanduser()
    cfg_path = Path.home() / ".gemini" / "config" / "plugins" / "drake-os" / "config.json"
    if cfg_path.is_file():
        try:
            cfg = json.loads(cfg_path.read_text(encoding="utf-8", errors="replace"))
            if isinstance(cfg, dict):
                mem = cfg.get("memory") if isinstance(cfg.get("memory"), dict) else {}
                raw = str(mem.get("stateDir") or cfg.get("stateDir") or "").strip()
                if raw:
                    return Path(os.path.expanduser(raw))
        except (OSError, ValueError):
            pass
    return Path.home() / ".gemini" / "state" / "drake-os"


def _read_drake_os_state(cid: str) -> dict:
    if not cid:
        return {}
    st_path = _drake_os_state_dir() / f"{_safe_cid(cid)}.state.json"
    if not st_path.is_file():
        return {}
    try:
        loaded = json.loads(st_path.read_text(encoding="utf-8", errors="replace"))
        return loaded if isinstance(loaded, dict) else {}
    except (OSError, ValueError):
        return {}


def _full_transcript_path(tp: str) -> str:
    if not tp:
        return ""
    p = Path(tp)
    if p.name == "transcript.jsonl":
        full = p.with_name("transcript_full.jsonl")
        if full.is_file():
            return str(full)
    return tp


def _extract_sender_and_body(text: str) -> tuple[str, str]:
    m_wrap = _SYS_MSG_WRAPPER_RX.search(text)
    inner = m_wrap.group(1) if m_wrap else text
    m_sender = _SENDER_RX.search(inner[:400])
    parent_cid = m_sender.group(1).strip() if m_sender else ""
    m_msg = _MSG_CONTENT_RX.search(inner)
    body = (m_msg.group(1) if m_msg else inner).strip()
    return parent_cid, body


def _inspect_transcript(tp: str) -> tuple[bool | None, str, str]:
    path = _full_transcript_path(tp)
    if not path or not os.path.isfile(path):
        return None, "", ""
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            for _ in range(200):
                line = f.readline()
                if not line:
                    break
                line = line.strip()
                if not line:
                    continue
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(row, dict):
                    continue
                src = str(row.get("source") or "").upper()
                typ = str(row.get("type") or "").upper()
                if src == "SYSTEM_SDK":
                    continue
                if src == "USER_EXPLICIT" or typ == "USER_INPUT":
                    return False, "", ""
                if src == "SYSTEM" and typ == "SYSTEM_MESSAGE":
                    raw = str(row.get("content") or "")
                    _, body = _extract_sender_and_body(raw)
                    return True, raw, body
    except OSError:
        return None, "", ""
    return None, "", ""


def _lookup_parent_scratch(parent_cid: str) -> Path | None:
    if not parent_cid:
        return None
    idx_path = _drake_os_state_dir() / "scratch_index.json"
    if idx_path.is_file():
        try:
            data = json.loads(idx_path.read_text(encoding="utf-8", errors="replace"))
            val = data.get(parent_cid) if isinstance(data, dict) else None
            if isinstance(val, str) and val:
                return Path(os.path.expanduser(val))
        except (OSError, ValueError):
            pass
    for base in (".gemini/antigravity-cli", ".gemini/antigravity"):
        candidate = Path.home() / base / "brain" / parent_cid / "scratch"
        if candidate.is_dir():
            return candidate
    return None


def _role_from_dispatch_packet(cid: str, msg_text: str) -> str:
    parent_cid, brief_body = _extract_sender_and_body(msg_text)
    if not parent_cid or (cid and parent_cid == cid):
        return ""
    parent_scratch = _lookup_parent_scratch(parent_cid)
    packets_dir = (parent_scratch / "subgoals") if parent_scratch else None
    if not packets_dir or not packets_dir.is_dir():
        return ""
    m_sg = _SUBGOAL_TAG_RX.search(brief_body)
    sg_id = m_sg.group(1).strip().upper() if m_sg else ""
    norm = re.sub(r"\s+", " ", brief_body.strip())
    body_hash = hashlib.sha256(norm.encode("utf-8", errors="replace")).hexdigest() if norm else ""
    for p in packets_dir.glob("*.json"):
        try:
            pkt = json.loads(p.read_text(encoding="utf-8", errors="replace"))
        except (OSError, ValueError):
            continue
        if not isinstance(pkt, dict):
            continue
        claimed_by = str(pkt.get("claimed_by") or "")
        if claimed_by:
            matched = bool(cid and claimed_by == cid)
        else:
            matched = bool(
                (sg_id and str(pkt.get("subgoal_id") or "").upper() == sg_id)
                or (body_hash and str(pkt.get("prompt_hash") or "") == body_hash)
            )
        if matched:
            pkt_role = str(pkt.get("role") or "").strip().lower()
            if pkt_role and pkt_role != "auto":
                return pkt_role
    return ""


def _role_from_goal(artifact_dir: str, cid: str) -> str:
    if artifact_dir.strip():
        goal_p = Path(os.path.expanduser(artifact_dir.strip())) / "scratch" / "GOAL.md"
    elif cid:
        goal_p = _drake_os_state_dir() / "scratch" / _safe_cid(cid) / "GOAL.md"
    else:
        return ""
    if not goal_p.is_file():
        return ""
    try:
        goal_lines = goal_p.read_text(encoding="utf-8", errors="replace").splitlines()[:6]
    except OSError:
        return ""
    for line in goal_lines:
        m = _GOAL_ROLE_RX.match(line.strip())
        if m:
            role = m.group(1).strip().lower()
            return role if role and role != "auto" else ""
    return ""


def _agent_role(payload: dict) -> tuple[str, bool]:
    explicit_role = str(
        payload.get("agent_type")
        or payload.get("agentRole")
        or payload.get("subagentRole")
        or payload.get("subagentType")
        or payload.get("role")
        or os.environ.get("DRAKE_OS_ROLE")
        or ""
    ).strip().lower()
    has_explicit_sub = bool(
        payload.get("agent_id")
        or payload.get("isSubagent")
        or payload.get("is_subagent")
        or explicit_role
    )

    cid = str(payload.get("conversationId") or payload.get("session_id") or "")
    tp = str(payload.get("transcriptPath") or payload.get("transcript_path") or "")
    art_dir = str(payload.get("artifactDirectoryPath") or "")

    st = _read_drake_os_state(cid)
    depth_val = st.get("depth")
    has_int_depth = isinstance(depth_val, int) and not isinstance(depth_val, bool)
    st_sub = bool(st.get("subagent_booted")) or (has_int_depth and depth_val > 0)
    st_is_main = has_int_depth and depth_val == 0 and not st.get("subagent_booted")

    tp_is_sub, raw_msg, _ = _inspect_transcript(tp)
    raw_input = str(payload.get("lastUserInput") or payload.get("prompt") or "")
    msg_is_sub = bool(raw_input and _SUBAGENT_MSG_RX.search(raw_input[:800]))
    if has_explicit_sub or st_sub:
        is_subagent = True
    elif st_is_main or tp_is_sub is False:
        is_subagent = False
    elif tp_is_sub is True or msg_is_sub:
        is_subagent = True
    else:
        is_subagent = False

    if not is_subagent:
        return "", False

    if explicit_role:
        return explicit_role, True

    st_role = str(st.get("role") or "").strip().lower()
    if st_role and st_role != "auto":
        return st_role, True

    if raw_msg:
        pkt_role = _role_from_dispatch_packet(cid, raw_msg)
        if pkt_role:
            return pkt_role, True

    goal_role = _role_from_goal(art_dir, cid)
    if goal_role:
        return goal_role, True

    return "", True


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


def _extract_host(token: str) -> str:
    if URL_HOST_RX.match(token):
        try:
            return (urlsplit(token).hostname or "").lower()
        except ValueError:
            return ""
    if token.startswith("[") and "]" in token:
        return token[: token.index("]") + 1].lower()
    if "@" in token:
        before_colon = token.split(":", 1)[0]
        if "@" in before_colon:
            after_at = before_colon.split("@", 1)[1]
            if after_at.startswith("[") and "]" in token:
                return token[token.index("[") : token.index("]") + 1].lower()
            return after_at.lower()
    return token.split(":", 1)[0].lower()


def _is_allowed_target(token: str, allowed_hosts: tuple[str, ...]) -> bool:
    host = _extract_host(token)
    return bool(host) and host in allowed_hosts


def _is_local_target(token: str) -> bool:
    return _is_allowed_target(token, LOCAL_HOSTS)


def _is_remote_copy_target(token: str) -> bool:
    if URL_HOST_RX.match(token):
        return True
    if token.startswith("[") and "]:" in token:
        return True
    if ":" in token:
        before_colon = token.split(":", 1)[0]
        if before_colon and "/" not in before_colon:
            return True
    return False


def _split_shell_segments(cmd: str) -> list[list[str]]:
    try:
        lexer = shlex.shlex(cmd, posix=True, punctuation_chars=";&|\n")
        lexer.whitespace_split = True
        tokens = list(lexer)
    except ValueError:
        tokens = cmd.split()

    segments: list[list[str]] = []
    cur: list[str] = []
    for tok in tokens:
        if tok in SHELL_SEPARATORS:
            if cur:
                segments.append(cur)
                cur = []
        else:
            cur.append(tok)
    if cur:
        segments.append(cur)
    return segments


def _strip_command_prefixes(tokens: list[str]) -> list[str]:
    idx = 0
    while idx < len(tokens):
        tok = tokens[idx]
        if ENV_ASSIGN_RX.match(tok):
            idx += 1
            continue
        base = os.path.basename(tok)
        if base in SHELL_WRAPPERS:
            idx += 1
            continue
        if base == "env":
            idx += 1
            while idx < len(tokens) and (tokens[idx].startswith("-") or ENV_ASSIGN_RX.match(tokens[idx])):
                if tokens[idx] in ("-u", "-C"):
                    idx += 2
                else:
                    idx += 1
            continue
        break
    return tokens[idx:]


def _net_block(cmd_name: str, net: str) -> tuple[str, str]:
    return (
        "deny" if net == "none" else "ask",
        f"folder-env-guard: outbound network command '{cmd_name}' is blocked "
        f"under network='{net}' in .agent-env.json; delegate public web lookups to finder.",
    )


def _validate_ssh_jump_or_opt(flag: str, val: str, allowed_hosts: tuple[str, ...]) -> bool:
    if flag == "-J":
        return all(_is_allowed_target(part.strip(), allowed_hosts) for part in val.split(",") if part.strip())
    if flag == "-o":
        m = re.match(r"^(proxycommand|proxyjump)\s*(?:=|\s)\s*(.+)$", val.strip(), re.IGNORECASE)
        if m:
            if m.group(1).lower() == "proxycommand":
                return False
            jump = m.group(2)
            return all(_is_allowed_target(part.strip(), allowed_hosts) for part in jump.split(",") if part.strip())
    return True


def _check_ssh_cmd(
    tokens: list[str],
    *,
    allowed_hosts: tuple[str, ...],
    net: str,
    role: str,
) -> tuple[str | None, str | None]:
    skip_flag: str | None = None
    end_of_flags = False
    dest: str | None = None
    remote_tokens: list[str] = []

    for tok in tokens[1:]:
        if skip_flag is not None:
            if not _validate_ssh_jump_or_opt(skip_flag, tok, allowed_hosts):
                return _net_block("ssh", net)
            skip_flag = None
            continue
        if dest is not None:
            remote_tokens.append(tok)
            continue
        if not end_of_flags:
            if tok == "--":
                end_of_flags = True
                continue
            if tok.startswith("-") and tok != "-":
                if tok in SSH_ARG_FLAGS:
                    skip_flag = tok
                    continue
                if len(tok) > 2 and tok[:2] in SSH_ARG_FLAGS:
                    if not _validate_ssh_jump_or_opt(tok[:2], tok[2:], allowed_hosts):
                        return _net_block("ssh", net)
                continue
        dest = tok

    if dest is not None and not _is_allowed_target(dest, allowed_hosts):
        return _net_block("ssh", net)

    if remote_tokens:
        remote_cmd = remote_tokens[0] if len(remote_tokens) == 1 else shlex.join(remote_tokens)
        return _check_shell_network(remote_cmd, net=net, role=role)
    return None, None


def _check_copy_cmd(
    cmd_name: str,
    tokens: list[str],
    *,
    allowed_hosts: tuple[str, ...],
    net: str,
    role: str,
) -> tuple[str | None, str | None]:
    arg_flags = SCP_ARG_FLAGS if cmd_name == "scp" else RSYNC_ARG_FLAGS
    skip_flag: str | None = None
    end_of_flags = False

    for tok in tokens[1:]:
        if skip_flag is not None:
            if cmd_name == "scp" and not _validate_ssh_jump_or_opt(skip_flag, tok, allowed_hosts):
                return _net_block(cmd_name, net)
            if cmd_name == "rsync" and skip_flag in ("-e", "--rsh"):
                decision, reason = _check_shell_network(tok, net=net, role=role)
                if decision:
                    return decision, reason
            skip_flag = None
            continue
        if not end_of_flags:
            if tok == "--":
                end_of_flags = True
                continue
            if tok.startswith("-") and tok != "-":
                if tok in arg_flags:
                    skip_flag = tok
                    continue
                if cmd_name == "rsync" and tok.startswith("--rsh="):
                    decision, reason = _check_shell_network(tok.split("=", 1)[1], net=net, role=role)
                    if decision:
                        return decision, reason
                    continue
                if len(tok) > 2 and tok[:2] in arg_flags and not tok.startswith("--"):
                    if cmd_name == "scp" and not _validate_ssh_jump_or_opt(tok[:2], tok[2:], allowed_hosts):
                        return _net_block(cmd_name, net)
                    if cmd_name == "rsync" and tok[:2] == "-e":
                        decision, reason = _check_shell_network(tok[2:], net=net, role=role)
                        if decision:
                            return decision, reason
                continue
        if _is_remote_copy_target(tok) and not _is_allowed_target(tok, allowed_hosts):
            return _net_block(cmd_name, net)
    return None, None


def _check_shell_network(cmd: str, *, net: str, role: str) -> tuple[str | None, str | None]:
    if net not in ("finder-only", "none") or role == "finder":
        return None, None

    for raw_seg in _split_shell_segments(cmd):
        tokens = _strip_command_prefixes(raw_seg)
        if not tokens:
            continue
        cmd_name = os.path.basename(tokens[0])

        if cmd_name in SHELL_INTERPRETERS:
            for idx, tok in enumerate(tokens[1:], start=1):
                if tok == "--":
                    break
                if tok.startswith("-") and not tok.startswith("--") and "c" in tok[1:]:
                    if idx + 1 < len(tokens):
                        decision, reason = _check_shell_network(tokens[idx + 1], net=net, role=role)
                        if decision:
                            return decision, reason
                    break
            continue

        if cmd_name not in OUTBOUND_NET_CMDS:
            continue

        allowed_hosts = LOCAL_HOSTS + STUDIO_HOSTS if (net == "finder-only" and cmd_name in SSH_NET_CMDS) else LOCAL_HOSTS

        if cmd_name == "ssh":
            decision, reason = _check_ssh_cmd(tokens, allowed_hosts=allowed_hosts, net=net, role=role)
            if decision:
                return decision, reason
        elif cmd_name in ("scp", "rsync"):
            decision, reason = _check_copy_cmd(cmd_name, tokens, allowed_hosts=allowed_hosts, net=net, role=role)
            if decision:
                return decision, reason
        else:
            non_flag = [t for t in tokens[1:] if not t.startswith("-")]
            if any(not _is_allowed_target(t, allowed_hosts) for t in non_flag):
                return _net_block(cmd_name, net)
    return None, None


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
    decision, reason = _check_shell_network(cmd, net=policy["network"], role=role)
    if decision:
        return decision, reason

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
        _, is_subagent = _agent_role(payload)
        if not is_subagent and not found and _mark_first_run_once(session_id, root_dir):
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
        if (not is_subagent and not found and _mark_first_run_once(session_id, root_dir))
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
