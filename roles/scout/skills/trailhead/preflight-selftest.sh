#!/usr/bin/env bash
# Self-test for preflight.sh's gbrain arm-status classifier (gb_classify).
#
# WHY THIS EXISTS
# ---------------
# `gbrain query` output is an UPSTREAM CONTRACT that preflight.sh parses but
# does not own. gbrain ships from a separate tree on its own schedule. When its
# output format moves, preflight.sh does not error: it silently reclassifies.
# That has already happened once. The original detector keyed on a stderr string
# ("arm failed") that gbrain later replaced with a structured stdout block, and
# from that day forward a genuinely dead search arm was reported as EXECUTED.
# Nothing threw. Nothing logged. The gate simply started lying, and the lie was
# indistinguishable from a pass for as long as nobody re-derived it by hand.
#
# So the contract gets a RUN, not a reading. A format change must surface as a
# failing fixture here, not as a wrong verdict in a prior-art report six weeks
# from now.
#
# WHAT IT SCORES
# --------------
# The SHIPPING gb_classify, sed-extracted from preflight.sh and sourced. It is
# deliberately not a copy of the function: scoring a retyped copy measures
# transcription fidelity, not the bytes that actually run in the gate.
#
# EXIT CODES
# ----------
#   0  every fixture matched, positive control fired, style clean
#   1  one or more fixtures mismatched, or the positive control never fired
#   2  COULD NOT RUN (missing preflight.sh, extraction failed, no matcher).
#      Exit 2 IS NOT A PASS. A check that never executed and a check that
#      passed are byte-identical from the outside, which is the entire defect
#      class this file exists to guard, so it gets its own code and says so.
#
# NEGATIVE CONTROL
# ----------------
# Every checker here can be forced to fail, to prove it is wired to anything at
# all:
#   GB_SELFTEST_FORCE_FAIL=style    injects an em dash into the extracted copy
#   GB_SELFTEST_FORCE_FAIL=verdict  corrupts one expected verdict
# A checker that cannot be made to fail on demand is not known to run.

set -uo pipefail

SELFTEST_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
SRC="${GB_SELFTEST_SRC:-$SELFTEST_DIR/preflight.sh}"
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
FN="$WORK/gb_fn.sh"
FORCE="${GB_SELFTEST_FORCE_FAIL:-}"

die2() { echo "COULD NOT RUN (exit 2, which is NOT a pass): $*"; exit 2; }

# ---------------------------------------------------------------- extraction
[[ -f "$SRC" ]] || die2 "preflight.sh not found at $SRC"
sed -n '/^gb_classify()/,/^}/p' "$SRC" > "$FN"

# Structural guard, NOT a pinned line count. A hard-coded length rots on the
# next legitimate edit and then fires as a false alarm, which trains everyone
# to ignore it. Assert the SHAPE instead: correct opener, correct closer, and
# the awk body actually present.
LINES=$(wc -l < "$FN" | tr -d ' ')
[[ "$LINES" -ge 10 ]] \
  || die2 "extraction yielded $LINES lines; gb_classify not found in $SRC"
head -1 "$FN" | grep -q '^gb_classify() *{' \
  || die2 "extraction does not start with gb_classify() {"
tail -1 "$FN" | grep -q '^}' \
  || die2 "extraction does not end with a closing brace (sed range overran)"
grep -q 'awk' "$FN"   || die2 "extracted function contains no awk body"
grep -q 'END {' "$FN" || die2 "extracted awk body has no END block"

if [[ "$FORCE" == "style" ]]; then
  printf '# forced negative control: em dash \xe2\x80\x94 injected\n' >> "$FN"
fi

# shellcheck disable=SC1090
source "$FN" || die2 "sourcing the extracted function failed"
declare -F gb_classify >/dev/null || die2 "gb_classify did not define after source"
echo "extracted gb_classify: $LINES lines from $SRC"

# ------------------------------------------------------------------ fixtures
# Expected values are REGEXES, not exact strings. The contract under test is
# the classification (does a dead accountable arm read as DEGRADED), not the
# prose. Pinning full sentences would make every wording tweak a red run.
FIX_NAMES=(); FIX_IN=(); FIX_EXPECT=()
add() { FIX_NAMES+=("$1"); FIX_IN+=("$2"); FIX_EXPECT+=("$3"); }

BENIGN_TAIL='  vector_text     NOT_EXECUTED  0 candidates, reason=no_embedding_provider
  vector_image    NOT_EXECUTED  0 candidates, reason=no_embedding_provider
  vector_unified  NOT_EXECUTED  0 candidates, reason=unified_multimodal_routing_off
  relational      NOT_EXECUTED  0 candidates, reason=mode_relational_retrieval_off
[1] 0.61 slug-a  Title A'

add "healthy (keyless)" \
"arms: 2 ready, 0 degraded, 0 failed, 4 not executed (of 6)
  keyword         READY         5 candidates, 12ms
  title           READY         3 candidates, 8ms
