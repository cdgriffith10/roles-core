#!/usr/bin/env python3
"""Receipts for check_scorer.py: the ledger, the guard a scorer runs on import, and the amend line.
Standard library only.

A ledger is <dir>/scorer_ledger.jsonl. Every line holds "prev", the sha256 of the line before it.
A receipt is the sha256 of one passing "check" line.

In a scorer, and in every local module it imports, before any def:
    import os, sys; sys.path.insert(0, os.path.expanduser("~/.claude/roles/experimenter/skills/scorer-build")); import receipt; receipt.require(__file__)

In a runner:
    score = receipt.load("scorer_ledger.jsonl", "<receipt sha256 from plan.md>")

Before an edit to the scorer, a mutant, the labeled set or bars.json:
    python3 receipt.py amend amendment.txt [--ledger <dir>/scorer_ledger.jsonl]

Before the scorer version that a holdout will judge first reaches the ledger:
    python3 receipt.py seal --holdout holdout.jsonl [--ledger <dir>/scorer_ledger.jsonl]

Before the first check that reads panel labels:
    python3 receipt.py panel panel.json [--ledger <dir>/scorer_ledger.jsonl]
"""
import argparse
import datetime
import hashlib
import importlib.util
import json
import os
import pathlib
import sys

LEDGER_NAME = "scorer_ledger.jsonl"
# The checker's child carries "<nonce file>:<secret>" here. The file holds the parent's pid and the
# secret's sha256, so a stale or copied value fails once the checker exits or another process reads it.
TOKEN_ENV = "SCORER_CHECK_TOKEN"
SCORED = (0, 1)  # exit codes of a check that ran the scorer; exit 2 never reached it


class ReceiptError(RuntimeError):
    pass


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_of(path):
    try:
        return sha256_bytes(pathlib.Path(path).read_bytes())
    except OSError:
        return None


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def rel(path, ledger):
    """Ledger key for a file: relative to the ledger's folder when inside it, else absolute."""
    p = pathlib.Path(path).resolve()
    try:
        return p.relative_to(pathlib.Path(ledger).resolve().parent).as_posix()
    except ValueError:
        return str(p)


def absolute(key, ledger):
    p = pathlib.Path(key)
    return p if p.is_absolute() else pathlib.Path(ledger).resolve().parent / p


def find_ledger(file):
    """The nearest scorer_ledger.jsonl in a folder above `file`. The current directory plays no part."""
    for folder in pathlib.Path(file).resolve().parents:
        if (folder / LEDGER_NAME).is_file():
            return folder / LEDGER_NAME
    raise ReceiptError(f"no {LEDGER_NAME} in any folder above {file}")


def read_ledger(ledger):
    """[(line sha256, record)], after checking that each line names the sha256 of the one before."""
    out, prev = [], None
    path = pathlib.Path(ledger)
    if not path.is_file():
        return out
    for n, raw in enumerate(path.read_text().splitlines(), 1):
        try:
            record = json.loads(raw)
        except json.JSONDecodeError:
            raise ReceiptError(f"{ledger}:{n}: not JSON")
        if not isinstance(record, dict) or record.get("prev") != prev:
            raise ReceiptError(f"{ledger}:{n}: 'prev' does not match the sha256 of line {n - 1}; "
                               "an earlier line was changed or removed")
        prev = sha256_bytes(raw.encode())
        out.append((prev, record))
    return out


def append(ledger, record):
    """Append one line that names the line before it. Returns the new line's sha256."""
    lines = read_ledger(ledger)
    record = dict(record, prev=lines[-1][0] if lines else None)
    raw = json.dumps(record, sort_keys=True)
    with open(ledger, "a") as f:
        f.write(raw + "\n")
    return sha256_bytes(raw.encode())


def scored_checks(lines, entry=None):
    return [(sha, r) for sha, r in lines if r.get("kind") == "check" and r.get("exit") in SCORED
            and (entry is None or (r.get("scorer") or {}).get("entry") == entry)]


def state_of(record):
    """The bytes an amendment must precede an edit to: closure, labeled set, bars, mutants."""
    return {"closure": dict(record.get("closure") or {}),
            "set": (record.get("set") or {}).get("sha256"),
            "bars": (record.get("bars") or {}).get("sha256"),
            "mutants": {m["direction"]: m.get("file_sha256") for m in record.get("mutants") or []}}


