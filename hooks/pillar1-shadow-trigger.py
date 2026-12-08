#!/usr/bin/env python3
"""Dual-runtime (Antigravity PreInvocation + Claude Code UserPromptSubmit) 100-prompt reminder hook.

Monitors the Pillar 1 (Jev 5Q) shadow log (`jev5q_shadow.jsonl`). Once 100 eligible
real-user prompts (`caller != "subagent_hook"` and valid `session_phase`) accumulate:
  1. Generates a high-contrast bare bold HTML reminder page (`reminder_100.html`).
  2. Opens Google Chrome ONCE via `open -a "Google Chrome" <file-uri>` (macOS).
  3. Injects an unambiguous bold reminder into the active agent runtime.

Stdlib-only; fails open safely outputting `{}` on unexpected errors.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import html
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Any

DEFAULT_SHADOW_LOG = (
    "~/Desktop/experiments/"
    "2026-12-07-comms-plan-grill-routing/shadow_log/jev5q_shadow.jsonl"
)
DEFAULT_SHADOW_STATE = (
    "~/Desktop/experiments/"
    "2026-12-07-comms-plan-grill-routing/shadow_log/trigger_state.json"
)
DEFAULT_SHADOW_HTML = (
    "~/Desktop/experiments/"
    "2026-12-07-comms-plan-grill-routing/shadow_log/reminder_100.html"
)
SUMMARY_PATH = "~/Desktop/Microlab/2026-12-07-comms-plan-grill-routing/SUMMARY.md"
SPEC_PATH = "~/Desktop/experiments/2026-12-07-comms-plan-grill-routing/SPEC.md"
VALID_PHASES = frozenset({"grill", "execute", "direct_qa"})


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _resolve_config() -> tuple[Path, Path, Path, int, bool]:
    log_path = Path(os.environ.get("PILLAR1_SHADOW_LOG") or DEFAULT_SHADOW_LOG).expanduser()
    state_path = Path(os.environ.get("PILLAR1_SHADOW_STATE") or DEFAULT_SHADOW_STATE).expanduser()
    html_path = Path(os.environ.get("PILLAR1_SHADOW_HTML") or DEFAULT_SHADOW_HTML).expanduser()
    raw_thresh = os.environ.get("PILLAR1_SHADOW_THRESHOLD", "100").strip()
    try:
        threshold = max(1, int(raw_thresh))
    except ValueError:
        threshold = 100
    no_browser = os.environ.get("PILLAR1_NO_BROWSER", "0").strip().lower() in {"1", "true", "yes"}
    return log_path, state_path, html_path, threshold, no_browser


def count_shadow_log(log_path: Path) -> tuple[int, int, dict[str, int]]:
    """Return (eligible_count, total_lines, phase_counts) from a JSONL shadow log."""
    phase_counts = {"grill": 0, "execute": 0, "direct_qa": 0}
    if not log_path.is_file():
        return 0, 0, phase_counts

    eligible_count = 0
    total_lines = 0
    try:
        with open(log_path, "r", encoding="utf-8", errors="replace") as fh:
            for raw_line in fh:
                line = raw_line.strip()
                if not line:
                    continue
                try:
                    row = json.loads(line)
                except Exception:
                    continue
                if not isinstance(row, dict):
                    continue
                total_lines += 1
                if row.get("caller") == "subagent_hook":
                    continue
                phase = row.get("session_phase")
                if phase in VALID_PHASES:
                    eligible_count += 1
                    phase_counts[phase] += 1
    except OSError:
        return 0, 0, {"grill": 0, "execute": 0, "direct_qa": 0}
    return eligible_count, total_lines, phase_counts


def load_state(state_path: Path) -> dict[str, Any]:
    if not state_path.is_file():
        return {}
    try:
        data = json.loads(state_path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def atomic_write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    tmp.write_text(content, encoding="utf-8")
    os.replace(tmp, path)


def save_state(state_path: Path, state: dict[str, Any]) -> None:
    atomic_write_text(state_path, json.dumps(state, indent=2, sort_keys=True) + "\n")


def detect_runtime(payload: dict[str, Any], override: str | None = None) -> str:
    if override in {"antigravity", "claude_code"}:
        return override
    if any(
        k in payload
        for k in ("hookEventName", "conversationId", "toolCall", "artifactDirectoryPath", "lastUserInput")
    ):
        return "antigravity"
    if any(k in payload for k in ("hook_event_name", "session_id", "tool_name", "tool_input", "prompt")):
        return "claude_code"
    return "claude_code"


def read_stdin_payload() -> dict[str, Any]:
    if sys.stdin is None or sys.stdin.isatty():
        return {}
    try:
        raw = sys.stdin.read()
    except Exception:
        return {}
    if not raw or not raw.strip():
        return {}
    try:
        obj = json.loads(raw)
        return obj if isinstance(obj, dict) else {}
    except Exception:
        return {}


def render_reminder_html(
    *,
    eligible_count: int,
    total_lines: int,
    phase_counts: dict[str, int],
    log_path: Path,
) -> str:
    e_count = html.escape(str(eligible_count))
    e_total = html.escape(str(total_lines))
    e_grill = html.escape(str(phase_counts["grill"]))
    e_exec = html.escape(str(phase_counts["execute"]))
    e_qa = html.escape(str(phase_counts["direct_qa"]))
    e_log = html.escape(str(log_path))
    e_summary = html.escape(SUMMARY_PATH)
    e_spec = html.escape(SPEC_PATH)
    return (
        "<!DOCTYPE html>\n"
        "<html lang=\"en\">\n"
        "<head>\n"
        "<meta charset=\"utf-8\">\n"
        f"<title>PILLAR 1 (JEV 5Q) SHADOW LOG HIT {e_count} PROMPTS</title>\n"
        "<style>\n"
        "body { background: #ffffff; color: #000000; font-family: -apple-system, BlinkMacSystemFont, Helvetica, Arial, sans-serif; margin: 48px; line-height: 1.4; }\n"
        "h1 { font-size: 36px; font-weight: 900; margin-bottom: 24px; }\n"
        "p, li, pre { font-size: 20px; font-weight: 700; }\n"
        "code, pre { background: #f2f2f2; padding: 6px 10px; border: 2px solid #000000; }\n"
        "</style>\n"
        "</head>\n"
        "<body>\n"
        f"<h1><strong>PILLAR 1 (JEV 5Q) SHADOW LOG HIT {e_count} PROMPTS — TIME TO START REVIEW &amp; PROMOTION</strong></h1>\n"
        f"<p><strong>Phase Breakdown (Eligible={e_count}, Total Logged Lines={e_total}): "
        f"grill={e_grill} | execute={e_exec} | direct_qa={e_qa}</strong></p>\n"
        "<p><strong>What This Is:</strong> Comms Plan-to-Grill Pillar 1 "
        "(<code>2026-12-07-comms-plan-grill-routing</code> / <code>comms#5</code>), moving Jev 5Q from "
        "shadow-log to production after blind labeling of 100 real prompts.</p>\n"
        "<p><strong>Files to Read &amp; Label:</strong></p>\n"
        "<ul>\n"
        f"<li><strong>Shadow Log:</strong> <code>{e_log}</code></li>\n"
        f"<li><strong>Microlab Summary:</strong> <code>{e_summary}</code></li>\n"
        f"<li><strong>Spec:</strong> <code>{e_spec}</code></li>\n"
        "</ul>\n"
        "<p><strong>Acknowledge or Snooze Once Started:</strong></p>\n"
        "<pre><strong>python3 ~/code/roles-core/hooks/pillar1-shadow-trigger.py --ack\n"
        "python3 ~/code/roles-core/hooks/pillar1-shadow-trigger.py --snooze 25</strong></pre>\n"
        "</body>\n"
        "</html>\n"
    )


def build_agent_message(
    *,
    eligible_count: int,
    threshold: int,
    phase_counts: dict[str, int],
    log_path: Path,
) -> str:
    g = phase_counts["grill"]
    e = phase_counts["execute"]
    d = phase_counts["direct_qa"]
    return (
        f"**[PILLAR 1 — JEV 5Q SHADOW LOG HIT {eligible_count}/{threshold} PROMPTS — ACTION REQUIRED]**\n"
        f"**TELL DRAKE IN BOLD AT THE TOP OF YOUR RESPONSE AND OFFER TO BEGIN RIGHT NOW: "
        f"The Pillar 1 (Jev 5Q) shadow log for 2026-12-07-comms-plan-grill-routing "
        f"(Comms Plan-to-Grill, comms#5) has reached {eligible_count} logged real prompts "
        f"(grill={g}, execute={e}, direct_qa={d}). Next step: blind-label the 100 real prompts in "
        f"{log_path} to verify real-world accuracy before enabling hard auto-convergence in "
        f"~/code/roles-core/bin/jev-route.py. Read {SUMMARY_PATH} and {SPEC_PATH}. "
        f"Once Drake starts or dismisses this, run: "
        f"python3 ~/code/roles-core/hooks/pillar1-shadow-trigger.py --ack (or --snooze 25).**"
    )


def format_hook_output(runtime: str, message: str) -> dict[str, Any]:
    if runtime == "antigravity":
        return {"injectSteps": [{"systemMessage": {"systemMessage": message}}]}
    return {
        "hookSpecificOutput": {
            "hookEventName": "UserPromptSubmit",
            "additionalContext": message,
        }
    }


def open_chrome_once(html_path: Path) -> bool:
    try:
        subprocess.Popen(
            ["open", "-a", "Google Chrome", html_path.resolve().as_uri()],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        return True
    except Exception:
        return False


def _status_payload(
    *,
    eligible_count: int,
    total_lines: int,
    threshold: int,
    phase_counts: dict[str, int],
    state: dict[str, Any],
    log_path: Path,
) -> dict[str, Any]:
    return {
        "eligible_count": eligible_count,
        "total_lines": total_lines,
        "threshold": threshold,
        "remaining": max(0, threshold - eligible_count),
        "phase_counts": phase_counts,
        "status": state.get("status") or "armed",
        "snoozed_until": state.get("snoozed_until"),
        "chrome_opened_at": state.get("chrome_opened_at"),
        "log_path": str(log_path),
    }


def run_hook(runtime_override: str | None = None) -> dict[str, Any]:
    log_path, state_path, html_path, threshold, no_browser = _resolve_config()
    eligible_count, total_lines, phase_counts = count_shadow_log(log_path)
    if eligible_count < threshold:
        return {}

    state = load_state(state_path)
    if state.get("status") == "done":
        return {}
    snoozed_until = state.get("snoozed_until")
    if isinstance(snoozed_until, int) and snoozed_until > eligible_count:
        return {}

    html_content = render_reminder_html(
        eligible_count=eligible_count,
        total_lines=total_lines,
        phase_counts=phase_counts,
        log_path=log_path,
    )
    try:
        atomic_write_text(html_path, html_content)
    except Exception:
        pass

    state_dirty = False
    if state.get("status") != "triggered" or state.get("snoozed_until") is not None:
        state["status"] = "triggered"
        state["triggered_at_count"] = eligible_count
        state.pop("snoozed_until", None)
        state_dirty = True

    if not state.get("chrome_opened_at") and not no_browser and sys.platform == "darwin":
        if open_chrome_once(html_path):
            state["chrome_opened_at"] = _utc_now()
            state["status"] = "triggered"
            state["triggered_at_count"] = eligible_count
            state_dirty = True

    if state_dirty:
        try:
            save_state(state_path, state)
        except Exception:
            pass

    payload = read_stdin_payload()
    runtime = detect_runtime(payload, override=runtime_override)
    msg = build_agent_message(
        eligible_count=eligible_count,
        threshold=threshold,
        phase_counts=phase_counts,
        log_path=log_path,
    )
    return format_hook_output(runtime, msg)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Pillar 1 (Jev 5Q) 100-prompt shadow-log reminder hook."
    )
    parser.add_argument("--status", action="store_true", help="Print current shadow log counts and trigger state.")
    parser.add_argument("--ack", action="store_true", help="Mark reminder as done so it stops firing.")
    parser.add_argument("--snooze", type=int, default=None, metavar="N", help="Snooze for N additional eligible prompts.")
    parser.add_argument("--reset", action="store_true", help="Clear trigger_state.json.")
    parser.add_argument(
        "--runtime",
        choices=["antigravity", "claude_code"],
        default=None,
        help="Explicitly select runtime output schema.",
    )
    args = parser.parse_args(argv)

    log_path, state_path, _html_path, threshold, _no_browser = _resolve_config()

    if args.status:
        eligible_count, total_lines, phase_counts = count_shadow_log(log_path)
        state = load_state(state_path)
        print(
            json.dumps(
                _status_payload(
                    eligible_count=eligible_count,
                    total_lines=total_lines,
                    threshold=threshold,
                    phase_counts=phase_counts,
                    state=state,
                    log_path=log_path,
                ),
                indent=2,
            )
        )
        return 0

    if args.ack:
        eligible_count, _total_lines, _phase_counts = count_shadow_log(log_path)
        state = load_state(state_path)
        state["status"] = "done"
        state["acked_at"] = _utc_now()
        state["acked_at_count"] = eligible_count
        save_state(state_path, state)
        print(json.dumps({"ok": True, "status": "done", "eligible_count": eligible_count}))
        return 0

    if args.snooze is not None:
        n = max(1, args.snooze)
        eligible_count, _total_lines, _phase_counts = count_shadow_log(log_path)
        state = load_state(state_path)
        state["status"] = "snoozed"
        state["snoozed_until"] = eligible_count + n
        state["snoozed_at"] = _utc_now()
        state.pop("chrome_opened_at", None)
        save_state(state_path, state)
        print(
            json.dumps(
                {
                    "ok": True,
                    "status": "snoozed",
                    "eligible_count": eligible_count,
                    "snoozed_until": state["snoozed_until"],
                }
            )
        )
        return 0

    if args.reset:
        if state_path.exists():
            state_path.unlink()
        print(json.dumps({"ok": True, "status": "armed"}))
        return 0

    try:
        out = run_hook(runtime_override=args.runtime)
    except Exception:
        out = {}
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
