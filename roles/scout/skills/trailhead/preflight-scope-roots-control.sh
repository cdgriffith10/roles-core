#!/usr/bin/env bash
# Control for the THIRD SCAN ROOT in preflight.sh (TRAILHEAD_CLAUDE_ROOT).
#
# WHY THIS EXISTS
# ---------------
# ~/.claude is the working tree of drakegriffith/claude-harness. Until
# 2026-08-18 preflight.sh declared exactly two roots, TRAILHEAD_VAULT and
# TRAILHEAD_CODE_ROOT, and neither reached it. The prior-art gate that exists to
# stop harness work being re-derived could not read the repo where harness work
# lands, and it rendered that hole as `VERDICT: READY` — the same bytes a
# genuinely clean corpus produces. Absence looked like a pass.
#
# The one thing that made it survivable, ~/code/claude-harness, is a clone
# created 2026-08-17 that NOTHING refreshes. Enumerated at the time of this fix:
# zero cron entries, zero launchd jobs, zero hooks touch it; its reflog holds one
# clone and one hand-run fast-forward. Ten tracked files existed only in
# ~/.claude and eleven more differed in content.
#
# WHAT IT SCORES
# --------------
# The SHIPPING preflight.sh, invoked as a subprocess with all three roots
# redirected at fixtures. Nothing is retyped or re-implemented: scoring a copy
# measures transcription, not the bytes that run.
#
# ARMS (every one paired; a green suite must contain a red-by-construction case)
#   PRE-FIX   the version of preflight.sh from before this fix, recovered FROM
#             GIT, must return READY on prior art that exists only in the claude
#             root. This is the defect, executed. No sha is hard-coded: the
#             revision is DERIVED by walking this file's history for the newest
#             commit whose preflight.sh lacks TRAILHEAD_CLAUDE_ROOT. A pinned sha
#             would rot on the next commit and then accuse the wrong code.
#   POSITIVE  the shipping version must return HITS on that same fixture, and
#             must name the file. This is the arm that proves the fix works.
#   NEGATIVE  a genuinely novel subject against the same fixture must still
#             return READY. Without it, a change that reported HITS
#             unconditionally would pass the positive arm and look like a fix.
#   STALE     prior art in the claude root and a ~/code clone of the same remote
#             that does NOT carry it. Must return HITS and name the file. This
#             arm carries the claim that replaces a mirror-freshness gate:
#             because the authoritative tree is searched directly, how far behind
#             the mirror is no longer changes any verdict. If this arm ever goes
#             red, that claim is dead and a freshness gate has to be built.
#   DEDUP     claude root and a ~/code clone that DO both carry it must report
#             one candidate, not two. Closing a blind spot must not manufacture
#             corroboration by counting one file as two precedents.
#
# EXIT CODES
#   0  every arm scored as expected
#   1  one or more arms scored wrong
#   2  COULD NOT RUN. Exit 2 IS NOT A PASS. Includes: preflight.sh missing, git
#      history unreadable, no pre-fix revision derivable, and ZERO SUBJECTS
#      INSPECTED — a control that inspected nothing is byte-identical to one
#      that passed, which is the defect class this whole file is about.

set -uo pipefail

CLAUDE_DIR_REAL="${CLAUDE_DIR:-$HOME/.claude}"
SRC="${TH_CONTROL_SRC:-$CLAUDE_DIR_REAL/skills/trailhead/preflight.sh}"
REPO="${TH_CONTROL_REPO:-$CLAUDE_DIR_REAL}"
RELPATH="skills/trailhead/preflight.sh"
SYMBOL="TRAILHEAD_CLAUDE_ROOT"

WORK=$(mktemp -d)
trap 'chmod -R u+rwX "$WORK" 2>/dev/null; rm -rf "$WORK"' EXIT

SUBJECTS=0; FAILS=0; CHECKS=0
die2() { echo "COULD NOT RUN (exit 2, which is NOT a pass): $*"; exit 2; }
ok()   { CHECKS=$((CHECKS + 1)); echo "  [ok ] $1"; }
bad()  { CHECKS=$((CHECKS + 1)); FAILS=$((FAILS + 1)); echo "  [FAIL] $1"; }
score(){ # score <label> <got> <want>
  if [[ "$2" -eq "$3" ]]; then ok "$1 (exit $3)"; else bad "$1 — want exit $3, got $2"; fi; }
