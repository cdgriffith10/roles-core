#!/usr/bin/env python3
"""PostToolUse(Edit|Write|MultiEdit) hook (Tier 0): after a builder edits a .rs file,
enforce Option 1 zero suppressions (#[allow]/#[expect] scan) and run clippy on its crate with the
lint list beside this file, handing all findings back.

Who is checked: a subagent whose agent_type is "builder" or starts with "builder-". Every other
caller passes. Exit 0 means clean or not checked; exit 2 puts the findings on stderr, which Claude
Code shows to the agent. The list lives in lints.txt and clippy.toml beside this file, outside the
repo, so the builder cannot loosen it from the worktree. An error in the hook lets the call through.
RUST_LINT_HOOK_ALL=1 checks every caller (for tests).
"""
import json, os, re, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAX_LINES = 60
SUPPRESSION_RX = re.compile(r"#!?\[\s*(?:allow|expect)\s*\(")


def lint_flags(text):
    """lints.txt text -> clippy flags; a line is 'LEVEL NAME  # note'."""
    flag = {"deny": "-D", "forbid": "-F"}
    rows = (line.split("#")[0].split() for line in text.splitlines())
    return [part for row in rows if len(row) == 2 and row[0] in flag for part in (flag[row[0]], row[1])]


def suppression_findings(path):
    """Option 1: scan the edited .rs file for #[allow(...)] / #[expect(...)] / #![...] attributes."""
    target = Path(path)
    if not target.is_file():
        return []
    hits = []
    for lineno, line in enumerate(target.read_text().splitlines(), 1):
        code_part = line.split("//", 1)[0]
        match = SUPPRESSION_RX.search(code_part)
        if match:
            hits.append(
                f"{path}:{lineno}: Option 1 zero-suppression violation ({match.group(0)}...): "
                "no #[allow] or #[expect] suppressions are permitted; rewrite the code or stop and "
                "report the conflict in your hand-back."
            )
    return hits


def crate_root(path):
    """Nearest folder at or above path that holds Cargo.toml, else None."""
    return next((d for d in Path(path).resolve().parents if (d / "Cargo.toml").is_file()), None)


def checked(event):
    kind = event.get("agent_type") or ""
    return os.environ.get("RUST_LINT_HOOK_ALL") == "1" or kind == "builder" or kind.startswith("builder-")


def main():
    event = json.load(sys.stdin)
    path = (event.get("tool_input") or {}).get("file_path") or ""
    if not (checked(event) and path.endswith(".rs")):
        return 0
    lines = suppression_findings(path)
    root = crate_root(path)
    if root is not None:
        cargo = os.environ.get("CARGO") or str(Path.home() / ".cargo/bin/cargo")
        run = subprocess.run(
            [cargo, "clippy", "--quiet", "--all-targets", "--message-format=short", "--"]
            + lint_flags((HERE / "lints.txt").read_text()),
            cwd=root, capture_output=True, text=True, timeout=240,
            env={**os.environ, "CLIPPY_CONF_DIR": str(HERE)},
        )
        if run.returncode != 0:
            lines += [l for l in run.stderr.splitlines() if l.strip()]
    if not lines:
        return 0
    shown = lines[:MAX_LINES]
    more = len(lines) - len(shown)
    sys.stderr.write("Rust lint findings; fix the code, the lint list is not yours to change:\n"
                     + "\n".join(shown) + (f"\n({more} more lines)" if more > 0 else "") + "\n")
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as err:  # a broken hook must not block the builder
        sys.stderr.write(f"rust-lint-hook error, call let through: {err}\n")
        sys.exit(0)
