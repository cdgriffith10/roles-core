#!/usr/bin/env python3
"""Check a scorer against a labeled set before any test uses it. Standard library only.

    python3 check_scorer.py --labeled set.jsonl --scorer adapter.py:score \\
        --mutant strict=strict.py:score --mutant lenient=lenient.py:score \\
        --pin adapter.py=<sha256> --pin scorer.py=<sha256> \\
        --bars bars.json --ledger <dir>/scorer_ledger.jsonl [--holdout holdout.jsonl] [--panel panel.json]

Every run appends one line to the ledger. A passing line's sha256 is the receipt; receipt.py reads it.

Labeled set, one JSON object per line, the same keys on every row ("note", "votes", "panel_row" may vary):
    id        unique string; the scorer sees a random id in its place
    form      the answer form this row tests (exact, number, date, choice, verdict ...)
    class     one of CLASSES below, or "unscorable"
    truth     "pass" or "fail"; "not_measured" for an unscorable row
    source    "planted", "drake" or "panel": who knows the truth. An older scorer's label is refused.
    case      the question or thread the row was built from; rows of one case are not independent
    pattern   a name from "patterns" in bars.json: how the answer is built
    answer    string or null
    expected  whatever the scorer compares against; null only on an unscorable row, and only
              when bars.json sets "unscorable_null_expected": true
    arm       optional; with it the checker prints both rates per arm and gates the gap
    ...       whatever else the scorer reads (question, distractors)

bars.json, every key required unless marked:
    max_false_fail, max_false_pass   rates, at most MAX_BAR
    max_arm_gap                      rate, at most MAX_BAR; null when no row carries "arm"
    min_rows                         rows per form and class, at least MIN_ROWS_FLOOR
    min_unscorable                   unscorable rows, at least MIN_UNSCORABLE_FLOOR
    skips                            [{"form", "class", "reason"}], at most MAX_SKIPS_PER_FORM per form
    anchor_gates                     {"full_min", "none_max"}: the run's two anchor arms
    class_weights                    {"false_fail": {class: w}, "false_pass": {class: w}}, each summing
                                     to 1: the class mix of real answers, estimated from the pilot
    patterns                         the pattern names rows may carry
    unscorable_null_expected         optional, default false
    panel                            {"min_alpha", "min_planted_right"}; required with --panel

A scorer or a mutant is one of:
    file.py:func   func(row) returns True (pass), False (fail) or None (not measured). It runs in a
                   child `python3 -I` and gets shuffled rows without the label keys. A raise counts
                   as not measured. The file and every local module it loads carry the guard line
                   from receipt.py, and every file it loads outside the standard library has a --pin.
    file.jsonl     one {"id", "verdict": "pass"|"fail"|"not_measured", "error": null or text} per
                   labeled row, for a judge model or a scorer in another language. Needs
                   --produced-by wrapper=PATH and --produced-by prompt=PATH.

A mutant is a broken copy of the scorer in its own file: one strict, one lenient. The set must catch
each through a rate gate in its own direction that the scorer passes, by MUTANT_MARGIN_ROWS rows.

--panel panel.json: {"labelers": [model ids], "prompt_sha256", "runner": {"path", "sha256",
"closure": {path: sha256}}, "input": {"path", "sha256"}, "raw_votes": {"path", "sha256"},
"vote_rule": "unanimous", "date"}. Paths sit beside panel.json. Input rows hold only question,
answer, gold, distractors. Raw votes are {"row": index into input, "labeler", "vote"} lines. A
labeled row with votes carries "panel_row" and "votes": {labeler: "pass"|"fail"}. Register the file
first: python3 receipt.py panel panel.json.

Exit 0: every gate passed. Exit 1: a gate failed. Exit 2: bad input or arguments.
"""
import argparse
import ast
import collections
import json
import math
import os
import pathlib
import random
import secrets
import subprocess
import sys
import sysconfig
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import receipt  # noqa: E402

# class -> truths a row of that class may carry
CLASSES = {
    "plain_right": {"pass"},
    "reworded_right": {"pass"},
    "right_with_extra": {"pass"},  # the right value beside a distractor, a banned word or added context
    "near_miss": {"fail"},
    "hedged": {"pass", "fail"},  # the plan rules whether a hedged right value counts
    "abstain": {"pass", "fail"},  # pass when the truth is "no answer exists"
    "wrong": {"fail"},
}
UNSCORABLE = "unscorable"  # empty or malformed input: the scorer must refuse it
SOURCES = {"drake", "planted", "panel"}
REQUIRED_KEYS = ("id", "form", "class", "truth", "source", "case", "pattern", "answer", "expected")
OPTIONAL_KEYS = {"note", "votes", "panel_row"}  # the only keys that may sit on some rows and not others
LABEL_KEYS = {"class", "truth", "source", "arm", "case", "pattern", "note", "votes", "panel_row"}  # never shown to a scorer

# ---- floors and caps no bars.json can move ----
# Analyst review 2026-11-21 (analyst-review-2026-11-21/review.md, intervals_out.txt) gates at 10%
# and names no looser bar, so 10% is the cap. Engineer attacks A5, A5b passed with bars of 0.5 and 1.
MAX_BAR = 0.10
CONFIDENCE = 0.95  # one-sided Clopper-Pearson, review.md "interval-based gates on class-pooled n"
ALPHA = 1 - CONFIDENCE
# intervals_out.txt section B: a 10-row cell with a true 20% error rate passes "rate <= 10%" 37.6% of
# the time, so the cell rate is a screen and the class gate below decides. 10 is the floor (attack A6).
MIN_ROWS_FLOOR = 10
# The reviews set no number. An unscorable class gets the same floor as any cell (stricter than the old 1).
MIN_UNSCORABLE_FLOOR = 10
# review.md: date and choice cells drew on 3 cases each, so 12 rows stood on 3 independent draws.
MIN_CASES_PER_CELL = 6
# intervals_out.txt section C: 0 errors in 29 rows is the fewest that puts the upper bound under 10%.
MIN_CASES_PER_CLASS = 29
# A pattern with this many rows in a direction is gated like a class; under it, on its point rate.
PATTERN_GATE_MIN_ROWS = 29
NEVER_SKIP = {"plain_right", "right_with_extra", "near_miss", "wrong"}  # engineer attack A7 skipped five
MAX_SKIPS_PER_FORM = 2
# Engineer case line 11, intervals_out.txt section E: the strict mutant was caught at 2/12 where 1/12
# passes. A catch must clear the gate's largest passing count by this many rows.
MUTANT_MARGIN_ROWS = 2
# A holdout is opened once. A second look, or a look after the scorer changed, is tuning to it.
# It is sealed for a scorer version when its sha256 reaches the ledger (receipt.py seal, or a check
# that names it) before that version's closure does. After a spent holdout: seal a new one, then edit.
HOLDOUT_USES_PER_SCORER_VERSION = 1
HOLDOUT_MUST_HOLD = NEVER_SKIP
# Krippendorff's own threshold for relying on labels (Content Analysis, 2004: alpha >= .800).
PANEL_ALPHA_FLOOR = 0.80
PANEL_PLANTED_FLOOR = 1 - MAX_BAR  # a labeler wrong on over 10% of known rows is worse than the bar it serves
PANEL_MIN_LABELERS = 2
PANEL_MIN_SEEDED = MIN_ROWS_FLOOR
PANEL_INPUT_KEYS = {"question", "answer", "gold", "distractors"}
CHILD_TIMEOUT_S = 600