says() { # says <label> <needle>
  if grep -qi -- "$2" "$OUTF"; then ok "$1"; else bad "$1 — output never said '$2'"; fi; }

[[ -f "$SRC" ]] || die2 "preflight.sh not found at $SRC"
command -v rg >/dev/null 2>&1 || die2 "ripgrep absent; preflight cannot run at all"
git -C "$REPO" rev-parse --git-dir >/dev/null 2>&1 || die2 "$REPO is not a git repo"

# --------------------------------------------------------------- pre-fix code
# DERIVED, never pinned. Newest commit whose preflight.sh does not yet contain
# the symbol this fix introduced.
#
# NO PIPELINE HERE, and that is load-bearing. The obvious spelling is
#   if ! git show "$sha:$RELPATH" | grep -q "$SYMBOL"; then ...
# and it is WRONG under the `set -o pipefail` at the top of this file. `grep -q`
# exits the instant it matches, which SIGPIPEs `git show` into exit 141, and
# pipefail promotes that to the pipeline's status. So a version that DOES carry
# the symbol scores non-zero exactly like one that does not, the negation fires,
# and the walk stops at the newest commit every time.
#
# It passed anyway on first run, because before the fix was committed the newest
# commit genuinely lacked the symbol and the right answer came out of a broken
# test. It only went red when the fix landed and the conditions changed. Cheap
# instance of a rule this machine already holds: re-running a check verbatim
# reproduces its blind spot byte for byte, so vary the conditions.
PREFIX_SHA=""
BLOB="$WORK/blob"
while read -r sha; do
  [[ -n "$sha" ]] || continue
  git -C "$REPO" show "$sha:$RELPATH" > "$BLOB" 2>/dev/null || continue
  if ! grep -q "$SYMBOL" "$BLOB"; then
    PREFIX_SHA="$sha"; break
  fi
done < <(git -C "$REPO" log --format=%H -- "$RELPATH" 2>/dev/null)
[[ -n "$PREFIX_SHA" ]] || die2 "no commit of $RELPATH lacks $SYMBOL; pre-fix arm has nothing to run"
PREFIX_SH="$WORK/preflight-prefix.sh"
git -C "$REPO" show "$PREFIX_SHA:$RELPATH" > "$PREFIX_SH" 2>/dev/null \
  || die2 "could not extract $RELPATH at $PREFIX_SHA"
[[ -s "$PREFIX_SH" ]] || die2 "extracted pre-fix preflight.sh is empty"
grep -q "$SYMBOL" "$PREFIX_SH" && die2 "extracted pre-fix copy still contains $SYMBOL"
grep -q "$SYMBOL" "$SRC" || die2 "shipping copy does NOT contain $SYMBOL; nothing to control"
echo "pre-fix revision derived: $PREFIX_SHA (first ancestor without $SYMBOL)"
echo "shipping copy: $SRC"
echo

# ----------------------------------------------------------------- fixtures
GITQ="git -c user.email=t@t -c user.name=t -c commit.gpgsign=false -c init.defaultBranch=main"
mkrepo() { mkdir -p "$1"; printf '%s\n' "$3" > "$1/$2"
  ( cd "$1" && $GITQ init -q . && $GITQ add -A && $GITQ commit -qm x ) >/dev/null 2>&1; }

ART='the widget frobnicator lives here'
SUBJ="frobnicator widget"
# ASSEMBLED AT RUNTIME, never written whole, and this is not stylistic.
# This file lives INSIDE the tree preflight.sh now searches. A nonsense token
# spelled out here becomes genuine prior art for itself, so the "novel subject"
# arm scores its own source file and reports HITS. That is not a hypothetical:
# the first version of this control hard-coded the words, and the very first
# real-corpus run of the fixed gate returned
#   PRIOR ART: 1 file(s) ... 3/4 ... skills/trailhead/preflight-scope-roots-control.sh
# The gate was right and the control was contaminated. Splitting each token
# across a printf argument keeps the whole word off disk while the runtime
# value stays exactly what the arm needs.
#
# General form of the trap, worth knowing before adding any fixture here: once a
# checker lives inside the corpus its subject searches, its OWN vocabulary is
# part of what it measures. Verify with: preflight.sh "$NOVEL" must be READY.
NOVEL="$(printf '%s%s %s%s %s%s' zzq qxx flarn buckle grim wald)"

