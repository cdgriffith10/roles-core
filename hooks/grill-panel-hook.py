#!/usr/bin/env python3
"""Dual-runtime (Antigravity + Claude Code) hook enforcing the multi-agent double-blind grill panel.

Events handled:
  - PreInvocation (Antigravity) / UserPromptSubmit (Claude Code):
      Detects grill activation (`general` vs `microlab`), respects opt-outs, ignores subagents,
      initializes/upgrades `grill_state.json`, and injects a concise protocol reminder (<= 3,500 chars).
  - PreToolUse on invoke_subagent (Antigravity) / Agent|Task (Claude Code):
      For `[grill-questioner: ...]` and `[grill-blind: ...]` dispatches:
        1. Enforces Neon models only (rejects flash/flash_lite/haiku/sonnet).
        2. For `[grill-blind: ...]`, enforces strict blindness via `detect_blind_leak()`.
        3. Auto-records dispatched seats into `grill_state.json` under flock.
  - PreToolUse on ask_question (Antigravity) / AskUserQuestion (Claude Code):
      When grill state is active:
        1. Blocks user-side double-blind leaks (`detect_panel_leak_to_user()`).
        2. Enforces round-k Neon questioner count (general >=1; microlab >=experimenter_n distinct experimenter-*).
        3. Enforces round-k blind panel seats in microlab mode (>=experimenter_n experimenter-* + >=2 analyst-*
           plus all compiled `blind_seats_required`).
        4. Marks `asked_user = True` on allow.
  - PostToolUse on ask_question (Antigravity) / AskUserQuestion (Claude Code):
      Marks `drake_answered = True` in microlab mode (returning `{}` on Antigravity so tool results
      are preserved, and `additionalContext` reveal instructions on Claude Code).

Stdlib-only; fails open safely on unexpected internal errors.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

OPT_OUT_RX = re.compile(
    r"(?i)\b(?:skip\s+grill\s+panel|disable\s+grill\s+panel|stop\s+grilling|"
    r"no\s+grill\s+panel|turn\s+off\s+grill\s+panel)\b"
)
QUESTIONER_TAG_RX = re.compile(r"\[grill-questioner:\s*([^\]]+)\]", re.IGNORECASE)
BLIND_TAG_RX = re.compile(r"\[grill-blind:\s*([^\]]+)\]", re.IGNORECASE)
TAG_KV_RX = re.compile(r"([a-zA-Z0-9_-]+)=([^\s\]]+)")

DISALLOWED_MODELS_ANTIGRAVITY: frozenset[str] = frozenset(
    {"flash", "flash_lite", "flash-lite", "haiku", "sonnet"}
)
DISALLOWED_MODELS_CLAUDE: frozenset[str] = frozenset(
    {"haiku", "sonnet", "flash", "flash_lite", "flash-lite"}
)

KNOWN_SUBROLES: tuple[str, ...] = (
    "experimenter-design",
    "experimenter-instrument",
    "experimenter-readout",
    "analyst-objective",
    "analyst-measure",
    "analyst-fit-check",
)

MAX_REMINDER_CHARS = 3500

ADDITIONAL_METADATA_RX = re.compile(
    r"(?is)<ADDITIONAL_METADATA\b[^>]*>.*?(?:</ADDITIONAL_METADATA>|$)"
)
USER_SETTINGS_CHANGE_RX = re.compile(
    r"(?is)<USER_SETTINGS_CHANGE\b[^>]*>.*?(?:</USER_SETTINGS_CHANGE>|$)"
)
USER_REQUEST_RX = re.compile(r"(?is)<USER_REQUEST\b[^>]*>(.*?)</USER_REQUEST>")
USER_REQUEST_OPEN_RX = re.compile(r"(?is)<USER_REQUEST\b[^>]*>")


def clean_antigravity_prompt(text: str) -> str:
    """Strip Antigravity metadata wrappers and extract <USER_REQUEST> content when present."""
    if not text:
        return ""
    cleaned = ADDITIONAL_METADATA_RX.sub("", text)
    cleaned = USER_SETTINGS_CHANGE_RX.sub("", cleaned)
    if USER_REQUEST_RX.search(cleaned):
        parts = [m.strip() for m in USER_REQUEST_RX.findall(cleaned) if m.strip()]
        return "\n".join(parts)
    cleaned = USER_REQUEST_OPEN_RX.sub("", cleaned)
    return cleaned.strip()


def detect_runtime(payload: dict[str, Any]) -> str:
    if any(
        k in payload
        for k in ("hookEventName", "conversationId", "toolCall", "artifactDirectoryPath", "lastUserInput")
    ):
        return "antigravity"
    if any(k in payload for k in ("hook_event_name", "session_id", "tool_name", "tool_input")):
        return "claude_code"
    return "claude_code"


def find_grill_panel_script() -> Path | None:
    candidates: list[Path] = []
    env_path = os.environ.get("GRILL_PANEL_SCRIPT", "").strip()
    if env_path:
        candidates.append(Path(env_path).expanduser())
    candidates.append(Path(__file__).resolve().parent.parent / "bin" / "grill-panel.py")
    candidates.append(Path.home() / ".claude" / "bin" / "grill-panel.py")
    candidates.append(Path.home() / "code" / "roles-core" / "bin" / "grill-panel.py")
    for p in candidates:
        if p.is_file():
            return p
    return None


def find_grill_handoff_skill() -> Path | None:
    candidates: list[Path] = []
    env_path = os.environ.get("GRILL_HANDOFF_SKILL", "").strip()
    if env_path:
        candidates.append(Path(env_path).expanduser())
    candidates.append(Path(__file__).parent.parent / "skills" / "grill-handoff" / "SKILL.md")
    candidates.append(Path.home() / ".gemini" / "config" / "plugins" / "drake-os" / "skills" / "grill-handoff" / "SKILL.md")
    candidates.append(Path.home() / ".claude" / "skills" / "grill-handoff" / "SKILL.md")
    for p in candidates:
        if p.is_file():
            return p
    return None


def load_grill_panel_module() -> tuple[ModuleType | None, Path | None]:
    script_path = find_grill_panel_script()
    if script_path is None:
        return None, None
    spec = importlib.util.spec_from_file_location("grill_panel", str(script_path))
    if spec is None or spec.loader is None:
        return None, script_path
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod, script_path


def _safe_id(raw: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]", "_", raw or "default")
    return cleaned[:96] or "default"


def resolve_state_path(payload: dict[str, Any], runtime: str) -> Path:
    override = os.environ.get("GRILL_PANEL_STATE", "").strip()
    if override:
        return Path(override).expanduser()
    if runtime == "antigravity":
        art_dir = str(payload.get("artifactDirectoryPath") or "").strip()
        if art_dir:
            return Path(art_dir).expanduser() / "scratch" / "grill_state.json"
        cid = _safe_id(str(payload.get("conversationId") or "unknown"))
        cli_path = Path.home() / ".gemini" / "antigravity-cli" / "scratch" / "grill" / f"{cid}.json"
        ide_path = Path.home() / ".gemini" / "antigravity" / "scratch" / "grill" / f"{cid}.json"
        if cli_path.is_file():
            return cli_path
        if ide_path.is_file():
            return ide_path
        tp = str(payload.get("transcriptPath") or "")
        if "antigravity-cli" in tp:
            return cli_path
        if "antigravity" in tp:
            return ide_path
        if (Path.home() / ".gemini" / "antigravity-cli").is_dir():
            return cli_path
        return ide_path
    sid = _safe_id(str(payload.get("session_id") or "unknown"))
    return Path.home() / ".claude" / "state" / "grill" / f"{sid}.json"


def _is_antigravity_subagent(transcript_path: str, last_user_input: str) -> bool:
    if transcript_path and os.path.isfile(transcript_path):
        try:
            with open(transcript_path, "r", encoding="utf-8", errors="replace") as f:
                for _ in range(12):
                    line = f.readline()
                    if not line:
                        break
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        row = json.loads(line)
                    except Exception:
                        continue
                    src = str(row.get("source") or "").upper()
                    typ = str(row.get("type") or "").upper()
                    if src == "SYSTEM_SDK":
                        continue
                    if src == "USER_EXPLICIT" or typ == "USER_INPUT":
                        return False
                    if src == "SYSTEM" and typ == "SYSTEM_MESSAGE":
                        return True
        except Exception:
            pass
    text = last_user_input or ""
    stripped = text.lstrip()
    if stripped.startswith("[Message]") or "[Message] timestamp=" in stripped[:250]:
        return True
    if re.search(r"(?is)(?:\bSUB-GOAL\s*\(SG-\d+\)|\[Message\][^\n]*\bsender=)", text[:800]):
        return True
    return False


def is_subagent(payload: dict[str, Any], runtime: str) -> bool:
    if runtime == "claude_code":
        if payload.get("agent_id"):
            return True
        tp = str(payload.get("transcript_path") or "")
        if "/subagents/" in tp or "\\subagents\\" in tp:
            return True
        prompt = str(payload.get("prompt") or "")
        if re.search(r"(?is)(?:\bSUB-GOAL\s*\(SG-\d+\)|\[Message\][^\n]*\bsender=)", prompt[:800]):
            return True
        return False
    tp = str(payload.get("transcriptPath") or "")
    last_in = str(payload.get("lastUserInput") or "")
    return _is_antigravity_subagent(tp, last_in)


def _extract_row_text(row: dict[str, Any]) -> str:
    for key in ("content", "text", "message", "userInput"):
        val = row.get(key)
        if isinstance(val, str) and val.strip():
            return val
        if isinstance(val, dict):
            inner = val.get("text") or val.get("content") or val.get("userInput")
            if isinstance(inner, str) and inner.strip():
                return inner
        if isinstance(val, list):
            parts = []
            for item in val:
                if isinstance(item, str):
                    parts.append(item)
                elif isinstance(item, dict) and isinstance(item.get("text"), str):
                    parts.append(item["text"])
            if parts:
                return "\n".join(parts)
    return ""


def extract_latest_user_prompt(payload: dict[str, Any], runtime: str) -> str:
    if runtime == "claude_code":
        return str(payload.get("prompt") or "")

    tp = str(payload.get("transcriptPath") or "")
    if tp:
        p = Path(tp)
        if p.name == "transcript.jsonl":
            full = p.with_name("transcript_full.jsonl")
            if full.is_file():
                p = full
        if p.is_file():
            try:
                size = p.stat().st_size
                max_bytes = 512 * 1024
                with open(p, "rb") as f:
                    if size > max_bytes:
                        f.seek(size - max_bytes)
                        f.readline()
                    raw_lines = f.read().decode("utf-8", errors="replace").splitlines()
                for line in reversed(raw_lines):
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        row = json.loads(line)
                    except Exception:
                        continue
                    if not isinstance(row, dict):
                        continue
                    src = str(row.get("source") or "").upper()
                    typ = str(row.get("type") or "").upper()
                    if src == "USER_EXPLICIT" or typ == "USER_INPUT":
                        extracted = clean_antigravity_prompt(_extract_row_text(row))
                        if extracted:
                            return extracted
            except Exception:
                pass
    return clean_antigravity_prompt(str(payload.get("lastUserInput") or ""))


def load_workflow_json(payload: dict[str, Any], runtime: str) -> dict[str, Any] | None:
    candidates: list[Path] = []
    if runtime == "antigravity":
        art_dir = str(payload.get("artifactDirectoryPath") or "").strip()
        if art_dir:
            candidates.append(Path(art_dir).expanduser() / "scratch" / "WORKFLOW.json")
    cwd = str(payload.get("cwd") or "").strip()
    if cwd:
        candidates.append(Path(cwd).expanduser() / "WORKFLOW.json")
    for p in candidates:
        if p.is_file():
            try:
                obj = json.loads(p.read_text(encoding="utf-8"))
                if isinstance(obj, dict):
                    return obj
            except Exception:
                continue
    return None


def _out_noop(runtime: str) -> dict[str, Any] | None:
    return {} if runtime == "antigravity" else None


def _out_allow(runtime: str) -> dict[str, Any] | None:
    return {"decision": "allow"} if runtime == "antigravity" else None


def _out_deny(runtime: str, reason: str) -> dict[str, Any]:
    if runtime == "antigravity":
        return {"decision": "deny", "reason": reason}
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }


def _out_inject_prompt(runtime: str, message: str) -> dict[str, Any]:
    capped = message[:MAX_REMINDER_CHARS]
    if runtime == "antigravity":
        return {"injectSteps": [{"systemMessage": {"systemMessage": capped}}]}
    return {
        "hookSpecificOutput": {
            "hookEventName": "UserPromptSubmit",
            "additionalContext": capped,
        }
    }


def _out_post_tool(runtime: str, message: str) -> dict[str, Any] | None:
    if runtime != "claude_code":
        return {}
    return {
        "hookSpecificOutput": {
            "hookEventName": "PostToolUse",
            "additionalContext": message[:MAX_REMINDER_CHARS],
        }
    }


def _out_stop_block(runtime: str, reason: str) -> dict[str, Any]:
    if runtime == "antigravity":
        return {"decision": "continue", "reason": reason}
    return {"decision": "block", "reason": reason}


def _parse_tag_kv(tag_body: str) -> dict[str, str]:
    return {k.lower(): v for k, v in TAG_KV_RX.findall(tag_body)}


def _infer_subrole(role: str, role_label: str, prompt: str) -> str:
    combined = f"{role_label} {prompt[:600]}".lower()
    for sr in KNOWN_SUBROLES:
        if sr in combined:
            return sr
    return role


def _build_protocol_reminder(
    *,
    state: dict[str, Any],
    state_path: Path,
    script_path: Path | None,
    runtime: str,
) -> str:
    mode = str(state.get("mode") or "general")
    k = int(state.get("current_round") or 1)
    exp_n = int(state.get("experimenter_n") or 2)
    r = (state.get("rounds") or {}).get(str(k)) or {}
    cli = str(script_path) if script_path else "grill-panel.py"
    model_hint = 'Model: "inherit" (Neon — NEVER flash/flash_lite)' if runtime == "antigravity" else "model: opus/fable (Neon — NEVER haiku/sonnet)"

    lines: list[str] = []
    if mode == "microlab" and r.get("asked_user") and not r.get("revealed"):
        lines.extend(
            [
                f"[grill-panel] HIGH PRIORITY — ROUND {k} DOUBLE-BLIND REVEAL PENDING:",
                "Drake has been asked round questions while the blind panel ran in parallel.",
                "Before moving to the next deeper round:",
                f"1. Record Drake's answers & all blind panelist answers via `{cli} record-answer --state {state_path} --round {k} ...`",
                f"2. Run `{cli} reveal --state {state_path} --round {k}` and show Drake the side-by-side table (Drake vs Experimenter 1/2 vs Analyst 1/2)!",
                f"3. Advance with `{cli} next-round --state {state_path}` before generating deeper follow-up questions.",
                "",
            ]
        )

    lines.append(f"[grill-panel] Active mode=`{mode}` | round={k} | state=`{state_path}`")
    lines.append(f"- Neon requirement: ALL grill subagents must run on Neon ({model_hint}).")

    if mode == "general":
        lines.extend(
            [
                f"- Round {k} gate: dispatch >= 1 independent Neon questioner subagent tagged `[grill-questioner: round={k} role=analyst subrole=analyst-objective]` before asking Drake questions.",
                f"- Helper CLI: `{cli} init --state {state_path} --mode general` / `compile` / `next-round`.",
                "- Blind answering panel is NOT required in `general` mode.",
            ]
        )
    else:
        study = str(state.get("study_dir") or "").strip()
        if study:
            lines.append(f"- Study dir: `{study}`")
        lines.extend(
            [
                f"- Phase 1 (Question Queue): dispatch {exp_n} distinct Neon `experimenter-*` subrole questioners tagged `[grill-questioner: round={k} role=experimenter subrole=<subrole>]`, then compile with `{cli} compile --state {state_path} --round {k} --questions-json <file>`.",
                f"- Phase 2 (Double-Blind Panel): generate leak-free bare-stem briefs via `{cli} blind-packets --state {state_path} --round {k}` and dispatch all routed blind Neon seats ({exp_n} `experimenter-*` + 2 `analyst-*`) tagged `[grill-blind: round={k} role=<role> subrole=<subrole> qids=<Q1,...>]` BEFORE asking Drake.",
                "- Strict double-blind invariant: blind subagents receive ONLY bare question stems + material paths (ZERO options, ZERO `(Recommended)`, ZERO `➡️`, ZERO recommendations, ZERO Drake answers). Never leak blind panel answers into questions shown to Drake.",
                f"- Reveal AFTER Drake answers: record answers and run `{cli} reveal --state {state_path} --round {k}` before `{cli} next-round`.",
            ]
        )
    handoff_skill = find_grill_handoff_skill()
    if handoff_skill is not None:
        lines.append(
            f"- Handoff on settle: if grilling crossed >=1 compaction or heavy bloat before execution, read `{handoff_skill}`."
        )
    return "\n".join(lines)


def handle_prompt_submit(
    payload: dict[str, Any],
    runtime: str,
    gp: ModuleType,
    script_path: Path | None,
) -> dict[str, Any] | None:
    if is_subagent(payload, runtime):
        return _out_noop(runtime)

    prompt = extract_latest_user_prompt(payload, runtime)
    if not prompt.strip() or gp._is_non_user_wrapper(prompt):
        return _out_noop(runtime)

    state_path = resolve_state_path(payload, runtime)

    if OPT_OUT_RX.search(prompt):
        def _deactivate(st: dict[str, Any] | None) -> tuple[dict[str, Any] | None, None]:
            if st is None:
                return None, None
            st["active"] = False
            return st, None

        if state_path.is_file():
            gp.mutate_state(state_path, _deactivate)
        return _out_noop(runtime)

    cwd = str(payload.get("cwd") or "")
    wf = load_workflow_json(payload, runtime)
    p_hash = gp.prompt_hash(prompt)
    existing = gp.load_state(state_path)

    if existing and existing.get("active") and existing.get("last_prompt_hash") == p_hash:
        msg = _build_protocol_reminder(
            state=existing,
            state_path=state_path,
            script_path=script_path,
            runtime=runtime,
        )
        return _out_inject_prompt(runtime, msg)

    detected = gp.detect_grill_mode(prompt, cwd=cwd, workflow=wf)
    is_hard = any(
        str(r).startswith(("slash:", "xml:", "workflow:mode=grill"))
        for r in (detected.get("reasons") or [])
    )

    if not (existing and existing.get("active")) and not is_hard:
        intent_clean = gp._strip_non_intent_text(prompt)
        if not gp._is_negated_grill_request(intent_clean) and not gp._is_meta_grill_discussion(intent_clean):
            jev_res = gp.classify_grill_with_jev(prompt, cwd=cwd, workflow=wf, timeout_s=1.2)
            if jev_res.get("source") == "jev":
                detected = jev_res

    def _sync(st: dict[str, Any] | None) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
        changed = False
        if st is not None and st.get("active"):
            if st.get("last_prompt_hash") != p_hash:
                if gp.advance_round_if_answered(st):
                    changed = True
                st["last_prompt_hash"] = p_hash
                changed = True
            if detected.get("is_grill"):
                if st.get("mode") == "general" and detected["mode"] == "microlab":
                    st["mode"] = "microlab"
                    k = int(st.get("current_round") or 1)
                    r = gp.ensure_round(st, k)
                    r["questioner_seats_required"] = gp.select_questioner_subroles(
                        f"{prompt} {detected['study_dir']}",
                        experimenter_n=int(st.get("experimenter_n") or 2),
                    )
                    changed = True
                if detected["study_dir"] and not st.get("study_dir"):
                    st["study_dir"] = detected["study_dir"]
                    changed = True
        elif detected.get("is_grill"):
            st = gp.make_initial_state(
                mode=detected["mode"],
                topic=prompt[:400].strip(),
                materials=[detected["study_dir"]] if detected["study_dir"] else [],
                experimenter_n=2,
                study_dir=detected["study_dir"],
            )
            st["last_prompt_hash"] = p_hash
            changed = True
        return (st if changed else None), st

    state = gp.mutate_state(state_path, _sync)
    if not state or not state.get("active"):
        return _out_noop(runtime)

    msg = _build_protocol_reminder(
        state=state,
        state_path=state_path,
        script_path=script_path,
        runtime=runtime,
    )
    return _out_inject_prompt(runtime, msg)


def _find_dispatch_tag(prompt: str) -> tuple[str, dict[str, str]] | None:
    """Return `(kind, kv)` only for genuine structured dispatch tags, ignoring backticked/doc mentions."""
    valid_keys = {"round", "role", "subrole", "qids"}
    for kind, rx in (("blind", BLIND_TAG_RX), ("questioner", QUESTIONER_TAG_RX)):
        for m in rx.finditer(prompt):
            start = m.start()
            # Ignore inline-code mentions such as `[grill-blind: ...]`
            if start > 0 and prompt[start - 1] == "`":
                continue
            kv = _parse_tag_kv(m.group(1))
            concrete = {
                k: v
                for k, v in kv.items()
                if k in valid_keys and v and not v.startswith("<") and "..." not in v
            }
            if concrete:
                return kind, kv
    return None


def _extract_tool_args(payload: dict[str, Any], runtime: str) -> dict[str, Any]:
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


def handle_pre_subagent(
    payload: dict[str, Any],
    runtime: str,
    gp: ModuleType,
    script_path: Path | None,
) -> dict[str, Any] | None:
    args = _extract_tool_args(payload, runtime)
    if runtime == "antigravity":
        prompt = str(args.get("Prompt") or "")
        model = str(args.get("Model") or "").strip().lower()
        type_name = str(args.get("TypeName") or "").strip().lower()
        role_label = str(args.get("Role") or "")
        disallowed = DISALLOWED_MODELS_ANTIGRAVITY
    else:
        prompt = str(args.get("prompt") or "")
        model = str(args.get("model") or "").strip().lower()
        type_name = str(args.get("subagent_type") or "").strip().lower()
        role_label = str(args.get("description") or "")
        disallowed = DISALLOWED_MODELS_CLAUDE

    found = _find_dispatch_tag(prompt)
    if found is None:
        return _out_allow(runtime)

    kind, kv = found

    # 1. Neon model enforcement
    if model in disallowed:
        req_hint = 'Model: "inherit" (or omit / "pro")' if runtime == "antigravity" else 'model: "opus" or "fable" (or omit)'
        return _out_deny(
            runtime,
            f"[grill-panel] Non-Neon model `{model}` is forbidden for grill subagents. "
            f"All grill questioners and blind panelists MUST run on Neon ({req_hint}).",
        )

    state_path = resolve_state_path(payload, runtime)
    cli = str(script_path) if script_path else "grill-panel.py"

    # 2. Strict blindness leak check for [grill-blind: ...]
    if kind == "blind":
        leaks = gp.detect_blind_leak(prompt)
        if leaks:
            return _out_deny(
                runtime,
                f"[grill-panel] Double-blind leak detected in `[grill-blind: ...]` prompt: {', '.join(leaks)}. "
                f"Blind panelists must receive ONLY bare question stems + grounded material paths "
                f"(ZERO options, ZERO `(Recommended)`, ZERO `➡️`, ZERO recommendations, ZERO Drake answers). "
                f"Generate clean packets via `{cli} blind-packets --state {state_path}`.",
            )

    # 3. Record dispatch into grill_state.json
    def _record(st: dict[str, Any] | None) -> tuple[dict[str, Any], None]:
        role = (kv.get("role") or type_name or "analyst").strip().lower()
        subrole = (kv.get("subrole") or _infer_subrole(role, role_label, prompt)).strip().lower()
        seat = subrole or role
        qids = [q.strip() for q in kv.get("qids", "").split(",") if q.strip()]

        if st is None:
            inferred_mode = "microlab" if (kind == "blind" or seat.startswith("experimenter-")) else "general"
            st = gp.make_initial_state(mode=inferred_mode)

        try:
            rnum = int(kv["round"]) if "round" in kv else int(st.get("current_round") or 1)
        except ValueError:
            rnum = int(st.get("current_round") or 1)

        r = gp.ensure_round(st, rnum)
        bucket_key = "blind_dispatched" if kind == "blind" else "questioners_dispatched"
        bucket: list[dict[str, Any]] = list(r.get(bucket_key) or [])

        entry = {
            "seat": seat,
            "role": role,
            "subrole": subrole,
            "qids": qids,
            "model": model or ("inherit" if runtime == "antigravity" else "opus"),
            "ts": gp.utc_now_iso(),
        }
        updated = False
        for i, existing in enumerate(bucket):
            if isinstance(existing, dict) and existing.get("seat") == seat:
                merged_qids = sorted(set(existing.get("qids") or []) | set(qids))
                entry["qids"] = merged_qids
                bucket[i] = entry
                updated = True
                break
        if not updated:
            bucket.append(entry)
        r[bucket_key] = bucket
        return st, None

    gp.mutate_state(state_path, _record)
    return _out_allow(runtime)


def handle_pre_ask_user(
    payload: dict[str, Any],
    runtime: str,
    gp: ModuleType,
    script_path: Path | None,
) -> dict[str, Any] | None:
    if os.environ.get("GRILL_PANEL_BYPASS") == "1":
        return _out_allow(runtime)

    state_path = resolve_state_path(payload, runtime)
    state = gp.load_state(state_path)
    if not state or not state.get("active"):
        return _out_allow(runtime)

    tool_args = _extract_tool_args(payload, runtime)

    # 1. Double-blind user-side leak check
    user_leaks = gp.detect_panel_leak_to_user(tool_args)
    if user_leaks:
        return _out_deny(
            runtime,
            f"[grill-panel] Double-blind violation: do not reveal blind panel answers before Drake answers! "
            f"Detected leak pattern(s): {', '.join(user_leaks)}. "
            f"Remove all blind panelist answers from the questions sent to Drake; reveal side-by-side ONLY after Drake answers.",
        )

    k = int(state.get("current_round") or 1)
    mode = str(state.get("mode") or "general")
    exp_n = int(state.get("experimenter_n") or 2)
    r = gp.ensure_round(state, k)
    cli = str(script_path) if script_path else "grill-panel.py"

    q_seats = {
        str(d.get("seat") or d.get("subrole") or d.get("role") or "")
        for d in (r.get("questioners_dispatched") or [])
        if isinstance(d, dict)
    } - {""}
    b_seats = {
        str(d.get("seat") or d.get("subrole") or d.get("role") or "")
        for d in (r.get("blind_dispatched") or [])
        if isinstance(d, dict)
    } - {""}

    missing: list[str] = []

    if mode == "general":
        if len(q_seats) < 1:
            missing.append(
                f"Phase 1 questioner: need >= 1 Neon questioner dispatched for round {k} "
                f"(tag `[grill-questioner: round={k} role=analyst subrole=analyst-objective]`). "
                f"Run `{cli} init --state {state_path} --mode general`."
            )
    else:
        exp_q = sorted(s for s in q_seats if s.startswith("experimenter-"))
        if len(exp_q) < exp_n:
            need_more = exp_n - len(exp_q)
            missing.append(
                f"Phase 1 questioners: have {len(exp_q)}/{exp_n} distinct Neon `experimenter-*` questioners "
                f"for round {k} ({exp_q or 'none'}); dispatch {need_more} more tagged "
                f"`[grill-questioner: round={k} role=experimenter subrole=<experimenter-design|experimenter-instrument|experimenter-readout>]`. "
                f"Run `{cli} init --state {state_path} --mode microlab`."
            )

        exp_b = sorted(s for s in b_seats if s.startswith("experimenter-"))
        ana_b = sorted(s for s in b_seats if s.startswith("analyst-"))
        if len(exp_b) < exp_n:
            missing.append(
                f"Phase 2 blind experimenters: have {len(exp_b)}/{exp_n} distinct `experimenter-*` blind Neon seats "
                f"for round {k} ({exp_b or 'none'})."
            )
        if len(ana_b) < 2:
            missing.append(
                f"Phase 2 blind analysts: have {len(ana_b)}/2 distinct `analyst-*` blind Neon seats "
                f"for round {k} ({ana_b or 'none'})."
            )

        required_blind = list(r.get("blind_seats_required") or [])
        missing_routed = [s for s in required_blind if s not in b_seats]
        if missing_routed:
            missing.append(
                f"Compiled routed blind seats not yet dispatched for round {k}: {', '.join(missing_routed)}."
            )

        if any("Phase 2" in m or "Compiled routed" in m for m in missing):
            missing.append(
                f"Generate leak-free blind packets with `{cli} compile --state {state_path} --round {k} --questions-json <file>` "
                f"and `{cli} blind-packets --state {state_path} --round {k}`."
            )

    if missing:
        checklist = "\n".join(f"- {item}" for item in missing)
        return _out_deny(
            runtime,
            f"[grill-panel] Round {k} ({mode}) gate unmet before asking Drake:\n{checklist}",
        )

    def _mark_asked(st: dict[str, Any] | None) -> tuple[dict[str, Any] | None, None]:
        if st is None:
            return None, None
        gp.ensure_round(st, k)["asked_user"] = True
        return st, None

    gp.mutate_state(state_path, _mark_asked)
    return _out_allow(runtime)


def handle_post_ask_user(
    payload: dict[str, Any],
    runtime: str,
    gp: ModuleType,
    script_path: Path | None,
) -> dict[str, Any] | None:
    state_path = resolve_state_path(payload, runtime)
    state = gp.load_state(state_path)
    if not state or not state.get("active"):
        return _out_noop(runtime)

    k = int(state.get("current_round") or 1)

    def _mark_answered(st: dict[str, Any] | None) -> tuple[dict[str, Any] | None, None]:
        if st is None:
            return None, None
        gp.ensure_round(st, k)["drake_answered"] = True
        return st, None

    gp.mutate_state(state_path, _mark_answered)

    if state.get("mode") != "microlab":
        return _out_noop(runtime)

    cli = str(script_path) if script_path else "grill-panel.py"
    msg = (
        f"[grill-panel] Drake has answered round {k} (microlab double-blind mode).\n"
        f"Next steps BEFORE moving to round {k + 1}:\n"
        f"1. Collect the blind answers from the 2 experimenter + 2 analyst Neon panelists.\n"
        f"2. Record Drake's answers and all blind panelist answers via `{cli} record-answer --state {state_path} --round {k} ...`.\n"
        f"3. Run `{cli} reveal --state {state_path} --round {k}` and show Drake the side-by-side comparison table "
        f"(Drake vs Experimenter 1 vs Experimenter 2 vs Analyst 1 vs Analyst 2) before calling `{cli} next-round --state {state_path}`."
    )
    return _out_post_tool(runtime, msg)


def _extract_claude_assistant_text(row: dict[str, Any]) -> str:
    msg = row.get("message")
    if isinstance(msg, dict):
        content = msg.get("content")
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            parts: list[str] = []
            for block in content:
                if isinstance(block, dict) and block.get("type") == "text" and isinstance(block.get("text"), str):
                    parts.append(block["text"])
            if parts:
                return "\n".join(parts)
    return _extract_row_text(row)


def _extract_last_assistant_message(payload: dict[str, Any], runtime: str) -> str:
    for key in ("last_assistant_message", "lastAssistantMessage", "assistantMessage", "response"):
        val = payload.get(key)
        if isinstance(val, str) and val.strip():
            return val

    tp = str((payload.get("transcriptPath") if runtime == "antigravity" else payload.get("transcript_path")) or "")
    if not tp:
        return ""
    p = Path(tp)
    if runtime == "antigravity" and p.name == "transcript.jsonl":
        full = p.with_name("transcript_full.jsonl")
        if full.is_file():
            p = full
    if not p.is_file():
        return ""
    try:
        size = p.stat().st_size
        max_bytes = 512 * 1024
        with open(p, "rb") as f:
            if size > max_bytes:
                f.seek(size - max_bytes)
                f.readline()
            raw_lines = f.read().decode("utf-8", errors="replace").splitlines()
        for line in reversed(raw_lines):
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except Exception:
                continue
            if not isinstance(row, dict):
                continue
            typ = str(row.get("type") or "").upper()
            src = str(row.get("source") or "").upper()
            role = str(row.get("role") or (row.get("message") or {}).get("role") or "").lower()
            if runtime == "claude_code":
                if row.get("type") == "assistant" or role == "assistant":
                    txt = _extract_claude_assistant_text(row)
                    if txt.strip():
                        return txt
            else:
                if role == "assistant" or src == "MODEL" or typ in ("MODEL_RESPONSE", "ASSISTANT_MESSAGE", "RESPONSE", "TEXT"):
                    txt = _extract_row_text(row)
                    if txt.strip():
                        return txt
    except Exception:
        return ""
    return ""


def _looks_like_plain_text_grill(text: str) -> bool:
    if not text or not text.strip():
        return False
    if "❓" in text:
        return True
    if re.search(r"(?m)^\s*(?:\*\*)?Q\d+(?:\*\*)?\s*[-:]", text):
        return True
    if "➡️" in text and "?" in text:
        return True
    list_qs = re.findall(r"(?m)^\s*(?:[-*•]|\d+[.)]|Q\d+[:.\s-])[^\n]{5,}\?\s*$", text)
    if list_qs:
        return True
    q_lines = re.findall(r"(?m)^[^\n]{8,}\?\s*$", text)
    return len(q_lines) >= 2


def handle_stop(
    payload: dict[str, Any],
    runtime: str,
    gp: ModuleType,
    script_path: Path | None,
) -> dict[str, Any] | None:
    if is_subagent(payload, runtime):
        return _out_noop(runtime)
    if runtime == "antigravity":
        term = str(payload.get("terminationReason") or "").strip().upper()
        if term and term != "NO_TOOL_CALL":
            return _out_noop(runtime)
        if payload.get("continuationActive"):
            return _out_noop(runtime)
    else:
        if payload.get("stop_hook_active"):
            return _out_noop(runtime)

    state_path = resolve_state_path(payload, runtime)
    state = gp.load_state(state_path)
    if not state or not state.get("active"):
        return _out_noop(runtime)

    k = int(state.get("current_round") or 1)
    r = gp.ensure_round(state, k)
    if int(r.get("stop_block_count") or 0) >= 1 or r.get("asked_user"):
        return _out_noop(runtime)

    last_msg = _extract_last_assistant_message(payload, runtime)
    if not _looks_like_plain_text_grill(last_msg):
        return _out_noop(runtime)

    def _inc_stop(st: dict[str, Any] | None) -> tuple[dict[str, Any] | None, None]:
        if st is None:
            return None, None
        rnd = gp.ensure_round(st, k)
        rnd["stop_block_count"] = int(rnd.get("stop_block_count") or 0) + 1
        return st, None

    gp.mutate_state(state_path, _inc_stop)

    ask_tool = "ask_question" if runtime == "antigravity" else "AskUserQuestion"
    cli = str(script_path) if script_path else "grill-panel.py"
    mode = str(state.get("mode") or "general")
    q_seats = {
        str(d.get("seat") or d.get("subrole") or d.get("role") or "")
        for d in (r.get("questioners_dispatched") or [])
        if isinstance(d, dict)
    } - {""}
    seat_hint = ""
    if not q_seats:
        seat_hint = (
            f" First dispatch the required Round {k} Neon `[grill-questioner: round={k} ...]` "
            f"subagent(s) (see `{cli} status --state {state_path}`)."
        )
    reason = (
        f"[grill-panel] Plain-text grill questions detected on Stop during active Round {k} ({mode})."
        f"{seat_hint} Deliver all grill questions via `{ask_tool}` instead of ending the turn in plain text."
    )
    return _out_stop_block(runtime, reason)


def handle(payload: dict[str, Any]) -> tuple[str, dict[str, Any] | None]:
    runtime = detect_runtime(payload)
    event = str(
        (payload.get("hookEventName") if runtime == "antigravity" else payload.get("hook_event_name")) or ""
    )
    gp, script_path = load_grill_panel_module()
    if gp is None:
        if runtime == "antigravity" and event == "PreToolUse":
            return runtime, _out_allow(runtime)
        return runtime, _out_noop(runtime)

    if event in ("PreInvocation", "UserPromptSubmit"):
        return runtime, handle_prompt_submit(payload, runtime, gp, script_path)

    if event == "PreToolUse":
        tool_name = str(
            (((payload.get("toolCall") or {}).get("name")) or payload.get("toolName") or "")
            if runtime == "antigravity"
            else (payload.get("tool_name") or "")
        )
        if tool_name in ("invoke_subagent", "Agent", "Task"):
            return runtime, handle_pre_subagent(payload, runtime, gp, script_path)
        if tool_name in ("ask_question", "AskUserQuestion"):
            return runtime, handle_pre_ask_user(payload, runtime, gp, script_path)
        return runtime, _out_allow(runtime)

    if event == "PostToolUse":
        tool_name = str(
            (((payload.get("toolCall") or {}).get("name")) or payload.get("toolName") or "")
            if runtime == "antigravity"
            else (payload.get("tool_name") or "")
        )
        if tool_name in ("ask_question", "AskUserQuestion"):
            return runtime, handle_post_ask_user(payload, runtime, gp, script_path)
        return runtime, _out_noop(runtime)

    if event == "Stop":
        return runtime, handle_stop(payload, runtime, gp, script_path)

    return runtime, _out_noop(runtime)


def main() -> int:
    runtime = "claude_code"
    event = ""
    try:
        raw = sys.stdin.read()
        if not raw.strip():
            return 0
        payload = json.loads(raw)
        if not isinstance(payload, dict):
            return 0
        runtime = detect_runtime(payload)
        event = str(
            (payload.get("hookEventName") if runtime == "antigravity" else payload.get("hook_event_name")) or ""
        )
        runtime, out = handle(payload)
        if out is not None:
            sys.stdout.write(json.dumps(out))
        return 0
    except Exception:
        if runtime == "antigravity":
            out = _out_allow(runtime) if event == "PreToolUse" else _out_noop(runtime)
            sys.stdout.write(json.dumps(out))
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
