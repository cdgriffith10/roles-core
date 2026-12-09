#!/usr/bin/env python3
"""O(N + M) + re.ASCII token-grounding guard for verifying grounded numbers, paths, SHAs, and IDs."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

TOKEN_RX = re.compile(
    r"https?://[^\s)\]>\"';\x60]+"
    r"|file:///[^\s)\]>\"';\x60]+"
    r"|(?<![A-Za-z0-9_])[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}(?![A-Za-z0-9_])"
    r"|(?<![A-Za-z0-9_])\d{4}-\d{2}-\d{2}[tT]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:[zZ]|[+-]\d{2}:?\d{2})?(?![A-Za-z0-9_])"
    r"|(?<![A-Za-z0-9_])\d{4}-\d{2}-\d{2}(?![A-Za-z0-9_])"
    r"|(?<![A-Za-z0-9_./])[+-]?\d+(?:\.\d+)?(?:/[+-]?\d+(?:\.\d+)?)+(?![A-Za-z0-9_./])"
    r"|(?<![A-Za-z0-9_+.-])~?/?[\w.][\w.-]*(?:/[\w.-]+)+/?"
    r"|(?<![A-Za-z0-9_])(?=[0-9a-f]*[a-f])(?=[0-9a-f]*[0-9])[0-9a-f]{7,64}(?![A-Za-z0-9_])"
    r"|#\d+(?:/\d+)*(?![A-Za-z0-9_])"
    r"|(?<![A-Za-z0-9_])[+-]?\$\d+(?:,\d+)*(?:\.\d+)?(?![A-Za-z0-9_])"
    r"|(?<![A-Za-z0-9_.])[a-z]+\d+(?:\.\d+)+(?![A-Za-z0-9_])"
    r"|(?<![A-Za-z0-9_.-])(?=[a-z0-9_-]*-\d)[a-z][a-z0-9_]*(?:-[a-z0-9_]+(?:\.\d+)*)+(?![A-Za-z0-9_-]|\.[A-Za-z0-9_])"
    r"|(?<![A-Za-z0-9_.])[+-]?\d+(?:\.\d+)?[eE][+-]?\d+(?![A-Za-z0-9_])"
    r"|(?<![A-Za-z0-9_.])[+-]?\d+(?:,\d+)*(?:\.\d+)?[a-z]+\d+(?![A-Za-z0-9_])"
    r"|(?<![A-Za-z0-9_.])\d+(?:_\d+)+(?![A-Za-z0-9_]|\.[A-Za-z0-9_])"
    r"|(?:(?<![A-Za-z0-9_.])|(?<=\.\.))[+-]?\d+(?:,\d+)*(?:\.\d+)*(?![0-9_]|(?:[a-z]+[0-9_]))"
    r"|(?<![A-Za-z0-9_.])\.\d+(?![0-9_]|(?:[a-z]+[0-9_]))",
    re.ASCII,
)
UNIT_SUFFIX_RX = re.compile(r"(%(?:/[a-z]+)?|/[a-z]+|[a-z]+(?:/[a-z]+)?)(?![a-z0-9_])")
WORD_LIKE_RX = re.compile(r"(?<![a-z0-9_.-])[a-z][a-z0-9_-]*(?![a-z0-9_.-])")

_NORM_COMMA_RX = re.compile(r"(?<=\d),(?=\d{3}(?!\d))")
_NUMERIC_SLASH_RX = re.compile(r"^[+-]?\d+(?:\.\d+)?(?:/[+-]?\d+(?:\.\d+)?)+$", re.ASCII)
_HEX_SHA_RX = re.compile(r"^(?=[0-9a-f]*[a-f])(?=[0-9a-f]*[0-9])[0-9a-f]{7,64}$")
_UUID_RX = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
_DATE_OR_UUID_RX = re.compile(r"^(?:\d{4}-\d{2}-\d{2}|[0-9a-f]{8}-[0-9a-f]{4}-)", re.ASCII)
_HYPHEN_ID_RX = re.compile(
    r"^(?=[a-z0-9_-]*-\d)[a-z][a-z0-9_]*(?:-[a-z0-9_]+(?:\.\d+)*)+$",
    re.ASCII,
)


def flat(text: str) -> str:
    """Collapse arbitrary whitespace runs into single spaces."""
    return " ".join(str(text or "").split())


def norm(text: str) -> str:
    """Normalize text for grounding by flattening whitespace, lowercasing, and stripping thousands commas."""
    return _NORM_COMMA_RX.sub("", flat(text).lower())


def _is_word_char(ch: str) -> bool:
    return bool(ch) and (ch.isalnum() or ch == "_")


def _before_punct_ok(
    held: str,
    start: int,
    tok: str,
    *,
    flags: tuple[bool, bool, bool],
) -> bool:
    is_hex_sha, is_uuid, is_hyphen_id = flags
    before = held[start - 1]
    before2 = held[start - 2] if start > 1 else ""
    before3 = held[start - 3] if start > 2 else ""

    if before == ".":
        if tok.startswith("."):
            return False
        if before2 == ".":
            return True
        return is_hex_sha and not (before2 and before2.isdigit())
    if before == "/":
        if before2 == "-" and (not before3 or not (before3.isalnum() or before3 in "_.-/")):
            return True
        return not (before2 and (before2.isalnum() or before2 in "_.-/"))
    if before in {"+", "-"}:
        if is_hex_sha or is_uuid:
            return True
        if is_hyphen_id:
            return False
        return _is_word_char(before2)
    return True


def _before_boundary_ok(
    held: str,
    start: int,
    tok: str,
    *,
    flags: tuple[bool, bool, bool, bool],
) -> bool:
    """Check the left boundary of a candidate match inside `held`."""
    is_hash, is_hex_sha, is_uuid, is_hyphen_id = flags
    if start <= 0:
        return True
    before = held[start - 1]
    before2 = held[start - 2] if start > 1 else ""

    if is_hash:
        return before != "#"
    if _is_word_char(before):
        return (
            before == "v"
            and tok[0].isdigit()
            and "." in tok
            and not _is_word_char(before2)
        )
    return _before_punct_ok(
        held,
        start,
        tok,
        flags=(is_hex_sha, is_uuid, is_hyphen_id),
    )


def _unit_matches_at(held: str, end: int, unit_suffix: str) -> bool:
    um = UNIT_SUFFIX_RX.match(held, end)
    return bool(um and um.group(1) == unit_suffix)


def _after_slash_ok(
    held: str,
    end: int,
    unit_suffix: str,
    *,
    is_hash: bool,
    is_currency: bool,
) -> bool:
    if unit_suffix:
        return _unit_matches_at(held, end, unit_suffix)
    after2 = held[end + 1] if end + 1 < len(held) else ""
    if is_hash or (is_currency and after2 and after2.isalpha()):
        return True
    return not (after2 and (after2.isalnum() or after2 in "_.-~"))


def _after_boundary_ok(
    held: str,
    end: int,
    unit_suffix: str,
    *,
    flags: tuple[bool, bool, bool, bool],
) -> bool:
    """Check the right boundary and optional unit suffix of a candidate match inside `held`."""
    is_hash, is_currency, is_hex_sha, is_uuid = flags
    after = held[end] if end < len(held) else ""
    after2 = held[end + 1] if end + 1 < len(held) else ""

    if after:
        if _is_word_char(after):
            return bool(unit_suffix and _unit_matches_at(held, end, unit_suffix))
        if after == ".":
            if not ((is_hex_sha or is_uuid) and after2 and after2.isalpha()) and after2 and _is_word_char(after2):
                return False
        elif after == "/":
            if not _after_slash_ok(held, end, unit_suffix, is_hash=is_hash, is_currency=is_currency):
                return False
        elif after == "%" and unit_suffix:
            return _unit_matches_at(held, end, unit_suffix)

    return not unit_suffix or _unit_matches_at(held, end, unit_suffix)


def _is_token_grounded(tok: str, held: str, *, unit_suffix: str = "") -> bool:
    """Check whether `tok` appears in `held` at valid token boundaries."""
    if not tok:
        return True
    is_hash = tok.startswith("#")
    is_currency = tok.startswith(("$", "+$", "-$"))
    is_hex_sha = bool(_HEX_SHA_RX.fullmatch(tok))
    is_uuid = bool(_UUID_RX.fullmatch(tok))
    is_hyphen_id = bool(_HYPHEN_ID_RX.fullmatch(tok))

    before_flags = (is_hash, is_hex_sha, is_uuid, is_hyphen_id)
    after_flags = (is_hash, is_currency, is_hex_sha, is_uuid)

    for m in re.finditer(re.escape(tok), held):
        if _before_boundary_ok(held, m.start(), tok, flags=before_flags) and _after_boundary_ok(
            held,
            m.end(),
            unit_suffix,
            flags=after_flags,
        ):
            return True
    return False


def _clean_token(raw_tok: str) -> str:
    if raw_tok[-1] not in ".,:":
        return raw_tok
    if raw_tok.startswith(("http://", "https://", "file:///")):
        return raw_tok.rstrip(".,:")
    return raw_tok.rstrip(".,")


def _collect_grounding_keys(norm_s: str) -> list[tuple[str, str]]:
    """Extract deduplicated `(cleaned_token, unit_suffix)` pairs from normalized text in O(N)."""
    n = len(norm_s)
    seen_no_unit: set[str] = set()
    seen_keys: set[tuple[str, str]] = set()
    out: list[tuple[str, str]] = []
    unit_match = UNIT_SUFFIX_RX.match
    hex_fullmatch = _HEX_SHA_RX.fullmatch
    date_uuid_match = _DATE_OR_UUID_RX.match

    for m in TOKEN_RX.finditer(norm_s):
        raw_tok = m.group(0)
        end = m.end()
        nxt = norm_s[end] if end < n else ""
        might_have_unit = (
            end < n
            and (nxt in "%/" or ("a" <= nxt <= "z"))
            and raw_tok[-1].isdigit()
            and (raw_tok[0].isdigit() or raw_tok[0] in "+-$.")
        )
        if not might_have_unit and raw_tok in seen_no_unit:
            continue

        cleaned = _clean_token(raw_tok)
        if not cleaned:
            continue

        unit_suffix = ""
        if (
            might_have_unit
            and cleaned == raw_tok
            and "/" not in cleaned
            and ("-" not in cleaned or not date_uuid_match(cleaned))
            and (len(cleaned) < 7 or not hex_fullmatch(cleaned))
        ):
            um = unit_match(norm_s, end)
            if um:
                unit_suffix = um.group(1)

        if not unit_suffix:
            seen_no_unit.add(raw_tok)
        key = (cleaned, unit_suffix)
        if key not in seen_keys:
            seen_keys.add(key)
            out.append(key)
    return out


def _add_path_suffixes(cleaned: str, held_keys: set[tuple[str, str]]) -> None:
    if (
        "/" not in cleaned
        or cleaned.startswith(("http://", "https://", "file:///"))
        or _NUMERIC_SLASH_RX.fullmatch(cleaned)
    ):
        return
    parts = [p for p in cleaned.strip("/").split("/") if p]
    if len(parts) < 2:
        return
    start = max(0, len(parts) - 16)
    for i in range(start, len(parts) - 1):
        suf = "/".join(parts[i:])
        if not _NUMERIC_SLASH_RX.fullmatch(suf):
            held_keys.add((suf, ""))


def _build_held_keys(held: str) -> set[tuple[str, str]]:
    """Build the O(M) lookup set of grounded keys and path/version variants from `held`."""
    held_keys: set[tuple[str, str]] = set()
    for key in _collect_grounding_keys(held):
        held_keys.add(key)
        cleaned, us = key
        if us:
            continue
        if cleaned.startswith("v") and len(cleaned) > 1 and cleaned[1].isdigit() and "." in cleaned:
            held_keys.add((cleaned[1:], ""))
        if cleaned.endswith("/") and len(cleaned) > 1 and not _NUMERIC_SLASH_RX.fullmatch(cleaned.rstrip("/")):
            held_keys.add((cleaned.rstrip("/"), ""))
        _add_path_suffixes(cleaned, held_keys)
    return held_keys


def _is_variant_grounded(
    cleaned: str,
    us: str,
    held_keys: set[tuple[str, str]],
) -> bool:
    if us:
        return False
    if cleaned.startswith("v") and len(cleaned) > 1 and cleaned[1].isdigit():
        if (cleaned[1:], "") in held_keys:
            return True
    if cleaned.endswith("/") and len(cleaned) > 1:
        stripped = cleaned.rstrip("/")
        if not _NUMERIC_SLASH_RX.fullmatch(stripped) and (stripped, "") in held_keys:
            return True
    return False


def _is_slash_word_pair_grounded(
    cleaned: str,
    us: str,
    *,
    held: str,
    held_words_cache: list[set[str] | None],
) -> bool:
    """Ground paired multi-char word labels like `dev/held-out` when every segment appears as a word."""
    if (
        us
        or "/" not in cleaned
        or cleaned.startswith(("/", "~", "http://", "https://", "file:///"))
        or _NUMERIC_SLASH_RX.fullmatch(cleaned)
        or any(ch.isdigit() for ch in cleaned)
    ):
        return False
    segs = [seg for seg in cleaned.split("/") if seg]
    if len(segs) < 2 or not all(len(seg) >= 2 and "." not in seg for seg in segs):
        return False
    if held_words_cache[0] is None:
        held_words_cache[0] = set(WORD_LIKE_RX.findall(held))
    return all(seg in held_words_cache[0] for seg in segs)


def ungrounded_tokens(text: str, source_text: str) -> list[str]:
    """Return numbers, paths, SHAs, and ticket IDs not grounded in source_text in O(|text| + |source_text|)."""
    held = norm(source_text)
    norm_text = norm(text)
    if not norm_text:
        return []

    held_keys = _build_held_keys(held)
    held_words_cache: list[set[str] | None] = [None]
    missing: list[str] = []
    for key in _collect_grounding_keys(norm_text):
        if key in held_keys:
            continue
        cleaned, us = key
        if _is_variant_grounded(cleaned, us, held_keys):
            continue
        if _is_slash_word_pair_grounded(cleaned, us, held=held, held_words_cache=held_words_cache):
            continue
        missing.append(cleaned)
    return missing


def _read_arg_text(
    path_arg: str | None,
    inline_arg: str | None,
    *,
    path_flag: str,
    inline_flag: str,
    parser: argparse.ArgumentParser,
) -> str:
    if path_arg is not None and inline_arg is not None:
        parser.error(f"specify only one of {path_flag} or {inline_flag}")
    if path_arg is None and inline_arg is None:
        parser.error(f"one of {path_flag} or {inline_flag} is required")
    if inline_arg is not None:
        return inline_arg
    if path_arg is None:
        parser.error(f"one of {path_flag} or {inline_flag} is required")
    if path_arg == "-":
        return sys.stdin.read()
    try:
        return Path(path_arg).read_text(encoding="utf-8")
    except OSError as exc:
        parser.error(f"failed to read {path_flag} {path_arg!r}: {exc}")


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint emitting JSON `{"grounded": bool, "ungrounded": [...]}` and exiting 0/1."""
    parser = argparse.ArgumentParser(
        description="Verify that numbers, paths, SHAs, and IDs in candidate text are grounded in source text.",
    )
    parser.add_argument("--candidate", help="Path to candidate text file, or '-' for stdin.")
    parser.add_argument("--text", dest="candidate_text", help="Candidate text string.")
    parser.add_argument("--source", help="Path to source text file, or '-' for stdin.")
    parser.add_argument("--source-text", help="Source text string.")
    args = parser.parse_args(argv)

    if args.candidate == "-" and args.source == "-":
        parser.error("only one of --candidate or --source may read from '-' (stdin)")

    candidate = _read_arg_text(
        args.candidate,
        args.candidate_text,
        path_flag="--candidate",
        inline_flag="--text",
        parser=parser,
    )
    source = _read_arg_text(
        args.source,
        args.source_text,
        path_flag="--source",
        inline_flag="--source-text",
        parser=parser,
    )

    missing = ungrounded_tokens(candidate, source)
    sys.stdout.write(json.dumps({"grounded": not missing, "ungrounded": missing}) + "\n")
    return 0 if not missing else 1


if __name__ == "__main__":
    raise SystemExit(main())