SKILL_DIR = pathlib.Path(__file__).resolve().parent
RECEIPT_PY = SKILL_DIR / "receipt.py"
BARS_KEYS = {"max_false_fail", "max_false_pass", "max_arm_gap", "min_rows", "min_unscorable", "skips",
             "anchor_gates", "class_weights", "patterns"}
BARS_OPTIONAL = {"unscorable_null_expected", "panel"}
DIRECTIONS = {"strict": ("false_fail", "false-fail"), "lenient": ("false_pass", "false-pass")}

# Runs in the child. No argv; the job arrives on stdin and the result leaves on the real stdout.
RUNNER = r'''
import json, os, sys
_out = os.fdopen(os.dup(1), "w")
os.dup2(2, 1)
sys.stdout = sys.stderr
_job = json.loads(sys.stdin.read())
sys.path.insert(0, _job["skill_dir"])
import receipt
sys.path.remove(_job["skill_dir"])
_before = set(sys.modules)
_res = {"nonce": _job["nonce"], "verdicts": [], "load_error": None, "bad_return": None}
try:
    _func = receipt.load_callable(_job["path"], _job["func"])
except BaseException as e:
    _res["load_error"] = f"{type(e).__name__}: {e}"
else:
    for _row in _job["rows"]:
        try:
            _got = _func(_row)
        except BaseException as e:
            _res["verdicts"].append(["not_measured", f"{type(e).__name__}: {e}"])
            continue
        if _got is None:
            _res["verdicts"].append(["not_measured", None])
        elif _got is True or _got is False:
            _res["verdicts"].append(["pass" if _got else "fail", None])
        else:
            _res["bad_return"] = repr(_got)
            break
_res["files"] = sorted({os.path.realpath(f) for f in (getattr(m, "__file__", None)
                        for n, m in list(sys.modules.items()) if n not in _before) if f})
_out.write(json.dumps(_res))
_out.flush()
'''


class InputError(Exception):
    pass


def sha256_of(path):
    return receipt.sha256_of(path)


def read_jsonl(path):
    rows = []
    try:
        text = pathlib.Path(path).read_text()
    except OSError as e:
        raise InputError(f"{path}: {e}")
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as e:
            raise InputError(f"{path}:{n}: not JSON ({e})")
        if not isinstance(row, dict):
            raise InputError(f"{path}:{n}: not a JSON object")
        rows.append(row)
    return rows


# ---------------------------------------------------------------- bars.json

def _rate(bars, key, cap=1.0, where="bars.json"):
    v = bars.get(key)
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= v <= 1:
        raise InputError(f"{where}: '{key}' is a rate from 0 to 1")
    if v > cap:
        raise InputError(f"{where}: '{key}' is {v}, over the cap of {cap} (MAX_BAR in check_scorer.py)")
    return v


def load_bars(path):
    try:
        bars = json.loads(pathlib.Path(path).read_text())
    except (OSError, ValueError) as e:
        raise InputError(f"{path}: {e}")
    if not isinstance(bars, dict):
        raise InputError(f"{path}: not a JSON object")
    missing, extra = BARS_KEYS - set(bars), set(bars) - BARS_KEYS - BARS_OPTIONAL
    if missing or extra:
        raise InputError(f"{path}: missing keys {sorted(missing)}, unknown keys {sorted(extra)}")
    _rate(bars, "max_false_fail", MAX_BAR)
    _rate(bars, "max_false_pass", MAX_BAR)
    if bars["max_arm_gap"] is not None:
        _rate(bars, "max_arm_gap", MAX_BAR)
    for key, floor in (("min_rows", MIN_ROWS_FLOOR), ("min_unscorable", MIN_UNSCORABLE_FLOOR)):
        if isinstance(bars[key], bool) or not isinstance(bars[key], int) or bars[key] < floor:
            raise InputError(f"{path}: '{key}' is {bars[key]!r}; the floor is {floor}")
    per_form = collections.Counter()
    skips = {}
    if not isinstance(bars["skips"], list):
        raise InputError(f"{path}: 'skips' is a list")
    for s in bars["skips"]:
        if not isinstance(s, dict) or set(s) != {"form", "class", "reason"} or \
                not all(isinstance(v, str) and v.strip() for v in s.values()):
            raise InputError(f"{path}: a skip is {{'form', 'class', 'reason'}}, each a non-empty string; got {s!r}")
        if s["class"] not in CLASSES:
            raise InputError(f"{path}: skip names unknown class {s['class']!r}")
        if s["class"] in NEVER_SKIP:
            raise InputError(f"{path}: {s['class']} can never be skipped ({s['form']})")
        skips[(s["form"], s["class"])] = s["reason"]
    per_form.update(form for form, _ in skips)
    for form, n in per_form.items():
        if n > MAX_SKIPS_PER_FORM:
            raise InputError(f"{path}: {n} skips for form {form!r}; at most {MAX_SKIPS_PER_FORM}")
    gates = bars["anchor_gates"]
    if not isinstance(gates, dict) or set(gates) != {"full_min", "none_max"}:
        raise InputError(f"{path}: 'anchor_gates' is {{'full_min', 'none_max'}}")
    if not _rate(gates, "none_max", where=path) < _rate(gates, "full_min", where=path):
        raise InputError(f"{path}: anchor gate none_max must sit under full_min")
    pats = bars["patterns"]
    if not isinstance(pats, list) or not pats or not all(isinstance(p, str) and p for p in pats) \
            or len(set(pats)) != len(pats):
        raise InputError(f"{path}: 'patterns' is a non-empty list of distinct names")
    w = bars["class_weights"]
    if not isinstance(w, dict) or set(w) != {"false_fail", "false_pass"}:
        raise InputError(f"{path}: 'class_weights' is {{'false_fail': {{class: w}}, 'false_pass': {{class: w}}}}")
    for name, truth in (("false_fail", "pass"), ("false_pass", "fail")):
        d = w[name]
        if not isinstance(d, dict) or not d:
            raise InputError(f"{path}: class_weights.{name} is a non-empty object")
        for cls, v in d.items():
            if cls not in CLASSES or truth not in CLASSES[cls]:
                raise InputError(f"{path}: class_weights.{name} names {cls!r}, which holds no truth-{truth} rows")
            if isinstance(v, bool) or not isinstance(v, (int, float)) or v <= 0:
                raise InputError(f"{path}: class_weights.{name}.{cls} must be over 0")
        if abs(sum(d.values()) - 1) > 1e-6:
            raise InputError(f"{path}: class_weights.{name} sums to {sum(d.values()):.6f}, not 1")
    if not isinstance(bars.get("unscorable_null_expected", False), bool):
        raise InputError(f"{path}: 'unscorable_null_expected' is true or false")
    if "panel" in bars:
        p = bars["panel"]
        if not isinstance(p, dict) or set(p) != {"min_alpha", "min_planted_right"}:
            raise InputError(f"{path}: 'panel' is {{'min_alpha', 'min_planted_right'}}")
        for key, floor in (("min_alpha", PANEL_ALPHA_FLOOR), ("min_planted_right", PANEL_PLANTED_FLOOR)):
            if _rate(p, key, where=path) < floor:
                raise InputError(f"{path}: panel.{key} is {p[key]}; the floor is {floor}")
    return bars, skips


