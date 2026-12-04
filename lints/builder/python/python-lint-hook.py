#!/usr/bin/env python3
"""PostToolUse(Edit|Write|MultiEdit) hook (Tier 0): after a builder edits a .py file,
run ruff on that file with the rule list beside this file, add three small ast checks, and hand the
findings back.

Who is checked: a subagent whose agent_type is "builder" or starts with "builder-". Every other
caller passes. Exit 0 means clean or not checked; exit 2 puts the findings on stderr, which Claude
Code shows to the agent. ruff.toml and lints.txt sit beside this file, outside the repo, and ruff
runs with --config (an explicit config stops discovery of repo configs; ruff refuses --config
together with --isolated) and --ignore-noqa, so neither a repo config nor a `# noqa` can loosen the
list (Option 1 universal zero suppressions).
An error in the hook lets the call through. PY_LINT_HOOK_ALL=1 checks every caller (for tests).
"""
import ast, json, os, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAX_LINES = 60
MUTATORS = {"append", "extend", "insert", "remove", "pop", "clear", "sort", "reverse",
            "update", "add", "discard", "setdefault", "popitem"}


def is_dataclass_call(dec):
    """-> (is a dataclass decorator, has frozen=True)."""
    call = dec if isinstance(dec, ast.Call) else None
    name = ast.unparse(call.func if call else dec)
    if name.split(".")[-1] != "dataclass":
        return False, False
    frozen = call is not None and any(
        k.arg == "frozen" and isinstance(k.value, ast.Constant) and k.value.value is True
        for k in call.keywords)
    return True, frozen


def param_mutations(fn):
    """Lines in fn that mutate one of its own parameters (never rebound in fn)."""
    args = fn.args
    names = {a.arg for a in args.posonlyargs + args.args + args.kwonlyargs} - {"self", "cls"}
    nodes = [n for stmt in fn.body for n in ast.walk(stmt)]
    names -= {n.id for n in nodes if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
    for n in nodes:
        if (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                and n.func.attr in MUTATORS and isinstance(n.func.value, ast.Name)
                and n.func.value.id in names):
            yield n.lineno, f"{n.func.value.id}.{n.func.attr}() mutates an argument"
        targets = (n.targets if isinstance(n, ast.Assign) else
                   [n.target] if isinstance(n, (ast.AugAssign, ast.AnnAssign)) else [])
        for t in targets:
            if (isinstance(t, (ast.Subscript, ast.Attribute)) and isinstance(t.value, ast.Name)
                    and t.value.id in names):
                yield n.lineno, f"assignment into argument {t.value.id} mutates it"


def custom_findings(path, source):
    """ast checks ruff has no rule for: unfrozen dataclass, hasattr/getattr probing, argument mutation."""
    out = []
    for n in ast.walk(ast.parse(source)):
        if isinstance(n, ast.ClassDef):
            for dec in n.decorator_list:
                is_dc, frozen = is_dataclass_call(dec)
                if is_dc and not frozen:
                    out.append((dec.lineno, "CUSTOM-FROZEN @dataclass without frozen=True"))
        elif (isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
              and (n.func.id == "hasattr" or (n.func.id == "getattr" and len(n.args) == 3))):
            out.append((n.lineno, f"CUSTOM-PROBE {n.func.id}() probing; use the type or an explicit check"))
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            out += [(ln, f"CUSTOM-MUTARG {msg}; return a new value") for ln, msg in param_mutations(n)]
    return [f"{path}:{ln}: {msg}" for ln, msg in sorted(set(out))]


def checked(event):
    kind = event.get("agent_type") or ""
    return os.environ.get("PY_LINT_HOOK_ALL") == "1" or kind == "builder" or kind.startswith("builder-")


def main():
    event = json.load(sys.stdin)
    path = (event.get("tool_input") or {}).get("file_path") or ""
    if not (checked(event) and path.endswith(".py") and Path(path).is_file()):
        return 0
    ruff = os.environ.get("RUFF") or "/opt/homebrew/bin/ruff"
    run = subprocess.run(
        [ruff, "check", "--config", str(HERE / "ruff.toml"), "--ignore-noqa",
         "--no-cache", "--output-format=concise", "--quiet", path],
        capture_output=True, text=True, timeout=60)
    if run.returncode not in (0, 1):
        raise RuntimeError(f"ruff exit {run.returncode}: {run.stderr.strip()}")
    lines = [l for l in run.stdout.splitlines() if l.strip()]
    lines += custom_findings(path, Path(path).read_text())
    if not lines:
        return 0
    shown = lines[:MAX_LINES]
    more = len(lines) - len(shown)
    sys.stderr.write("Python lint findings; fix the code, the lint list is not yours to change:\n"
                     + "\n".join(shown) + (f"\n({more} more lines)" if more > 0 else "") + "\n")
    return 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as err:  # a broken hook must not block the builder
        sys.stderr.write(f"python-lint-hook error, call let through: {err}\n")
        sys.exit(0)