def state_now(record, ledger):
    """The same files as state_of(record), hashed now."""
    def h(key):
        return sha256_of(absolute(key, ledger)) if key else None
    return {"closure": {k: h(k) for k in record.get("closure") or {}},
            "set": h((record.get("set") or {}).get("path")),
            "bars": h((record.get("bars") or {}).get("path")),
            "mutants": {m["direction"]: h(m.get("path")) for m in record.get("mutants") or []}}


def _differs(then, current):
    out = [k for k in then["closure"] if then["closure"][k] != current["closure"].get(k)]
    out += [name for name in ("set", "bars") if then[name] != current[name]]
    return out


def _hold(sha, record, ledger, lines):
    """Raise unless `record` passed, kept the amend-before-edit order, is the latest check of its
    scorer, and its closure, labeled set and bars hold the bytes it certified."""
    if record.get("exit") != 0:
        raise ReceiptError(f"ledger line {sha[:12]} is a failed check (exit {record.get('exit')})")
    if record.get("order_slip") is not False:
        raise ReceiptError(f"ledger line {sha[:12]} carries order_slip: an edit came before its amendment. "
                           "Write the amendment, run receipt.py amend, then rerun the checker")
    latest = scored_checks(lines, record["scorer"]["entry"])[-1][0]
    if latest != sha:
        raise ReceiptError(f"ledger line {sha[:12]} was superseded by check {latest[:12]} of the same scorer")
    changed = _differs(state_of(record), state_now(record, ledger))
    if changed:
        raise ReceiptError(f"changed since receipt {sha[:12]}: {', '.join(changed)}. "
                           "Rerun check_scorer.py before any test uses the scorer")
    return record


def _checker_child():
    """True when the process that started this one is a running checker that left a nonce file."""
    path, _, secret = os.environ.get(TOKEN_ENV, "").rpartition(":")
    if not path or not secret:
        return False
    try:
        nonce = json.loads(pathlib.Path(path).read_text())
    except (OSError, ValueError):
        return False
    return nonce.get("secret_sha256") == sha256_bytes(secret.encode()) and nonce.get("pid") == os.getppid()


def require(file):
    """Raise ReceiptError unless `file` is in the closure of a passing, unslipped, current receipt.
    The checker's own child is let through: it is the run that decides the receipt."""
    if _checker_child():
        return
    ledger = find_ledger(file)
    lines = read_ledger(ledger)
    key = rel(file, ledger)
    for sha, record in reversed(scored_checks(lines)):
        if key in (record.get("closure") or {}):
            _hold(sha, record, ledger, lines)
            return
    raise ReceiptError(f"{ledger} holds no check whose closure names {key}")


def verify(ledger, receipt_sha):
    """Return the ledger record behind `receipt_sha`, or raise ReceiptError."""
    lines = read_ledger(ledger)
    for sha, record in lines:
        if sha == receipt_sha:
            if record.get("kind") != "check":
                raise ReceiptError(f"ledger line {sha[:12]} is not a check")
            return _hold(sha, record, ledger, lines)
    raise ReceiptError(f"{ledger} holds no line with sha256 {receipt_sha}")