# ---------------------------------------------------------------- labeled rows

def load_labeled(path, bars):
    rows = read_jsonl(path)
    if not rows:
        raise InputError(f"{path}: no rows")
    seen = set()
    keys = set(rows[0]) - OPTIONAL_KEYS
    for i, r in enumerate(rows, 1):
        where = f"{path} row {i}"
        lacks = [k for k in REQUIRED_KEYS if k not in r]
        if lacks:
            raise InputError(f"{where}: lacks {lacks}; every row needs {list(REQUIRED_KEYS)}")
        if set(r) - OPTIONAL_KEYS != keys:
            raise InputError(f"{where}: keys differ from row 1 by {sorted((set(r) - OPTIONAL_KEYS) ^ keys)}; "
                             "one schema for the whole set")
        for key in ("id", "form", "class", "truth", "source", "case", "pattern"):
            if not isinstance(r[key], str) or not r[key]:
                raise InputError(f"{where}: needs a non-empty string '{key}'")
        if r["id"] in seen:
            raise InputError(f"{where}: duplicate id {r['id']!r}")
        seen.add(r["id"])
        if r["source"] not in SOURCES:
            raise InputError(f"{where}: source {r['source']!r}; a label comes from {sorted(SOURCES)}, "
                             "not from another scorer")
        if r["pattern"] not in bars["patterns"]:
            raise InputError(f"{where}: pattern {r['pattern']!r} is not in bars.json 'patterns'")
        if r["answer"] is not None and not isinstance(r["answer"], str):
            raise InputError(f"{where}: 'answer' is a string or null")
        if r["class"] == UNSCORABLE:
            allowed = {"not_measured"}
        elif r["class"] in CLASSES:
            allowed = CLASSES[r["class"]]
        else:
            raise InputError(f"{where}: unknown class {r['class']!r}; use {sorted(CLASSES) + [UNSCORABLE]}")
        if r["truth"] not in allowed:
            raise InputError(f"{where}: class {r['class']} cannot have truth {r['truth']!r}; allowed {sorted(allowed)}")
        if r["expected"] is None and not (r["class"] == UNSCORABLE and bars.get("unscorable_null_expected", False)):
            raise InputError(f"{where}: 'expected' is null; only an unscorable row may hold null, and only "
                             "when bars.json sets unscorable_null_expected")
    return rows


# ---------------------------------------------------------------- intervals

def binom_cdf(k, n, p):
    if p <= 0:
        return 1.0
    if p >= 1:
        return 1.0 if k >= n else 0.0
    lp, lq = math.log(p), math.log1p(-p)
    return min(1.0, sum(math.exp(math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1) + i * lp + (n - i) * lq)
                        for i in range(k + 1)))


def cp_upper(k, n, confidence=CONFIDENCE):
    """One-sided Clopper-Pearson upper bound: the p at which P(X <= k | n, p) falls to 1 - confidence."""
    if n == 0 or k >= n:
        return 1.0
    lo, hi = 0.0, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if binom_cdf(k, n, mid) > 1 - confidence:
            lo = mid
        else:
            hi = mid
    return hi


def k_allowed(n, bar, confidence=CONFIDENCE):
    """Most errors in n rows whose upper bound stays at or under the bar; -1 when even 0 errors miss."""
    k = -1
    while k + 1 < n and cp_upper(k + 1, n, confidence) <= bar:
        k += 1
    return k


def krippendorff_alpha(units):
    """Nominal alpha over units, each a list of the labels its raters gave. None when undefined."""
    o = collections.Counter()
    for votes in units:
        m = len(votes)
        if m < 2:
            continue
        for i, a in enumerate(votes):
            for j, b in enumerate(votes):
                if i != j:
                    o[(a, b)] += 1 / (m - 1)
    n_c = collections.Counter()
    for (a, _), v in o.items():
        n_c[a] += v
    n = sum(n_c.values())
    expected = sum(n_c[a] * n_c[b] for a in n_c for b in n_c if a != b)
    if n <= 1 or expected == 0:
        return None
    return 1 - (n - 1) * sum(v for (a, b), v in o.items() if a != b) / expected


# ---------------------------------------------------------------- running a scorer

def is_stdlib(path):
    p = pathlib.Path(path)
    if {"site-packages", "dist-packages"} & set(p.parts):
        return False
    return any(p.is_relative_to(pathlib.Path(sysconfig.get_paths()[k]).resolve()) for k in ("stdlib", "platstdlib"))


def is_local(path):
    p = pathlib.Path(path)
    return not is_stdlib(p) and not {"site-packages", "dist-packages"} & set(p.parts) and p != RECEIPT_PY


def has_guard(path):
    """True when a top-level require(__file__) call comes before the file's first def or class."""
    try:
        tree = ast.parse(pathlib.Path(path).read_text())
    except (OSError, SyntaxError, ValueError):
        return False
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            return False
        call = node.value if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call) else None
        if call is None:
            continue
        f = call.func
        named = (isinstance(f, ast.Attribute) and f.attr == "require" and isinstance(f.value, ast.Name)
                 and f.value.id == "receipt") or (isinstance(f, ast.Name) and f.id == "require")
        if named and len(call.args) == 1 and isinstance(call.args[0], ast.Name) and call.args[0].id == "__file__":
            return True
    return False


def split_spec(spec):
    file, _, name = spec.rpartition(":")
    if not file or not name:
        raise InputError(f"{spec}: give file.py:func or file.jsonl")
    path = pathlib.Path(file).resolve()
    if not path.is_file():
        raise InputError(f"{spec}: no file {path}")
    return path, name


