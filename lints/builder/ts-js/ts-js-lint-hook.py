#!/usr/bin/env python3
"""PostToolUse(Edit|Write|MultiEdit) hook (Tier 0): after a builder edits a .ts, .tsx, .js,
.jsx, .mjs or .cjs file, run ESLint on that file with the rule list beside this file and hand
the findings back.

Who is checked: a subagent whose agent_type is "builder" or starts with "builder-". Every other
caller passes. Exit 0 means clean or not checked; exit 2 puts the findings on stderr, which Claude
Code shows to the agent. An error in the hook lets the call through.

The repo's own config and inline comments cannot loosen the list: ESLint runs with
--no-config-lookup (ignore every eslint.config.* in the repo), -c eslint.config.mjs (the file
beside this one) and --no-inline-config (so "eslint-disable" comments do nothing; Option 1 universal
zero suppressions). The repo's tsconfig.json, if one covers the file, only supplies types to the
typed rules (typescript-eslint refuses a default project for a file a repo tsconfig covers, so the
hook retries once without the default project); it selects no rule.

How the hook finds the linter: nothing is installed globally. It uses the folder named by the env
var TSJS_LINT_HOME, else ~/.cache/ts-js-lint. That folder needs node_modules/.bin/eslint and the
packages the config loads. One-time setup, pinned to the versions the config was tested with:
  npm install --prefix "$TSJS_LINT_HOME" eslint@10.16.0 typescript-eslint@8.74.0 \
      eslint-plugin-functional@10.0.1 typescript@6.0.3
If eslint is missing there, the hook says so on stderr and lets the call through. `node` must be on PATH.
"""
import json, os, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXTENSIONS = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs")
MAX_LINES = 60


def checked(event):
    kind = event.get("agent_type") or ""
    return kind == "builder" or kind.startswith("builder-")


def lint_home():
    return Path(os.environ.get("TSJS_LINT_HOME") or Path.home() / ".cache" / "ts-js-lint")


def run_eslint(eslint, home, target, default_project):
    run = subprocess.run(
        [str(eslint), "--no-config-lookup", "--no-inline-config", "-c", str(HERE / "eslint.config.mjs"),
         "--format", "json", target.name],
        capture_output=True, text=True, timeout=90, cwd=target.parent,
        env={**os.environ, "TSJS_LINT_HOME": str(home), "TSJS_DEFAULT_PROJECT": "1" if default_project else "0"})
    if run.returncode not in (0, 1):
        raise RuntimeError(f"eslint exit {run.returncode}: {(run.stderr or run.stdout).strip()[:500]}")
    return json.loads(run.stdout)


def main():
    event = json.load(sys.stdin)
    path = (event.get("tool_input") or {}).get("file_path") or ""
    if not (checked(event) and path.endswith(EXTENSIONS) and Path(path).is_file()):
        return 0
    home = lint_home()
    eslint = home / "node_modules" / ".bin" / "eslint"
    if not eslint.is_file():
        raise RuntimeError(f"no eslint at {eslint}; set TSJS_LINT_HOME or run the npm install in the hook docstring")
    target = Path(path).resolve()
    results = run_eslint(eslint, home, target, default_project=True)
    if any("found in the project service" in m["message"] for r in results for m in r["messages"]):
        results = run_eslint(eslint, home, target, default_project=False)  # a repo tsconfig covers the file
    lines = []
    for result in results:
        for m in result["messages"]:
            if m.get("ruleId") is None and not m.get("fatal"):
                continue  # "file ignored" notices
            text = (m["message"] or "").splitlines()[0]
            lines.append(f"{path}:{m['line']}:{m['column']}: {m.get('ruleId') or 'parse-error'} {text}")
    if not lines:
        return 0
    shown = lines[:MAX_LINES]
    more = len(lines) - len(shown)
    sys.stderr.write("TS/JS lint findings; fix the code, the lint list is not yours to change:\n"
                     + "\n".join(shown) + (f"\n({more} more lines)" if more > 0 else "") + "\n")
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as err:  # a broken hook must not block the builder
        sys.stderr.write(f"ts-js-lint-hook error, call let through: {err}\n")
        sys.exit(0)
