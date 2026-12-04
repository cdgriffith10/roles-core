#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Anonymize CSV, JSONL and JSON files against a private entity key.

  anonymize.py init  --key KEY
  anonymize.py add   --key KEY --type client --name "Name" [--alias A ...] [--note N]
  anonymize.py add   --key KEY --entity client_01 --alias A [--alias B ...]
  anonymize.py run   --config CFG --in RAW --out OUT [--key KEY] [--report R]
                     [--review V | --no-review]
  anonymize.py check --key KEY --in FILE [--config CFG] [--names-only]

Exit codes
  0  clean; run renames the output into place
  1  a known name, or the salt, survived
  2  usage, config or key error, unsafe key location, or an unlisted field
  3  a residual identifier pattern (url, email, phone, mention, address, geo) survived
  4  the k-anonymity check failed
run writes the output only on exit 0 and writes the report on every exit.
Standard library only. Rules and reasons live in SKILL.md beside this file.
"""
from __future__ import annotations

import argparse
import contextlib
import csv
import datetime as dt
import fcntl
import hashlib
import hmac
import itertools
import json
import math
import os
import re
import secrets
import sys
import tempfile
import tomllib
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

EXIT_OK, EXIT_NAME, EXIT_USAGE, EXIT_RESIDUAL, EXIT_K = 0, 1, 2, 3, 4
KEY_FIELDS = ["entity_id", "type", "name", "aliases", "note", "added"]
SALT_ROW = "_salt"
TYPE_RE = re.compile(r"[a-z][a-z0-9]{0,15}")
ID_RE = re.compile(r"[a-z][a-z0-9]*_(?:\d{2,}|[0-9a-f]{16})")
SYNC_MARKERS = (
    "/library/mobile documents/", "/library/cloudstorage/", "/google drive/",
    "/googledrive", "/my drive/", "/dropbox/", "/onedrive", "/icloud drive/",
    "/box sync/",
)
TREATS = {"keep", "drop", "id", "redact", "coarsen"}
NORMALIZE = {"exact", "handle", "email", "phone", "text"}
COARSEN_TO = {"date", "hour", "week", "month", "year", "weekday", "hour_of_day",
              "bins", "log10", "sig", "prefix", "map"}
RESIDUAL_KINDS = {"url", "email", "phone", "mention", "address", "geo"}
CONFIG_KEYS = {"namespace", "key_file", "format", "unlisted", "k", "k_entity",
               "quasi_identifiers", "csv_skip_prefix", "tz", "entity_lists",
               "small_cells", "fields"}
SPEC_KEYS = {"treat", "type", "normalize", "to", "edges", "digits", "n", "map",
             "default", "allow_residual"}

# ---------------------------------------------------------------- patterns
DROP_CHARS = set("​‌‍⁠﻿­᠎")
TAG_RE = re.compile(
    r"\[(?:url(?::[a-z][a-z0-9]*_[0-9a-f]+)?|email|phone|address|geo|[a-z][a-z0-9]*_[0-9a-f]+)\]")
URL_RE = re.compile(r"(?i)\b(?:[a-z][a-z0-9+.-]*://|www\.)[^\s<>\"'\[\]]+")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
MENTION_RE = re.compile(r"(?<![\w@./])@([A-Za-z0-9_](?:[A-Za-z0-9_.]{0,28}[A-Za-z0-9_])?)")
TLDS = ("com|net|org|co|io|ai|app|biz|info|ca|uk|au|mx|nz|ie|shop|store|cafe|coffee|"
        "tea|art|studio|design|online|site|xyz|dev|tv|fm|ly|gg|life|live|blog|page|link|"
        "club|food|menu|bar|restaurant|bakery|boutique|salon|beauty|fitness|health|"
        "clinic|law|edu|gov|events|photography|media|agency|marketing|tutoring|academy")
DOMAIN_RE = re.compile(
    rf"(?i)(?<![\w@.-])(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+(?:{TLDS})\b(?:/[^\s<>\"']*)?")
PHONE_RE = re.compile(
    r"(?<![\w+])(?:\+?1[\s.-]?)?(?:\(\d{3}\)|\d{3})[\s.-]?\d{3}[\s.-]?\d{4}(?!\w)"
    r"|(?<![\w+])\+\d{1,3}(?:[\s.-]?\d){7,13}(?!\w)")
STREET = (r"(?i:st|street|ave|avenue|rd|road|blvd|boulevard|dr|drive|ln|lane|way|ct|court|"
          r"pl|place|pkwy|parkway|hwy|highway|ter|terrace|cir|circle|trl|trail|sq|square)")
ADDRESS_RE = re.compile(
    rf"\b\d{{1,6}}[A-Za-z]?\s+(?:[NSEW]\.?\s+)?(?:[A-Z0-9][\w'.-]*\s+){{0,3}}"
    rf"[A-Z0-9][\w'.-]*\s+{STREET}\b\.?"
    rf"(?:,?\s*(?:#|(?i:apt|suite|ste|unit)\.?)\s*[\w-]+)?"
    rf"|\b(?i:p\.?\s?o\.?\s+box)\s+\d+")
GEO_RE = re.compile(
    r"(?<![\w.-])-?\d{1,2}\.\d{3,}\u00b0?\s*[NS]?(?:\s*,\s*|\s+)"
    r"(?:(?i:lon|lng|long|longitude)\s*[:=]?\s*)?-?\d{1,3}\.\d{3,}\u00b0?\s*[EW]?(?![\w.])")
NUMERIC_RE = re.compile(r"[-+]?[\d,]*\.?\d+(?:[eE][-+]?\d+)?")
TRAIL_PUNCT = ".,;:!?)"
CAP_RE = re.compile(r"\b[A-Z][a-z][\w'-]*(?:[ ]+[A-Z][a-z][\w'-]*)*")
HASHTAG_RE = re.compile(r"(?<![\w#])#(\w+)")
CAP_STOP = set("""The A An I We Our You Your This That These Those It Its My Me He She They
Their There Here What When Where Why How Who And But Or So If Then Now New Come Get Try
Thank Thanks Happy Hello Hi Hey Today Tomorrow Tonight Monday Tuesday Wednesday Thursday
Friday Saturday Sunday January February March April May June July August September October
November December Fall Spring Summer Winter Christmas Halloween Thanksgiving Easter Link
Bio DM Free Open Closed Order Shop Book Visit Follow Tag Share Like Comment Save""".split())


class UsageError(Exception):
    """A config, key or usage problem: exit 2."""


DROP = object()


# ---------------------------------------------------------------- folding
def fold(s: str, lower: bool = True) -> tuple[str, list[int]]:
    """NFKD, strip marks and zero-width characters, lowercase.

    Returns the folded string and, for each folded character, the index of
    the original character it came from."""
    out: list[str] = []
    idx: list[int] = []
    for i, ch in enumerate(s):
        if ch in DROP_CHARS:
            continue
        for c in unicodedata.normalize("NFKD", ch):
            if unicodedata.combining(c):
                continue
            for c2 in (c.lower() if lower else c):
                if not unicodedata.combining(c2):
                    out.append(c2)
                    idx.append(i)
    return "".join(out), idx


def fold_str(s: str, lower: bool = True) -> str:
    return fold(s, lower)[0]


def compact(s: str, lower: bool = True) -> str:
    return "".join(c for c in fold_str(s, lower) if c.isalnum())


def outside_tags(text: str, fn) -> str:
    parts, pos = [], 0
    for m in TAG_RE.finditer(text):
        if m.start() > pos:
            parts.append(fn(text[pos:m.start()]))
        parts.append(m.group(0))
        pos = m.end()
    if pos < len(text):
        parts.append(fn(text[pos:]))
    return "".join(parts)


def segments_outside_tags(text: str):
    pos = 0
    for m in TAG_RE.finditer(text):
        if m.start() > pos:
            yield text[pos:m.start()]
        pos = m.end()
    if pos < len(text):
        yield text[pos:]


def normalize_value(v, mode: str) -> str:
    s = str(v).strip()
    if mode == "exact":
        return s
    if mode == "handle":
        return unicodedata.normalize("NFKC", s).strip().lstrip("@").lower()
    if mode == "email":
        return unicodedata.normalize("NFKC", s).strip().lower()
    if mode == "phone":
        d = re.sub(r"\D", "", s)
        return d[1:] if len(d) == 11 and d.startswith("1") else d
    if mode == "text":
        return " ".join(fold_str(s).split())
    raise UsageError(f"unknown normalize mode {mode!r}")


def term_kind(t: str) -> str:
    if t.startswith("="):
        return "cs"
    if EMAIL_RE.fullmatch(t):
        return "email"
    if re.fullmatch(r"[\d\s().+-]+", t) and len(re.sub(r"\D", "", t)) >= 7:
        return "phone"
    return "ci"


# ---------------------------------------------------------------- files
def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def atomic_write_text(path: Path, text: str, mode: int = 0o600) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        os.fchmod(fd, mode)
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    except BaseException:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(tmp)
        raise


def default_file_mode() -> int:
    old = os.umask(0)
    os.umask(old)
    return 0o666 & ~old


def location_problems(path: Path, out_dir: Path | None = None) -> list[str]:
    """Reasons a private file (key, entity list, review) must not live here."""
    p = path.expanduser().resolve()
    low = str(p).lower() + "/"
    probs = []
    for marker in SYNC_MARKERS:
        if marker in low:
            probs.append(f"it sits in a synced folder ({marker.strip('/')})")
            break
    claude_dir = (Path.home() / ".claude").resolve()
    if p == claude_dir or claude_dir in p.parents:
        probs.append("it sits under ~/.claude, which harness-sync mirrors and commits")
    for parent in p.parents:
        if (parent / ".git").exists():
            probs.append(f"it sits inside a git work tree ({parent})")
            break
    if out_dir is not None:
        od = out_dir.expanduser().resolve()
        if p == od or od in p.parents:
            probs.append("it sits inside the output directory")
    return probs


@contextlib.contextmanager
def key_lock(key_path: Path):
    lock = key_path.with_name(key_path.name + ".lock")
    fd = os.open(lock, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)


# ---------------------------------------------------------------- key
class Entity:
    __slots__ = ("id", "type", "name", "aliases", "note", "added", "source")

    def __init__(self, eid, etype, name, aliases=(), note="", added="", source="key"):
        self.id, self.type, self.name = eid, etype, name
        self.aliases = [a for a in aliases if a]
        self.note, self.added, self.source = note, added, source

    def terms(self) -> list[str]:
        return [self.name, *self.aliases]


class Key:
    def __init__(self, path: Path, salt: bytes, entities: list[Entity]):
        self.path, self.salt, self.entities = path, salt, entities

    @property
    def fingerprint(self) -> str:
        return hmac.new(self.salt, b"anonymize-fingerprint", hashlib.sha256).hexdigest()[:12]

    @classmethod
    def load(cls, path: Path, require_private: bool = True) -> "Key":
        path = path.expanduser()
        if not path.exists():
            raise UsageError(f"key file not found: {path} (create it with: init --key {path})")
        if require_private:
            mode = path.stat().st_mode & 0o777
            if mode & 0o077:
                raise UsageError(f"key file mode is {mode:o}; run: chmod 600 {path}")
            probs = location_problems(path)
            if probs:
                raise UsageError("refusing the key file: " + "; ".join(probs))
        salt, entities = None, []
        with open(path, encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            if reader.fieldnames != KEY_FIELDS:
                raise UsageError(f"key file header must be {','.join(KEY_FIELDS)}")
            for row in reader:
                if row["entity_id"] == SALT_ROW:
                    salt = bytes.fromhex(row["name"])
                    continue
                aliases = [a for a in (row["aliases"] or "").split("|") if a]
                entities.append(Entity(row["entity_id"], row["type"], row["name"], aliases,
                                       row["note"] or "", row["added"] or ""))
        if not salt or len(salt) < 16:
            raise UsageError("key file has no usable _salt row")
        return cls(path, salt, entities)

    def save(self) -> None:
        rows = [{"entity_id": SALT_ROW, "type": "", "name": self.salt.hex(),
                 "aliases": "", "note": "never copy this row", "added": ""}]
        for e in self.entities:
            rows.append({"entity_id": e.id, "type": e.type, "name": e.name,
                         "aliases": "|".join(e.aliases), "note": e.note, "added": e.added})
        buf = _csv_text(KEY_FIELDS, rows)
        atomic_write_text(self.path, buf, 0o600)


def _csv_text(fields, rows) -> str:
    import io
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=fields, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def hash_id(salt: bytes, etype: str, normalized: str) -> str:
    digest = hmac.new(salt, f"{etype}\x1f{normalized}".encode(), hashlib.sha256).hexdigest()
    return f"{etype}_{digest[:16]}"


# ---------------------------------------------------------------- matcher
class Matcher:
    """Finds registered names in text, however they are spelled or spaced."""

    def __init__(self, entities: list[Entity]):
        self.ci: dict[str, str] = {}
        self.cs: dict[str, str] = {}
        self.email: dict[str, str] = {}
        self.phone: dict[str, str] = {}
        self.conflicts = 0
        ci_pats: dict[str, int] = {}
        cs_pats: dict[str, int] = {}
        for e in entities:
            for raw in e.terms():
                t = raw.strip()
                if not t:
                    continue
                kind = term_kind(t)
                if kind == "email":
                    table, k = self.email, t.lower()
                elif kind == "phone":
                    table, k = self.phone, normalize_value(t, "phone")
                elif kind == "cs":
                    table, k = self.cs, compact(t[1:], lower=False)
                else:
                    table, k = self.ci, compact(t.lstrip("@"))
                if not k:
                    continue
                if k in table and table[k] != e.id:
                    self.conflicts += 1
                    continue
                table[k] = e.id
                if kind in ("ci", "cs"):
                    body = t[1:] if kind == "cs" else t.lstrip("@")
                    # Long names tolerate separators between letters (J-u-n-i-p-e-r);
                    # short ones only between words, to spare ordinary text.
                    if len(k) >= 8:
                        units = list(k)
                    else:
                        units = [w for w in re.split(r"[\W_]+", fold_str(body, kind == "ci")) if w]
                    if units:
                        pats = ci_pats if kind == "ci" else cs_pats
                        pats[r"[\W_]*".join(map(re.escape, units))] = len(k)
        self.rx_ci = self._alternation(ci_pats)
        self.rx_cs = self._alternation(cs_pats)
        longs = sorted((k for k in self.ci if len(k) >= 8), key=len, reverse=True)
        meds = sorted((k for k in self.ci if 4 <= len(k) < 8), key=len, reverse=True)
        self.rx_long = re.compile("|".join(map(re.escape, longs))) if longs else None
        self.rx_med = re.compile("|".join(map(re.escape, meds))) if meds else None

    @staticmethod
    def _alternation(pats: dict[str, int]):
        if not pats:
            return None
        body = "|".join(sorted(pats, key=lambda p: (-pats[p], p)))
        return re.compile(rf"(?<![^\W_])(?:{body})(?![^\W_])")

    def in_compact(self, c: str, special: bool) -> str | None:
        if self.rx_long:
            m = self.rx_long.search(c)
            if m:
                return self.ci[m.group(0)]
        if special and self.rx_med:
            m = self.rx_med.search(c)
            if m:
                return self.ci[m.group(0)]
        return None

    @staticmethod
    def is_special(tok: str) -> bool:
        return (tok.lstrip("([{\"'").startswith(("#", "@")) or "://" in tok
                or "www." in tok.lower() or re.search(r"[A-Za-z0-9]\.[A-Za-z]{2,}", tok) is not None)

    def token_hit(self, tok: str) -> str | None:
        c = compact(tok)
        if len(c) < 4:
            return None
        return self.in_compact(c, self.is_special(tok))

    def alias_hits(self, seg: str):
        """Yield (start, end, entity_id) spans in seg for Pass A matches."""
        for rx, lower, table in ((self.rx_cs, False, self.cs), (self.rx_ci, True, self.ci)):
            if rx is None or not seg:
                continue
            f, idx = fold(seg, lower)
            for m in rx.finditer(f):
                eid = table.get(compact(m.group(0), lower))
                if eid is None or m.end() == m.start():
                    continue
                s, e = idx[m.start()], idx[m.end() - 1] + 1
                while e < len(seg) and (unicodedata.combining(seg[e]) or seg[e] in DROP_CHARS):
                    e += 1
                yield s, e, eid

    def names_in(self, text: str) -> list[str]:
        hits = []
        for seg in segments_outside_tags(text):
            hits.extend(eid for _, _, eid in self.alias_hits(seg))
            for tok in seg.split():
                eid = self.token_hit(tok)
                if eid:
                    hits.append(eid)
        return hits


def residuals_in(text: str, allow=()) -> set[str]:
    kinds = set()
    numeric = NUMERIC_RE.fullmatch(text.strip()) is not None
    for seg in segments_outside_tags(text):
        if "url" not in allow and (URL_RE.search(seg) or DOMAIN_RE.search(seg)):
            kinds.add("url")
        if "email" not in allow and EMAIL_RE.search(seg):
            kinds.add("email")
        if "mention" not in allow and MENTION_RE.search(seg):
            kinds.add("mention")
        if "phone" not in allow and not numeric and PHONE_RE.search(seg):
            kinds.add("phone")
        if "address" not in allow and ADDRESS_RE.search(seg):
            kinds.add("address")
        if "geo" not in allow and GEO_RE.search(seg):
            kinds.add("geo")
    return kinds


# ---------------------------------------------------------------- anonymizer
class CollisionError(UsageError):
    pass


class Anonymizer:
    def __init__(self, key: Key, entities: list[Entity]):
        self.key = key
        self.m = Matcher(entities)
        self.salt_hex = key.salt.hex()
        self.redactions: Counter = Counter()
        self.entity_hits: Counter = Counter()
        self.seen: dict[str, str] = {}
        self.mentions: Counter = Counter()      # (raw handle, id) -> n, private review only
        self.capitalized: Counter = Counter()   # private review only
        self.hashtags: Counter = Counter()      # private review only

    # -- ids
    def registered(self, n: str, mode: str) -> str | None:
        if mode == "email":
            return self.m.email.get(n)
        if mode == "phone":
            return self.m.phone.get(n)
        if mode in ("handle", "text"):
            return self.m.ci.get(compact(n))
        return None

    def pseudonym(self, etype: str, value, mode: str) -> tuple[str, bool]:
        n = normalize_value(value, mode)
        if n == "":
            return "", False
        eid = self.registered(n, mode)
        if eid:
            return eid, True
        pid = hash_id(self.key.salt, etype, n)
        prev = self.seen.setdefault(pid, n)
        if prev != n:
            raise CollisionError(f"hash collision on {pid}; rotate the salt and rebuild")
        return pid, False

    # -- free text
    def redact(self, text: str) -> str:
        t = URL_RE.sub(self._url, text)
        t = outside_tags(t, lambda s: EMAIL_RE.sub(self._tag("email"), s))
        t = outside_tags(t, lambda s: MENTION_RE.sub(self._mention, s))
        t = outside_tags(t, lambda s: DOMAIN_RE.sub(self._url, s))
        t = outside_tags(t, lambda s: GEO_RE.sub(self._tag("geo"), s))
        t = outside_tags(t, lambda s: PHONE_RE.sub(self._tag("phone"), s))
        t = outside_tags(t, lambda s: ADDRESS_RE.sub(self._tag("address"), s))
        t = outside_tags(t, self._pass_a)
        t = outside_tags(t, self._pass_b)
        return t

    def _tag(self, kind: str):
        def sub(_m):
            self.redactions[kind] += 1
            return f"[{kind}]"
        return sub

    def _url(self, m) -> str:
        raw = m.group(0)
        core = raw.rstrip(TRAIL_PUNCT)
        tail = raw[len(core):]
        try:
            parts = urlsplit(core if "://" in core else "http://" + core)
            where = (parts.hostname or "") + parts.path
        except ValueError:
            where = core
        eid = self.m.in_compact(compact(where), special=True)
        self.redactions["url"] += 1
        if eid:
            self.entity_hits[eid] += 1
            return f"[url:{eid}]{tail}"
        return f"[url]{tail}"

    def _mention(self, m) -> str:
        raw = m.group(1)
        handle = raw.rstrip(".")
        tail = raw[len(handle):]
        pid, registered = self.pseudonym("acct", handle, "handle")
        if registered:
            self.redactions["mention_registered"] += 1
            self.entity_hits[pid] += 1
        else:
            self.redactions["mention_hashed"] += 1
            self.mentions[(handle.lower(), pid)] += 1
        return f"[{pid}]{tail}"

    def _pass_a(self, seg: str) -> str:
        out, pos = [], 0
        for s, e, eid in sorted(self.m.alias_hits(seg)):
            if s < pos:
                continue
            out.append(seg[pos:s])
            out.append(f"[{eid}]")
            pos = e
            self.redactions["name"] += 1
            self.entity_hits[eid] += 1
        out.append(seg[pos:])
        return "".join(out)

    def _pass_b(self, seg: str) -> str:
        def sub(m):
            tok = m.group(0)
            eid = self.m.token_hit(tok)
            if eid is None:
                return tok
            lead = re.match(r"[(\[{\"']*[#@]?", tok).group(0)
            trail = re.search(r"[.,!?;:)\]}\"']*$", tok).group(0)
            self.redactions["name_in_token"] += 1
            self.entity_hits[eid] += 1
            return f"{lead}[{eid}]{trail}"
        return re.sub(r"\S+", sub, seg)

    def scrub(self, text: str) -> str:
        """Take names, emails and phones out of a label or message; counters stay put."""
        saved = (self.redactions.copy(), self.entity_hits.copy())
        t = outside_tags(text, lambda s: EMAIL_RE.sub("[email]", s))
        t = outside_tags(t, lambda s: PHONE_RE.sub("[phone]", s))
        t = outside_tags(t, self._pass_a)
        t = outside_tags(t, self._pass_b)
        self.redactions, self.entity_hits = saved
        return t

    def note_review(self, redacted: str) -> None:
        for m in CAP_RE.finditer(redacted):
            phrase = m.group(0)
            if " " not in phrase:
                if phrase in CAP_STOP:
                    continue
                before = redacted[:m.start()].rstrip()
                if not before or before[-1] in ".!?\n:":
                    continue
            self.capitalized[phrase] += 1
        for m in HASHTAG_RE.finditer(redacted):
            self.hashtags[m.group(1).lower()] += 1


# ---------------------------------------------------------------- coarsening
def parse_dt(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        x = float(v)
        return dt.datetime.fromtimestamp(x / 1000 if x > 1e11 else x, dt.timezone.utc)
    s = str(v).strip()
    if s.isdigit() and len(s) in (10, 13):
        return parse_dt(int(s))
    try:
        return dt.datetime.fromisoformat(s[:-1] + "+00:00" if s.endswith("Z") else s)
    except ValueError:
        pass
    for fmt in ("%Y%m%d", "%m/%d/%Y %H:%M:%S", "%m/%d/%Y %H:%M", "%m/%d/%Y", "%m/%d/%y",
                "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%d %H:%M:%S %z", "%b %d, %Y"):
        try:
            return dt.datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


def parse_num(v):
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = str(v).strip().replace(",", "").replace("$", "")
    try:
        return float(s)
    except ValueError:
        return None


def _num_out(x: float):
    return int(x) if float(x).is_integer() else x


def _fmt_edge(x) -> str:
    return str(_num_out(float(x)))


def coarsen(value, spec: dict, tz):
    """Return (new_value, ok). ok is False when the value would not parse."""
    to = spec["to"]
    if value is None or value == "":
        return value, True
    if to in ("date", "hour", "week", "month", "year", "weekday", "hour_of_day"):
        d = parse_dt(value)
        if d is None:
            return None, False
        if d.tzinfo is not None and tz is not None:
            d = d.astimezone(tz)
        if to == "date":
            return d.date().isoformat(), True
        if to == "hour":
            return d.strftime("%Y-%m-%d %H:00"), True
        if to == "week":
            y, w, _ = d.isocalendar()
            return f"{y}-W{w:02d}", True
        if to == "month":
            return d.strftime("%Y-%m"), True
        if to == "year":
            return str(d.year), True
        if to == "weekday":
            return d.strftime("%a"), True
        return f"{d.hour:02d}", True
    if to in ("bins", "log10", "sig"):
        x = parse_num(value)
        if x is None or math.isnan(x):
            return None, False
        if to == "bins":
            edges = spec["edges"]
            if x < edges[0]:
                return f"<{_fmt_edge(edges[0])}", True
            for lo, hi in zip(edges, edges[1:]):
                if lo <= x < hi:
                    return f"{_fmt_edge(lo)}-{_fmt_edge(hi)}", True
            return f">={_fmt_edge(edges[-1])}", True
        if x == 0:
            return 0, True
        sign = -1 if x < 0 else 1
        if to == "log10":
            return _num_out(sign * 10 ** math.floor(math.log10(abs(x)))), True
        digits = int(spec.get("digits", 2))
        return _num_out(round(x, -int(math.floor(math.log10(abs(x)))) + digits - 1)), True
    if to == "prefix":
        return str(value)[: int(spec["n"])], True
    if to == "map":
        return spec["map"].get(str(value), spec.get("default", "other")), True
    raise UsageError(f"unknown coarsen target {to!r}")


# ---------------------------------------------------------------- config
class Rule:
    __slots__ = ("name", "segs", "spec")

    def __init__(self, name, segs, spec):
        self.name, self.segs, self.spec = name, segs, spec

    @property
    def treat(self):
        return self.spec["treat"]


def load_config(path: Path) -> dict:
    try:
        if path.suffix.lower() == ".json":
            cfg = json.loads(path.read_text(encoding="utf-8"))
        else:
            with open(path, "rb") as f:
                cfg = tomllib.load(f)
    except FileNotFoundError:
        raise UsageError(f"config not found: {path}")
    except (tomllib.TOMLDecodeError, json.JSONDecodeError) as exc:
        raise UsageError(f"config does not parse: {exc}")
    unknown = set(cfg) - CONFIG_KEYS
    if unknown:
        raise UsageError(f"unknown config keys: {sorted(unknown)}")
    if cfg.get("unlisted", "fail") not in ("fail", "drop"):
        raise UsageError("unlisted must be 'fail' or 'drop'")
    k = cfg.get("k", 10)
    if not isinstance(k, int) or k < 2:
        raise UsageError("k must be an integer of 2 or more")
    fields = cfg.get("fields")
    if not isinstance(fields, dict) or not fields:
        raise UsageError("config needs a [fields] table naming every field")
    for name, spec in fields.items():
        validate_spec(name, spec)
    sc = cfg.get("small_cells")
    if sc is not None:
        if not isinstance(sc, dict) or "count" not in sc or not isinstance(sc.get("measures", []), list):
            raise UsageError("small_cells needs count = FIELD and measures = [FIELDS]")
    return cfg


def validate_spec(name: str, spec) -> None:
    if not isinstance(spec, dict) or spec.get("treat") not in TREATS:
        raise UsageError(f"field {name!r}: treat must be one of {sorted(TREATS)}")
    extra = set(spec) - SPEC_KEYS
    if extra:
        raise UsageError(f"field {name!r}: unknown keys {sorted(extra)}")
    t = spec["treat"]
    if t == "id":
        if not TYPE_RE.fullmatch(str(spec.get("type", ""))):
            raise UsageError(f"field {name!r}: id needs type = a short lowercase word")
        if spec.setdefault("normalize", "exact") not in NORMALIZE:
            raise UsageError(f"field {name!r}: normalize must be one of {sorted(NORMALIZE)}")
    if t == "coarsen":
        to = spec.get("to")
        if to not in COARSEN_TO:
            raise UsageError(f"field {name!r}: coarsen to must be one of {sorted(COARSEN_TO)}")
        if to == "bins":
            edges = spec.get("edges")
            if (not isinstance(edges, list) or len(edges) < 1
                    or any(not isinstance(e, (int, float)) for e in edges) or edges != sorted(edges)):
                raise UsageError(f"field {name!r}: bins needs ascending numeric edges")
        if to == "prefix" and not isinstance(spec.get("n"), int):
            raise UsageError(f"field {name!r}: prefix needs n = an integer")
        if to == "map" and not isinstance(spec.get("map"), dict):
            raise UsageError(f"field {name!r}: map needs a map table")
    allow = spec.get("allow_residual", [])
    if not isinstance(allow, list) or set(allow) - RESIDUAL_KINDS:
        raise UsageError(f"field {name!r}: allow_residual takes {sorted(RESIDUAL_KINDS)}")


def load_entity_lists(cfg: dict, key: Key) -> list[Entity]:
    out = []
    for i, el in enumerate(cfg.get("entity_lists", [])):
        try:
            p = Path(el["file"]).expanduser()
            etype, name_col = el["type"], el["name_column"]
        except (KeyError, TypeError):
            raise UsageError(f"entity_lists[{i}] needs file, type and name_column")
        if not TYPE_RE.fullmatch(etype):
            raise UsageError(f"entity_lists[{i}]: type must be a short lowercase word")
        if not p.is_absolute():
            p = key.path.parent / p
        probs = location_problems(p)
        if probs:
            raise UsageError(f"refusing entity list {p.name}: " + "; ".join(probs))
        if not p.exists():
            raise UsageError(f"entity list not found: {p}")
        alias_col = el.get("alias_column")
        with open(p, encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                name = (row.get(name_col) or "").strip()
                if not name:
                    continue
                aliases = [a.strip() for a in (row.get(alias_col) or "").split("|")] if alias_col else []
                out.append(Entity(hash_id(key.salt, etype, normalize_value(name, "text")),
                                  etype, name, aliases, source="list"))
    return out


# ---------------------------------------------------------------- run
def seg_match(rule_seg: str, path_seg: str) -> bool:
    return rule_seg == path_seg or (not rule_seg.endswith("[]")
                                    and re.sub(r"(\[\])+$", "", path_seg) == rule_seg)


class Job:
    def __init__(self, cfg: dict, anon: Anonymizer, fmt: str):
        self.cfg, self.anon, self.fmt = cfg, anon, fmt
        self.policy = cfg.get("unlisted", "fail")
        tzname = cfg.get("tz")
        try:
            self.tz = ZoneInfo(tzname) if tzname else None
        except Exception:
            raise UsageError(f"unknown tz {tzname!r}")
        self.rules = [Rule(n, tuple(n.split(".")) if fmt != "csv" else (n,), s)
                      for n, s in cfg["fields"].items()]
        self.by_column = {r.name: r for r in self.rules}
        self._cache: dict[tuple, Rule | None] = {}
        self._deeper: dict[tuple, bool] = {}
        self.field_stats: dict[str, Counter] = defaultdict(Counter)
        self.distinct: dict[str, set] = defaultdict(set)
        self.unlisted: set[str] = set()
        self.extra_cells = 0
        self.names: list[tuple[str, str, int]] = []
        self.residuals: list[tuple[str, str, int]] = []
        self.salt_leak = 0
        self.row = 0

    # -- label for the report: alias redaction keeps names out of paths
    def label(self, path: str) -> str:
        return self.anon.scrub(path) if path else "<root>"

    def rule_for(self, segs: tuple) -> Rule | None:
        if segs in self._cache:
            return self._cache[segs]
        best = None
        for r in self.rules:
            if len(r.segs) <= len(segs) and all(seg_match(a, b) for a, b in zip(r.segs, segs)):
                if best is None or len(r.segs) > len(best.segs):
                    best = r
        self._cache[segs] = best
        return best

    def has_deeper(self, segs: tuple) -> bool:
        if segs not in self._deeper:
            self._deeper[segs] = any(
                len(r.segs) > len(segs) and all(seg_match(a, b) for a, b in zip(r.segs, segs))
                for r in self.rules)
        return self._deeper[segs]

    # -- treatments
    def apply(self, rule: Rule, value):
        spec, st = rule.spec, self.field_stats[rule.name]
        st["values"] += 1
        t = spec["treat"]
        if t == "keep":
            return value
        if t == "drop":
            st["dropped"] += 1
            return DROP
        if t == "redact":
            if isinstance(value, str) and value:
                new = self.anon.redact(value)
                self.anon.note_review(new)
                if new != value:
                    st["changed"] += 1
                return new
            return value
        if t == "id":
            if value is None or value == "" or isinstance(value, (dict, list)):
                return value
            pid, registered = self.anon.pseudonym(spec["type"], value, spec["normalize"])
            st["changed"] += 1
            if registered:
                st["registered"] += 1
                self.anon.entity_hits[pid] += 1
            self.distinct[rule.name].add(pid)
            return pid
        new, ok = coarsen(value, spec, self.tz)
        if not ok:
            st["unparsed_blanked"] += 1
            return "" if self.fmt == "csv" else None
        if new != value:
            st["changed"] += 1
        if self.fmt == "csv" and new is not None:
            new = str(new)
        return new

    def walk(self, node, segs: tuple):
        rule = self.rule_for(segs) if segs else None
        if isinstance(node, (dict, list)):
            if rule is not None and rule.treat == "drop" and not self.has_deeper(segs):
                self.field_stats[rule.name]["dropped"] += 1
                return DROP
            if isinstance(node, dict):
                out = {}
                for k, v in node.items():
                    r = self.walk(v, segs + (str(k),))
                    if r is not DROP:
                        out[k] = r
            else:
                child = segs[:-1] + (segs[-1] + "[]",) if segs else ("[]",)
                out = [r for r in (self.walk(v, child) for v in node) if r is not DROP]
            if node and not out and (rule is None or rule.treat == "drop"):
                return DROP
            return out
        if rule is None:
            if node is None and segs and self.has_deeper(segs):
                return None
            self.unlisted.add(".".join(segs) or "<root>")
            return DROP
        return self.apply(rule, node)

    # -- checks on output
    def scan_value(self, text: str, path: str, rule: Rule | None, is_key: bool = False):
        if not text:
            return
        if self.anon.salt_hex in text.lower():
            self.salt_leak += 1
        if rule is not None and rule.treat == "id" and not is_key and ID_RE.fullmatch(text):
            return
        for eid in self.anon.m.names_in(text):
            self.names.append((eid, path, self.row))
        allow = rule.spec.get("allow_residual", []) if rule is not None and not is_key else []
        for kind in residuals_in(text, allow):
            self.residuals.append((kind, path, self.row))

    def scan(self, node, segs: tuple):
        if isinstance(node, dict):
            parent_rule = self.rule_for(segs) if segs else None
            for k, v in node.items():
                self.scan_value(str(k), "key in " + (".".join(segs) or "<root>"), parent_rule, True)
                self.scan(v, segs + (str(k),))
        elif isinstance(node, list):
            child = segs[:-1] + (segs[-1] + "[]",) if segs else ("[]",)
            for v in node:
                self.scan(v, child)
        elif isinstance(node, str):
            rule = self.rule_for(segs) if segs else None
            self.scan_value(node, rule.name if rule else ".".join(segs), rule)

    # -- small cells and k
    def small_cells(self, rec: dict) -> None:
        sc = self.cfg.get("small_cells")
        if not sc:
            return
        k = int(sc.get("k", self.cfg.get("k", 10)))
        c = parse_num(rec.get(sc["count"]))
        small = c is not None and 0 < c < k
        if small:
            for m in sc.get("measures", []):
                if m in rec:
                    rec[m] = "" if self.fmt == "csv" else None
            self.field_stats["<small_cells>"]["suppressed_rows"] += 1
        rec["suppressed"] = ("1" if small else "0") if self.fmt == "csv" else small


def get_path(rec, path: str):
    cur = rec
    for part in path.split("."):
        if not isinstance(cur, dict):
            return None
        cur = cur.get(part)
    return cur


def iter_csv_rows(path: Path, skip_prefix: str | None, counters: Counter):
    f = open(path, encoding="utf-8-sig", newline="")
    try:
        first = None
        for line in f:
            if skip_prefix and line.startswith(skip_prefix):
                counters["preamble_lines_dropped"] += 1
                continue
            if skip_prefix and not line.strip():
                counters["preamble_lines_dropped"] += 1
                continue
            first = line
            break
        if first is None:
            return
        yield from csv.reader(itertools.chain([first], f))
    finally:
        f.close()


def detect_format(cfg: dict, in_path: Path) -> str:
    fmt = cfg.get("format")
    if fmt is None:
        suf = in_path.suffix.lower()
        fmt = {".csv": "csv", ".jsonl": "jsonl", ".ndjson": "jsonl", ".json": "json"}.get(suf)
    if fmt not in ("csv", "jsonl", "json"):
        raise UsageError("cannot tell the input format; set format = csv, jsonl or json")
    return fmt


def cmd_run(args) -> int:
    in_path = Path(args.inp).expanduser()
    out_path = Path(args.out).expanduser()
    report_path = Path(args.report).expanduser() if args.report else \
        out_path.with_name(out_path.name + ".anon-report.json")
    review_path = None if args.no_review else (
        Path(args.review).expanduser() if args.review
        else in_path.with_name(in_path.name + ".anon-review.json"))
    report: dict = {
        "tool": "anonymize.py",
        "script_sha256": sha256_file(Path(__file__)),
        "run_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "status": "error", "exit_code": EXIT_USAGE,
    }
    anon = None
    try:
        cfg_path = Path(args.config).expanduser()
        cfg = load_config(cfg_path)
        report["namespace"] = cfg.get("namespace", "")
        report["config_sha256"] = sha256_file(cfg_path)
        key_src = args.key or os.environ.get("ANON_KEY_FILE")
        if key_src:
            key_path = Path(key_src).expanduser()
        elif cfg.get("key_file"):
            key_path = Path(cfg["key_file"]).expanduser()
            if not key_path.is_absolute():
                key_path = cfg_path.parent / key_path
        else:
            raise UsageError("no key: pass --key, set ANON_KEY_FILE or key_file in the config")
        out_dir = out_path.parent.resolve() if out_path.parent.exists() else out_path.parent
        probs = location_problems(key_path, out_dir)
        if probs:
            raise UsageError("refusing the key file: " + "; ".join(probs))
        key = Key.load(key_path)
        list_entities = load_entity_lists(cfg, key)
        anon = Anonymizer(key, key.entities + list_entities)
        report["key"] = {"salt_fingerprint": key.fingerprint, "entities": len(key.entities),
                         "list_entities": len(list_entities),
                         "alias_conflicts_key_wins": anon.m.conflicts}
        if not in_path.exists():
            raise UsageError(f"input not found: {in_path}")
        if in_path.resolve() == out_path.resolve():
            raise UsageError("--out must differ from --in")
        if review_path is not None:
            rprobs = [p for p in location_problems(review_path, out_dir)
                      if "output directory" in p or "~/.claude" in p]
            if rprobs:
                raise UsageError("refusing the review file (it holds raw names): "
                                 + "; ".join(rprobs) + "; pass --review PATH or --no-review")
        fmt = detect_format(cfg, in_path)
        job = Job(cfg, anon, fmt)
        code = _run_job(job, cfg, fmt, in_path, out_path, review_path, report)
        return code
    except UsageError as exc:
        msg = anon.scrub(str(exc)) if anon is not None else str(exc)
        report["error"] = msg
        print(f"anonymize: {msg}", file=sys.stderr)
        return EXIT_USAGE
    finally:
        if "input" in report or "error" in report:
            if anon is not None:
                for part in ("input", "output"):
                    if part in report and report[part].get("file"):
                        report[part]["file"] = anon.scrub(report[part]["file"])
            atomic_write_text(report_path, json.dumps(report, indent=2, ensure_ascii=False) + "\n",
                              default_file_mode())
            print(f"anonymize: exit {report['exit_code']} {report['status']}; report {report_path}",
                  file=sys.stderr)


def _run_job(job: Job, cfg, fmt, in_path: Path, out_path: Path, review_path, report) -> int:
    anon = job.anon
    counters: Counter = Counter()
    qi = cfg.get("quasi_identifiers", [])
    k = int(cfg.get("k", 10))
    k_entity = cfg.get("k_entity")
    groups: dict[tuple, set] = defaultdict(set)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=out_path.parent, prefix=f".{out_path.name}.", suffix=".tmp")
    rows_in = rows_out = 0
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as out:
            def finish(rec):
                nonlocal rows_out
                job.small_cells(rec) if isinstance(rec, dict) else None
                if qi and isinstance(rec, dict):
                    g = tuple(str(get_path(rec, q)) for q in qi)
                    groups[g].add(str(get_path(rec, k_entity)) if k_entity else job.row)
                job.scan(rec, ())
                rows_out += 1
                return rec

            if fmt == "csv":
                rows = iter_csv_rows(in_path, cfg.get("csv_skip_prefix"), counters)
                header = next(rows, None)
                if header is None:
                    raise UsageError("input CSV is empty")
                keep_cols = []
                for col in header:
                    rule = job.by_column.get(col)
                    if rule is None:
                        job.unlisted.add(col)
                    elif rule.treat == "drop":
                        job.field_stats[col]["dropped_column"] = 1
                    else:
                        keep_cols.append(col)
                out_cols = keep_cols + (["suppressed"] if cfg.get("small_cells") else [])
                writer = csv.writer(out, lineterminator="\n")
                writer.writerow(out_cols)
                job.row = 0
                for col in out_cols:
                    job.scan_value(col, "header", None, True)
                for cells in rows:
                    job.row += 1
                    rows_in += 1
                    if len(cells) > len(header):
                        job.extra_cells += len(cells) - len(header)
                    rec = {}
                    for col, val in zip(header, cells):
                        rule = job.by_column.get(col)
                        if rule is None or rule.treat == "drop":
                            if rule is not None:
                                job.field_stats[col]["values"] += 1
                            continue
                        rec[col] = job.apply(rule, val)
                    for col in keep_cols:
                        rec.setdefault(col, "")
                    finish(rec)
                    writer.writerow(["" if rec.get(c) is None else rec.get(c) for c in out_cols])
            elif fmt == "jsonl":
                with open(in_path, encoding="utf-8-sig") as f:
                    for line in f:
                        if not line.strip():
                            continue
                        job.row += 1
                        rows_in += 1
                        try:
                            obj = json.loads(line)
                        except json.JSONDecodeError:
                            raise UsageError(f"line {job.row} is not valid JSON")
                        rec = job.walk(obj, ())
                        rec = {} if rec is DROP else rec
                        out.write(json.dumps(finish(rec), ensure_ascii=False) + "\n")
            else:
                try:
                    doc = json.loads(in_path.read_text(encoding="utf-8-sig"))
                except json.JSONDecodeError as exc:
                    raise UsageError(f"input is not valid JSON: {exc}")
                items = doc if isinstance(doc, list) else [doc]
                done = []
                for obj in items:
                    job.row += 1
                    rows_in += 1
                    rec = job.walk(obj, ())
                    done.append(finish({} if rec is DROP else rec))
                out.write(json.dumps(done if isinstance(doc, list) else done[0],
                                     ensure_ascii=False, indent=2) + "\n")
        below = {g: len(v) for g, v in groups.items() if len(v) < k}
        names_by_entity = Counter(eid for eid, _, _ in job.names)
        report["input"] = {"file": in_path.name, "sha256": sha256_file(in_path), "rows": rows_in,
                           "format": fmt}
        report["fields"] = {job.label(n): dict(c) | ({"distinct_ids": len(job.distinct[n])}
                                                     if n in job.distinct else {})
                            for n, c in job.field_stats.items()}
        report["redactions"] = dict(anon.redactions)
        report["entity_hits"] = dict(anon.entity_hits)
        report["parsing"] = dict(counters) | ({"extra_cells_dropped": job.extra_cells}
                                              if job.extra_cells else {})
        report["unlisted_fields"] = sorted(job.label(p) for p in job.unlisted)[:100]
        report["unlisted_policy"] = job.policy
        report["k_anonymity"] = {"quasi_identifiers": qi, "k": k, "k_entity": k_entity,
                                 "groups": len(groups), "groups_below_k": len(below),
                                 "smallest": [{"group": list(g), "n": n} for g, n in
                                              sorted(below.items(), key=lambda x: x[1])[:20]]}
        report["survivors"] = {
            "names": [{"entity": e, "field": job.label(p), "row": r} for e, p, r in job.names[:50]],
            "names_total": len(job.names), "names_by_entity": dict(names_by_entity),
            "residual": [{"kind": kd, "field": job.label(p), "row": r}
                         for kd, p, r in job.residuals[:50]],
            "residual_total": len(job.residuals),
            "salt_found": job.salt_leak,
        }
        if job.unlisted and job.policy == "fail":
            code, status = EXIT_USAGE, "unlisted_fields"
        elif job.names or job.salt_leak:
            code, status = EXIT_NAME, "names_survived"
        elif job.residuals:
            code, status = EXIT_RESIDUAL, "residual_patterns"
        elif below:
            code, status = EXIT_K, "k_anonymity_failed"
        else:
            code, status = EXIT_OK, "ok"
        report["status"], report["exit_code"] = status, code
        if code == EXIT_OK:
            os.chmod(tmp, default_file_mode())
            report["output"] = {"file": out_path.name, "sha256": sha256_file(Path(tmp)),
                                "rows": rows_out}
            os.replace(tmp, out_path)
        else:
            report["output"] = {"file": out_path.name, "written": False}
            os.unlink(tmp)
        if review_path is not None:
            write_review(review_path, anon, in_path)
        return code
    except BaseException:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(tmp)
        raise


def write_review(path: Path, anon: Anonymizer, in_path: Path) -> None:
    review = {
        "PRIVATE": "Holds raw names. Keep it beside the raw input; never copy it to a dataset.",
        "input": str(in_path),
        "how_to_use": "Register real people, businesses and products with: anonymize.py add",
        "unregistered_mentions": [{"handle": h, "id": i, "n": n}
                                  for (h, i), n in anon.mentions.most_common(50)],
        "capitalized_phrases": [{"text": t, "n": n} for t, n in anon.capitalized.most_common(80)],
        "hashtags": [{"tag": t, "n": n} for t, n in anon.hashtags.most_common(50)],
    }
    atomic_write_text(path, json.dumps(review, indent=2, ensure_ascii=False) + "\n", 0o600)


# ---------------------------------------------------------------- init/add/check
def cmd_init(args) -> int:
    p = Path(args.key).expanduser()
    if p.exists():
        raise UsageError(f"{p} exists; refusing to overwrite a key (IDs would change)")
    probs = location_problems(p)
    if probs:
        raise UsageError("refusing that key location: " + "; ".join(probs))
    p.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    key = Key(p, secrets.token_bytes(32), [])
    key.save()
    print(f"created {p} (mode 600), salt fingerprint {key.fingerprint}")
    print("back it up encrypted; losing it breaks every ID, leaking it undoes every ID")
    return EXIT_OK


def cmd_add(args) -> int:
    p = Path(args.key).expanduser()
    with key_lock(p):
        key = Key.load(p)
        index: dict[str, str] = {}
        for e in key.entities:
            for t in e.terms():
                index[compact(t.lstrip("=@"))] = e.id
        new_terms = list(args.alias or [])
        if args.entity:
            ent = next((e for e in key.entities if e.id == args.entity), None)
            if ent is None:
                raise UsageError(f"no entity {args.entity}")
            if not new_terms:
                raise UsageError("give at least one --alias")
        else:
            if not args.type or not args.name:
                raise UsageError("add needs --type and --name, or --entity and --alias")
            if not TYPE_RE.fullmatch(args.type):
                raise UsageError("type must be a short lowercase word, e.g. client, comp, person")
            used = [int(e.id.rsplit("_", 1)[1]) for e in key.entities
                    if e.type == args.type and re.fullmatch(rf"{args.type}_\d+", e.id)]
            eid = f"{args.type}_{(max(used) + 1 if used else 1):02d}"
            ent = Entity(eid, args.type, args.name.strip(), [], args.note or "",
                         dt.date.today().isoformat())
            new_terms = [ent.name] + new_terms
        for t in new_terms:
            t = t.strip()
            kind = term_kind(t)
            c = compact(t.lstrip("=@"))
            if kind == "ci" and len(c) < 3:
                raise UsageError(f"alias {t!r} is under 3 letters; prefix = for a case-sensitive match")
            if kind == "cs" and len(c) < 2:
                raise UsageError(f"alias {t!r} is too short")
            owner = index.get(c)
            if owner and owner != ent.id:
                raise UsageError(f"alias {t!r} already belongs to {owner}")
            index[c] = ent.id
        if args.entity:
            ent.aliases.extend(t.strip() for t in new_terms if t.strip() not in ent.aliases)
        else:
            ent.aliases = [t.strip() for t in new_terms[1:]]
            key.entities.append(ent)
        key.save()
    print(f"{'updated' if args.entity else 'added'} {ent.id}")
    print("datasets built before this change still carry the old hash for this name; rebuild them from raw")
    return EXIT_OK


def cmd_check(args) -> int:
    key = Key.load(Path(args.key).expanduser())
    ents = list(key.entities)
    if args.config:
        ents += load_entity_lists(load_config(Path(args.config).expanduser()), key)
    m = Matcher(ents)
    path = Path(args.inp).expanduser()
    names, residual, salt = Counter(), Counter(), 0
    where: list[str] = []

    def look(text: str, line: int):
        nonlocal salt
        if key.salt.hex() in text.lower():
            salt += 1
            where.append(f"line {line}: salt")
        if ID_RE.fullmatch(text):
            return
        for eid in m.names_in(text):
            names[eid] += 1
            where.append(f"line {line}: {eid}")
        if not args.names_only:
            for kind in residuals_in(text):
                residual[kind] += 1
                where.append(f"line {line}: {kind}")

    def walk(node, line):
        if isinstance(node, dict):
            for kk, v in node.items():
                look(str(kk), line)
                walk(v, line)
        elif isinstance(node, list):
            for v in node:
                walk(v, line)
        elif isinstance(node, str):
            look(node, line)

    suf = path.suffix.lower()
    with open(path, encoding="utf-8-sig", newline="") as f:
        if suf == ".csv":
            for i, row in enumerate(csv.reader(f), 1):
                for cell in row:
                    look(cell, i)
        elif suf in (".jsonl", ".ndjson"):
            for i, line in enumerate(f, 1):
                if line.strip():
                    try:
                        walk(json.loads(line), i)
                    except json.JSONDecodeError:
                        look(line, i)
        elif suf == ".json":
            walk(json.load(f), 0)
        else:
            for i, line in enumerate(f, 1):
                look(line, i)
    print(json.dumps({"names": dict(names), "residual": dict(residual), "salt_found": salt,
                      "first_hits": where[:20]}, indent=2))
    if names or salt:
        return EXIT_NAME
    if residual:
        return EXIT_RESIDUAL
    return EXIT_OK


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init", help="create a key file with a fresh salt")
    p.add_argument("--key", required=True)
    p = sub.add_parser("add", help="register an entity or add aliases to one")
    p.add_argument("--key", required=True)
    p.add_argument("--type")
    p.add_argument("--name")
    p.add_argument("--entity")
    p.add_argument("--alias", action="append")
    p.add_argument("--note")
    p = sub.add_parser("run", help="anonymize one file")
    p.add_argument("--config", required=True)
    p.add_argument("--in", dest="inp", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--key")
    p.add_argument("--report")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--review")
    g.add_argument("--no-review", action="store_true")
    p = sub.add_parser("check", help="scan any file for known names and identifier patterns")
    p.add_argument("--key", required=True)
    p.add_argument("--in", dest="inp", required=True)
    p.add_argument("--config")
    p.add_argument("--names-only", action="store_true")
    args = ap.parse_args(argv)
    try:
        return {"init": cmd_init, "add": cmd_add, "run": cmd_run, "check": cmd_check}[args.cmd](args)
    except UsageError as exc:
        print(f"anonymize: {exc}", file=sys.stderr)
        return EXIT_USAGE


if __name__ == "__main__":
    sys.exit(main())