def run_child(spec, rows):
    """Score rows in a child `python3 -I`. Returns ({id: (verdict, error)}, files the scorer loaded)."""
    path, func = split_spec(spec)
    order = list(range(len(rows)))
    random.SystemRandom().shuffle(order)
    blind = [dict({k: v for k, v in rows[i].items() if k not in LABEL_KEYS}, id=secrets.token_hex(8)) for i in order]
    secret, nonce = secrets.token_hex(16), secrets.token_hex(16)
    job = {"skill_dir": str(SKILL_DIR), "path": str(path), "func": func, "rows": blind, "nonce": nonce}
    with tempfile.TemporaryDirectory() as d:
        token = pathlib.Path(d) / "nonce.json"
        token.write_text(json.dumps({"pid": os.getpid(), "secret_sha256": receipt.sha256_bytes(secret.encode())}))
        env = dict(os.environ, **{receipt.TOKEN_ENV: f"{token}:{secret}"})
        try:
            proc = subprocess.run([sys.executable, "-I", "-B", "-c", RUNNER], input=json.dumps(job), text=True,
                                  capture_output=True, env=env, timeout=CHILD_TIMEOUT_S)
        except subprocess.TimeoutExpired:
            raise InputError(f"{spec}: no result after {CHILD_TIMEOUT_S} seconds")
    try:
        res = json.loads(proc.stdout)
        assert res["nonce"] == nonce
    except (ValueError, KeyError, TypeError, AssertionError):
        raise InputError(f"{spec}: the child wrote no result (exit {proc.returncode}): {proc.stderr.strip()[-300:]}")
    if res["load_error"]:
        raise InputError(f"{spec}: did not load ({res['load_error']})")
    if res["bad_return"]:
        raise InputError(f"{spec}: returned {res['bad_return']}; return True, False or None")
    if len(res["verdicts"]) != len(rows):
        raise InputError(f"{spec}: {len(res['verdicts'])} verdicts for {len(rows)} rows")
    verdicts = {rows[i]["id"]: tuple(v) for i, v in zip(order, res["verdicts"])}
    files = {pathlib.Path(f) for f in res["files"] if not is_stdlib(f)} | {path}
    return verdicts, files


def verdicts_from_outputs(spec, rows):
    out = {}
    ids = {r["id"] for r in rows}
    for r in read_jsonl(spec):
        v = r.get("verdict")
        if v not in ("pass", "fail", "not_measured"):
            raise InputError(f"{spec}: id {r.get('id')!r} has verdict {v!r}")
        if r.get("id") in out:
            raise InputError(f"{spec}: duplicate id {r.get('id')!r}")
        if r.get("id") not in ids:
            raise InputError(f"{spec}: id {r.get('id')!r} is not in the labeled set")
        out[r["id"]] = (v, r.get("error") or None)
    missing = [i for i in ids if i not in out]
    if missing:
        raise InputError(f"{spec}: no output for {len(missing)} labeled rows, first {sorted(missing)[:3]}")
    return out


def verdicts_from(spec, rows):
    """({id: (verdict, error)}, files loaded). Rows are every row the scorer must see, in one child."""
    if spec.endswith(".jsonl"):
        return verdicts_from_outputs(spec, rows), set()
    return run_child(spec, rows)


# ---------------------------------------------------------------- gates

class Tally:
    def __init__(self):
        self.n = self.truth_pass = self.truth_fail = self.false_fail = self.false_pass = self.not_measured = 0

    def add(self, truth, verdict):
        self.n += 1
        if verdict == "not_measured":
            self.not_measured += 1  # never an error in either direction
        elif truth == "pass":
            self.truth_pass += 1
            self.false_fail += verdict == "fail"
        else:
            self.truth_fail += 1
            self.false_pass += verdict == "pass"

    def kn(self, direction):
        return (self.false_fail, self.truth_pass) if direction == "strict" else (self.false_pass, self.truth_fail)

    def rate(self, direction):
        k, n = self.kn(direction)
        return k / n if n else None

    def cells(self):
        def cell(k, n):
            return f"{k}/{n} {k / n:6.1%} <={cp_upper(k, n):.3f}" if n else "-"
        return (f"{self.n:4}  {cell(self.false_fail, self.truth_pass):>22}  "
                f"{cell(self.false_pass, self.truth_fail):>22}  {self.not_measured:4}")


def set_gates(rows, bars, skips):
    """Gates on the labeled set alone."""
    fails = []
    counts = collections.Counter((r["form"], r["class"]) for r in rows)
    cases = collections.defaultdict(set)
    for r in rows:
        cases[(r["form"], r["class"])].add(r["case"])
        cases[r["class"]].add(r["case"])
    forms = sorted({r["form"] for r in rows})
    for form in forms:
        for cls in CLASSES:
            n = counts[(form, cls)]
            if (form, cls) in skips:
                if n:
                    fails.append(f"set: {form}/{cls} is skipped but has {n} rows")
                continue
            if n < bars["min_rows"]:
                fails.append(f"set: {form}/{cls} has {n} rows, needs {bars['min_rows']}")
            if len(cases[(form, cls)]) < MIN_CASES_PER_CELL:
                fails.append(f"set: {form}/{cls} draws on {len(cases[(form, cls)])} distinct cases, "
                             f"needs {MIN_CASES_PER_CELL}")
    for cls in CLASSES:
        if any((form, cls) not in skips for form in forms) and len(cases[cls]) < MIN_CASES_PER_CLASS:
            fails.append(f"set: class {cls} draws on {len(cases[cls])} distinct cases, needs {MIN_CASES_PER_CLASS}")
    for form, cls in skips:
        if form not in forms:
            fails.append(f"set: a skip names form {form!r}, which has no rows")
    n_unscorable = sum(r["class"] == UNSCORABLE for r in rows)
    if n_unscorable < bars["min_unscorable"]:
        fails.append(f"set: {n_unscorable} unscorable rows, needs {bars['min_unscorable']}")
    return fails