$BENIGN_TAIL" \
'^EXECUTED: keyword\+title READY; 4 of 6 arms not executed, benign'

add "healthy (all 6 READY)" \
"arms: 6 ready, 0 degraded, 0 failed, 0 not executed (of 6)
  keyword         READY         5 candidates, 12ms
  title           READY         3 candidates, 8ms
  vector_text     READY         9 candidates, 44ms
  vector_image    READY         2 candidates, 31ms
  vector_unified  READY         4 candidates, 29ms
  relational      READY         1 candidates, 18ms
[1] 0.91 slug-a  Title A" \
'^EXECUTED: keyword\+title READY$'

add "title FAILED" \
"arms: 1 ready, 0 degraded, 1 failed, 4 not executed (of 6)
  keyword         READY         5 candidates, 12ms
  title           FAILED        0 candidates, 3ms, reason=threw, error=column p.search_vector does not exist
$BENIGN_TAIL" \
'^DEGRADED: accountable arm title=FAILED'

add "title DEGRADED" \
"arms: 1 ready, 1 degraded, 0 failed, 4 not executed (of 6)
  keyword         READY         5 candidates, 12ms
  title           DEGRADED      0 candidates, 6ms, reason=ran_zero_candidates
$BENIGN_TAIL" \
'^DEGRADED: accountable arm title=DEGRADED'

add "keyword FAILED" \
"arms: 1 ready, 0 degraded, 1 failed, 4 not executed (of 6)
  keyword         FAILED        0 candidates, 2ms, reason=threw, error=relation chunks does not exist
  title           READY         3 candidates, 8ms
$BENIGN_TAIL" \
'^DEGRADED: accountable arm keyword=FAILED'

add "cache (all NOT_EXECUTED)" \
"arms: 0 ready, 0 degraded, 0 failed, 6 not executed (of 6)
  keyword         NOT_EXECUTED  0 candidates, reason=served_from_query_cache
  title           NOT_EXECUTED  0 candidates, reason=served_from_query_cache
  vector_text     NOT_EXECUTED  0 candidates, reason=served_from_query_cache
  vector_image    NOT_EXECUTED  0 candidates, reason=served_from_query_cache
  vector_unified  NOT_EXECUTED  0 candidates, reason=served_from_query_cache
  relational      NOT_EXECUTED  0 candidates, reason=served_from_query_cache
[1] 0.88 slug-a  Title A" \
'^EXECUTED from query cache: 0 arms ran, arm health UNVERIFIED$'

add "image modality (kw/title NE)" \
"arms: 1 ready, 0 degraded, 0 failed, 5 not executed (of 6)
  keyword         NOT_EXECUTED  0 candidates, reason=modality_image_skips_text_arms
  title           NOT_EXECUTED  0 candidates, reason=modality_image_skips_text_arms
  vector_text     NOT_EXECUTED  0 candidates, reason=modality_image_only
  vector_image    READY         4 candidates, 51ms
  vector_unified  NOT_EXECUTED  0 candidates, reason=unified_multimodal_routing_off
  relational      NOT_EXECUTED  0 candidates, reason=mode_relational_retrieval_off
[1] 0.77 img-a  An image" \
'^EXECUTED, arm health UNKNOWN: accountable keyword=NOT_EXECUTED.*title=NOT_EXECUTED'

add "vector-only FAILED" \
"arms: 2 ready, 0 degraded, 1 failed, 3 not executed (of 6)
  keyword         READY         5 candidates, 12ms
  title           READY         3 candidates, 8ms
  vector_text     FAILED        0 candidates, 9ms, reason=threw, error=connection reset
  vector_image    NOT_EXECUTED  0 candidates, reason=no_embedding_provider
  vector_unified  NOT_EXECUTED  0 candidates, reason=unified_multimodal_routing_off
  relational      NOT_EXECUTED  0 candidates, reason=mode_relational_retrieval_off
[1] 0.61 slug-a  Title A" \
'^EXECUTED: keyword\+title READY;.*1 vector/relational arm\(s\) failed or degraded, not accountable'

add "legacy, no arms block" \
"[1] 0.83 some-slug  A page title
[2] 0.71 other-slug Another title" \
'^EXECUTED, arm health UNKNOWN: no arms block'

add "legacy stderr 'arm failed'" \
"warning: title search arm failed, continuing without it
[1] 0.83 some-slug  A page title" \
'^DEGRADED: a search arm failed \(legacy stderr warning\)'

add "arms NOT REPORTED" \
"arms: NOT REPORTED (no arm status on this response)
No results." \
'^EXECUTED, arm health UNKNOWN: gbrain reported no arm status$'

add "truncated (2 arm rows)" \
"arms: 2 ready, 0 degraded, 0 failed, 0 not executed (of 2)
  keyword         READY         5 candidates, 12ms
  title           READY         3 candidates, 8ms