V="$WORK/vault"; mkdir -p "$V"
printf 'neutral baseline text for the control file\n' > "$V/CLAUDE.md"
EMPTYCODE="$WORK/code-empty"; mkdir -p "$EMPTYCODE"
CR="$WORK/claude-root"; mkrepo "$CR" prior-in-claude.md "$ART"

OUTF="$WORK/out"
run() { # run <preflight> <claude-root> <code-root> <subject...>
  local pf="$1" cr="$2" cd_="$3"; shift 3
  SUBJECTS=$((SUBJECTS + 1))
  TRAILHEAD_VAULT="$V" TRAILHEAD_CODE_ROOT="$cd_" TRAILHEAD_CLAUDE_ROOT="$cr" \
    CLAUDE_STATE_DIR="$WORK/ledger" bash "$pf" "$@" > "$OUTF" 2>&1
  RC=$?
}

# ------------------------------------------------------------------ PRE-FIX
# The pre-fix binary does not know the variable, so the export is inert and the
# claude root is simply never searched. That is the whole defect: it must come
# back READY over a corpus that demonstrably holds the answer.
echo "--- PRE-FIX arm: the defect, executed ---"
run "$PREFIX_SH" "$CR" "$EMPTYCODE" $SUBJ
score "pre-fix code returns READY on prior art it cannot see" "$RC" 0
if grep -qi "prior-in-claude.md" "$OUTF"; then
  bad "pre-fix code named the file — the premise of this fix is wrong"
else
  ok "pre-fix code never names the file that holds the answer"
fi

echo "--- POSITIVE arm: prior art ONLY in the claude root ---"
run "$SRC" "$CR" "$EMPTYCODE" $SUBJ
score "shipping code returns HITS" "$RC" 1
says "shipping code names the file inside the claude root" "prior-in-claude.md"

echo "--- NEGATIVE arm: the fix is not a constant ---"
run "$SRC" "$CR" "$EMPTYCODE" $NOVEL
score "a genuinely novel subject still returns READY" "$RC" 0

echo "--- STALE arm: a mirror that is behind cannot hide the answer ---"
CG="$WORK/code-stale"; mkrepo "$CG/mirror" old.md "nothing of interest here"
( cd "$CG/mirror" && $GITQ remote add origin https://example.com/harness.git ) >/dev/null 2>&1
CRR="$WORK/claude-root-remote"; mkrepo "$CRR" shared.md "$ART"
( cd "$CRR" && $GITQ remote add origin https://example.com/harness.git ) >/dev/null 2>&1
run "$SRC" "$CRR" "$CG" $SUBJ
score "art absent from the stale mirror is still found at the root" "$RC" 1
says "names the file the stale mirror does not carry" "shared.md"
# and the pre-fix code, given the same stale mirror, sees nothing at all
run "$PREFIX_SH" "$CRR" "$CG" $SUBJ
score "pre-fix code + stale mirror = READY, the shipped failure mode" "$RC" 0

echo "--- DEDUP arm: closing the hole must not invent corroboration ---"
CG2="$WORK/code-fresh"; mkrepo "$CG2/mirror" shared.md "$ART"
( cd "$CG2/mirror" && $GITQ remote add origin https://example.com/harness.git ) >/dev/null 2>&1
run "$SRC" "$CRR" "$CG2" $SUBJ
score "root plus an up-to-date mirror reports hits" "$RC" 1
says "declares one clone group over the two checkouts" "2 checkouts of https://example.com/harness"
N=$(grep -c 'shared\.md' "$OUTF")
if [[ "$N" -eq 1 ]]; then ok "one file in two checkouts is ONE candidate (got $N)"
else bad "clone dedup — want 1 listing of shared.md, got $N"; fi

echo "--- UNSEARCHABLE arm: a third root that cannot be read halts ---"
run "$SRC" "$WORK/no-such-claude-root" "$EMPTYCODE" $SUBJ
score "missing claude root is NOT_EXECUTED, never READY" "$RC" 2
says "names the claude root as the reason" "claude"

echo
echo "subjects inspected: $SUBJECTS"
if [[ "$SUBJECTS" -eq 0 ]]; then
  echo "ZERO SUBJECTS INSPECTED — exit 2, which is NOT a pass."
  exit 2
fi
if [[ $FAILS -eq 0 ]]; then
  echo "CONTROL PASSED ($CHECKS checks over $SUBJECTS subjects)"; exit 0
else
  echo "CONTROL FAILED: $FAILS of $CHECKS checks"; exit 1
fi