def score_gates(rows, verdicts, bars, arm_gate=True, baseline=True):
    """Gates on what one scorer did with rows. Returns (report lines, failures, rate gates).

    A rate gate is {"direction", "name", "k", "n", "allowed"}: it fails when k is over allowed.
    """
    lines, fails, gates = [], [], []
    by_cell, by_class, by_pattern, by_arm = (collections.defaultdict(Tally) for _ in range(4))
    total = Tally()
    correct = scorable = 0
    for r in rows:
        verdict, error = verdicts[r["id"]]
        if error and verdict != "not_measured":
            fails.append(f"crash: id {r['id']} raised ({error}) and was scored {verdict}; it is not measured")
        if r["class"] == UNSCORABLE:
            if verdict != "not_measured":
                fails.append(f"crash: unscorable id {r['id']} was scored {verdict}; the scorer must refuse it")
            continue
        scorable += 1
        if verdict == "not_measured":
            fails.append(f"not measured: id {r['id']} ({r['form']}/{r['class']}) is scorable and got no score"
                         + (f" ({error})" if error else ""))
        correct += verdict == r["truth"]
        for tally in (by_cell[(r["form"], r["class"])], by_class[r["class"]], by_pattern[r["pattern"]], total) \
                + ((by_arm[r["arm"]],) if "arm" in r else ()):
            tally.add(r["truth"], verdict)

    def gate(prefix, name, t, by_interval):
        for direction, (key, word) in DIRECTIONS.items():
            k, n = t.kn(direction)
            if not n:
                continue
            bar = bars[f"max_{key}"]
            if by_interval:  # the upper bound must sit at or under the bar
                allowed = k_allowed(n, bar)
                said = f"{k}/{n}, 95% upper bound {cp_upper(k, n):.3f}, is over {bar:.1%}"
            else:  # a screen on the point rate
                allowed = math.floor(bar * n + 1e-9)
                said = f"{k / n:.1%} is over {bar:.1%}"
            gates.append({"direction": direction, "name": f"{prefix} {name}", "k": k, "n": n, "allowed": allowed})
            if k > allowed:
                fails.append(f"{direction}: {prefix} {name} {word} rate {said}".replace("cell ", "", 1))

    lines.append(f"{'':34} {'n':>4}  {'false fail':>22}  {'false pass':>22}  {'n/m':>4}"
                 f"   (<= one-sided {CONFIDENCE:.0%} Clopper-Pearson upper bound)")
    for (form, cls), t in sorted(by_cell.items()):
        lines.append(f"{form + '/' + cls:34} {t.cells()}")
        gate("cell", f"{form}/{cls}", t, False)
    for cls, t in sorted(by_class.items()):
        lines.append(f"{'class ' + cls:34} {t.cells()}")
        gate("class", cls, t, True)
    for pat, t in sorted(by_pattern.items()):
        lines.append(f"{'pattern ' + pat:34} {t.cells()}")
        for direction in DIRECTIONS:
            k, n = t.kn(direction)
            one = Tally()  # one direction at a time: each has its own row count
            if direction == "strict":
                one.false_fail, one.truth_pass = k, n
            else:
                one.false_pass, one.truth_fail = k, n
            gate("pattern", pat, one, n >= PATTERN_GATE_MIN_ROWS)
    lines.append(f"{'all, unweighted (description)':34} {total.cells()}")

    # Overall rate: the class rates weighted by the real class mix in bars.json. Method: Bonferroni.
    # Each of the m classes gets a one-sided Clopper-Pearson bound at confidence 1 - ALPHA/m, and the
    # gate reads the weighted sum of those bounds. With probability at least 95% every class rate
    # sits under its bound at once, so the weighted sum sits under the summed bound for any weights.
    # It is exact-coverage, needs no simulation or prior, and errs wide: 0 errors needs about 45
    # rows per class at m = 5 where a class gate alone needs 29.
    for direction, (key, word) in DIRECTIONS.items():
        weights, bar = bars["class_weights"][key], bars[f"max_{key}"]
        absent = [c for c in weights if not by_class[c].kn(direction)[1]]
        unweighted = [c for c, t in by_class.items() if t.kn(direction)[1] and c not in weights]
        if absent or unweighted:
            fails.append(f"{direction}: weighted {word} rate needs measured rows for {sorted(absent)} and a "
                         f"weight in bars.json for {sorted(unweighted)}")
            continue
        conf = 1 - ALPHA / len(weights)
        point = sum(w * by_class[c].rate(direction) for c, w in weights.items())
        upper = sum(w * cp_upper(*by_class[c].kn(direction), conf) for c, w in weights.items())
        lines.append(f"weighted {word} rate {point:.3f}, 95% upper bound {upper:.3f} (Bonferroni over {len(weights)} classes)")
        if upper > bar:
            fails.append(f"{direction}: weighted {word} rate {point:.3f}, 95% upper bound {upper:.3f}, is over {bar:.1%}")

    if by_arm and arm_gate:
        for arm, t in sorted(by_arm.items()):
            lines.append(f"{'arm ' + str(arm):34} {t.cells()}")
        for direction, (key, word) in DIRECTIONS.items():
            rates = {a: t.rate(direction) for a, t in by_arm.items() if t.rate(direction) is not None}
            if len(rates) > 1:
                hi, lo = max(rates, key=rates.get), min(rates, key=rates.get)
                gap = rates[hi] - rates[lo]
                lines.append(f"{word} gap between arms: {gap:.1%} ({hi} {rates[hi]:.1%}, {lo} {rates[lo]:.1%})")
                if gap > bars["max_arm_gap"]:
                    fails.append(f"arm: {word} rate differs by {gap:.1%} between {hi} and {lo}, "
                                 f"over {bars['max_arm_gap']:.1%}")

    if baseline:
        n_pass = sum(r["truth"] == "pass" for r in rows)
        n_fail = sum(r["truth"] == "fail" for r in rows)
        lines.append(f"correct {correct}/{scorable}; always-pass {n_pass}/{scorable}; always-fail {n_fail}/{scorable}")
        if correct <= n_pass:
            fails.append(f"baseline: {correct} correct does not beat always-pass at {n_pass}")
        if correct <= n_fail:
            fails.append(f"baseline: {correct} correct does not beat always-fail at {n_fail}")
    return lines, fails, gates


def mutant_catches(direction, scorer_gates, mutant_gates):
    """Rate gates in the mutant's own direction that the scorer passes and the mutant misses by
    MUTANT_MARGIN_ROWS or more. A crash or a not-measured row is in no gate's count."""
    passed = {g["name"] for g in scorer_gates if g["direction"] == direction and g["k"] <= g["allowed"]}
    word = DIRECTIONS[direction][1]
    return [f"{g['name']} {word} {g['k']}/{g['n']} (gate allows {g['allowed']})" for g in mutant_gates
            if g["direction"] == direction and g["name"] in passed and g["k"] >= g["allowed"] + MUTANT_MARGIN_ROWS]


# ---------------------------------------------------------------- panel