[1] 0.61 slug-a  Title A" \
'TRUNCATED report, 2 arm rows of 6'

add "summary line, no arm rows" \
"arms: 2 ready, 0 degraded, 0 failed, 4 not executed (of 6)
[1] 0.61 slug-a  Title A" \
'^EXECUTED, arm health UNKNOWN: arm summary present, per-arm rows missing$'

add "healthy, 0 ranked hits" \
"arms: 2 ready, 0 degraded, 0 failed, 4 not executed (of 6)
  keyword         READY         5 candidates, 12ms
  title           READY         3 candidates, 8ms
  vector_text     NOT_EXECUTED  0 candidates, reason=no_embedding_provider
  vector_image    NOT_EXECUTED  0 candidates, reason=no_embedding_provider
  vector_unified  NOT_EXECUTED  0 candidates, reason=unified_multimodal_routing_off
  relational      NOT_EXECUTED  0 candidates, reason=mode_relational_retrieval_off
No results." \
'0 ranked hits$'

add "empty output" "" \
'^NOT_EXECUTED: no ranked output and no arm status$'

if [[ "$FORCE" == "verdict" ]]; then
  FIX_EXPECT[0]='^THIS VERDICT CANNOT HAPPEN \(forced negative control\)'
fi

# --------------------------------------------------------------------- run
CHECKED=0; FAILED=0; DEGRADED_SEEN=0
echo
printf '%-30s %-4s %s\n' "CASE" "OK" "VERDICT"
printf '%-30s %-4s %s\n' "----" "--" "-------"
for i in "${!FIX_NAMES[@]}"; do
  v=$(gb_classify <<< "${FIX_IN[$i]}")
  CHECKED=$((CHECKED + 1))
  if [[ "$v" =~ ${FIX_EXPECT[$i]} ]]; then ok="ok"; else ok="FAIL"; FAILED=$((FAILED + 1)); fi
  [[ "$v" == DEGRADED* ]] && DEGRADED_SEEN=$((DEGRADED_SEEN + 1))
  printf '%-30s %-4s %s\n' "${FIX_NAMES[$i]}" "$ok" "$v"
  [[ "$ok" == "FAIL" ]] && printf '%-30s      expected /%s/\n' "" "${FIX_EXPECT[$i]}"
done

# Subject count. A gate that passed over zero subjects is byte-identical to one
# that passed over all of them unless the denominator is printed.
echo
echo "$CHECKED fixtures checked, $FAILED mismatched"

# ------------------------------------------------------- positive control
echo "positive control: DEGRADED verdicts fired = $DEGRADED_SEEN"
if [[ $DEGRADED_SEEN -eq 0 ]]; then
  echo "positive control did not fire; corpus never reached the branch, run is void"
  exit 1
fi

# ------------------------------------------------------------ style check
# BSD grep has no -P and no \u escapes, so the class is written as literal
# UTF-8 bytes via python3, which is also the matcher. If python3 is absent the
# check CANNOT RUN, and that is exit 2, never a silent skip.
command -v python3 >/dev/null 2>&1 || die2 "python3 unavailable; style matcher cannot run"
echo
echo "style check (no em dash, no emoji in the shipped verdict strings):"
python3 - "$FN" <<'PY'
import re, sys, unicodedata
src = open(sys.argv[1], encoding='utf-8').read()
bad = re.compile('[—\U0001F300-\U0001FAFF✀-➿]')
ctl = bad.findall("positive control — em dash plus \U0001F600 emoji")
hits = bad.findall(src)
print(f"  positive control (dirty string, must be 2): {len(ctl)}")
print(f"  shipped function (must be 0): {len(hits)} "
      f"{[unicodedata.name(c, 'UNKNOWN') for c in hits]}")
if len(ctl) != 2:
    print("  matcher did not detect its own control; style check CANNOT RUN")
    sys.exit(2)
sys.exit(1 if hits else 0)
PY
STYLE=$?
case $STYLE in
  0) echo "  style clean" ;;
  2) echo "COULD NOT RUN (exit 2, which is NOT a pass): style matcher failed its own control"; exit 2 ;;
  *) echo "  STYLE FAIL"; STYLE_FAIL=1 ;;
esac

echo
if [[ $FAILED -gt 0 || ${STYLE_FAIL:-0} -eq 1 ]]; then
  echo "RESULT: FAIL ($FAILED of $CHECKED fixtures mismatched, style=$([[ ${STYLE_FAIL:-0} -eq 1 ]] && echo FAIL || echo clean))"
  echo "gbrain's output format is an upstream contract. A mismatch here usually"
  echo "means gbrain changed shape and preflight.sh is now classifying blind."
  exit 1
fi
echo "RESULT: PASS ($CHECKED fixtures, positive control fired $DEGRADED_SEEN times)"
exit 0