def load_callable(path, name):
    path = pathlib.Path(path).resolve()
    if not path.is_file():
        raise ReceiptError(f"no file {path}")
    sys.path.insert(0, str(path.parent))
    try:
        spec = importlib.util.spec_from_file_location(f"_scorer_{sha256_bytes(str(path).encode())[:12]}", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    finally:
        sys.path.remove(str(path.parent))
    if not callable(getattr(mod, name, None)):
        raise ReceiptError(f"{path.name} has no callable {name!r}")
    return getattr(mod, name)


def load(ledger, receipt_sha):
    """The callable the check certified: func(row) returns True, False or None."""
    record = verify(ledger, receipt_sha)
    scorer = record["scorer"]
    if scorer.get("kind") != "callable":
        raise ReceiptError(f"receipt {receipt_sha[:12]} certifies outputs, not a callable; score through the "
                           "pinned wrapper and check its outputs again")
    return load_callable(absolute(scorer["path"], ledger), scorer["func"])


def amend(amendment, ledger=None):
    """Append an amend line. in_order is False when the bytes already differ from the last check."""
    amendment = pathlib.Path(amendment)
    if not amendment.is_file() or not amendment.read_text().strip():
        raise ReceiptError(f"{amendment}: write the change, the reason and the value you expect first")
    ledger = pathlib.Path(ledger) if ledger else find_ledger(amendment)
    checks = scored_checks(read_ledger(ledger))
    if not checks:
        raise ReceiptError(f"{ledger} holds no check to amend")
    sha, last = checks[-1]
    snapshot = state_now(last, ledger)
    record = {"kind": "amend", "time": now(), "rests_on": sha, "snapshot": snapshot,
              "amendment": {"path": rel(amendment, ledger), "sha256": sha256_of(amendment)},
              "in_order": snapshot == state_of(last)}
    return append(ledger, record), record


def register_panel(panel, ledger=None):
    """Append a panel line, so a later check can show panel.json was fixed before it ran."""
    panel = pathlib.Path(panel)
    if not panel.is_file():
        raise ReceiptError(f"no file {panel}")
    ledger = pathlib.Path(ledger) if ledger else find_ledger(panel)
    record = {"kind": "panel", "time": now(), "panel": {"path": rel(panel, ledger), "sha256": sha256_of(panel)}}
    return append(ledger, record), record


def seal(holdout, ledger=None):
    """Append a seal line: the holdout's sha256, row count and time. Hashes and counts; parses no row."""
    holdout = pathlib.Path(holdout)
    if not holdout.is_file():
        raise ReceiptError(f"no file {holdout}")
    ledger = pathlib.Path(ledger) if ledger else find_ledger(holdout)
    if ledger.name != LEDGER_NAME or not ledger.parent.is_dir():
        raise ReceiptError(f"--ledger must be <an existing folder>/{LEDGER_NAME}")
    rows = sum(1 for line in holdout.read_bytes().splitlines() if line.strip())
    record = {"kind": "seal", "time": now(),
              "holdout": {"path": rel(holdout, ledger), "sha256": sha256_of(holdout), "rows": rows}}
    return append(ledger, record), record


def closure_sha(closure):
    return sha256_bytes(json.dumps(closure, sort_keys=True).encode())


def first_holdout_line(lines, holdout_sha):
    """Index of the first seal or check line that names these holdout bytes, or None."""
    for i, (_, r) in enumerate(lines):
        if r.get("kind") in ("seal", "check") and (r.get("holdout") or {}).get("sha256") == holdout_sha:
            return i
    return None


def first_closure_line(lines, closure_sha256):
    """Index of the first line that shows this closure: any check, scored or not, or an amend snapshot."""
    for i, (_, r) in enumerate(lines):
        seen = r.get("closure_sha256") if r.get("kind") == "check" else None
        if r.get("kind") == "amend" and (r.get("snapshot") or {}).get("closure"):
            seen = closure_sha(r["snapshot"]["closure"])
        if seen == closure_sha256:
            return i
    return None


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, arg in (("amend", "amendment"), ("panel", "panel")):
        s = sub.add_parser(name)
        s.add_argument(arg)
        s.add_argument("--ledger", help=f"default: the nearest {LEDGER_NAME} above the file")
    s = sub.add_parser("seal")
    s.add_argument("--holdout", required=True)
    s.add_argument("--ledger", help=f"default: the nearest {LEDGER_NAME} above the file")
    s = sub.add_parser("verify")
    s.add_argument("ledger")
    s.add_argument("receipt")
    a = p.parse_args(argv)
    try:
        if a.cmd == "amend":
            sha, record = amend(a.amendment, a.ledger)
            print(f"amend line {sha}  in_order {str(record['in_order']).lower()}")
            if not record["in_order"]:
                print("the bytes changed before this amendment: the next receipt carries order_slip")
        elif a.cmd == "seal":
            sha, record = seal(a.holdout, a.ledger)
            print(f"seal line {sha}  holdout {record['holdout']['sha256']}  rows {record['holdout']['rows']}")
        elif a.cmd == "panel":
            sha, _ = register_panel(a.panel, a.ledger)
            print(f"panel line {sha}")
        else:
            verify(a.ledger, a.receipt)
            print(f"receipt {a.receipt} holds")
    except ReceiptError as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