def check_panel(path, rows, bars, ledger_lines, closures):
    """Recompute panel labels from the raw votes. Returns (report lines, failures, ids of split rows)."""
    lines, fails = [], []
    path = pathlib.Path(path).resolve()
    if "panel" not in bars:
        raise InputError("--panel needs 'panel': {'min_alpha', 'min_planted_right'} in bars.json")
    try:
        panel = json.loads(path.read_text())
    except (OSError, ValueError) as e:
        raise InputError(f"{path}: {e}")
    need = {"labelers", "prompt_sha256", "runner", "input", "raw_votes", "vote_rule", "date"}
    if not isinstance(panel, dict) or set(panel) != need:
        raise InputError(f"{path}: needs exactly the keys {sorted(need)}")
    labelers = panel["labelers"]
    if not isinstance(labelers, list) or len(set(labelers)) != len(labelers) or len(labelers) < PANEL_MIN_LABELERS:
        raise InputError(f"{path}: 'labelers' is {PANEL_MIN_LABELERS} or more distinct model ids")
    if panel["vote_rule"] != "unanimous":
        raise InputError(f"{path}: vote_rule {panel['vote_rule']!r}; the checker knows 'unanimous'")
    sha = sha256_of(path)
    lines.append(f"panel {path.name}  sha256 {sha}  labelers {', '.join(labelers)}  dated {panel['date']}")
    if not any(r.get("kind") == "panel" and r["panel"]["sha256"] == sha for _, r in ledger_lines):
        raise InputError(f"{path}: this panel.json is not in the ledger; run receipt.py panel on it before the "
                         "first check that reads its labels")

    def pinned(entry, what):
        if not isinstance(entry, dict) or not {"path", "sha256"} <= set(entry):
            raise InputError(f"{path}: '{what}' is {{'path', 'sha256'}}")
        file = (path.parent / entry["path"]).resolve()
        if sha256_of(file) != entry["sha256"]:
            raise InputError(f"{path}: {what} {file} is {sha256_of(file)}, pinned {entry['sha256']}")
        return file

    runner = pinned(panel["runner"], "runner")
    panel_closure = {runner: panel["runner"]["sha256"]}
    for key, want in (panel["runner"].get("closure") or {}).items():
        panel_closure[pinned({"path": key, "sha256": want}, "runner.closure")] = want
    for name, closure in closures.items():
        shared = sorted(str(f) for f, h in closure.items() if f != RECEIPT_PY
                        and (f in panel_closure or h in panel_closure.values()))
        if shared:
            raise InputError(f"{path}: the panel runner shares {shared} with the {name}; labels must not come "
                             "from the code they judge")
    inputs = read_jsonl(pinned(panel["input"], "input"))
    for i, r in enumerate(inputs):
        if set(r) - PANEL_INPUT_KEYS:
            raise InputError(f"{path}: input row {i} holds {sorted(set(r) - PANEL_INPUT_KEYS)}; a labeler sees "
                             f"only {sorted(PANEL_INPUT_KEYS)}")
    raw = collections.defaultdict(dict)
    for v in read_jsonl(pinned(panel["raw_votes"], "raw_votes")):
        if v.get("labeler") not in labelers or v.get("vote") not in ("pass", "fail") or \
                not isinstance(v.get("row"), int) or not 0 <= v["row"] < len(inputs) or v["labeler"] in raw[v["row"]]:
            raise InputError(f"{path}: bad raw vote {v!r}")
        raw[v["row"]][v["labeler"]] = v["vote"]

    split, units, seeded = set(), [], collections.defaultdict(lambda: [0, 0])
    for r in rows:
        if "votes" not in r:
            if r["source"] == "panel":
                raise InputError(f"id {r['id']}: source panel needs 'votes' and 'panel_row'")
            continue
        i = r.get("panel_row")
        if not isinstance(i, int) or isinstance(i, bool) or i not in raw or inputs[i].get("answer") != r["answer"]:
            raise InputError(f"id {r['id']}: panel_row {i!r} does not point at this answer in the panel input")
        if r["votes"] != raw[i] or set(raw[i]) != set(labelers):
            raise InputError(f"id {r['id']}: its votes are not the raw votes for panel row {i}")
        votes = [raw[i][m] for m in labelers]
        units.append(votes)
        if r["source"] == "planted":  # a seeded row: the truth was known before the panel saw it
            for m in labelers:
                seeded[m][0] += raw[i][m] == r["truth"]
                seeded[m][1] += 1
        elif r["source"] == "panel":
            if len(set(votes)) > 1:
                split.add(r["id"])
                lines.append(f"split, out of every gate: id {r['id']} votes {raw[i]}")
            elif votes[0] != r["truth"]:
                raise InputError(f"id {r['id']}: truth {r['truth']!r}, but the panel voted {votes[0]!r}")
        else:
            raise InputError(f"id {r['id']}: source {r['source']!r} cannot carry votes")
    alpha = krippendorff_alpha(units)
    lines.append(f"panel rows {len(units)}, split {len(split)}, Krippendorff alpha (nominal) "
                 + ("undefined" if alpha is None else f"{alpha:.3f}") + f", bar {bars['panel']['min_alpha']}")
    if alpha is None or alpha < bars["panel"]["min_alpha"]:
        fails.append(f"panel: agreement alpha {alpha if alpha is None else round(alpha, 3)} is under "
                     f"{bars['panel']['min_alpha']}")
    for m in labelers:
        right, n = seeded[m]
        lines.append(f"labeler {m}: {right}/{n} seeded rows right")
        if n < PANEL_MIN_SEEDED:
            fails.append(f"panel: labeler {m} saw {n} seeded planted rows, needs {PANEL_MIN_SEEDED}")
        elif right / n < bars["panel"]["min_planted_right"]:
            fails.append(f"panel: labeler {m} got {right}/{n} seeded rows right, under "
                         f"{bars['panel']['min_planted_right']:.1%}")
    return lines, fails, split, sha


# ---------------------------------------------------------------- main

def parse_args(argv):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--labeled", required=True, help="labeled set JSONL")
    p.add_argument("--scorer", required=True, help="file.py:func or outputs file.jsonl")
    p.add_argument("--mutant", action="append", required=True, metavar="DIRECTION=SPEC",
                   help="strict=file.py:func and lenient=file.py:func, one each, in files of their own")
    p.add_argument("--pin", action="append", default=[], metavar="PATH=SHA256",
                   help="a file the scorer loads and the hash plan.md pins; one for every file outside the "
                        "standard library")
    p.add_argument("--bars", required=True, help="bars.json, written before the first check")
    p.add_argument("--ledger", required=True, help=f"<dir>/{receipt.LEDGER_NAME}, in a folder above the scorer")
    p.add_argument("--holdout", help="a labeled set no scorer edit has seen; opened once, after every other gate passes")
    p.add_argument("--produced-by", action="append", default=[], metavar="ROLE=PATH",
                   help="for a .jsonl scorer: wrapper=PATH and prompt=PATH, the files that made the outputs")
    p.add_argument("--panel", help="panel.json, for rows whose source is panel")
    return p.parse_args(argv)


def run(a, rec, out, fails):
    ledger = pathlib.Path(a.ledger).resolve()
    if ledger.name != receipt.LEDGER_NAME or not ledger.parent.is_dir():
        raise InputError(f"--ledger {a.ledger}: name it <dir>/{receipt.LEDGER_NAME} in a folder that exists")
    try:
        ledger_lines = receipt.read_ledger(ledger)
    except receipt.ReceiptError as e:
        raise InputError(str(e))
    rec["ledger_ok"] = True

    def key(path):
        return receipt.rel(path, ledger)

    bars, skips = load_bars(a.bars)
    rec["bars"] = {"path": key(a.bars), "sha256": sha256_of(a.bars), "values": bars}
    rows = load_labeled(a.labeled, bars)
    rec["set"] = {"path": key(a.labeled), "sha256": sha256_of(a.labeled), "rows": len(rows),
                  "by_source": dict(collections.Counter(r["source"] for r in rows))}
    rec["attempt"] = 1 + sum(r["set"]["sha256"] == rec["set"]["sha256"] for _, r in receipt.scored_checks(ledger_lines))
    if "arm" in rows[0] and bars["max_arm_gap"] is None:
        raise InputError("rows carry 'arm': state max_arm_gap in bars.json")
    if not a.panel and any(r["source"] == "panel" or "votes" in r for r in rows):
        raise InputError("rows carry panel labels or votes: give --panel panel.json")

    out.append(f"labeled set {a.labeled}  rows {len(rows)}  sha256 {rec['set']['sha256']}  "
               f"attempt {rec['attempt']} on these bytes")
    out.append(f"bars {a.bars}  sha256 {rec['bars']['sha256']}")
    out.append(f"bars: false fail <= {bars['max_false_fail']:.1%}, false pass <= {bars['max_false_pass']:.1%}, "
               f"rows per form and class >= {bars['min_rows']}, unscorable rows >= {bars['min_unscorable']}"
               + (f", arm gap <= {bars['max_arm_gap']:.1%}" if bars["max_arm_gap"] is not None else "")
               + f", anchors full >= {bars['anchor_gates']['full_min']}, none <= {bars['anchor_gates']['none_max']}")
    for (form, cls), reason in sorted(skips.items()):
        out.append(f"skipped {form}/{cls}: {reason}")

    # ---- the scorer and its closure
    outputs = a.scorer.endswith(".jsonl")
    if outputs:
        entry_path = pathlib.Path(a.scorer).resolve()
        rec["scorer"] = {"kind": "outputs", "entry": key(entry_path), "path": key(entry_path), "func": None}
    else:
        entry_path, func = split_spec(a.scorer)
        rec["scorer"] = {"kind": "callable", "entry": f"{key(entry_path)}:{func}", "path": key(entry_path), "func": func}

    mutants = {}
    for m in a.mutant:
        direction, _, spec = m.partition("=")
        if direction not in DIRECTIONS or not spec or direction in mutants:
            raise InputError(f"--mutant {m!r}: give strict=SPEC and lenient=SPEC, one each")
        if spec.endswith(".jsonl") != outputs:
            raise InputError(f"--mutant {m!r}: a mutant takes the scorer's form, file.py:func or file.jsonl")
        mutants[direction] = (spec, pathlib.Path(spec).resolve() if outputs else split_spec(spec)[0])
    if set(mutants) != set(DIRECTIONS):
        raise InputError("--mutant: both strict=SPEC and lenient=SPEC are required")
    shas = {"scorer": sha256_of(entry_path), **{d: sha256_of(p) for d, (_, p) in mutants.items()}}
    if None in shas.values() or len(set(shas.values())) != 3:
        raise InputError("the scorer and the two mutants must be three files with three different sha256: "
                         + ", ".join(f"{k} {str(v)[:12]}" for k, v in shas.items()))

    holdout = None
    if a.holdout:
        if outputs:
            raise InputError("--holdout needs a file.py:func scorer; an outputs file cannot score rows it has not seen")
        holdout = load_labeled(a.holdout, bars)
        rec["holdout"] = {"path": key(a.holdout), "sha256": sha256_of(a.holdout), "rows": len(holdout), "opened": False}
        if rec["holdout"]["sha256"] == rec["set"]["sha256"]:
            raise InputError("--holdout is the labeled set")

    verdicts, files = verdicts_from(a.scorer, rows)
    closure = {f: sha256_of(f) for f in files}
    pinned = {}
    for pin in a.pin:
        path, _, want = pin.rpartition("=")
        if not path or not pathlib.Path(path).is_file():
            raise InputError(f"--pin {pin!r}: write PATH=SHA256 for a file that exists")
        got = sha256_of(path)
        pinned[pathlib.Path(path).resolve()] = got
        out.append(f"pin {path}  {got}")
        if got != want.strip().lower():
            fails.append(f"hash: {path} is {got}, pinned {want}")
    produced = {}
    for item in a.produced_by:
        role, _, path = item.partition("=")
        if role not in ("wrapper", "prompt") or not pathlib.Path(path).is_file():
            raise InputError(f"--produced-by {item!r}: write wrapper=PATH or prompt=PATH for a file that exists")
        produced[role] = pathlib.Path(path).resolve()
        out.append(f"produced by {role} {path}  {sha256_of(path)}")
    if outputs:
        if set(produced) != {"wrapper", "prompt"}:
            raise InputError("a .jsonl scorer needs --produced-by wrapper=PATH and --produced-by prompt=PATH")
        if entry_path in produced.values() or produced["wrapper"] == produced["prompt"] or \
                pathlib.Path(a.labeled).resolve() in produced.values():
            raise InputError("--produced-by: the wrapper and the prompt are two files, neither the outputs nor the set")
        closure[entry_path] = sha256_of(entry_path)
        closure.update({p: sha256_of(p) for p in produced.values()})
        rec["scorer"]["produced_by"] = {role: key(p) for role, p in produced.items()}
        rec["guard"] = None
    else:
        if produced:
            raise InputError("--produced-by goes with a .jsonl scorer")
        closure[RECEIPT_PY] = sha256_of(RECEIPT_PY)
        for f in sorted(closure):
            if f != RECEIPT_PY and f not in pinned:
                fails.append(f"hash: {f} is loaded by the scorer and has no --pin")
        guards = {f: has_guard(f) for f in sorted(files) if is_local(f)}
        rec["guard"] = {"present": all(guards.values()), "files": {key(f): g for f, g in guards.items()}}
        for f, g in guards.items():
            if not g:
                fails.append(f"guard: {f} lacks the receipt.require(__file__) line before its first def; "
                             "no receipt for a scorer that runs unchecked")
                continue
            try:
                found = receipt.find_ledger(f) if ledger.is_file() else next(
                    (d / receipt.LEDGER_NAME for d in f.parents
                     if (d / receipt.LEDGER_NAME).is_file() or d == ledger.parent), None)
            except receipt.ReceiptError:
                found = None
            if found != ledger:
                fails.append(f"ledger: {f} would look for its receipt in {found}, not {ledger}; put the ledger "
                             "in a folder above every scorer file, with no other ledger between")
    closure.update(pinned)
    rec["closure"] = {key(f): h for f, h in sorted(closure.items())}
    rec["closure_sha256"] = receipt.closure_sha(rec["closure"])
    out.append(f"closure {rec['closure_sha256']}")
    for k, h in rec["closure"].items():
        out.append(f"  {h}  {k}")

    # ---- amend before edit
    prior = receipt.scored_checks(ledger_lines, rec["scorer"]["entry"])
    rec["mutants"] = [{"direction": d, "spec": spec, "path": key(p), "file_sha256": shas[d], "catches": []}
                      for d, (spec, p) in sorted(mutants.items())]
    if prior:
        last_sha, last = prior[-1]
        after = [i for i, (sha, _) in enumerate(ledger_lines) if sha == last_sha][0]
        amends = [(sha, r) for sha, r in ledger_lines[after + 1:] if r.get("kind") == "amend"]
        if amends:
            rec["amend"] = amends[-1][0]
            rec["order_slip"] = any(not r.get("in_order") for _, r in amends)
        else:
            rec["order_slip"] = bool(last.get("order_slip")) or receipt.state_of(last) != receipt.state_of(rec)
        if rec["order_slip"]:
            out.append("ORDER SLIP: the scorer, a mutant, the set or the bars changed after the last check with no "
                       "amendment before the edit")
            fails.append("order: an edit came before its amendment; write the amendment, run receipt.py amend, "
                         "then rerun this check")

    # ---- panel
    mutant_runs = {d: verdicts_from(spec, rows) for d, (spec, _) in sorted(mutants.items())}
    split = set()
    if a.panel:
        closures = {"scorer": closure, **{f"{d} mutant": {f: sha256_of(f) for f in mutant_runs[d][1]} for d in mutant_runs}}
        lines, panel_fails, split, panel_sha = check_panel(a.panel, rows, bars, ledger_lines, closures)
        rec["panel"] = {"path": key(a.panel), "sha256": panel_sha, "split": sorted(split)}
        out += lines
        fails += panel_fails
    gated = [r for r in rows if r["id"] not in split]

    # ---- gates
    fails += set_gates(gated, bars, skips)
    lines, scorer_fails, scorer_rate_gates = score_gates(gated, verdicts, bars)
    out.append(f"\nscorer {a.scorer}")
    out += lines
    fails += scorer_fails

    for m in rec["mutants"]:
        _, _, gates = score_gates(gated, mutant_runs[m["direction"]][0], bars)
        m["catches"] = mutant_catches(m["direction"], scorer_rate_gates, gates)
        spec = mutants[m["direction"]][0]
        if m["catches"]:
            out.append(f"mutant {m['direction']} {spec}: caught by {len(m['catches'])} gates")
            out += [f"  catch: {c}" for c in m["catches"]]
        else:
            out.append(f"mutant {m['direction']} {spec}: NOT caught")
            fails.append(f"mutant: {m['direction']} {spec} trips no {DIRECTIONS[m['direction']][1]} rate gate that the "
                         f"scorer passes, by {MUTANT_MARGIN_ROWS} rows or more; the labeled set cannot see that break")

    # ---- holdout: opened once, and only when everything else passed
    if holdout is not None:
        h = rec["holdout"]
        out.append(f"\nholdout {a.holdout}  rows {h['rows']}  sha256 {h['sha256']}")
        reason = None
        used = [sha for sha, r in receipt.scored_checks(ledger_lines)
                if (r.get("holdout") or {}).get("sha256") == h["sha256"] and r["holdout"].get("opened")]
        # Sealed: a seal or check line names these bytes before any line shows this scorer version.
        sealed_at = receipt.first_holdout_line(ledger_lines, h["sha256"])
        version_at = receipt.first_closure_line(ledger_lines, rec["closure_sha256"])
        main_ids = {r["id"] for r in rows}
        main_answers = {(r["form"], r["answer"], json.dumps(r["expected"], sort_keys=True)) for r in rows}
        shared = [r["id"] for r in holdout if r["id"] in main_ids or r["class"] != UNSCORABLE and
                  (r["form"], r["answer"], json.dumps(r["expected"], sort_keys=True)) in main_answers]
        missing = sorted(HOLDOUT_MUST_HOLD - {r["class"] for r in holdout})
        if len(used) >= HOLDOUT_USES_PER_SCORER_VERSION:
            reason = f"check {used[0][:12]} already opened these bytes; a holdout is read once. Have a new one written"
        elif sealed_at is None:
            reason = ("no earlier ledger line names these bytes; run receipt.py seal --holdout before this "
                      "scorer version first reaches the ledger")
        elif version_at is not None and version_at <= sealed_at:
            reason = (f"ledger line {version_at + 1} shows this scorer version and the holdout first appears on "
                      f"line {sealed_at + 1}, so it was not sealed before the scorer version")
        elif shared:
            reason = f"{len(shared)} rows repeat the labeled set, first {shared[:3]}"
        elif missing:
            reason = f"it holds no rows of {missing}"
        if reason:
            fails.append(f"holdout: refused, {reason}")
        elif fails:
            out.append("holdout not opened: a gate above failed, and these bytes stay unseen")
        else:
            h["opened"] = True
            hv, _ = verdicts_from(a.scorer, holdout)
            lines, hfails, _ = score_gates(holdout, hv, bars, arm_gate=False, baseline=False)
            out += lines
            fails += [f"holdout {f}" for f in hfails]
            if hfails:
                out.append("the holdout is spent: a recheck after any scorer edit needs a new one")


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    rec = {"kind": "check", "time": receipt.now(), "checker_sha256": sha256_of(__file__),
           "receipt_py_sha256": sha256_of(RECEIPT_PY), "argv": argv, "exit": None, "failed_gates": [],
           "scorer": None, "closure": {}, "closure_sha256": None, "guard": None, "mutants": [], "set": None,
           "holdout": None, "panel": None, "bars": None, "attempt": None, "amend": None, "order_slip": False}
    out, fails, error = [], [], None
    try:
        a = parse_args(argv)
        ledger_arg = a.ledger
    except SystemExit as e:
        if not e.code:
            raise
        ledger_arg = argv[argv.index("--ledger") + 1] if "--ledger" in argv[:-1] else None
        error = "bad arguments"
    if error is None:
        try:
            run(a, rec, out, fails)
        except InputError as e:
            error = str(e)
    print("\n".join(out))
    if error is None:
        print()
        for f in fails:
            print(f"FAIL {f}")
        print(f"RESULT: {'FAIL, ' + str(len(fails)) + ' gates' if fails else 'PASS'}")
        rec["exit"] = 1 if fails else 0
        rec["failed_gates"] = fails
    else:
        print(f"INPUT ERROR: {error}", file=sys.stderr)
        rec["exit"], rec["error"] = 2, error
    ledger_ok = rec.pop("ledger_ok", False)
    if ledger_arg and (ledger_ok or (pathlib.Path(ledger_arg).name == receipt.LEDGER_NAME
                                     and pathlib.Path(ledger_arg).parent.is_dir())):
        try:
            sha = receipt.append(ledger_arg, rec)
            print(f"ledger line {sha}" + (f"\nRECEIPT {sha}" if rec["exit"] == 0 else ""))
        except receipt.ReceiptError as e:
            print(f"LEDGER NOT WRITTEN: {e}", file=sys.stderr)
    return rec["exit"]


if __name__ == "__main__":
    sys.exit(main())
