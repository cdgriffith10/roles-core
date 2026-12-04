#!/usr/bin/env bash
# trailhead/preflight.sh — prior-art preflight. Refuses to return a clean result
# it cannot justify.
#
# UNIT: one MATCHING FILE — a distinct file whose content or filename contains at
# least MIN_COV (2, or 1 for a single-term subject) of the subject's 4+-character
# terms, deduplicated by (remote identity, repo-relative path) so one logical file
# held in N checkouts counts once. That is what `PRIOR ART: N file(s)` reports.
#
# The unit is written down here because it was NOT obvious from the output and was
# twice described wrongly in one conversation on 2026-08-18 — once as a corpus size,
# once as an unspecified "hit count" — before anyone read this file. Two things it
# is NOT: it is not the number of files SEARCHED (that is `files inspected`), and it
# is not a count of prior art. See docs/decisions/2026-08-19-trailhead-hit-count-
# does-not-discriminate.md for what it measures instead.
#
# WHY THE SHAPE IS ODD
# The failure this guards is not "the search was bad". Measured 2026-08-12: both
# duplicated-work incidents involved prior art a single grep would have found,
# and a same-day findability test scored 10 of 10. The failures were upstream of
# any query being issued. So this script has exactly two jobs:
#   1. be fast enough that running it beats skipping it. A gate slower than the
#      impatience it guards against gets bypassed, and then it is theatre.
#   2. make a zero result distinguishable from a search that never ran. Every
#      scope reports whether it EXECUTED, separately from what it CONCLUDED.
#
# THIS SCRIPT DOES NOT CLAIM TO FIND PRIOR ART. Measured 2026-08-12: no keyword
# ranking (AND, term coverage, term frequency, repo-level frequency) surfaces
# night_night/rulebook.py for the natural subject "completion gate worker diff",
# because that file contains zero occurrences of "completion". Do not add a
# cleverer ranker and do not restore AND-matching. The job is (a) prove a search
# executed, distinguishably from a search that found nothing, and (b) force a
# written disposition.
#
# EXIT CODES (four states; only 0 permits continuation)
#   0  READY        every scope executed, no candidates
#   1  HITS         candidates found; disposition each before starting
#   2  NOT_EXECUTED a scope failed to execute, or nothing was inspected
#   3  USAGE
#
# USAGE
#   preflight.sh "completion gate worker diff"     # terms OR-ed, 4+ chars
#   preflight.sh --scope ~/somewhere-else "term"
#   preflight.sh --self-test                       # prove the gate can fail
#
# shellcheck disable=SC2046
# SC2046 (word splitting on an unquoted command substitution) is disabled at
# FILE scope here, and for this one code only, because this file's self-test
# harness is built on one deliberate idiom repeated ~110 times:
#     expect "<description>" $(<predicate> && echo 0 || echo 1)
# The substitution yields exactly one word, "0" or "1", by construction:
# `echo 0` and `echo 1` are its only producers, so there is nothing to split.
# Per-line disables would add ~110 comment lines to one test harness for zero
# additional information. REMOVAL CONDITION: rewrite the `expect` helper to
# take an already-evaluated status argument instead of a substitution, then
# delete this directive.
set -uo pipefail

# CAPTURED ONCE, HERE, BEFORE ANYTHING ELSE RUNS (#170).
#
# ledger_write's cwd column is supposed to answer "where was this run LAUNCHED
# from", and the only faithful way to answer that is to read $PWD before this
# script's own body has any chance to change it. Today nothing does: every `cd`
# below lives inside a `( ... )` subshell (scout S2, 2026-08-25), so a bare
# `$PWD` read at ledger_write time is still correct. This is PROPHYLACTIC, not a
# fix for a live defect -- it removes the dependency on that invariant holding
# forever, so a future edit that adds one un-subshelled `cd` drifts nothing but
# its own local reasoning, never the record of where the run began. See D30.
LAUNCH_PWD="$PWD"

VAULT="${TRAILHEAD_VAULT:-$HOME/brain-actual-intelligence}"
CODE_ROOT="${TRAILHEAD_CODE_ROOT:-$HOME/code}"
# THIRD ROOT — the harness repo itself. ~/.claude IS the working tree of
# drakegriffith/claude-harness, and until 2026-08-18 no declared root reached
# it: VAULT and CODE_ROOT were the whole corpus, and neither contains it. So the
# gate that exists to stop harness work being re-derived could not see the repo
# where harness work lands, and it reported that absence as VERDICT: READY —
# byte-identical to a genuinely clean search.
#
# Coverage came only from ~/code/claude-harness, a clone made 2026-08-17 that
# nothing refreshes (no cron, no launchd, no hook: enumerated, zero). Measured
# at the time of this fix: 10 files present here and absent there, 11 more with
# different content, 2 commits behind within hours of a manual fast-forward.
# A proxy nobody updates is a blind spot wearing a scope's clothing.
#
# Note it is scanned through the GIT arm, never the rg arm. ~/.claude is ~6GB of
# transcripts and caches around 429 tracked files; `git ls-files` applies the
# repo's own deny-by-default .gitignore, so the corpus is the hand-written files
# and nothing else. That is also why `.claude` STAYS in the EXC glob list below:
# that glob governs the rg arm, whose job is to keep per-repo `*/.claude/`
# directories and this 6GB tree out of plain-directory scans. The two are not in
# conflict, and deleting the glob to "let .claude in" would re-admit the 6GB.
CLAUDE_ROOT="${TRAILHEAD_CLAUDE_ROOT:-$HOME/.claude}"
EXTRA_SCOPES=(); SELFTEST=0
MAX_SHOW="${TRAILHEAD_MAX_SHOW:-40}"
PARALLEL="${TRAILHEAD_PARALLEL:-12}"

# ---------------------------------------------------------------------------
# RUN LEDGER
#
# The gate had no record of its own firing. That makes the numerator of "is
# trailhead actually used?" unrecoverable: 10 runs and 300 runs leave identical
# traces. One row per invocation, appended, never read by this script.
#
# The sink is ONE expression on purpose. Redirecting CLAUDE_STATE_DIR (or
# CLAUDE_DIR) redirects the log by construction, so a test cannot write its own
# fixtures into the production ledger — the failure that put 567 self-test rows
# into the real hook-health log. The internal --self-test below re-points it and
# asserts the production path stayed untouched.
#
# This ledger records that a run HAPPENED and what it concluded. It does NOT
# record whether the session should have run it — the denominator is still
# unmeasured, so a low row count here is not yet evidence of low compliance.
#
# WHERE IT LIVES, AND WHY NOT UNDER ~/.claude (#162 S1/S5, 2026-08-25)
#
# The default used to be `${CLAUDE_STATE_DIR:-${CLAUDE_DIR:-$HOME/.claude}/state}`,
# i.e. INSIDE a declared search root, and `ledger_write` mkdir -p'd it from the
# EXIT trap — which fires on a HALT. Measured on a machine with no harness:
#
#   run 1  halts "declared claude root does not exist: ~/.claude"  ...and, on the
#          way out, CREATES ~/.claude/state to write the row explaining the halt.
#   run 2  passes check_root over that directory. The root now "exists"; the only
#          thing in it is run 1's log.
#   run 3  the fabricated root is not a git repo, so it is scanned through the rg
#          arm, and the report names ~/.claude/state/trailhead-runs.jsonl as
#          PRIOR ART. The tool's memory of being asked is served back as an
#          answer.
#
# A halt that fabricates the root it halted on unlocks itself on the next run,
# and the unlock is silent: run 2 is byte-identical to a genuinely healthy root.
# Two changes, and each is needed on its own. (1) The default moves off
# $HOME/.claude entirely, to the XDG state directory, so on a stranger's machine
# the record of a run cannot be mistaken for a corpus. (2) `ledger_write`
# refuses to CREATE any directory that is, or contains, a declared search root
# — see `ledger_fabricates_root` — so an explicit CLAUDE_STATE_DIR pointed back
# inside a missing root cannot re-open the same hole.
#
# CLAUDE_STATE_DIR stays the explicit override and is unchanged: the harness sets
# it, and creating a state directory INSIDE a root that already exists is still
# allowed (that is the harness's own layout, ~/.claude/state, and it fabricates
# nothing). CLAUDE_DIR is no longer consulted; it only ever named a Claude-Code
# directory, which is exactly the thing the ledger must stop living in.
# ---------------------------------------------------------------------------
LEDGER_DIR="${CLAUDE_STATE_DIR:-${XDG_STATE_HOME:-$HOME/.local/state}/trailhead}"
LEDGER="$LEDGER_DIR/trailhead-runs.jsonl"
LEDGER_ARMED=0
# Pre-declared so an early exit (usage, no valid term) can still write a row
# under `set -u`. The main body overwrites all of these with real values.
SCOPES=(); HIT_COUNT=0; INSPECTED=0; DEAD=0; SILENT=0; SUBJECT=""

# A VERDICT IS A CLAIM, AND ONLY THE VERDICT BLOCK MAY MAKE ONE.
#
# Set to 1 immediately before the verdict `if` at the foot of this file, and
# nowhere else. Deliberately NOT set by any earlier exit path: `halt` and the
# usage exits carry their own honest codes and are recorded as themselves.
#
# Measured 2026-08-19, reproduced deterministically (`kill -TERM` at 25s of a
# live scan, CLAUDE_STATE_DIR redirected to a temp dir so the production ledger
# was untouched):
#
#   {"subject":"gate blocks commits during solar eclipse","verdict":"READY",
#    "exit":0,"hits":0,"inspected":0,"scopes":2,"scopes_executed":2,...}
#
# The caller correctly saw 143. The LEDGER -- the only durable record this gate
# keeps of itself -- recorded a killed scan as a clean one, because `$?` in an
# EXIT trap after a signal is not the status of any conclusion this script
# reached. It reached none. One such row was already sitting in the production
# ledger before this fix.
#
# `inspected:0` beside `scopes_executed:2` is the tell, and the two fields
# contradict each other ON THE SAME ROW, which is why the second half of this
# fix stops claiming an execution tally that never ran.
VERDICT_REACHED=0
TALLY_DONE=0

# Verdict is derived from the exit code, not from a second variable set beside
# each echo. One contract, so the row can never disagree with what the gate told
# the caller. The one exception is stated above and is a REFUSAL, never a claim:
# an exit status that asserts a conclusion (0 READY / 1 HITS) is only believed
# when the block that draws conclusions was actually reached.
ledger_verdict() {
  if [[ $VERDICT_REACHED -eq 0 && ( "$1" -eq 0 || "$1" -eq 1 ) ]]; then
    printf 'NOT_EXECUTED'; return
  fi
  case "$1" in
    0) printf 'READY' ;; 1) printf 'HITS' ;;
    2) printf 'NOT_EXECUTED' ;; 3) printf 'USAGE' ;; *) printf 'ABEND' ;;
  esac
}

# Runs on EVERY exit path, including a crash. Must never alter the exit code and
# must never fail loudly: a broken ledger is not a reason to block work.
# EVERY STRING SLOT, NOT JUST THE SUBJECT (#80, 2026-08-20).
#
# This escaper existed and was applied to exactly ONE of the five string slots.
# `ts`, `verdict`, `cwd` and `session` were interpolated raw, so a newline in
# any of them split the row across two lines mid-string -- shape #1 of #80, and
# 11 of the 173 lines in the production ledger on 2026-08-20 are the head or the
# tail of such a row.
#
# Not hypothetical, and reproduced on the SHIPPING file at both ends:
#
#   CLAUDE_CODE_SESSION_ID=$'abc\n  2026-07-23  5/6 x1 content ~/...json' \
#     preflight.sh "widget alpha beta gamma"    -> 2 lines, 0 parseable
#   cd "$(printf 'a\nb')" && preflight.sh ...   -> 2 lines, 0 parseable
#
# The second is the tell that this is a real production path rather than a
# contrived one: `$PWD` is not something the caller opts into.
#
# Three louder hypotheses were measured and are RULED OUT; do not re-chase them.
#   - O_APPEND interleaving of concurrent row writes. 1200 rows from 6 writers
#     against 4 interleaving report appenders produced 0 fragments: the row
#     printf reaches the file in ONE write.
#   - stdout pointed at the ledger (the second writer, closed at 30d964c). 8
#     concurrent runs, 3 of them writing their report into the ledger: 231
#     unparseable lines, 0 torn rows. It makes stray lines, not torn ones.
#   - a forked stdio buffer flushing a stale tail into each `$( )` capture.
#     bash 3.2.57 flushes; 3000 buffered lines followed by `$(date)`,
#     `$(func)` and `$(printf|sed|tr)` all captured clean.
jesc() { printf '%s' "${1:-}" | sed 's/\\/\\\\/g; s/"/\\"/g' | tr -d '\n\r\t'; }

# THE LEDGER MAY NOT INVENT A SEARCH ROOT (#162 S1, 2026-08-25).
#
# `mkdir -p` creates every missing ancestor, so a sink underneath a root that
# does not exist yet CREATES that root on the way out of the halt that named it
# missing. The next run then passes check_root over the hole this one dug. The
# default sink no longer lives there, but a default is not a guarantee:
# CLAUDE_STATE_DIR is an override anyone can point back inside a missing root,
# and the failure it produces is a silent self-unlock, not an error.
#
# Prints the offending directory and returns 0 when creating $1 would bring a
# declared root into existence; prints nothing and returns 1 otherwise. Three
# cases, and only the third is refused:
#   - the sink already exists                 nothing is created         ALLOW
#   - the sink is inside an EXISTING root      creates a child of a real
#                                              root; this is the harness's
#                                              own ~/.claude/state layout  ALLOW
#   - a directory that would be created IS a declared root, or CONTAINS
#     one (ancestor fabrication, e.g. inventing $HOME itself)             REFUSE
#
# Comparison is lexical and never realpath: the paths in question do not exist
# yet, so there is nothing to resolve, and a symlink cannot be followed to a
# root that has not been created either.
ledger_fabricates_root() {
  local d="${1%/}" pending="" p r
  [[ -n "$d" ]] || return 1
  case "$d" in /*) ;; *) d="$PWD/$d" ;; esac
  # Every directory `mkdir -p "$1"` would have to create, deepest first.
  while [[ -n "$d" && "$d" != "/" && ! -d "$d" ]]; do
    pending="$pending$d
"
    d="${d%/*}"; [[ -n "$d" ]] || d="/"
  done
  [[ -n "$pending" ]] || return 1
  while IFS= read -r p; do
    [[ -n "$p" ]] || continue
    for r in "$VAULT" "$CODE_ROOT" "$CLAUDE_ROOT" ${EXTRA_SCOPES+"${EXTRA_SCOPES[@]}"}; do
      r="${r%/}"; [[ -n "$r" ]] || continue
      case "$r" in /*) ;; *) r="$PWD/$r" ;; esac
      if [[ "$r" == "$p" || "$r" == "$p"/* ]]; then printf '%s' "$p"; return 0; fi
    done
  done <<< "$pending"
  return 1
}

ledger_write() {
  local rc="$1"
  [[ $LEDGER_ARMED -eq 1 ]] || return 0
  LEDGER_ARMED=0
  local esc ts_f vd_f cwd_f sess_f
  esc=$(jesc "${SUBJECT:-}")
  ts_f=$(jesc "$(date -u +%Y-%m-%dT%H:%M:%SZ)")
  vd_f=$(jesc "$(ledger_verdict "$rc")")
  # $LAUNCH_PWD, NOT THE LIVE $PWD (#170): the row's cwd is a claim about where
  # the run STARTED, and reading the live value here would let any later `cd`
  # -- present or future -- answer a different question than the one the column
  # name asks. See the capture note at the top of this file, and D30.
  cwd_f=$(jesc "$LAUNCH_PWD")
  sess_f=$(jesc "${CLAUDE_CODE_SESSION_ID:-${CLAUDE_SESSION_ID:-unknown}}")

  # SLOT CONTAMINATION IS NOT ROW SHAPE, and since 7972a12 it is the SILENT half
  # of #80 (W6, 2026-08-20). `jesc` deletes \n\r\t, so a value that arrives
  # already carrying foreign text no longer TEARS the row -- it produces a
  # perfectly parseable row with garbage inside a slot. That is strictly worse
  # than a tear: a torn row announces itself to any reader, a poisoned one does
  # not, and every count of "parseable rows" scores it green.
  #
  # THIS IS WHAT THE 2026-08-19 ROWS ACTUALLY ARE, and it corrects the open
  # question this issue was left on. That comment sent the next reader at
  # interleaving -- the row printf reaching the file in several write() calls
  # with another writer's bytes landing between. REFUTED by the file itself:
  # `"subject":"` occurs exactly 136 times against 136 lines beginning `{`, so
  # not one row lost a byte, and interleaving cannot produce a whole row's worth
  # of intact fields in order. The foreign text is INSIDE the values:
  #
  #   {"ts":"2026-08-19T18:41:43Z\n  2026-08-03  7/7 x1 content ~/...md","subject":" ...
  #
  # `ts` is `$(date -u ...)`. A date that comes back carrying a prior-art table
  # line was contaminated in the CAPTURE, upstream of every write, so no
  # write-side fix can see it and none of the three ruled-out hypotheses apply.
  #
  # What the sink CAN check is each slot against what it is allowed to be. `ts`
  # is a fixed-width UTC timestamp and `verdict` is a closed set of five words;
  # neither can legitimately be anything else, so this is a derivable oracle
  # rather than a pin. A row that fails is still WRITTEN -- #80's harm is that a
  # run which cannot be described is indistinguishable from one that never
  # happened -- but it is written as a row that SAYS it is contaminated.
  local slot_bad=""
  case "$ts_f" in
    [0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9]:[0-9][0-9]:[0-9][0-9]Z) ;;
    *) slot_bad="ts" ;;
  esac
  case "$vd_f" in
    READY|HITS|NOT_EXECUTED|USAGE|ABEND) ;;
    *) slot_bad="${slot_bad:+$slot_bad+}verdict" ;;
  esac
  # REFUSE, and say so, rather than digging the hole described above. Losing one
  # row is a cost; leaving behind a directory that the NEXT run reads as a
  # searchable root is a false clean. The stderr line is the record in that case:
  # the ledger is the only durable place a run can say it happened, so when it
  # cannot be written the caller has to be told once, out loud, on the stream
  # that is never the ledger. It does not change the exit code and does not stop
  # the run — a broken ledger is still not a reason to block work.
  local fab
  fab=$(ledger_fabricates_root "$LEDGER_DIR")
  if [[ -n "$fab" ]]; then
    printf 'trailhead: run ledger NOT written. Creating %s would invent a declared search root; a halt must not fabricate the root it halted on. Point CLAUDE_STATE_DIR outside every search root.\n' \
      "$fab" >&2
    return 0
  fi
  mkdir -p "$LEDGER_DIR" 2>/dev/null || return 0
  # `null`, never a number, when the per-scope tally never ran. Zero is a count
  # and would be read as one; the honest value for "nobody looked" is absence.
  local exec_field="null"
  [[ $TALLY_DONE -eq 1 ]] && exec_field=$((${#SCOPES[@]} - ${DEAD:-0} - ${SILENT:-0}))
  # ONE printf, ONE line, assembled first and written once.
  #
  # COUNT THE UNIT. "26 of 104 rows unparseable" (#80, 2026-08-19) counted LINES
  # and called them rows. Re-derived 2026-08-20 over the same file, unit stated:
  # 173 newline-terminated LINES, 125 parseable. Of the 48 that are not, 11 are
  # a row head and 11 the matching tail, so 11 ROWS are torn; the other 26 lines
  # (19 stray report text, 7 blank) are foreign lines BETWEEN rows and were
  # never rows at all. So the ledger holds 136 recorded runs, not 173, and the
  # torn-row rate is 11/136 = 8.1%, not 27.7%. Both numbers are real and they
  # answer different questions; the 27.7% one is not the denominator anyone
  # asking "how often does preflight pass?" wants.
  local row
  row=$(printf '{"ts":"%s","subject":"%s","verdict":"%s","exit":%d,"reached_verdict":%s,"hits":%s,"inspected":%s,"scopes":%s,"scopes_executed":%s,"cwd":"%s","session":"%s","pid":%d}' \
    "$ts_f" "$esc" "$vd_f" "$rc" \
    "$([[ $VERDICT_REACHED -eq 1 ]] && printf true || printf false)" \
    "${HIT_COUNT:-0}" "${INSPECTED:-0}" "${#SCOPES[@]}" "$exec_field" \
    "$cwd_f" "$sess_f" "$$")
  # A ROW IS ONE LINE, and that is now asserted rather than assumed. Per-slot
  # escaping is only as complete as the list of slots; the next field added to
  # this printf will not go through `jesc` unless its author remembers. This
  # catches that, and it is the check the file did not have, so a torn record
  # became a silent one. The fallback keeps ts, exit and pid: #80's harm is that
  # an unparseable row is indistinguishable from a run that never happened, so
  # a run that cannot be described in full must still be able to say it ran.
  case "$row" in
    *"
"*) row=$(printf '{"ts":"%s","subject":"","verdict":"%s","exit":%d,"reached_verdict":%s,"hits":null,"inspected":null,"scopes":null,"scopes_executed":null,"cwd":"","session":"","pid":%d,"note":"row spanned more than one line; a value carried a newline"}' \
          "$ts_f" "$vd_f" "$rc" \
          "$([[ $VERDICT_REACHED -eq 1 ]] && printf true || printf false)" "$$") ;;
  esac
  # A contaminated slot replaces the row with one that keeps only what is still
  # trustworthy. `ts` is emptied rather than re-derived: a second `$(date)` call
  # runs through the same contaminated capture and would poison the replacement
  # too. Line ORDER in an append-only file already carries the ordering, so an
  # empty ts costs a reader nothing it cannot recover.
  if [[ -n "$slot_bad" ]]; then
    local ts_ok="$ts_f" vd_ok="$vd_f"
    case "$slot_bad" in *ts*) ts_ok="" ;; esac
    case "$slot_bad" in *verdict*) vd_ok="ABEND" ;; esac
    row=$(printf '{"ts":"%s","subject":"","verdict":"%s","exit":%d,"reached_verdict":%s,"hits":null,"inspected":null,"scopes":null,"scopes_executed":null,"cwd":"","session":"","pid":%d,"note":"slot contamination: %s"}' \
      "$ts_ok" "$vd_ok" "$rc" \
      "$([[ $VERDICT_REACHED -eq 1 ]] && printf true || printf false)" "$$" "$slot_bad")
  fi
  # An EMPTY row is a bare newline in the ledger, which reads as a torn line and
  # is indistinguishable from a run that never happened. Three such blank lines
  # were in the production file on 2026-08-20. `row` can only be empty if the
  # assembling printf failed, so record THAT rather than a blank: a run happened
  # and the record of it could not be built.
  [[ -n "$row" ]] || row=$(printf '{"ts":"%s","subject":"","verdict":"ABEND","exit":%d,"reached_verdict":false,"hits":null,"inspected":null,"scopes":null,"scopes_executed":null,"cwd":"","session":"","pid":%d,"note":"row assembly failed"}' \
    "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$rc" "$$")
  printf '%s\n' "$row" >> "$LEDGER" 2>/dev/null || true
  return 0
}
trap 'ledger_write $?' EXIT

usage() {
  cat <<'EOF'
trailhead preflight — prove a prior-art search executed before costly work starts.

  preflight.sh "completion gate worker diff"
  preflight.sh --scope /path/to/dir "subject terms"
  preflight.sh --self-test

exit 0 READY | 1 HITS | 2 NOT_EXECUTED | 3 USAGE
env: TRAILHEAD_VAULT TRAILHEAD_CODE_ROOT TRAILHEAD_CLAUDE_ROOT
     TRAILHEAD_MAX_SHOW TRAILHEAD_PARALLEL
EOF
}

# ARMED HERE, NOT AT THE FOOT OF THE FILE (#162 S8, 2026-08-25).
#
# "One row per invocation" was false for exactly the invocations a stranger is
# most likely to produce. The arming line used to sit below the self-test block,
# AFTER the ripgrep check and AFTER both usage exits, so the two cheapest ways to
# fail this gate — no rg on PATH (exit 2) and a malformed command line (exit 3) —
# left no trace at all. The numerator the ledger exists to supply was therefore
# systematically missing its failures, and "no rows" read as "nobody ran it"
# rather than "everybody who ran it fell out early". Note that the pre-declared
# SCOPES/HIT_COUNT/SUBJECT defaults above were already written FOR early exits:
# the intent was there, the arming line was in the wrong place.
#
# It is now armed before any exit path that has read argv, and the verdict tells
# the reader which kind of exit it was: USAGE for a command line, NOT_EXECUTED
# for a missing matcher.
#
# DISCARDED: keep `--help` unrecorded on the argument that reading the help is
# not an invocation of the gate. It costs an exception, and an exception is what
# produced this defect: the rule "every exit path writes one row" is checkable by
# reading the file, "every exit path except the ones we decided are not really
# runs" is not. A help read is one row saying USAGE, which is true.
LEDGER_ARMED=1

while [[ $# -gt 0 ]]; do
  case "$1" in
    --scope) [[ $# -ge 2 ]] || { usage >&2; exit 3; }; EXTRA_SCOPES+=("$2"); shift 2 ;;
    # DISARMED: the self-test is a test harness, not an invocation of the gate,
    # and its ~30 children each write their own row into a redirected sandbox.
    # A parent row would be the one row of the run that is NOT redirected, i.e.
    # the suite writing itself into the production ledger — the failure the
    # sandbox exists to prevent. This also covers the rg check below, which the
    # self-test reaches before its own block.
    --self-test) SELFTEST=1; LEDGER_ARMED=0; shift ;;
    -h|--help) usage; exit 3 ;;
    *) break ;;
  esac
done

short() { case "$1" in "$HOME"/*) printf "~%s" "${1#$HOME}" ;; *) printf "%s" "$1" ;; esac; }

halt() {
  echo
  echo "=============================================================="
  echo "VERDICT: NOT_EXECUTED — $1"
  echo "A search that did not run is not a search that found nothing. HALT."
  exit 2
}

# A CONFIG THE GATE CANNOT READ IS COULD-NOT-INSPECT (#174).
#
# TRAILHEAD_MAX_SHOW and TRAILHEAD_PARALLEL are read from the environment at the
# top of this file and then reach `[[ $RUNNING -ge $PARALLEL ]]` and
# `[[ $SHOWN -ge $MAX_SHOW ]]`. `[[ -ge ]]` ARITHMETIC-EXPANDS BOTH SIDES, and
# arithmetic expansion evaluates an array subscript, so a value is not merely a
# number that might be wrong -- it is an expression the shell runs. Measured on
# the shipping file, 2026-08-25, two separate harms from one unvalidated read:
#
#   TRAILHEAD_PARALLEL='SCOPES[$(touch /tmp/pwned)]'  -> /tmp/pwned is created
#   TRAILHEAD_PARALLEL=notanumber                     -> `set -u` kills the fan-out
#     loop mid-flight; the report stops after its header, no VERDICT line is ever
#     printed, and the process still EXITS 0. A caller writing
#     `preflight.sh "$subj" && start_work` therefore starts work on a run that
#     did not happen. (The LEDGER caught it -- the row says NOT_EXECUTED with
#     reached_verdict false, the #162 S8 guard doing its job -- but the ledger is
#     not what the caller reads.)
#
# So the exit-0-with-no-verdict is the worse half, and it needs no attacker: one
# typo in a shell profile produces it.
#
# VALIDATED HERE, not at the assignment lines, for two reasons that are the same
# reason: `halt` does not exist yet up there, and neither does the armed ledger.
# A refusal that leaves no row is the defect #162 S8 closed, and a refusal that
# does not use the house NOT_EXECUTED shape is one the reader has to learn twice.
#
# DISCARDED: clamp a bad value back to the default and carry on. It is one line
# shorter and it is the wrong direction on this gate -- a run under a
# configuration nobody can name is exactly the confident-verdict-over-an-unknown-
# corpus failure the whole file argues against. Silence is not evidence, and a
# silently substituted default is silence wearing a number.
check_int() { # check_int <env-name> <value> <min> <max>
  local n="$1" v="$2" lo="$3" hi="$4" clean
  # Printed back with control characters removed: the value is data, and a
  # refusal that lets it write its own line into the report is a smaller version
  # of the subject-forgery fixed further down.
  clean=$(printf '%s' "$v" | tr -d '[:cntrl:]')
  case "$v" in
    ''|*[!0-9]*) halt "$n must be a whole number between $lo and $hi; got: $clean" ;;
  esac
  # Length first, so the range comparison below -- which IS an arithmetic
  # expansion -- can never be handed enough digits to overflow into a negative.
  [[ ${#v} -le 9 ]] || halt "$n must be between $lo and $hi; got: $clean"
  # Safe: every character has been proved to be a digit, so there is no
  # expression left for the arithmetic context to evaluate.
  [[ "$v" -ge "$lo" && "$v" -le "$hi" ]] || halt "$n must be between $lo and $hi; got: $clean"
}
# MAX_SHOW's floor is 1, not 0. A cap of zero prints `PRIOR ART: N file(s)` and
# then lists none of them, which is a report that contradicts its own headline.
check_int TRAILHEAD_MAX_SHOW "$MAX_SHOW" 1 100000
check_int TRAILHEAD_PARALLEL "$PARALLEL" 1 256

command -v rg >/dev/null 2>&1 || { echo "trailhead needs ripgrep (rg)" >&2; halt "ripgrep (rg) is not on PATH; the non-git search arm cannot run."; }

# ---------------------------------------------------------------------------
# SELF TEST
#
# Six false-clean defects shipped past the previous self test, and every one of
# its six expectations used a single HEALTHY repo. A test that only ever passes
# measures nothing. So every case below either trips a defect (must exit 2, must
# never exit 0) or is the healthy control for one that does.
# ---------------------------------------------------------------------------
if [[ $SELFTEST -eq 1 ]]; then
  T=$(mktemp -d); EXPECT=0; FAILS=0
  GITQ="git -c user.email=t@t -c user.name=t -c commit.gpgsign=false -c init.defaultBranch=main"
  # $0 is whatever the caller typed, and `bash ./preflight.sh --self-test` makes
  # it RELATIVE. Every fixture below re-invokes the gate from the suite's own
  # cwd, where a relative $0 still resolves -- except the tear-cwd arm, which
  # `cd`s into a fixture directory first. There `bash "$0"` is a 127, the run
  # never starts, and the arm reports the gate's escaping as broken. Resolve the
  # path once, absolutely, so no fixture depends on how the suite was invoked.
  SELF=$(cd "$(dirname "$0")" && pwd -P)/$(basename "$0")

  expect() { # expect <label> <condition-result 0|1>
    EXPECT=$((EXPECT + 1))
    if [[ "$2" -eq 0 ]]; then echo "  [ok ] $1"; else echo "  [FAIL] $1"; FAILS=$((FAILS + 1)); fi
  }
  # run <vault> <coderoot> <subject...> -> sets RC and OUT
  # CLAUDE_STATE_DIR is redirected for every child run. Without it these ~20
  # invocations append fixture rows to the production ledger and the usage
  # count becomes a measure of how often the test ran.
  LEDGER_SANDBOX="$T/state"
  # TRAILHEAD_CLAUDE_ROOT is redirected for the same reason the ledger is: left
  # at its default every case below would search the REAL ~/.claude, so a
  # fixture's verdict would depend on what 25 concurrent sessions had committed
  # to the harness repo that minute. CR_FIX is a neutral one-file repo. The
  # cases that actually exercise the third root use run_cr and set it on
  # purpose.
  run() { local v="$1" c="$2"; shift 2
          OUT=$(TRAILHEAD_VAULT="$v" TRAILHEAD_CODE_ROOT="$c" \
                TRAILHEAD_CLAUDE_ROOT="$CR_FIX" \
                CLAUDE_STATE_DIR="$LEDGER_SANDBOX" "$0" "$@" 2>&1); RC=$?; }
  # run_cr <claude-root> <vault> <coderoot> <subject...>
  run_cr() { local cr="$1" v="$2" c="$3"; shift 3
             OUT=$(TRAILHEAD_VAULT="$v" TRAILHEAD_CODE_ROOT="$c" \
                   TRAILHEAD_CLAUDE_ROOT="$cr" \
                   CLAUDE_STATE_DIR="$LEDGER_SANDBOX" "$0" "$@" 2>&1); RC=$?; }
  expect_rc() { # expect_rc <label> <want>
    if [[ $RC -eq $2 ]]; then expect "$1 (exit $2)" 0; else expect "$1 — want exit $2, got $RC" 1; fi; }
  expect_says() {
    if grep -qi -- "$2" <<< "$OUT"; then expect "$1" 0; else expect "$1 — output never said '$2'" 1; fi; }
  expect_not() {
    if grep -qi -- "$2" <<< "$OUT"; then expect "$1 — output wrongly said '$2'" 1; else expect "$1" 0; fi; }

  mkvault() { mkdir -p "$1"; printf 'neutral baseline text for the control file\n' > "$1/CLAUDE.md"; }
  mkrepo() { # mkrepo <dir> <file> <content>
    mkdir -p "$1"; printf '%s\n' "$3" > "$1/$2"
    ( cd "$1" && $GITQ init -q . && $GITQ add -A && $GITQ commit -qm x ) >/dev/null 2>&1; }

  V="$T/vault"; mkvault "$V"
  EMPTYCODE="$T/code-empty"; mkdir -p "$EMPTYCODE"
  ART='the widget frobnicator lives here'
  SUBJ="frobnicator widget"
  # Neutral stand-in for ~/.claude. A REPO, not an empty directory: an empty one
  # would print the "verified empty" line on every single case and quietly turn
  # D11's expectation into a tautology.
  CR_FIX="$T/claude-neutral"; mkrepo "$CR_FIX" neutral.md "nothing of interest here"

  echo "--- baseline: the gate can find, and can pass ---"
  mkvault "$T/vfull"; printf '%s\n' "$ART" > "$T/vfull/prior.txt"
  run "$T/vfull" "$EMPTYCODE" $SUBJ
  expect_rc "finds planted prior art in the vault" 1
  expect_says "names the file it hit" "prior.txt"
  run "$T/vfull" "$EMPTYCODE" "zzzznotpresent qqqqnotpresent"
  expect_rc "clean subject passes" 0
  run "$T/vfull" "$EMPTYCODE" "abc de"
  expect_rc "rejects a subject with no 4+ char term" 3
  mkdir -p "$T/vempty"
  run "$T/vempty" "$EMPTYCODE" $SUBJ
  expect_rc "scope with zero files is NOT_EXECUTED, not clean" 2
  expect_says "says NOT_EXECUTED out loud" "NOT_EXECUTED"

  echo "--- D1: unborn HEAD (staged, never committed) ---"
  U="$T/c-unborn"; mkdir -p "$U/r1"; printf '%s\n' "$ART" > "$U/r1/prior.txt"
  ( cd "$U/r1" && $GITQ init -q . && $GITQ add -A ) >/dev/null 2>&1
  run "$V" "$U" $SUBJ
  expect_rc "unborn HEAD halts, never passes" 2
  expect_not "unborn HEAD is not rendered as READY" "VERDICT: READY"
  expect_says "names unborn HEAD as the reason" "head"
  C="$T/c-unborn-ctl"; mkrepo "$C/r1" prior.txt "$ART"
  run "$V" "$C" $SUBJ
  expect_rc "CONTROL: same repo committed reports hits" 1

  echo "--- D2: .git/objects emptied after a commit ---"
  O="$T/c-noobj"; mkrepo "$O/r1" prior.txt "$ART"; rm -rf "$O/r1/.git/objects"; mkdir -p "$O/r1/.git/objects"
  run "$V" "$O" $SUBJ
  expect_rc "missing object store halts" 2
  expect_not "missing object store is not rendered as READY" "VERDICT: READY"
  OC="$T/c-noobj-ctl"; mkrepo "$OC/r1" prior.txt "$ART"
  run "$V" "$OC" $SUBJ
  expect_rc "CONTROL: intact object store reports hits" 1

  echo "--- D3: unreadable scope (chmod 000) ---"
  L="$T/c-locked"; mkrepo "$L/r1" ok.txt "nothing here"
  mkdir -p "$L/locked"; printf '%s\n' "$ART" > "$L/locked/secret.txt"; chmod 000 "$L/locked"
  run "$V" "$L" $SUBJ
  RCL=$RC; chmod 755 "$L/locked" 2>/dev/null
  RC=$RCL; expect_rc "unreadable scope halts" 2
  LC="$T/c-locked-ctl"; mkrepo "$LC/r1" ok.txt "nothing here"; mkdir -p "$LC/plain"; printf '%s\n' "$ART" > "$LC/plain/secret.txt"
  run "$V" "$LC" $SUBJ
  expect_rc "CONTROL: readable sibling of the same shape reports hits" 1
  run "$V" "$EMPTYCODE" --scope "$T/does-not-exist" $SUBJ
  expect_rc "--scope at a nonexistent path halts" 2

  echo "--- D4: declared vault root is not a searchable directory ---"
  printf 'x\n' > "$T/vault-is-a-file"
  run "$T/vault-is-a-file" "$C" $SUBJ
  expect_rc "TRAILHEAD_VAULT pointing at a regular file halts" 2
  expect_says "names the vault as the reason" "vault"
  run "$T/no-such-vault" "$C" $SUBJ
  expect_rc "TRAILHEAD_VAULT pointing at nothing halts" 2
  run "$V" "$T/no-such-code-root" $SUBJ
  expect_rc "TRAILHEAD_CODE_ROOT pointing at nothing halts" 2
  run "$V" "$C" $SUBJ
  expect_rc "CONTROL: both roots real, run proceeds" 1

  echo "--- D5: one scope of several fails => whole run NOT_EXECUTED ---"
  M="$T/c-multi"; mkrepo "$M/good1" a.txt "$ART"; mkrepo "$M/good2" b.txt "$ART"
  mkdir -p "$M/broken"; printf '%s\n' "$ART" > "$M/broken/c.txt"
  ( cd "$M/broken" && $GITQ init -q . && $GITQ add -A ) >/dev/null 2>&1
  run "$V" "$M" $SUBJ
  expect_rc "one dead scope among healthy ones is NOT a partial pass" 2
  expect_says "reports the count of scopes that did not execute" "did NOT execute"
  MC="$T/c-multi-ctl"; mkrepo "$MC/good1" a.txt "$ART"; mkrepo "$MC/good2" b.txt "$ART"; mkrepo "$MC/good3" c.txt "$ART"
  run "$V" "$MC" $SUBJ
  expect_rc "CONTROL: all three healthy reports hits" 1

  echo "--- D6: prior art only in an untracked file ---"
  UT="$T/c-untracked"; mkrepo "$UT/r1" README.md "unrelated readme"
  printf '%s\n' "$ART" > "$UT/r1/scratch-note.txt"
  run "$V" "$UT" $SUBJ
  expect_rc "untracked prior art is found" 1
  expect_says "names the untracked file" "scratch-note.txt"
  UTC="$T/c-untracked-ctl"; mkrepo "$UTC/r1" README.md "unrelated readme"
  run "$V" "$UTC" $SUBJ
  expect_rc "CONTROL: same repo without the untracked file is clean" 0

  echo "--- D7: match in the FILENAME only, never in content ---"
  FN="$T/c-filename"; mkrepo "$FN/r1" completion-gate-worker-diff.md "no relevant words in this body at all"
  run "$V" "$FN" "completion gate worker diff"
  expect_rc "filename-only prior art is found" 1
  expect_says "names the filename-only hit" "completion-gate-worker-diff.md"
  expect_says "marks the hit as a name match" "name"
  # DOCUMENTED LIMITATION, asserted rather than silently passed: a filename that
  # matches only ONE subject term falls under the coverage floor (>=2 terms) and
  # is NOT reported. Widening it would flood the report, which fails identically.
  FN1="$T/c-filename-1term"; mkrepo "$FN1/r1" completion.md "no relevant words in this body at all"
  run "$V" "$FN1" "completion gate worker diff"
  expect_rc "LIMITATION (documented): a 1-term filename match is below the coverage floor" 0

  echo "--- D8: two clones of one remote; prior art only in the later one ---"
  G="$T/c-clones"
  mkrepo "$G/aaa-first" f.md "nothing of interest"
  ( cd "$G/aaa-first" && $GITQ remote add origin https://example.com/x.git ) >/dev/null 2>&1
  mkrepo "$G/zzz-second" f.md "$ART"
  ( cd "$G/zzz-second" && $GITQ remote add origin https://example.com/x.git ) >/dev/null 2>&1
  run "$V" "$G" $SUBJ
  expect_rc "prior art in the second clone of a remote is NOT dropped" 1
  expect_says "names the clone that actually holds it" "zzz-second"
  expect_says "declares the clone group by remote and count" "2 checkouts of https://example.com/x"
  # Negative control for the group line. Without it, a line that prints
  # unconditionally (as one did, from the bash-reserved GROUPS array) reads as a
  # pass forever.
  NG="$T/c-noclones"; mkrepo "$NG/one" f.md "nothing"
  ( cd "$NG/one" && $GITQ remote add origin https://example.com/one.git ) >/dev/null 2>&1
  mkrepo "$NG/two" g.md "nothing"
  ( cd "$NG/two" && $GITQ remote add origin https://example.com/two.git ) >/dev/null 2>&1
  run "$V" "$NG" $SUBJ
  expect_not "CONTROL: distinct remotes print no clone-group line" "clone group"
  # and the anti-corroboration property still holds: identical file in both
  # clones is reported once, not twice.
  G2="$T/c-clones-same"
  mkrepo "$G2/aaa" f.md "$ART"; ( cd "$G2/aaa" && $GITQ remote add origin https://example.com/y.git ) >/dev/null 2>&1
  mkrepo "$G2/bbb" f.md "$ART"; ( cd "$G2/bbb" && $GITQ remote add origin https://example.com/y.git ) >/dev/null 2>&1
  run "$V" "$G2" $SUBJ
  n=$(grep -c 'f\.md' <<< "$OUT")
  if [[ "$n" -eq 1 ]]; then expect "the same file in two clones is one candidate, not two" 0
  else expect "clone dedup of identical paths — want 1 listing, got $n" 1; fi

  echo "--- D9: hyphen and underscore vs spaced prior art ---"
  H="$T/c-hyphen"; mkrepo "$H/r1" p.md "we built a worker diff harness gate here"
  run "$V" "$H" "worker-diff harness_gate"
  expect_rc "hyphenated/underscored subject matches spaced prior art" 1
  H2="$T/c-hyphen2"; mkrepo "$H2/r1" p.md "we built a worker-diff harness_gate here"
  run "$V" "$H2" "worker diff harness gate"
  expect_rc "spaced subject matches hyphenated prior art" 1

  echo "--- D10: the matcher itself is missing ---"
  # The state dir is redirected here like it is for every other child run, and
  # since #162 S8 that is load-bearing rather than tidy: this halt now WRITES a
  # row, so an unredirected run would append a sentinel-subject row to the real
  # production ledger — the leak the D15 arm below exists to catch.
  RG_DIR="$LEDGER_SANDBOX/no-rg"; rm -rf "$RG_DIR"; mkdir -p "$RG_DIR"
  # PATH=/usr/bin:/bin used to stand in for "no rg installed", which only holds
  # where rg is NOT under one of those two directories. On Debian/Ubuntu, apt
  # installs ripgrep to /usr/bin/rg, so on that box this fixture would go red
  # over a perfectly healthy tool -- a false red the harness cannot ship.
  #
  # Build the PATH instead: an otherwise-empty directory holding symlinks to
  # only what this child actually calls before it halts -- bash, to run the
  # script itself (invoked directly below, not through the #!/usr/bin/env
  # shebang, so env is never in the chain); sed and tr, inside jesc; date and
  # mkdir, inside ledger_write, whose row-write T4 made load-bearing here -- and
  # nothing named rg, anywhere.
  RG_PATH="$T/no-rg-path"; rm -rf "$RG_PATH"; mkdir -p "$RG_PATH"
  for b in bash sed tr date mkdir; do
    bp=$(command -v "$b") && ln -s "$bp" "$RG_PATH/$b"
  done
  OUT=$(PATH="$RG_PATH" TRAILHEAD_VAULT="$C" TRAILHEAD_CODE_ROOT="$C" \
        TRAILHEAD_CLAUDE_ROOT="$CR_FIX" CLAUDE_STATE_DIR="$RG_DIR" \
        bash "$0" $SUBJ 2>&1); RC=$?
  expect_rc "ripgrep absent from PATH halts" 2
  # S8: this is the halt a stranger is most likely to hit, and it was the one the
  # ledger could not see, because the arming line sat below this check. The
  # negative control is the whole rest of the suite: ~30 sibling runs reach a
  # real verdict and record READY or HITS, so a row here is not a row that every
  # run writes regardless of what happened.
  RG_ROWS=$(wc -l < "$RG_DIR/trailhead-runs.jsonl" 2>/dev/null | tr -d ' ')
  expect "a run with no ripgrep still records ONE row (got ${RG_ROWS:-0})" \
    $([[ "${RG_ROWS:-0}" -eq 1 ]] && echo 0 || echo 1)
  expect "and that row says NOT_EXECUTED, exit 2" \
    $(grep -q '"verdict":"NOT_EXECUTED","exit":2' "$RG_DIR/trailhead-runs.jsonl" \
      2>/dev/null && echo 0 || echo 1)

  echo "--- D11: zero files, told apart from zero search ---"
  E="$T/c-emptydir"; mkrepo "$E/r1" prior.txt "$ART"; mkdir -p "$E/genuinely-empty"
  run "$V" "$E" $SUBJ
  expect_rc "a genuinely empty sibling directory does not halt the run" 1
  expect_says "reports the empty scope rather than hiding it" "verified empty"
  # ...but a scope whose file list is empty while files sit on disk is an
  # apparatus failure and must halt.
  I="$T/c-ignored"; mkrepo "$I/r1" README.md "unrelated"
  printf '*\n' > "$I/r1/.gitignore"; rm -f "$I/r1/README.md"
  ( cd "$I/r1" && $GITQ rm -q --cached README.md ) >/dev/null 2>&1
  printf '%s\n' "$ART" > "$I/r1/hidden-by-ignore.txt"
  run "$V" "$I" $SUBJ
  expect_rc "files on disk but an empty file list halts" 2
  expect_says "names the empty-list reason" "files-exist"

  echo "--- D13: the non-git matcher's exit status is READ, and 2 is not a pass ---"
  # The non-git branch runs its matcher and then reads `rc=$?`. If that status is
  # lost, a ripgrep that died is silently converted into a clean scan and
  # `content-arm-error` cannot fire on any input. The git branch above never had
  # this exposure because it captures the status of a command it ran directly.
  #
  # RE-ANCHORED BY #172, and the subject line changed with it. This block used to
  # be titled "pipefail is load-bearing": the branch read its status off the
  # pipeline `rg ... | sed > file`, where `$?` is SED's status unless `set -o
  # pipefail` is in force, and sed exits 0 on empty input. #172 deleted that pipe
  # -- the prefix strip was pasting a path into a sed program, see D23 -- so the
  # status is now read from an unpiped `rg`. What must not be deleted is the
  # `rc=$?` capture and its `-gt 1` test; `pipefail` at the top of the file is
  # now a default rather than the thing this fixture measures. The trigger and
  # both expectations below are UNCHANGED across that move, which is the point:
  # the protection was re-derived onto the new shape, not retired with the old.
  #
  # THIS SUBJECT IS GREEN TODAY AND THAT IS THE POINT. Nothing else in this file
  # says the non-git arm's status is inspected at all, so an ordinary tidy-up
  # deleting one line under the matcher would disarm it with no test going red.
  # Verified by mutation rather than by argument, both times. Before #172:
  # deleting `pipefail` turned both expectations below RED (exit 2 -> exit 1, and
  # the arm-error line disappears) and nothing else moved. After #172: deleting
  # `pipefail` leaves the whole suite green -- so that mutant no longer proves
  # anything and this block would have been measuring nothing -- while deleting
  # the `[[ $rc -gt 1 ]]` guard from the non-git branch turns exactly these two
  # RED, in the same direction, and nothing else. Do not "simplify" this away.
  #
  # Trigger is an unreadable SUBDIRECTORY, the cheapest real one: rg exits 2 while
  # still printing PARTIAL results, so the run looks complete and is not, and the
  # failure points at the flattering answer. 10 of 171 directories under ~/code are
  # non-git, so this is the live branch for every one of them.
  NG="$T/c-nongit"; mkdir -p "$NG/plainscope/unreadable"
  printf '%s\n' "$ART" > "$NG/plainscope/prior.txt"
  printf '%s\n' "$ART" > "$NG/plainscope/unreadable/hidden.txt"
  chmod 000 "$NG/plainscope/unreadable"
  run "$V" "$NG" $SUBJ
  chmod 755 "$NG/plainscope/unreadable"
  expect_rc "a non-git scope whose matcher exited 2 halts instead of reporting a verdict" 2
  expect_says "names the arm that failed rather than halting anonymously" "arm-error"

  echo "--- D12: a scope that reports nothing at all is not a clean scope ---"
  # Silence is not evidence: if a worker dies before writing its report, the run
  # must halt rather than count that scope as clean.
  run "$V" "$C" --scope "$T/vfull" $SUBJ
  expect_says "every scope is accounted for in the executed count" "of .* executed"

  echo "--- D14: the harness repo itself is a searched root ---"
  # THE DEFECT: ~/.claude is the working tree of claude-harness, and no declared
  # root reached it. Prior art that exists ONLY there produced VERDICT: READY,
  # which reads as "nobody has built this, go ahead" — the exact output a
  # genuinely clean corpus produces. A prior-art gate blind to the repo where
  # harness work lands is the failure it was built to prevent, wearing a pass.
  #
  # Every arm is paired. The positive arm proves the root is reached; the
  # negative arm proves the fix is not a constant that reports HITS regardless;
  # the missing-root arm proves an unsearchable third root halts rather than
  # degrading to a quiet two-root run, which is how this defect stayed invisible.
  CR="$T/claude-with-art"; mkrepo "$CR" prior-in-claude.md "$ART"
  run_cr "$CR" "$V" "$EMPTYCODE" $SUBJ
  expect_rc "prior art ONLY in the claude root is found" 1
  expect_says "names the file inside the claude root" "prior-in-claude.md"
  CRN="$T/claude-no-art"; mkrepo "$CRN" unrelated.md "nothing of interest here"
  run_cr "$CRN" "$V" "$EMPTYCODE" $SUBJ
  expect_rc "CONTROL: same root without the artifact stays READY" 0
  run_cr "$T/no-such-claude-root" "$V" "$EMPTYCODE" $SUBJ
  expect_rc "TRAILHEAD_CLAUDE_ROOT pointing at nothing halts" 2
  expect_says "names the claude root as the reason" "claude"
  printf 'x\n' > "$T/claude-is-a-file"
  run_cr "$T/claude-is-a-file" "$V" "$EMPTYCODE" $SUBJ
  expect_rc "TRAILHEAD_CLAUDE_ROOT pointing at a regular file halts" 2
  # The claude root and a ~/code clone of the SAME remote must collapse into one
  # clone group, so closing the blind spot does not manufacture corroboration by
  # reporting one logical file as two independent precedents.
  CRG="$T/claude-clone"; mkrepo "$CRG" shared.md "$ART"
  ( cd "$CRG" && $GITQ remote add origin https://example.com/harness.git ) >/dev/null 2>&1
  CG="$T/code-with-clone"; mkrepo "$CG/mirror" shared.md "$ART"
  ( cd "$CG/mirror" && $GITQ remote add origin https://example.com/harness.git ) >/dev/null 2>&1
  run_cr "$CRG" "$V" "$CG" $SUBJ
  expect_rc "claude root plus its ~/code mirror still reports hits" 1
  expect_says "declares the two checkouts as one clone group" "2 checkouts of https://example.com/harness"
  n=$(grep -c 'shared\.md' <<< "$OUT")
  if [[ "$n" -eq 1 ]]; then expect "one file in root+mirror is ONE candidate, not two" 0
  else expect "clone dedup across claude root and mirror — want 1 listing, got $n" 1; fi
  # And the case that motivated the whole fix: the mirror is STALE, so the file
  # exists only in the claude root. It must be found from the root, not missed
  # because a proxy nobody refreshes happens not to carry it yet.
  CG2="$T/code-stale-clone"; mkrepo "$CG2/mirror" old.md "nothing of interest here"
  ( cd "$CG2/mirror" && $GITQ remote add origin https://example.com/harness.git ) >/dev/null 2>&1
  run_cr "$CRG" "$V" "$CG2" $SUBJ
  expect_rc "prior art missing from a stale mirror is still found at the root" 1
  expect_says "names the file the stale mirror does not carry" "shared.md"

  echo "--- run ledger: records every invocation, isolates its own writes ---"
  # NAME THE UNIT: "rows written BY THIS SELF-TEST", not "rows in the file".
  #
  # This assertion used to compare `wc -l` before and after. That is a
  # repo-granularity enumerator answering a process-granularity question, and it
  # failed on 2026-08-19 for a reason that had nothing to do with isolation: ~20
  # sessions share this machine and one of them was running preflight for real,
  # so the production ledger legitimately grew mid-self-test. A leak detector that
  # fires on someone else's correct behaviour gets muted, and a muted detector is
  # the thing it was built to prevent.
  #
  # The self-test's subjects are deliberate sentinels that no real invocation
  # would carry, so a row bearing one IS a leak and a row not bearing one is not.
  # Recorded by byte offset rather than line count: only bytes appended after this
  # point are examined, so an unrelated row that was already there cannot count.
  # NOT the path spelled a second time. $LEDGER was computed at the top of this
  # file from the ambient environment, which is exactly what a child that failed
  # to inherit the sandbox would resolve to — so the leak check follows the
  # default wherever it moves (it moved on 2026-08-25, #162 S5) instead of
  # watching a location nothing writes to any more and reporting zero leaks.
  PROD_LEDGER="$LEDGER"
  PROD_OFFSET=$( [[ -f "$PROD_LEDGER" ]] && wc -c < "$PROD_LEDGER" || echo 0 )
  PROD_OFFSET=$(( PROD_OFFSET + 0 ))
  LFILE="$LEDGER_SANDBOX/trailhead-runs.jsonl"
  LBEFORE=$( [[ -f "$LFILE" ]] && wc -l < "$LFILE" || echo 0 )
  run "$T/vfull" "$EMPTYCODE" "zzzznotpresent qqqqnotpresent"
  LAFTER=$( [[ -f "$LFILE" ]] && wc -l < "$LFILE" || echo 0 )
  expect "one clean run appends exactly one row" \
    $([[ $((LAFTER - LBEFORE)) -eq 1 ]] && echo 0 || echo 1)
  LAST=$(tail -1 "$LFILE" 2>/dev/null)
  expect "row carries the READY verdict for exit 0" \
    $(grep -q '"verdict":"READY","exit":0' <<< "$LAST" && echo 0 || echo 1)
  expect "row carries the subject" \
    $(grep -q 'zzzznotpresent' <<< "$LAST" && echo 0 || echo 1)
  run "$T/vfull" "$EMPTYCODE" $SUBJ
  expect "a HITS run is recorded too, not just clean ones" \
    $(tail -1 "$LFILE" 2>/dev/null | grep -q '"verdict":"HITS","exit":1' && echo 0 || echo 1)
  expect "row reports a nonzero inspected count" \
    $(tail -1 "$LFILE" 2>/dev/null | grep -qv '"inspected":0,' && echo 0 || echo 1)
  run "$T/vfull" "$EMPTYCODE" "abc de"
  expect "a rejected subject is still recorded as USAGE" \
    $(tail -1 "$LFILE" 2>/dev/null | grep -q '"verdict":"USAGE","exit":3' && echo 0 || echo 1)

  echo "--- D15: a run that was KILLED must not record itself as clean ---"
  # Reproduced by hand 2026-08-19 and therefore owed a fixture: SIGTERM mid-scan
  # left `$?` at 0 inside the EXIT trap, and the ledger recorded verdict READY,
  # exit 0, inspected 0, scopes_executed 2 -- a killed scan and a clean one
  # sharing one observable. One such row reached the production ledger.
  #
  # THE FIXTURE ROTTED, AND THE WAY IT ROTTED IS THE LESSON (#162, 2026-08-25).
  #
  # It used to borrow the REAL vault as its slow substrate and kill at a fixed
  # `sleep 2`, on the reasoning that a fixture tree finishes too fast to kill.
  # Both halves decayed. The subject was "frobnicator widget kill fixture", and
  # the vault has since accumulated notes ABOUT this self-test, so the scan of a
  # sentinel subject now returns 285 hits -- a contaminated baseline, the test
  # feeding on writing about the test. Measured on this machine: that scan
  # finishes in 1.455s wall at 704% CPU, i.e. BEFORE the 2s signal. The child
  # exited 1 on its own, KRC was 1 instead of 143, and four expectations failed
  # to construct on every single run. Live data as an oracle degrades every time
  # someone writes about the test; a wall-clock deadline degrades every time
  # someone buys a faster machine. Neither is a property of the code under test.
  #
  # THE PRECONDITION IS NOW OBSERVED, NOT TIMED. A shim `rg` on PATH -- the same
  # device D18 uses for `date` -- marks the file the moment the matcher is
  # entered and then blocks. The child therefore CANNOT reach its tally until it
  # is killed, so there is no race to lose: poll for the marker, assert the child
  # is still alive, then signal. Roots are all sandbox trees, so nothing here
  # depends on the size or contents of any real corpus, and whether the subject
  # has prior art is irrelevant -- the run is killed before any hit is counted.
  #
  # Still asserted rather than assumed, and the assertions got STRONGER, not
  # weaker: if the matcher was never entered, or the child was already dead when
  # the signal was sent, or the run was not really killed, each is a reported
  # FAILURE. A test that quietly skips when its precondition is missing is the
  # defect it is testing for.
  KL="$LEDGER_SANDBOX/kill"; rm -rf "$KL"; mkdir -p "$KL/bin"
  KSUBJ="zzzznotpresent kill fixture"
  KMARK="$KL/scan-entered"; KPIDS="$KL/blocked.pids"
  # Records its own pid BEFORE exec so the blocked processes can be reaped, then
  # becomes the sleep, so the pid stays valid. It never returns, so the scope's
  # worker never reports and the parent never leaves `wait`.
  #
  # SHEBANG AND HELPER RESOLVED THE SAME WAY THE SHIPPED FILE RESOLVES THEM
  # (#174). This shim used to hardcode `#!/bin/bash` and `/bin/sleep` while the
  # script it tests starts `#!/usr/bin/env bash`. On a Nix or BSD host neither
  # absolute path exists, the shim fails to exec, and the fixture that proves a
  # KILLED run is not recorded as clean would fail for a reason that has nothing
  # to do with the defect -- a test that breaks on the wrong axis teaches its
  # reader to disable it. `sleep` is resolved HERE, before the shim directory is
  # prepended to PATH, so it can never resolve back into this same directory.
  KSLEEP=$(command -v sleep)
  cat > "$KL/bin/rg" <<KGEOF
#!/usr/bin/env bash
printf '%s\n' \$\$ >> "$KPIDS"
printf 'x' >> "$KMARK"
exec "$KSLEEP" 30
KGEOF
  chmod +x "$KL/bin/rg"
  PATH="$KL/bin:$PATH" CLAUDE_STATE_DIR="$KL" TRAILHEAD_VAULT="$T/vfull" \
    TRAILHEAD_CODE_ROOT="$EMPTYCODE" TRAILHEAD_CLAUDE_ROOT="$CR_FIX" \
    bash "$0" "$KSUBJ" > "$KL/report.txt" 2>&1 &
  KPID=$!
  # Bounded, so a shim that never fires ends the wait and FAILS loudly instead of
  # hanging the suite. 10s is ~40x the observed 0.25s, not a guess at scan speed.
  KTRY=0
  while [[ ! -s "$KMARK" && $KTRY -lt 200 ]]; do sleep 0.05; KTRY=$((KTRY + 1)); done
  expect "FIXTURE: the child was observed INSIDE the matcher, not merely started" \
    $([[ -s "$KMARK" ]] && echo 0 || echo 1)
  KALIVE=1; kill -0 $KPID 2>/dev/null && KALIVE=0
  expect "FIXTURE: and it was still running when the signal was sent" "$KALIVE"
  # The braces exist only to swallow bash's own "Terminated: 15" job notice, which
  # it writes to the SUITE's stderr when it reaps a signalled background job. The
  # status is still read from `wait`, so nothing about the assertion is hidden --
  # a suite whose expected output contains a scary line teaches readers to skim.
  { kill -TERM $KPID 2>/dev/null; wait $KPID; KRC=$?; } 2>/dev/null
  while read -r kp; do kill -TERM "$kp" 2>/dev/null; done < "$KPIDS" 2>/dev/null
  expect_rc_val() { if [[ $1 -eq $2 ]]; then expect "$3" 0; else expect "$3 (got $1)" 1; fi; }
  expect_rc_val "$KRC" 143 "FIXTURE: the run really was killed, not merely slow"
  KROW=$(tail -1 "$KL/trailhead-runs.jsonl" 2>/dev/null)
  expect "a killed run is NOT recorded as READY" \
    $(grep -q '"verdict":"READY"' <<< "$KROW" && echo 1 || echo 0)
  expect "a killed run is recorded as NOT_EXECUTED" \
    $(grep -q '"verdict":"NOT_EXECUTED"' <<< "$KROW" && echo 0 || echo 1)
  expect "the row says it never reached a verdict" \
    $(grep -q '"reached_verdict":false' <<< "$KROW" && echo 0 || echo 1)
  expect "scopes_executed is null, not a tally nobody counted" \
    $(grep -q '"scopes_executed":null' <<< "$KROW" && echo 0 || echo 1)
  # CONTROL: the SAME invocation -- same subject, same three roots -- with the
  # shim removed and no signal sent must reach a real verdict, so the four
  # expectations above cannot be satisfied by breaking every run. This is also
  # the negative control on the shim itself: it isolates the one variable the
  # fixture changes, which the old control (a different subject, run through a
  # different helper) never did.
  KC="$LEDGER_SANDBOX/kill-control"; rm -rf "$KC"; mkdir -p "$KC"
  CLAUDE_STATE_DIR="$KC" TRAILHEAD_VAULT="$T/vfull" \
    TRAILHEAD_CODE_ROOT="$EMPTYCODE" TRAILHEAD_CLAUDE_ROOT="$CR_FIX" \
    bash "$0" "$KSUBJ" > "$KC/report.txt" 2>&1
  KCRC=$?
  KCROW=$(tail -1 "$KC/trailhead-runs.jsonl" 2>/dev/null)
  expect "CONTROL: an uninterrupted run still reaches a verdict" \
    $(grep -q '"reached_verdict":true' <<< "$KCROW" && echo 0 || echo 1)
  # And it counted its scopes. `scopes_executed:null` above is only evidence if
  # the same run, left alone, reports a number there.
  expect "CONTROL: and it reports a scope tally, not null" \
    $(grep -q '"scopes_executed":null' <<< "$KCROW" && echo 1 || echo 0)
  expect_rc_val "$KCRC" 0 "CONTROL: and it exits on its own conclusion, not a signal"
  # Bytes appended to the production ledger since PROD_OFFSET, filtered to rows
  # carrying one of THIS self-test's sentinel subjects. Anything else appended
  # there is another session doing its job.
  PROD_TAIL=$( [[ -f "$PROD_LEDGER" ]] && tail -c "+$((PROD_OFFSET + 1))" "$PROD_LEDGER" 2>/dev/null || printf '')
  PROD_LEAKED=$(grep -c -e 'zzzznotpresent' -e 'frobnicator widget' <<< "$PROD_TAIL")
  PROD_LEAKED=${PROD_LEAKED:-0}
  # POSITIVE CONTROL, in the shipping path: the same predicate must find a leak
  # when one is present, or "0 leaks" is just a grep that never matches anything.
  PROD_CTL=$(grep -c -e 'zzzznotpresent' -e 'frobnicator widget' \
    <<< '{"subject":"zzzznotpresent qqqqnotpresent","verdict":"READY"}')
  expect "CONTROL: the leak predicate finds a planted leak row" \
    $([[ "$PROD_CTL" -eq 1 ]] && echo 0 || echo 1)
  expect "the self-test wrote ZERO rows to the production ledger" \
    $([[ "$PROD_LEAKED" -eq 0 ]] && echo 0 || echo 1)

  echo "--- D16: stdout aimed at the ledger is refused, not absorbed (#80) ---"
  # The second writer #80 asked for. Not another program: this one, with its
  # stdout redirected onto the record. Before the guard, one such invocation put
  # 92 report lines into the ledger and 1 JSON row.
  #
  # The ASSERTION is on the ledger's contents, not on the exit code alone: a
  # guard that exits 2 while still printing its banner into the file has fixed
  # nothing, and an exit-code-only test cannot see the difference.
  SO_DIR="$LEDGER_SANDBOX/stdout-guard"; rm -rf "$SO_DIR"; mkdir -p "$SO_DIR"
  SO_LED="$SO_DIR/trailhead-runs.jsonl"; : > "$SO_LED"
  TRAILHEAD_VAULT="$T/vfull" TRAILHEAD_CODE_ROOT="$EMPTYCODE" \
    TRAILHEAD_CLAUDE_ROOT="$CR_FIX" CLAUDE_STATE_DIR="$SO_DIR" \
    bash "$0" "zzzznotpresent stdout guard fixture" >> "$SO_LED" 2>"$SO_DIR/err.txt"
  SORC=$?
  expect "a run whose stdout IS the ledger exits 2, never 0 or 1" \
    $([[ $SORC -eq 2 ]] && echo 0 || echo 1)
  # Count the unit: lines in the ledger that are NOT a JSON object. Report text
  # is the population this is about, so count it directly rather than by absence
  # of error. The guard's own probe line is one of them and is counted too.
  SO_JUNK=$(grep -vc '^{' "$SO_LED" 2>/dev/null); SO_JUNK=${SO_JUNK:-0}
  expect "the ledger gained no non-JSON line (got $SO_JUNK)" \
    $([[ "$SO_JUNK" -eq 0 ]] && echo 0 || echo 1)
  # ONE ROW PER RUN, AND THE JUNK COUNT ABOVE CANNOT SEE THIS (#174).
  #
  # Both writers on this path emit valid JSON, so counting non-JSON lines scores
  # the defect green. The inode probe writes a parseable NOT_EXECUTED row THROUGH
  # the caller's redirect into this very file; the EXIT trap then appended a
  # SECOND row for the same invocation, because `exit 2` left LEDGER_ARMED set.
  # Two rows, one run -- so every count of "how often did the gate run?" double-
  # counts exactly the runs that were REFUSED, which is the population a
  # compliance number cares about most. Counting ROWS is the only assertion that
  # can tell one run from two.
  SO_ROWS=$(wc -l < "$SO_LED" 2>/dev/null | tr -d ' ')
  expect "a refused run appends EXACTLY ONE row, never two (got ${SO_ROWS:-0})" \
    $([[ "${SO_ROWS:-0}" -eq 1 ]] && echo 0 || echo 1)
  # And the surviving row is the refusal AND still says what was asked. Disarming
  # the trap is only correct if the row that remains describes the run; a row
  # with no subject is a run the ledger cannot name.
  expect "and that one row records NOT_EXECUTED at exit 2" \
    $(grep -q '"verdict":"NOT_EXECUTED","exit":2' "$SO_LED" 2>/dev/null && echo 0 || echo 1)
  expect "and it carries the subject, so the refused run is still identifiable" \
    $(grep -q '"subject":"zzzznotpresent stdout guard fixture"' "$SO_LED" 2>/dev/null \
      && echo 0 || echo 1)
  expect "the refusal is on STDERR, never into the ledger it protects" \
    $(grep -q 'stdout is the run ledger' "$SO_LED" 2>/dev/null && echo 1 || echo 0)
  expect "and the caller was told, on stderr, which file it is" \
    $(grep -q 'stdout is the run ledger' "$SO_DIR/err.txt" 2>/dev/null && echo 0 || echo 1)
  # POSITIVE CONTROL: the identical invocation with stdout anywhere else must
  # still run and still record exactly one parseable row. Without this the guard
  # could refuse every run and both expectations above would still pass.
  CTL_DIR="$LEDGER_SANDBOX/stdout-control"; rm -rf "$CTL_DIR"; mkdir -p "$CTL_DIR"
  TRAILHEAD_VAULT="$T/vfull" TRAILHEAD_CODE_ROOT="$EMPTYCODE" \
    TRAILHEAD_CLAUDE_ROOT="$CR_FIX" CLAUDE_STATE_DIR="$CTL_DIR" \
    bash "$0" "zzzznotpresent stdout guard fixture" > "$CTL_DIR/report.txt" 2>/dev/null
  CTLRC=$?
  expect "CONTROL: stdout to an ordinary file is untouched by the guard" \
    $([[ $CTLRC -eq 0 || $CTLRC -eq 1 ]] && echo 0 || echo 1)
  CTL_ROWS=$(wc -l < "$CTL_DIR/trailhead-runs.jsonl" 2>/dev/null | tr -d ' ')
  expect "CONTROL: that run still recorded exactly one row (got ${CTL_ROWS:-0})" \
    $([[ "${CTL_ROWS:-0}" -eq 1 ]] && echo 0 || echo 1)
  CTL_JUNK=$(grep -vc '^{' "$CTL_DIR/trailhead-runs.jsonl" 2>/dev/null); CTL_JUNK=${CTL_JUNK:-0}
  expect "CONTROL: and that row is a JSON object" \
    $([[ "$CTL_JUNK" -eq 0 ]] && echo 0 || echo 1)

  echo "--- D17: a newline in ANY value cannot tear the row (#80) ---"
  # #80 shape 1: one row torn across two lines mid-string. Only SUBJECT was ever
  # escaped; ts, verdict, cwd and session went in raw. Two slots are poisoned
  # here because one is arguable and the other is not: a caller CHOOSES its
  # session id, but nobody chooses to be run from a directory whose name has a
  # newline in it, and $PWD reaches the row either way.
  #
  # Assertions are on the LEDGER's line count and on each line parsing, never on
  # the exit code: the run succeeds in both arms, and it succeeded while writing
  # a torn record. Counting lines is the only thing that could tell them apart.
  TR_BAD=$(printf 'abc\n  2026-07-23   5/6  x1     content      ~/code/a/x.json')
  tr_rows() { # $1 = ledger dir -> prints "<lines> <parseable>"
    local f="$1/trailhead-runs.jsonl" n=0 p=0 line
    while IFS= read -r line; do n=$((n+1))
      case "$line" in '{'*'}') p=$((p+1)) ;; esac
    done < "$f" 2>/dev/null
    printf '%s %s' "$n" "$p"; }
  TR_S="$LEDGER_SANDBOX/tear-session"; rm -rf "$TR_S"; mkdir -p "$TR_S"
  CLAUDE_CODE_SESSION_ID="$TR_BAD" TRAILHEAD_VAULT="$T/vfull" \
    TRAILHEAD_CODE_ROOT="$EMPTYCODE" TRAILHEAD_CLAUDE_ROOT="$CR_FIX" \
    CLAUDE_STATE_DIR="$TR_S" bash "$0" "zzzznotpresent tear fixture" \
    > "$TR_S/report.txt" 2>/dev/null
  TR_SR=$(tr_rows "$TR_S")
  expect "a newline in the session id records ONE parseable row (got $TR_SR)" \
    $([[ "$TR_SR" == "1 1" ]] && echo 0 || echo 1)
  # AND IT IS THE REAL ROW, not the fallback. Everything above this line counts
  # LINES, and leg 2's ABEND row is also one parseable line, so a guard that
  # fired on every run would satisfy every count in this arm.
  #
  # MEASURED, not imagined. Inverting the one-line `case` so EVERY row takes the
  # ABEND branch scores D17 at 7 of 7 green, over a ledger_write that records
  # nothing but failures. The whole 85-expectation suite catches it with exactly
  # ONE expectation, D14's "row carries the subject", in a different arm from the
  # guard it is about. Worse, the same mutation QUIETED a normally-red one: D15
  # "scopes_executed is null" passes under it, because ABEND rows carry null.
  # A mutation that makes a suite look healthier is the shape nobody goes
  # looking for.
  #
  # This assertion is the negative control the note predicate below never had:
  # leg 1 (escape every slot) must produce the REAL row, and leg 2 (refuse a
  # multi-line row) must not be what is holding this arm up.
  #
  # Credit C7 for the general form: a positive control covers the PREDICATE it
  # is pointed at, not the ARM it sits in, and a conspicuous correct control
  # nearby makes its uncontrolled neighbour harder to see rather than easier.
  # The `CONTROL: the row counter reports a torn row as torn` expectation ten
  # lines down is real and correct and controls `tr_rows` alone.
  expect "and it is the REAL row, not leg 2's ABEND fallback" \
    $(grep -q '"subject":"zzzznotpresent tear fixture"' \
      "$TR_S/trailhead-runs.jsonl" 2>/dev/null && echo 0 || echo 1)
  TR_C="$LEDGER_SANDBOX/tear-cwd"; rm -rf "$TR_C"; mkdir -p "$TR_C"
  TR_CD="$TR_C/$(printf 'dir\nwith newline')"; mkdir -p "$TR_CD" 2>/dev/null
  # $SELF, not $0: this is the only arm that runs the gate from a DIFFERENT cwd.
  ( cd "$TR_CD" 2>/dev/null && TRAILHEAD_VAULT="$T/vfull" \
      TRAILHEAD_CODE_ROOT="$EMPTYCODE" TRAILHEAD_CLAUDE_ROOT="$CR_FIX" \
      CLAUDE_STATE_DIR="$TR_C" bash "$SELF" \
      'zzzznotpresent tear "quoted" back\slash fixture' \
      > "$TR_C/report.txt" 2>"$TR_C/err.txt" )
  TR_CRC=$?
  # FIXTURE, ahead of the two assertions it feeds. "0 0" means EITHER the row
  # was torn OR the run never happened, and those are opposite verdicts read off
  # one number. A cd that failed, a $0 that did not resolve after the cd (127)
  # and a halt (2) are all could-not-inspect, and this arm reported all three as
  # a defect in `jesc`. Whatever else changes, the run must reach a verdict.
  expect "FIXTURE: the tear-cwd run reached a verdict (exit $TR_CRC)" \
    $([[ $TR_CRC -eq 0 || $TR_CRC -eq 1 ]] && echo 0 || echo 1)
  TR_CR=$(tr_rows "$TR_C")
  expect "a newline in \$PWD records ONE parseable row (got $TR_CR)" \
    $([[ "$TR_CR" == "1 1" ]] && echo 0 || echo 1)
  # THE SUITE WAS POINTED AT THE WRONG PROPERTY. Every assertion in this file
  # was about NEWLINES, and `jesc` also escapes backslashes and double quotes.
  # Not one of the 86 expectations fed it a subject containing either, so the
  # escaping half of the function was unmeasured -- which is why this arm's
  # subject now carries both rather than a new run being added for it.
  #
  # MEASURED. Dropping ONLY the quote clause from jesc, so a quoted subject
  # emits a raw `"` mid-string and the row is unreadable, the ordinary #80
  # failure:
  #
  #   clean tree                    1 of 86 fail (the D15 flake)
  #   no-quote-escape mutant, r1    5 of 86 fail
  #   no-quote-escape mutant, r2    1 of 86 fail  <- identical to clean
  #
  # Run 1 is the trap and it is worth more than the fix. Reading the TOTAL,
  # 5 beats 1 and the suite looks like it caught the mutation. It did not. The
  # four extra failures were all the D15 kill-fixture chain flaking under load,
  # whose subject carries no quote and which the mutation cannot reach. The
  # verdict is r2: 86 expectations, byte-identical result, over a broken
  # escaper. A total is not a verdict; WHICH expectations moved is.
  #
  # `tr_rows` cannot see it either, and that is deliberate to state: it counts
  # lines shaped like `{`...`}`, so a row with an unescaped quote mid-string
  # still counts as one parseable row. It is a TEAR detector, not a JSON
  # parser, and this arm needed something that reads the escaping itself.
  #
  # -F, so the pattern is bytes and not a regex. Inside single quotes \" and
  # \\ are a literal backslash-quote and backslash-backslash, which is what
  # correct escaping must put in the file.
  expect "a quote and a backslash in the subject are ESCAPED, not emitted raw" \
    $(grep -qF 'tear \"quoted\" back\\slash fixture' \
      "$TR_C/trailhead-runs.jsonl" 2>/dev/null && echo 0 || echo 1)
  # POSITIVE CONTROL on the fixture, not on the fix: the same predicate must be
  # able to SEE a torn row, or "1 1" is a counter that never counts to anything
  # else. A row assembled the old way, with the poisoned value interpolated raw.
  TR_X="$LEDGER_SANDBOX/tear-control"; rm -rf "$TR_X"; mkdir -p "$TR_X"
  printf '{"ts":"x","subject":"s","session":"%s","pid":1}\n' "$TR_BAD" \
    > "$TR_X/trailhead-runs.jsonl"
  TR_XR=$(tr_rows "$TR_X")
  expect "CONTROL: the row counter reports a torn row as torn (got $TR_XR)" \
    $([[ "$TR_XR" == "2 0" ]] && echo 0 || echo 1)
  # And the second leg: per-slot escaping is only as good as the list of slots,
  # so the assembled row is asserted to be one line. A future field added to the
  # printf without `jesc` must land as a self-describing ABEND, not as a tear.
  TR_M="$LEDGER_SANDBOX/tear-mutant"; rm -rf "$TR_M"; mkdir -p "$TR_M"
  sed 's|^  sess_f=$(jesc \(.*\))$|  sess_f=\1|' "$0" > "$TR_M/mutant.sh"
  # TWO-SIDED, AND ANCHORED. Two separate ways this fixture was wrong.
  #
  # ANCHORED: the first version's predicate was unanchored and counted the `sed`
  # line ABOVE, which contains the pattern it searches for. A line that
  # CONSTRUCTS a pattern matches that pattern. It reported "the mutant still has
  # jesc" while the mutant was in fact correct, and it was caught by this arm on
  # its first run, which is the only reason it is not still wrong.
  #
  # TWO-SIDED: a predicate is proven by a known-PRESENT input as well as a
  # known-absent one, and the anchored version only ever asked the absent side.
  # Rename this variable and the `sed` misses, the mutant is byte-identical to
  # its source, and the count is 0 on BOTH files, so "the mutant dropped a jesc
  # call" passes over a mutant that was never mutated. Measured, by renaming
  # sess_f throughout a copy: the inert mutant scores PASS / PASS / FAIL on the
  # three expectations here. So it does not go green over nothing -- the note
  # assertion below catches it -- but it goes red on the wrong subject, telling
  # its reader that leg 2 of the fix is broken when the fault is that the
  # fixture never built a mutant. The present-side assertion moves that red back
  # onto the fixture, where it can be acted on.
  #
  # Credit: C7, from a second instance of the same shape found the same hour in
  # hooks/lib/pipefail-earlyexit-control.sh. One is a slip; two is a property of
  # writing predicates mechanically.
  expect "FIXTURE: the unmutated file has exactly one jesc'd session slot" \
    $([[ "$(grep -c '^  sess_f=\$(jesc' "$0")" -eq 1 ]] && echo 0 || echo 1)
  expect "FIXTURE: the mutant really did drop one jesc call" \
    $([[ "$(grep -c '^  sess_f=\$(jesc' "$TR_M/mutant.sh")" -eq 0 ]] && echo 0 || echo 1)
  CLAUDE_CODE_SESSION_ID="$TR_BAD" TRAILHEAD_VAULT="$T/vfull" \
    TRAILHEAD_CODE_ROOT="$EMPTYCODE" TRAILHEAD_CLAUDE_ROOT="$CR_FIX" \
    CLAUDE_STATE_DIR="$TR_M" bash "$TR_M/mutant.sh" "zzzznotpresent tear fixture" \
    > "$TR_M/report.txt" 2>/dev/null
  TR_MR=$(tr_rows "$TR_M")
  expect "an unescaped slot still records ONE parseable row (got $TR_MR)" \
    $([[ "$TR_MR" == "1 1" ]] && echo 0 || echo 1)
  expect "and that row SAYS a value carried a newline" \
    $(grep -q '"note":"row spanned more than one line' "$TR_M/trailhead-runs.jsonl" \
      2>/dev/null && echo 0 || echo 1)

  echo "--- D18: a slot poisoned UPSTREAM of the row is recorded, not absorbed (#80) ---"
  # The half 7972a12 could not reach. That fix escapes every slot, so a value
  # carrying foreign text no longer tears the row -- `tr -d` glues the text in
  # and the row parses. Every "parseable rows" count then scores it GREEN, which
  # is how the 2026-08-19 rows would look today if they recurred.
  #
  # The shim reproduces the production mechanism rather than simulating its
  # result: `ts` is `$(date -u ...)`, so a `date` on PATH that returns a second
  # line poisons the CAPTURE, exactly where the production contamination
  # entered. Asserted on the ledger's CONTENTS -- a run that exits fine while
  # recording a poisoned ts has fixed nothing and no exit code can say so.
  SC_D="$LEDGER_SANDBOX/slot-contam"; rm -rf "$SC_D"; mkdir -p "$SC_D/bin"
  # Shebang and passthrough resolved like the shipped file's, not hardcoded to
  # /bin (#174) -- same reason as the kill shim above. The real `date` is
  # resolved HERE rather than inside the shim: by the time the shim runs, its own
  # directory is FIRST on PATH, so a PATH lookup for `date` inside it would find
  # this shim again and recurse until the process table gives out.
  SC_REAL_DATE=$(command -v date)
  cat > "$SC_D/bin/date" <<SCEOF
#!/usr/bin/env bash
if [[ "\$1" == "-u" ]]; then printf '2026-01-01T00:00:00Z\n  2026-08-03   7/7  x1     content      ~/code/x/judge.md\n'; exit 0; fi
exec "$SC_REAL_DATE" "\$@"
SCEOF
  chmod +x "$SC_D/bin/date"
  PATH="$SC_D/bin:$PATH" TRAILHEAD_VAULT="$T/vfull" TRAILHEAD_CODE_ROOT="$EMPTYCODE" \
    TRAILHEAD_CLAUDE_ROOT="$CR_FIX" CLAUDE_STATE_DIR="$SC_D" \
    bash "$0" "zzzznotpresent slot contamination fixture" \
    > "$SC_D/report.txt" 2>/dev/null
  SC_R=$(tr_rows "$SC_D")
  expect "FIXTURE: the shim really did poison the capture" \
    $([[ "$("$SC_D/bin/date" -u +%Y-%m-%dT%H:%M:%SZ | wc -l | tr -d ' ')" -eq 2 ]] && echo 0 || echo 1)
  expect "a poisoned ts still records ONE parseable row (got $SC_R)" \
    $([[ "$SC_R" == "1 1" ]] && echo 0 || echo 1)
  expect "and that row SAYS which slot was contaminated" \
    $(grep -q '"note":"slot contamination: ts"' "$SC_D/trailhead-runs.jsonl" \
      2>/dev/null && echo 0 || echo 1)
  # The assertion that would have failed before this guard: the foreign text
  # must not be inside a value. grep -F, so the pattern is bytes.
  expect "and the prior-art line is NOT glued into the ts slot" \
    $(grep -qF '2026-08-03   7/7  x1' "$SC_D/trailhead-runs.jsonl" \
      2>/dev/null && echo 1 || echo 0)
  # NEGATIVE CONTROL. Without it a validator that condemned EVERY row would pass
  # all four expectations above. Same invocation, no shim: the row must carry a
  # real timestamp and no note at all.
  SC_C="$LEDGER_SANDBOX/slot-control"; rm -rf "$SC_C"; mkdir -p "$SC_C"
  TRAILHEAD_VAULT="$T/vfull" TRAILHEAD_CODE_ROOT="$EMPTYCODE" \
    TRAILHEAD_CLAUDE_ROOT="$CR_FIX" CLAUDE_STATE_DIR="$SC_C" \
    bash "$0" "zzzznotpresent slot contamination fixture" \
    > "$SC_C/report.txt" 2>/dev/null
  SC_CR=$(tr_rows "$SC_C")
  expect "CONTROL: an unpoisoned run records ONE parseable row (got $SC_CR)" \
    $([[ "$SC_CR" == "1 1" ]] && echo 0 || echo 1)
  expect "CONTROL: and it carries NO contamination note" \
    $(grep -q '"note":"slot contamination' "$SC_C/trailhead-runs.jsonl" \
      2>/dev/null && echo 1 || echo 0)
  expect "CONTROL: and its ts is a real UTC timestamp, not emptied" \
    $(grep -qE '"ts":"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z"' \
      "$SC_C/trailhead-runs.jsonl" 2>/dev/null && echo 0 || echo 1)

  echo "--- D19: a halt must not fabricate the root it halted on (#162 S1/S5) ---"
  # THE STRANGER LOOP, run end to end in a sandbox HOME. Measured by the
  # clean-room audit on a machine with no harness: the halt wrote its row through
  # `mkdir -p $HOME/.claude/state`, so run 1 CREATED the root whose absence it
  # had just refused to search; run 2 passed check_root over a directory holding
  # nothing but run 1's log; and because that fabricated root is not a git repo
  # it was scanned through the rg arm, which reported the ledger itself as PRIOR
  # ART. The tool's memory of being asked, served back as an answer.
  #
  # This arm is the sequence, not a proxy for it: three real runs, one HOME, and
  # the assertions are on the FILESYSTEM (was the root created?) rather than on
  # any message, because every message in the loop was already correct.
  SH="$T/stranger-home"; mkdir -p "$SH"
  # $HOME must pre-exist. It is an ancestor of every declared root, so a $HOME
  # that does not exist is itself something the ledger must refuse to invent, and
  # a real stranger has a home directory. CLAUDE_STATE_DIR and XDG_STATE_HOME are
  # UNSET rather than redirected -- the whole subject of this arm is where the
  # DEFAULT lands, so redirecting it would test nothing.
  ST_LED="$SH/.local/state/trailhead"
  sthome() { # sthome <subject>  -> STRC, report in $SH/run.out
    env -u CLAUDE_STATE_DIR -u XDG_STATE_HOME HOME="$SH" \
      TRAILHEAD_VAULT="$T/vfull" TRAILHEAD_CODE_ROOT="$EMPTYCODE" \
      TRAILHEAD_CLAUDE_ROOT="$SH/.claude" \
      bash "$SELF" "$1" > "$SH/run.out" 2>&1; STRC=$?; }
  STSUBJ="zzzznotpresent stranger loop fixture"
  sthome "$STSUBJ"
  expect_rc_val "$STRC" 2 "a missing claude root halts"
  expect "and the halt did NOT create the root it halted on" \
    $([[ -e "$SH/.claude" ]] && echo 1 || echo 0)
  ST_R=$(tr_rows "$ST_LED")
  expect "the row landed in the XDG state dir instead (got $ST_R)" \
    $([[ "$ST_R" == "1 1" ]] && echo 0 || echo 1)
  expect "and it records the halt as NOT_EXECUTED, exit 2" \
    $(grep -q '"verdict":"NOT_EXECUTED","exit":2' "$ST_LED/trailhead-runs.jsonl" \
      2>/dev/null && echo 0 || echo 1)
  # NO SELF-UNLOCKING. Run 2 is the whole of S1: a gate that fabricates its own
  # root passes the second time, over a corpus it created. Run 3 is where the
  # ledger used to be reported as prior art.
  sthome "$STSUBJ"
  expect_rc_val "$STRC" 2 "the SECOND identical run still halts, over the same absence"
  sthome "$STSUBJ"
  expect_rc_val "$STRC" 2 "and so does the third"
  expect "no run in the loop ever created the claude root" \
    $([[ -e "$SH/.claude" ]] && echo 1 || echo 0)
  expect "and no report ever named the run ledger as prior art" \
    $(grep -q 'trailhead-runs.jsonl' "$SH/run.out" 2>/dev/null && echo 1 || echo 0)
  ST_R3=$(tr_rows "$ST_LED")
  expect "three halts left three parseable rows, one each (got $ST_R3)" \
    $([[ "$ST_R3" == "3 3" ]] && echo 0 || echo 1)
  # POSITIVE CONTROL on both filesystem predicates at once. Without it, "the root
  # was not created" is satisfied by an `-e` that can never be true, and "it
  # halts" by a gate that halts on everything. Same invocation, root now really
  # present: the run reaches a verdict AND `-e` reports the directory.
  mkrepo "$SH/.claude" neutral.md "nothing of interest here"
  sthome "$STSUBJ"
  expect_rc_val "$STRC" 0 "CONTROL: with the root really present the run reaches a verdict"
  expect "CONTROL: and the -e probe reports the root that IS there" \
    $([[ -e "$SH/.claude" ]] && echo 0 || echo 1)

  # S1's second half. Moving the default is not a guarantee, because
  # CLAUDE_STATE_DIR is an override anyone can point straight back inside a root
  # that does not exist -- including the harness's own spelling, $CLAUDE_ROOT/state.
  # Nothing under $FB is created by this fixture, so anything found there
  # afterwards was invented by the run.
  FB="$T/fab-guard"
  TRAILHEAD_VAULT="$T/vfull" TRAILHEAD_CODE_ROOT="$EMPTYCODE" \
    TRAILHEAD_CLAUDE_ROOT="$FB/claude" CLAUDE_STATE_DIR="$FB/claude/state" \
    bash "$SELF" "zzzznotpresent fabrication guard fixture" \
    > "$T/fab-guard.out" 2>"$T/fab-guard.err"
  FBRC=$?
  expect_rc_val "$FBRC" 2 "a ledger sink inside a missing root halts"
  expect "and NOTHING was created: not the root, not its parent" \
    $([[ -e "$FB" ]] && echo 1 || echo 0)
  # Silence is not evidence, including here: a row that cannot be written is a
  # run with no durable record, so the refusal has to be audible somewhere. It
  # goes to stderr, the one stream that is never the ledger.
  expect "the refusal is said out loud on stderr, not swallowed" \
    $(grep -q 'run ledger NOT written' "$T/fab-guard.err" 2>/dev/null && echo 0 || echo 1)
  # POSITIVE CONTROL, and it is also the compatibility assertion: the harness's
  # own sink is ~/.claude/state, INSIDE a declared root that EXISTS. Creating a
  # child of a real root fabricates nothing and must still be written -- a guard
  # that refused it would silently stop the production ledger, which is the same
  # class of failure with the sign flipped.
  FBC="$T/fab-control"; mkrepo "$FBC/claude" neutral.md "nothing of interest here"
  TRAILHEAD_VAULT="$T/vfull" TRAILHEAD_CODE_ROOT="$EMPTYCODE" \
    TRAILHEAD_CLAUDE_ROOT="$FBC/claude" CLAUDE_STATE_DIR="$FBC/claude/state" \
    bash "$SELF" "zzzznotpresent fabrication guard fixture" \
    > "$T/fab-control.out" 2>"$T/fab-control.err"
  FBCRC=$?
  expect_rc_val "$FBCRC" 0 "CONTROL: an existing root is not a missing one"
  FBC_R=$(tr_rows "$FBC/claude/state")
  expect "CONTROL: a sink inside an EXISTING root is still created and written (got $FBC_R)" \
    $([[ "$FBC_R" == "1 1" ]] && echo 0 || echo 1)
  expect "CONTROL: and that run printed no refusal" \
    $(grep -q 'run ledger NOT written' "$T/fab-control.err" 2>/dev/null && echo 1 || echo 0)

  echo "--- D20: every invocation that read argv leaves a row (#162 S8) ---"
  # The arming line used to sit below the self-test block, so both usage exits
  # left no trace: a malformed command line was indistinguishable from a session
  # that never ran the gate at all. Three shapes, one row each, all USAGE.
  #
  # NEGATIVE CONTROL, shared and named: the run-ledger arm above asserts READY on
  # a clean run and HITS on a dirty one, and D10 asserts NOT_EXECUTED on a
  # missing matcher. The verdict slot is therefore known to take four different
  # values across this suite, so "USAGE" here is a verdict and not a constant.
  us_run() { # us_run <sandbox-name> [args...]  -> USRC, USROWS, USROW
    local d="$LEDGER_SANDBOX/$1"; shift
    rm -rf "$d"; mkdir -p "$d"
    TRAILHEAD_VAULT="$T/vfull" TRAILHEAD_CODE_ROOT="$EMPTYCODE" \
      TRAILHEAD_CLAUDE_ROOT="$CR_FIX" CLAUDE_STATE_DIR="$d" \
      bash "$0" "$@" > "$d/report.txt" 2>&1
    USRC=$?; USROWS=$(tr_rows "$d")
  }
  us_expect() { # us_expect <label> <sandbox-name>
    expect "$1 exits USAGE (got $USRC)" $([[ $USRC -eq 3 ]] && echo 0 || echo 1)
    expect "$1 records ONE parseable row (got $USROWS)" \
      $([[ "$USROWS" == "1 1" ]] && echo 0 || echo 1)
    expect "$1 records it AS usage" \
      $(grep -q '"verdict":"USAGE","exit":3' \
        "$LEDGER_SANDBOX/$2/trailhead-runs.jsonl" 2>/dev/null && echo 0 || echo 1)
  }
  us_run no-args
  us_expect "a bare invocation" no-args
  us_run scope-no-value --scope
  us_expect "--scope with no value" scope-no-value
  us_run help-flag --help
  us_expect "a help read" help-flag

  echo "--- D21: scope SHAPE, reported, never a silent READY (#162 S2/S3) ---"
  # Two defects, one subject: the gate assumed the shape of its roots and said
  # nothing when the assumption was wrong. S3 is a false READY over prior art
  # sitting in plain view; S2 is a real search silently swapped for a weaker one.
  #
  # THE SHARED NEGATIVE CONTROL FOR THE ARM REPORT, named once here rather than
  # repeated per arm. One renderer prints every line of that block, and the last
  # case below makes it print `rg` for the vault and `git` for the claude root
  # inside ONE run, while the case before it prints `rg` for that same claude
  # root. A renderer stuck on either constant fails one of those three readings,
  # so "it said git" is a reading and not a label. Measured by mutation: pinning
  # the renderer to `git` turns exactly one expectation red and leaves the
  # degradation note (which reads the tally directly) green, which is also the
  # proof that those two mechanisms are independent.
  #
  # Each S3 arm additionally carries its own must-not-fire control, because a
  # gate that answered HITS to everything would satisfy the positive arms alone.

  # S3 case (i): loose FILES at the code root's top level. The enumerator was
  # `find -maxdepth 1 -mindepth 1 -type d`, so a file there belonged to no scope
  # at all and the audit measured "5 files inspected, READY" over prior art one
  # directory listing away.
  #
  # THE ARTIFACT LIVES IN EXACTLY ONE PLACE, and that is what makes the exit code
  # an assertion instead of decoration. Put a second copy inside the child repo
  # and the run exits 1 either way, so the arm goes green over the defect and
  # only the "names the file" line can move -- measured, on the mutant: the
  # verdict arm did not budge until the child was cleaned out. A false READY has
  # to be reproducible as a READY.
  SL="$T/code-loose"; mkrepo "$SL/r1" unrelated.txt "nothing of interest here"
  printf '%s\n' "$ART" > "$SL/loose-prior.md"
  run "$V" "$SL" $SUBJ
  expect_rc "prior art in a LOOSE file at the code root is found, not READY" 1
  expect_says "names the loose file itself" "loose-prior.md"
  # NOT "loose files at its top level": the note printed when there are NONE
  # says "holds no loose files at its top level", which CONTAINS that phrase, so
  # the assertion would have gone green over the defect. Caught by the m1
  # ablation, which turned the two verdict arms red and left this one green --
  # the whole reason a mutant is run before the fix is believed. Match a string
  # only the positive branch can produce.
  expect_says "and says the loose files were scanned as their own scope" \
    "holds loose files at its top level"
  run "$V" "$SL" "zzzznotpresent qqqqnotpresent"
  expect_rc "CONTROL: the same loose-file code root stays READY for an absent subject" 0

  # The shallow scope must NOT descend. Its subdirectories are already scopes, so
  # a scope that recursed would report every file under them a second time under
  # a second key -- manufactured corroboration, the failure the D4 dedup exists
  # to prevent. This arm does not discriminate the pre-fix file (which had no
  # such scope at all); it is the guard on the DISCARDED design named in the
  # scope-discovery comment, and it is the arm that goes red if `shallow` is ever
  # widened to `deep`. Verified by mutation: switching that one word turns this
  # line red and nothing else in the suite moves.
  SLD="$T/code-loose-dup"; mkrepo "$SLD/r1" prior.txt "$ART"
  printf '%s\n' "$ART" > "$SLD/also-loose.md"
  run "$V" "$SLD" $SUBJ
  SL_DUP=$(grep -c "r1/prior.txt" <<< "$OUT")
  expect "the child repo's file is listed ONCE, not once per scope that could see it (got $SL_DUP)" \
    $([[ "$SL_DUP" -eq 1 ]] && echo 0 || echo 1)

  # The false HALT the shallow scope could have introduced, and the reason its
  # existence probe is not a bare `find -type f`. rg skips hidden files, find
  # does not, so a code root whose only top-level file is a `.DS_Store` would get
  # a scope whose file list comes back empty while a file sits on disk -- which
  # `search_scope` correctly calls an apparatus failure, halting the whole run
  # over a Finder artifact. The positive control for this arm is the SL case
  # above: a code root with a real top-level file DOES get the scope, so this is
  # not a probe that has quietly stopped returning anything.
  SLH="$T/code-hidden-only"; mkrepo "$SLH/r1" prior.txt "$ART"
  printf 'binary junk\n' > "$SLH/.DS_Store"
  run "$V" "$SLH" $SUBJ
  expect_rc "a hidden-only top level does not halt the run over a Finder artifact" 1
  expect_says "and it is reported as having no loose files to search" \
    "holds no loose files at its top level"

  # S3 case (ii): the code root IS a git repo. Every subdirectory answers
  # `rev-parse --git-dir` through the PARENT's .git, so each became a scope and
  # `git -C <subdir> ls-files` never listed the repo's top-level files. The audit
  # measured "scopes 3 of 3 executed, READY" while git ls-files proved the hit
  # file was tracked.
  #
  # The subtree holds a DIFFERENT artifact, searched by a different subject, for
  # the same reason: sharing one artifact would make the primary run exit 1
  # through the subdirectory scope and the false READY would never reproduce.
  SR="$T/code-is-repo"; mkrepo "$SR" top-prior.md "$ART"
  SUBSUBJ="sprocket calibrator"
  mkdir -p "$SR/sub"; printf 'the sprocket calibrator lives here\n' > "$SR/sub/deep-prior.md"
  ( cd "$SR" && $GITQ add -A && $GITQ commit -qm y ) >/dev/null 2>&1
  # FIXTURE, and it is the auditor's own evidence line: if git does not consider
  # the file tracked then "the gate missed a tracked file" is not what this arm
  # measured, and a red below would be pointing at the fixture.
  expect "FIXTURE: git ls-files agrees the top-level file is tracked" \
    $(git -C "$SR" ls-files | grep -q '^top-prior.md$' && echo 0 || echo 1)
  run "$V" "$SR" $SUBJ
  expect_rc "prior art in the code root's own top-level tracked file is found, not READY" 1
  expect_says "names the top-level tracked file" "top-prior.md"
  expect_says "and the collapsed shape is stated, not left to be inferred" \
    "code root is itself a git repo"
  # Collapsing to one repo scope must not cost the subtree. Everything under the
  # repo is inside its ls-files corpus, so the deep file has to survive the
  # change that stopped making its directory a scope of its own.
  run "$V" "$SR" $SUBSUBJ
  expect_rc "and the subtree is still searched, not traded away for the top level" 1
  expect_says "naming the file inside the collapsed repo's subdirectory" "deep-prior.md"
  run "$V" "$SR" "zzzznotpresent qqqqnotpresent"
  expect_rc "CONTROL: the same repo-shaped code root stays READY for an absent subject" 0

  # S2: a third root that is a plain directory, in the shape Claude Code actually
  # writes. Measured by the audit on a stock one: 8 hits, 5 of them session
  # transcripts under projects/*.jsonl, 1 a todo, 1 a shell snapshot. A
  # transcript of the session that asked the question is the tool's memory of
  # being asked, not prior art -- the #162 S1 failure at a different address.
  CC="$T/claude-cc-plain"
  mkdir -p "$CC/projects/-Users-x-code" "$CC/todos" "$CC/shell-snapshots" \
           "$CC/statsig" "$CC/logs"
  printf '{"role":"user","text":"%s"}\n' "$ART" > "$CC/projects/-Users-x-code/sess-transcript.jsonl"
  printf '[{"content":"%s"}]\n'          "$ART" > "$CC/todos/abc-agent-todo.json"
  printf '# %s\n'                        "$ART" > "$CC/shell-snapshots/snapshot-zsh-1.sh"
  printf '%s\n'                          "$ART" > "$CC/statsig/statsig.cached.evaluations.1"
  printf '%s\n'                          "$ART" > "$CC/logs/claude-cli.log"
  # POSITIVE CONTROL, in the same fixture and load-bearing: a hand-written file
  # at the top level of the same root. Without it "no transcript was reported" is
  # equally satisfied by an rg arm that scanned nothing at all, and silence is
  # not evidence. The exclusions must remove the state directories and NOTHING
  # else.
  printf '%s\n' "$ART" > "$CC/genuine-note.md"
  run_cr "$CC" "$V" "$EMPTYCODE" $SUBJ
  expect_rc "a plain-directory third root still reaches a verdict, never a halt" 1
  expect_says "CONTROL: the rg arm really ran -- the hand-written file IS reported" \
    "genuine-note.md"
  # Asserted on the FILE names, not the directory names: the degradation note
  # below prints `projects/` and `todos/` itself, so a directory-name assertion
  # would be satisfied by the warning that says they were excluded.
  expect_not "a session transcript is not prior art" "sess-transcript.jsonl"
  expect_not "a todo list is not prior art" "abc-agent-todo.json"
  expect_not "a shell snapshot is not prior art" "snapshot-zsh-1.sh"
  expect_not "a feature-flag cache is not prior art" "statsig.cached.evaluations"
  expect_not "the CLI's own log is not prior art" "claude-cli.log"
  expect_says "the fall to the rg arm is REPORTED, not silent" \
    "claude root is NOT a git repo"
  expect_says "and the arm block names rg for that root" \
    "rg   (a plain directory"

  # And the other half of the shared control: the same root, as a repo.
  CCG="$T/claude-cc-repo"; mkrepo "$CCG" prior-in-claude.md "$ART"
  run_cr "$CCG" "$V" "$EMPTYCODE" $SUBJ
  expect_rc "CONTROL: a git-repo third root reaches a verdict too" 1
  expect_says "CONTROL: and the arm block names git for it" \
    "git  (a git repo"
  expect_not "CONTROL: a healthy third root carries NO degradation note" \
    "claude root is NOT a git repo"

  echo "--- D22: matcher control falls back across files before failing (#162 S4) ---"
  # Clean-room audit finding: the OLD selector stopped at the first preferred
  # name (CLAUDE.md, index.md, README.md) that EXISTED, never checked whether it
  # actually held an 8+ letter token, and voided every run over a short index.md
  # forever -- until a human edited that one file. This vault has no CLAUDE.md
  # and no README.md, so passing depends entirely on the fallback reaching a
  # plain file the old code never looked at.
  S4V="$T/c-s4-fallback"; mkdir -p "$S4V"
  printf 'a to be or is at it no so\n' > "$S4V/index.md"
  printf 'a permanent record of the decision lives here\n' > "$S4V/decision-log.md"
  run "$S4V" "$EMPTYCODE" $SUBJ
  expect_rc "short-words index.md falls back instead of voiding the run" 0
  expect_says "and the report names the file that actually supplied the control" \
    "decision-log.md"

  # Negative control, honest per this file's own idiom: a vault where NOTHING
  # clears the 8-letter bar must still fail loudly. The fallback trying every
  # file is not license to keep trying forever -- that residual failure is the
  # one this control exists to catch, and it must stay loud.
  S4N="$T/c-s4-none"; mkdir -p "$S4N"
  printf 'a to be or is at it no so\n' > "$S4N/index.md"
  printf 'no long word in here at all ok go now\n' > "$S4N/short-note.md"
  run "$S4N" "$EMPTYCODE" $SUBJ
  expect_rc "CONTROL: no file anywhere with an 8+ letter token still HALTS" 2
  expect_says "and names the residual reason plainly" \
    "no file in the searched scope holds a token"

  echo "--- D23: a scope whose NAME holds regex metacharacters (#172) ---"
  # THE DEFECT: the non-git arm stripped the scope prefix off each hit with
  # `sed "s|^$d/||"` -- a PATH pasted into a program, using the pipe character as
  # that program's own delimiter. A directory named with a pipe therefore closed
  # the substitution early, sed died ("bad flag in substitute command"), the file
  # list came back empty over a tree the gate could read perfectly, and the scope
  # was reported NOT_EXECUTED. That is a could-not-inspect INVENTED by the
  # reporting code on good input -- the one output this whole file exists to make
  # impossible. Found independently by both #172 review seats on the same tree,
  # the only code finding they converged on, which is why it is fixtured here.
  #
  # The name carries three hazard classes at once, on purpose. `|` is the
  # delimiter, and it is the one that HALTS. `&` is the whole-match backreference
  # in a sed replacement and `[1]` is a bracket expression in the pattern: those
  # two do not halt, they print the WRONG path, which is the same defect in the
  # tier nobody notices. A fixture holding only the character that crashed sed
  # would go green against an escaper that escaped that one character and left
  # the class alive.
  #
  # Verified by mutation: restoring the two sed prefix-strips on the shipping
  # file turns FIVE of the six expectations below red (exit 1 -> exit 2, "3 of 3"
  # -> "2 of 3", the file stops being named, sed's parse error appears, and even
  # the absent-subject control halts) while the rest of the suite stays green.
  # The sixth -- the doubled-path arm -- stays green on that mutant, because a
  # run that halts prints no candidate path at all. It is not redundant with the
  # others: it is the only arm that can see a strip which fails WITHOUT dying.
  #
  # OUT OF SCOPE, said out loud so this is not read as covering it: a TAB or a
  # NEWLINE in a FILE name still shifts the tab-delimited hit record, and a
  # BACKSLASH still reaches `awk -v base=`, which processes escape sequences.
  # Same family (path text handed to a parser), different addresses, not fixed
  # here.
  MCC="$T/code-metachar"; MCD="$MCC/pipe|amp&brack[1]"
  mkdir -p "$MCD"; printf '%s\n' "$ART" > "$MCD/prior.txt"
  run "$V" "$MCC" $SUBJ
  expect_rc "a scope named with regex metacharacters reaches a verdict, not a halt" 1
  expect "and it is COUNTED as executed rather than dropped from the tally" \
    $(grep -q "3 of 3 executed" <<< "$OUT" && echo 0 || echo 1)
  # Leading space is load-bearing: the report prints `kind      <path>`, so the
  # doubled form below still ENDS with this exact string. Without the space this
  # arm would go green over the cosmetic tier of the same defect.
  expect "names the hit under it, with the prefix stripped exactly once" \
    $(grep -Fq -- " $MCD/prior.txt" <<< "$OUT" && echo 0 || echo 1)
  # The cosmetic tier, asserted on its own: a strip that fails without killing
  # sed prints prefix + FULL path. That doubled form must appear nowhere.
  expect "and the path is not the prefix glued onto the whole path again" \
    $(grep -Fq -- "$MCD/$MCD" <<< "$OUT" && echo 1 || echo 0)
  expect "and no sub-program spilled a parse error onto the transcript" \
    $(grep -Eq 'bad flag in substitute|unterminated|^sed:| sed:' <<< "$OUT" \
      && echo 1 || echo 0)
  # CONTROL: not a gate that answers HITS to every metacharacter directory.
  run "$V" "$MCC" "zzzznotpresent qqqqnotpresent"
  expect_rc "CONTROL: the same metacharacter scope stays READY for an absent subject" 0

  echo "--- D24: a gbrain that CRASHES after printing a healthy block (#173) ---"
  # THE DEFECT: the semantic arm captured gbrain's stdout with `| head -40 || true`
  # and handed the text to gb_classify, so the subprocess exit status was never
  # read. A gbrain that printed a perfect six-arm READY block and then died was
  # reported EXECUTED. That is the could-not-inspect-reported-as-pass class the
  # epistemics invariants name, except worse than exit 2 or 128: the status was
  # not merely misread, it was discarded before anything could read it.
  #
  # WHY THE FIX IS BOTH-AND, NOT EITHER-OR. Text classification is not redundant
  # with the exit code and cannot be replaced by it: gb_classify exists BECAUSE a
  # gbrain that exits 0 with a dead arm is the failure that shipped once already
  # (see preflight-selftest.sh's header). So the arm now needs BOTH, and the two
  # layers are fixtured in two different places. preflight-selftest.sh scores the
  # text layer by extracting gb_classify and feeding it transcripts; it never runs
  # a subprocess, so it structurally CANNOT see the status layer. This block is
  # the only place the status layer is observed, end to end, through a real fork.
  #
  # The shim is one file used twice, switched by an exit code it reads from the
  # environment. Two shim files printing "the same" block would drift, and then a
  # hardcoded downgrade would pass: the control has to be the same bytes writing
  # the same stdout, differing in nothing but the status, or it controls nothing.
  GBD="$LEDGER_SANDBOX/gbrain-exit"; rm -rf "$GBD"; mkdir -p "$GBD/bin"
  cat > "$GBD/bin/gbrain" <<'GBEOF'
#!/usr/bin/env bash
# Healthiest transcript gb_classify can be handed: six arms READY, a ranked hit.
# Nothing about this text is a clue that the process is about to die.
cat <<'GBBLOCK'
arms: 6 ready, 0 degraded, 0 failed, 0 not executed (of 6)
  keyword         READY         5 candidates, 12ms
  title           READY         3 candidates, 8ms
  vector_text     READY         9 candidates, 44ms
  vector_image    READY         2 candidates, 31ms
  vector_unified  READY         4 candidates, 29ms
  relational      READY         1 candidates, 18ms
[1] 0.91 slug-a  Title A
GBBLOCK
exit "${TRAILHEAD_GB_SHIM_RC:-1}"
GBEOF
  chmod +x "$GBD/bin/gbrain"
  # <exit-code> -> sets GBOUT to the child's transcript. PATH prefix, not
  # replacement: the child still needs the real rg, git and awk.
  gb_run() {
    GBOUT=$(PATH="$GBD/bin:$PATH" TRAILHEAD_GB_SHIM_RC="$1" \
      TRAILHEAD_VAULT="$T/vfull" TRAILHEAD_CODE_ROOT="$EMPTYCODE" \
      TRAILHEAD_CLAUDE_ROOT="$CR_FIX" CLAUDE_STATE_DIR="$GBD" \
      bash "$SELF" "zzzznotpresent gbrain exit status fixture" 2>&1); }
  # `gbrain semantic` is the report's label column, so this anchor pins the
  # VERDICT FIELD. Matching bare EXECUTED anywhere on the line would also match
  # NOT_EXECUTED, which is the opposite verdict: the string that names the bug is
  # a substring of the string that names the fix.
  gb_says() { grep -Eq "gbrain semantic +$1" <<< "$GBOUT"; }
  # FIXTURE PRECONDITION, observed rather than assumed. If the shim did not print
  # a healthy block, or did not really fail, every assertion below goes green for
  # the wrong reason.
  GBSH=$(TRAILHEAD_GB_SHIM_RC=1 "$GBD/bin/gbrain" query x 2>&1); GBSHRC=$?
  expect "FIXTURE: the shim prints a six-arm READY block and still exits 1" \
    $([[ $GBSHRC -eq 1 ]] && grep -q '0 degraded, 0 failed' <<< "$GBSH" && echo 0 || echo 1)
  # NOTE: gb_classify itself cannot be called from here. It is defined BELOW this
  # self-test block, which exits before reaching it, so the text layer is proved
  # by the exit-0 control at the bottom of this block (same bytes, same stdout,
  # verdict EXECUTED) rather than by an in-place call.
  gb_run 1
  expect "the gate reached the gbrain arm at all (shim was on PATH, not SKIPPED)" \
    $(gb_says 'SKIPPED' && echo 1 || echo 0)
  expect "a gbrain that crashed is NOT reported EXECUTED, however healthy the text" \
    $(gb_says 'EXECUTED' && echo 1 || echo 0)
  expect "it is reported DEGRADED or NOT_EXECUTED" \
    $(gb_says '(DEGRADED|NOT_EXECUTED)' && echo 0 || echo 1)
  # A downgrade with no stated cause sends the reader to look for a dead arm that
  # does not exist. The status is the finding, so the status is printed.
  expect "and the line SAYS the exit status, so a reader can see why" \
    $(grep -Eq 'gbrain semantic .*exit(ed)? 1' <<< "$GBOUT" && echo 0 || echo 1)
  # 124 is timeout(1)'s deadline code. It is a could-not-complete like any other
  # nonzero, and it is the one a slow brain will actually produce in the field.
  gb_run 124
  expect "a timed-out gbrain (124) is not EXECUTED either" \
    $(gb_says 'EXECUTED' && echo 1 || echo 0)
  expect "and 124 is named, not flattened into a generic failure" \
    $(grep -Eq 'gbrain semantic .*124' <<< "$GBOUT" && echo 0 || echo 1)
  # CONTROL: the same shim, the same stdout, exit 0. Without this arm the whole
  # block is satisfied by hardcoding the gbrain verdict to NOT_EXECUTED, which
  # would report a healthy brain as broken forever and nobody would notice,
  # because a false NOT_EXECUTED reads exactly like an honest one.
  gb_run 0
  expect "CONTROL: the same block from a gbrain that exits 0 is still EXECUTED" \
    $(gb_says 'EXECUTED: keyword\+title READY' && echo 0 || echo 1)
  expect "CONTROL: and a clean run does not manufacture an exit-status complaint" \
    $(grep -Eq 'gbrain semantic .*exit(ed)? [0-9]' <<< "$GBOUT" && echo 1 || echo 0)

  echo "--- D28: READY carries the coverage-floor caveat SKILL.md already documents (#174) ---"
  # THE DEFECT: the READY line read `N files inspected, no prior art found` while
  # the ranking step above it had already DROPPED every candidate matching fewer
  # than MIN_COV of the subject's terms. Both halves are true and the sentence
  # made of them is not: "no prior art found" is a claim about the corpus, and
  # what the gate actually knows is "nothing cleared the floor". SKILL.md states
  # the limit; the verdict a caller reads did not, and the verdict is the part
  # that gets quoted.
  run "$T/vfull" "$EMPTYCODE" "zzzznotpresent qqqqnotpresent"
  expect_rc "an absent subject is still READY" 0
  expect_says "and READY now names the coverage floor" "coverage floor"
  expect_says "and states the floor it actually applied" "fewer than 2 of 2"
  # CONTROL: the caveat belongs to READY and to nothing else. A HITS run has not
  # dropped the reader's answer behind a floor -- it is showing them a list --
  # and a caveat printed on every verdict is one nobody reads on any of them.
  run "$T/vfull" "$EMPTYCODE" $SUBJ
  expect_rc "CONTROL: the same corpus with real hits still reports HITS" 1
  expect_not "CONTROL: and the HITS verdict does not borrow the READY caveat" "coverage floor"

  echo "--- D27: the rg arm says out loud that it never sees a dotfile (#174) ---"
  # NOT A BEHAVIOUR CHANGE, A DISCLOSURE. `rg --files` skips hidden files unless
  # --hidden is passed, and this arm does not pass it, so prior art kept in a
  # dotfile or under a dot-directory is invisible to every plain-directory scope
  # -- and the report said nothing about it. That is the shape this whole file
  # argues against: a corpus smaller than the reader believes, reported as a
  # clean search over the corpus they had in mind.
  #
  # Turning --hidden ON is a corpus-semantics decision with a real cost (it
  # re-admits caches, .git internals and editor state to the rg arm), so it is
  # NOT taken here. Saying which files were never looked at costs four lines.
  HD="$T/vault-hidden"; mkvault "$HD"
  printf 'zzqxhidden zzqxvisible\n' > "$HD/.hidden-note.md"
  printf 'zzqxhidden zzqxvisible\n' > "$HD/visible-note.md"
  run "$HD" "$EMPTYCODE" "zzqxhidden zzqxvisible"
  expect_rc "the visible copy of the planted art is found" 1
  expect_says "and the visible file is named" "visible-note.md"
  # FIXTURE PRECONDITION. The disclosure is only worth printing if it is TRUE,
  # and the way to know it is true is to plant the same bytes in a dotfile and
  # watch the gate miss them. If rg ever starts including hidden files this arm
  # goes red and the disclosure gets deleted rather than left lying.
  expect "FIXTURE: the identical bytes in a DOTFILE really are missed" \
    $(grep -q 'hidden-note.md' <<< "$OUT" && echo 1 || echo 0)
  expect_says "and the report discloses that hidden files were excluded" "hidden files"
  # CONTROL: every scope on the git arm, whose corpus is git ls-files and which
  # has no such exclusion. Without this the disclosure could print on every run,
  # including ones where it is false, and both expectations above stay green.
  HDG="$T/vault-hidden-git"; mkvault "$HDG"
  ( cd "$HDG" && $GITQ init -q . && $GITQ add -A && $GITQ commit -qm x ) >/dev/null 2>&1
  HDC="$T/code-hidden-git"; mkrepo "$HDC" only.md "nothing of interest here"
  run_cr "$CR_FIX" "$HDG" "$HDC" "zzqxhidden zzqxvisible"
  expect_rc "CONTROL: a run whose every scope is a git repo still reaches a verdict" 0
  expect_not "CONTROL: and it does NOT claim hidden files were excluded" "hidden files"

  echo "--- D26: a NAME match is a match on the file's name, not on a parent dir (#174) ---"
  # THE DEFECT: the name arm greps each subject term against a list of
  # repo-RELATIVE PATHS, so `zzqxparent/child.txt` was scored a name match for
  # the term `zzqxparent` and the report labelled it `name+content`. The file is
  # not called that. Its DIRECTORY is. A reader dispositioning the list is being
  # told the strongest signal this gate can offer -- someone named the artefact
  # after your subject -- about a file nobody named anything of the sort.
  #
  # THE FIX IS A RELABEL, NOT A NARROWING, and the choice matters more than the
  # code. Matching the basename only was the other option and it is REJECTED: in
  # this corpus directory names are how things are named (skills/trailhead/,
  # docs/runbooks/, references/harness-engineering/), so dropping path matches
  # would cut real coverage and push runs toward READY. On a gate whose whole
  # argument is that a false clean is the expensive failure, trading precision
  # for recall is the wrong direction. Keep the hit, keep its coverage, tell the
  # truth about WHERE the term was found.
  PD="$T/code-parentdir"; mkdir -p "$PD/r1/zzqxparent"
  printf 'zzqxcontent lives here\n' > "$PD/r1/zzqxparent/child.txt"
  printf 'unrelated\n' > "$PD/r1/README.md"
  ( cd "$PD/r1" && $GITQ init -q . && $GITQ add -A && $GITQ commit -qm x ) >/dev/null 2>&1
  run "$V" "$PD" "zzqxparent zzqxcontent"
  expect_rc "a term matching only a parent directory is still a candidate" 1
  expect_says "and the file is still named" "child.txt"
  expect "and its coverage is unchanged, so the floor was not touched" \
    $(grep -Eq 'child\.txt' <<< "$OUT" && grep -Eq '2/2 ' <<< "$OUT" && echo 0 || echo 1)
  expect "but it is NOT labelled a name match, because nothing is named that" \
    $(grep -Eq 'name\+content.*child\.txt' <<< "$OUT" && echo 1 || echo 0)
  expect "it is labelled a path match, which is what actually happened" \
    $(grep -Eq 'path\+content.*child\.txt' <<< "$OUT" && echo 0 || echo 1)
  # CONTROL: the SAME content and the SAME terms with the term in the FILE's own
  # name must still read `name+content`. Without this arm, deleting the name
  # label outright would satisfy every expectation above and silently demote
  # every genuine filename hit -- including D7's, in a different block.
  PDC="$T/code-parentdir-ctl"; mkrepo "$PDC/r1" zzqxparent-child.txt "zzqxcontent lives here"
  run "$V" "$PDC" "zzqxparent zzqxcontent"
  expect_rc "CONTROL: the term in the FILE's own name is still a candidate" 1
  expect "CONTROL: and that one IS a name match" \
    $(grep -Eq 'name\+content.*zzqxparent-child\.txt' <<< "$OUT" && echo 0 || echo 1)

  echo "--- D25: integer knobs are validated; a subject cannot forge a line (#174) ---"
  # MEASURED, NOT THEORISED, and this is the half the source ticket left open.
  # bash's `[[ a -ge b ]]` ARITHMETIC-EXPANDS both sides, and arithmetic
  # expansion evaluates an ARRAY SUBSCRIPT, so a value shaped like `a[$(cmd)]`
  # runs cmd. Reproduced standalone on this machine, 2026-08-25:
  #
  #   R=1; P='a[$(touch /tmp/x)]'; [[ $R -ge $P ]]    -> /tmp/x exists
  #
  # TRAILHEAD_PARALLEL reaches exactly that shape at the worker fan-out and
  # TRAILHEAD_MAX_SHOW reaches it at the hit-list cap. Both are read from the
  # ENVIRONMENT, so this is a live surface and not a lint.
  EV_D="$LEDGER_SANDBOX/envcheck"; rm -rf "$EV_D"; mkdir -p "$EV_D"
  ev_run() { # ev_run <NAME=VALUE...> -> sets OUT and RC over an absent subject
    OUT=$(env "$@" TRAILHEAD_VAULT="$T/vfull" TRAILHEAD_CODE_ROOT="$EMPTYCODE" \
          TRAILHEAD_CLAUDE_ROOT="$CR_FIX" CLAUDE_STATE_DIR="$EV_D" \
          bash "$SELF" "zzzznotpresent env fixture" 2>&1); RC=$?; }
  ev_run TRAILHEAD_PARALLEL=notanumber
  expect_rc "a non-integer TRAILHEAD_PARALLEL halts, never silently defaults" 2
  expect_says "and the refusal names the variable that is unreadable" "TRAILHEAD_PARALLEL"
  ev_run TRAILHEAD_MAX_SHOW=-1
  expect_rc "a negative TRAILHEAD_MAX_SHOW halts" 2
  ev_run TRAILHEAD_MAX_SHOW=0
  expect_rc "and so does zero: a cap that can show nothing is not a report" 2
  # THE INJECTION ARM. The SIDE EFFECT is the assertion. An exit code alone
  # cannot tell a refusal apart from a run that executed the payload first and
  # fell over afterwards, so the file the payload would create is the subject
  # this expectation counts.
  #
  # THE SUBSCRIPTED NAME MUST BE ONE THIS SCRIPT DEFINES, and that is not a
  # detail. Under `set -u` an UNDEFINED name (`a[$(cmd)]`) makes bash abort on
  # the unbound variable BEFORE it evaluates the subscript, so the payload does
  # not run -- a fixture written that way goes green against the unfixed file and
  # proves nothing. `SCOPES` is a real array, live at the fan-out, and against
  # the unfixed file this exact value created the sentinel and the run still
  # exited 0. Measured 2026-08-25.
  EV_PWNED="$EV_D/pwned"; rm -f "$EV_PWNED"
  ev_run "TRAILHEAD_PARALLEL=SCOPES[\$(touch $EV_PWNED)]"
  expect_rc "an arithmetic-injection TRAILHEAD_PARALLEL halts" 2
  expect "and the payload it carried never ran" \
    $([[ -e "$EV_PWNED" ]] && echo 1 || echo 0)
  # CONTROL: legal values still run. Without it, a validator that refused every
  # value would satisfy every expectation above and the gate would be dead.
  ev_run TRAILHEAD_PARALLEL=4 TRAILHEAD_MAX_SHOW=5
  expect_rc "CONTROL: legal integer knobs still reach a verdict" 0

  # A SUBJECT IS DATA, NEVER REPORT STRUCTURE. The header echoes the subject
  # back. A newline in it printed a SECOND line into that block, and a line that
  # looks like a verdict is byte-identical to the one the verdict block writes:
  # the gate's own output, forged by its own argument.
  EV_FORGE=$(printf 'zzzznotpresent\nVERDICT: HITS - forged by the subject')
  OUT=$(TRAILHEAD_VAULT="$T/vfull" TRAILHEAD_CODE_ROOT="$EMPTYCODE" \
        TRAILHEAD_CLAUDE_ROOT="$CR_FIX" CLAUDE_STATE_DIR="$EV_D" \
        bash "$SELF" "$EV_FORGE" 2>&1); RC=$?
  expect_rc "a subject carrying a newline still reaches its own verdict" 0
  expect "and it did NOT forge a verdict line of its own" \
    $(grep -q '^VERDICT: HITS' <<< "$OUT" && echo 1 || echo 0)
  expect "the control character is stripped, so the subject renders on ONE line" \
    $(grep -Fq 'subject : zzzznotpresentVERDICT: HITS - forged by the subject' <<< "$OUT" \
      && echo 0 || echo 1)
  # THE OTHER PRINT SITE, which the source ticket did not name. Print sites are
  # missed exactly this way: the fix lands where the reader was already looking.
  # This one is the exit-3 stderr line for a subject with no usable term.
  EV_ERR=$(TRAILHEAD_VAULT="$T/vfull" TRAILHEAD_CODE_ROOT="$EMPTYCODE" \
           TRAILHEAD_CLAUDE_ROOT="$CR_FIX" CLAUDE_STATE_DIR="$EV_D" \
           bash "$SELF" "$(printf 'abc\ndef')" 2>&1 >/dev/null); RC=$?
  expect_rc "a subject with no 4+ character term is still USAGE" 3
  expect "and its stderr complaint is ONE line, not a forged second one" \
    $([[ "$(grep -c . <<< "$EV_ERR")" -eq 1 ]] && echo 0 || echo 1)
  expect "and that line still shows what was rejected" \
    $(grep -Fq 'abcdef' <<< "$EV_ERR" && echo 0 || echo 1)

  echo "--- D29: no bare exec-of-argv-zero re-invocation reappears (#170) ---"
  # THE TEAR-CWD FIX (#162) RESOLVED $0 ONCE, INTO $SELF, at startup (see the
  # note above $SELF's own assignment): a RELATIVE $0 dangles the instant the
  # cwd it was relative TO changes, and an ABSOLUTE $SELF does not. Nothing
  # today re-invokes the gate by replacing this process with its own argv[0] --
  # scout S2 confirmed every `cd` in this file is inside a `( ... )` subshell
  # and no such re-invocation exists (2026-08-25). This is a TRIPWIRE against a
  # FUTURE edit reintroducing that exact class, not a fixture for a live defect.
  #
  # BRITTLE, ON PURPOSE, STATED HERE SO NO ONE OVER-TRUSTS IT: this is a literal
  # textual grep for ONE anti-pattern spelling -- an `exec` of a double-quoted
  # `$0` -- assembled at runtime below as D29_PAT. It catches THAT spelling
  # only, not the general class: not the same call written through $SELF
  # misused, not `bash "$0"` (used deliberately by every $SELF-unaware fixture
  # above, e.g. D17's `run`, and a DIFFERENT shape -- it forks a child rather
  # than replacing this process), not a bare relative `./preflight.sh` typed by
  # a caller, and not the same defect spelled with word-splitting or reached
  # through an intermediate variable. A future re-introduction in any other
  # spelling will not trip this guard; review remains the backstop for the
  # general class, this backstops only the one spelling that bit us.
  #
  # BUILT IN TWO PIECES so this assertion's OWN source lines never contain the
  # contiguous bytes they search for. D17 already paid for that lesson once
  # (credit C7): a predicate that constructs the string it searches for can
  # match its own construction line, scoring a clean file as already-violated
  # and a violated one no differently.
  D29_PAT='exec "$'; D29_PAT="${D29_PAT}0\""
  D29_HITS=$(grep -Fc "$D29_PAT" "$SELF" 2>/dev/null); D29_HITS=${D29_HITS:-0}
  expect "this file's own source has zero bare re-exec-of-\$0 lines (got $D29_HITS)" \
    $([[ "$D29_HITS" -eq 0 ]] && echo 0 || echo 1)
  # FIXTURE, TWO-SIDED: the zero-count above is worthless if the pattern cannot
  # SEE the thing it is named for. Planted in a throwaway file, built the same
  # two-piece way so this line does not self-match either.
  D29_M="$LEDGER_SANDBOX/exec-guard-mutant.sh"
  { printf '#!/usr/bin/env bash\n'; printf '%s\n' "$D29_PAT"; } > "$D29_M"
  D29_MHITS=$(grep -Fc "$D29_PAT" "$D29_M" 2>/dev/null); D29_MHITS=${D29_MHITS:-0}
  expect "FIXTURE: the guard's own pattern matches a planted violation (got $D29_MHITS)" \
    $([[ "$D29_MHITS" -ge 1 ]] && echo 0 || echo 1)
  rm -f "$D29_M"

  echo "--- D30: the ledger's cwd column survives a mid-run cd (#170) ---"
  # PROPHYLACTIC, NOT A LIVE DEFECT: ledger_write reads the LAUNCH directory
  # into the cwd column, and today every `cd` in this file is inside a
  # `( ... )` subshell (scout S2, 2026-08-25), so nothing top-level ever drifts
  # $PWD before the EXIT trap fires. This fixture guards a FUTURE edit that adds
  # a bare, un-subshelled `cd` somewhere in the main body: without the fix, such
  # a cd silently changes what the row says about where the run started.
  #
  # LAUNCH_PWD is captured ONCE, at the very top of the file (immediately after
  # `set -uo pipefail`, before VAULT/CODE_ROOT/CLAUDE_ROOT are even read), and
  # ledger_write's cwd_f slot reads THAT rather than the live $PWD. Proved here
  # by MUTATION, the same idiom as D13/D17: a copy of THIS file with one bare
  # `cd` injected just before the EXIT trap is armed, run for real, ledger row
  # read back.
  D30_ELSEWHERE="$T/d30-elsewhere"; mkdir -p "$D30_ELSEWHERE"
  D30_SANDBOX="$LEDGER_SANDBOX/launch-pwd"; rm -rf "$D30_SANDBOX"; mkdir -p "$D30_SANDBOX"
  # FIXTURE, PRESENT-SIDE: the shipped file really does read $LAUNCH_PWD, not
  # $PWD, in the cwd slot. If this count is not 1 the mutant built below is not
  # exercising the fix at all, and every expectation after it would be proving
  # nothing -- the same trap D17 named: a predicate proven only on its absent
  # side.
  expect "FIXTURE: ledger_write's cwd slot reads \$LAUNCH_PWD, not \$PWD" \
    $([[ "$(grep -c '^  cwd_f=\$(jesc "\$LAUNCH_PWD")' "$SELF")" -eq 1 ]] && echo 0 || echo 1)
  # THE MUTANT: an exact copy of $SELF with one bare `cd` inserted before the
  # EXIT trap is armed -- anchored on the trap line's CONTENT, never a line
  # number, since every line number named in this file's own ticket goes stale
  # the moment a line above it moves.
  D30_TRAPLN=$(grep -n "^trap 'ledger_write" "$SELF" | head -1 | cut -d: -f1)
  expect "FIXTURE: the trap line this mutant anchors on was actually found" \
    $([[ -n "$D30_TRAPLN" ]] && echo 0 || echo 1)
  D30_M1="$D30_SANDBOX/mutant-fixed.sh"
  awk -v ln="$D30_TRAPLN" -v elsewhere="$D30_ELSEWHERE" \
    'NR==ln { print "cd \"" elsewhere "\" 2>/dev/null" } { print }' \
    "$SELF" > "$D30_M1"
  expect "FIXTURE: the mutant really did gain one injected cd" \
    $([[ "$(grep -Fc "cd \"$D30_ELSEWHERE\" 2>/dev/null" "$D30_M1")" -eq 1 ]] && echo 0 || echo 1)
  # $PWD, not `pwd -P`: the production capture is `LAUNCH_PWD="$PWD"`, logical
  # and unresolved, and the mutant below inherits this shell's $PWD unchanged
  # (no cd happens between here and invoking it). Resolving symlinks here would
  # compare the fix against a path it never actually produces -- caught by
  # running this arm from /tmp, which is itself a symlink to /private/tmp on
  # macOS: `pwd -P` reports the resolved target while the mutant's own $PWD
  # still reads /tmp, and the two failed to match for a reason that had nothing
  # to do with the fix.
  D30_LAUNCH="$PWD"
  TRAILHEAD_VAULT="$T/vfull" TRAILHEAD_CODE_ROOT="$EMPTYCODE" \
    TRAILHEAD_CLAUDE_ROOT="$CR_FIX" CLAUDE_STATE_DIR="$D30_SANDBOX" \
    bash "$D30_M1" "zzzznotpresent launch-pwd fixture" \
    > "$D30_SANDBOX/report.txt" 2>&1
  D30_ROWCWD=$(grep -o '"cwd":"[^"]*"' "$D30_SANDBOX/trailhead-runs.jsonl" 2>/dev/null | tail -1)
  expect "a mid-run cd does not move the ledger's cwd off the launch dir (got $D30_ROWCWD)" \
    $([[ "$D30_ROWCWD" == "\"cwd\":\"$D30_LAUNCH\"" ]] && echo 0 || echo 1)
  expect "and the recorded cwd is NOT the directory the mutant cd'd into" \
    $(grep -Fq "\"cwd\":\"$D30_ELSEWHERE\"" "$D30_SANDBOX/trailhead-runs.jsonl" 2>/dev/null \
      && echo 1 || echo 0)
  # NEGATIVE CONTROL: revert ONLY the cwd read, keep the injected cd. If this
  # arm cannot fail, the fixture above has no discriminating power -- it would
  # pass over a file that dropped the fix entirely.
  D30_M2="$D30_SANDBOX/mutant-reverted.sh"
  sed 's|^  cwd_f=\$(jesc "\$LAUNCH_PWD")$|  cwd_f=$(jesc "$PWD")|' "$D30_M1" > "$D30_M2"
  # ANCHORED, not a loose grep for the token: this file's own comments (this one
  # included) say "$LAUNCH_PWD" several times, and an unanchored count would be
  # measuring prose, not code -- the same unanchored-pattern trap D17 named.
  expect "FIXTURE: the mutant-before-revert still reads \$LAUNCH_PWD once" \
    $([[ "$(grep -c '^  cwd_f=\$(jesc "\$LAUNCH_PWD")' "$D30_M1")" -eq 1 ]] && echo 0 || echo 1)
  expect "FIXTURE: the reverted mutant reads \$LAUNCH_PWD nowhere in the cwd slot" \
    $([[ "$(grep -c '^  cwd_f=\$(jesc "\$LAUNCH_PWD")' "$D30_M2")" -eq 0 ]] && echo 0 || echo 1)
  D30_SANDBOX2="$D30_SANDBOX/reverted"; mkdir -p "$D30_SANDBOX2"
  TRAILHEAD_VAULT="$T/vfull" TRAILHEAD_CODE_ROOT="$EMPTYCODE" \
    TRAILHEAD_CLAUDE_ROOT="$CR_FIX" CLAUDE_STATE_DIR="$D30_SANDBOX2" \
    bash "$D30_M2" "zzzznotpresent launch-pwd control" \
    > "$D30_SANDBOX2/report.txt" 2>&1
  expect "CONTROL: reverting the cwd read DOES let the mid-run cd leak through" \
    $(grep -Fq "\"cwd\":\"$D30_ELSEWHERE\"" "$D30_SANDBOX2/trailhead-runs.jsonl" 2>/dev/null \
      && echo 0 || echo 1)

  echo "--- D31: an empty or whitespace-only subject is USAGE, not a crash (wave-2 stress) ---"
  # Prior art: none (found by wave-2 edge-case stress seat 7b); fixed pre-launch.
  #
  # `read -r -a RAW <<< "$SUBJECT"` on an empty or whitespace-only SUBJECT
  # leaves RAW declared with zero elements, but expanding "${RAW[@]}" in the
  # for-loop below it trips THIS bash's `set -u` as an unbound variable (proved
  # bare, outside the gate, before this fixture was written) -- not the
  # documented `no term of 4+ characters` USAGE exit at D-code 3. The crash
  # exits 1, which is the SAME code the gate uses for HITS, and prints no
  # VERDICT line at all: a caller trusting the four-state exit contract reads a
  # crash as prior art found.
  #
  # An empty/whitespace subject has no term of any length, let alone 4+
  # characters -- it belongs on the SAME usage path as "abc", not a new one.
  run "$T/vfull" "$EMPTYCODE" ""
  expect_rc "an empty subject exits USAGE, not the RAW[@] crash's exit 1" 3
  expect "and it prints a usage complaint, not a bash unbound-variable error" \
    $(grep -Fq 'unbound variable' <<< "$OUT" && echo 1 || echo 0)
  expect "and it never fabricates a VERDICT line" \
    $(grep -q '^VERDICT:' <<< "$OUT" && echo 1 || echo 0)
  run "$T/vfull" "$EMPTYCODE" "   "
  expect_rc "a whitespace-only subject exits USAGE, not the RAW[@] crash's exit 1" 3
  expect "and it prints a usage complaint, not a bash unbound-variable error" \
    $(grep -Fq 'unbound variable' <<< "$OUT" && echo 1 || echo 0)
  expect "and it never fabricates a VERDICT line" \
    $(grep -q '^VERDICT:' <<< "$OUT" && echo 1 || echo 0)
  # REGRESSION, NOT NEW COVERAGE: the pre-existing short-subject USAGE path
  # (D-code 3 at "no term of 4+ characters") must still exit 3 for a subject
  # that IS non-empty but has no term of 4+ characters, unchanged by this fix.
  run "$T/vfull" "$EMPTYCODE" "ab"
  expect_rc "a too-short subject is still USAGE, unaffected by the empty-subject fix" 3

  echo "--- D32: the non-git FILE-ENUMERATION arm reads its exit status too (wave-2 review, finding 1) ---"
  # Prior art: claude-harness review pair chunk 8 (Codex + dispatcher re-derivation).
  #
  # THE DEFECT. In search_scope's non-git branch, `rg --files ... > "$raw"`
  # enumerated the scope's files and its exit status was DISCARDED -- no `rc=$?`.
  # The content-search loop just below it captured rc and set bad=1 on `rc -gt 1`;
  # the enumeration arm did not. So an `rg --files` exiting 2 (it could not read
  # part of the tree, printed the partial list it reached) was silently accepted:
  # the partial list fed name matching and the scope could reach READY over a
  # degraded enumeration -- could-not-inspect reported as a pass. The git branch
  # already guarded this via its `ls-files` check; the rg branch now does too.
  #
  # WHY D13 DOES NOT ALREADY COVER THIS. D13 makes an unreadable SUBDIRECTORY, so
  # BOTH the content search AND the enumeration exit 2, and the content arm's guard
  # halts the run -- the enumeration's missing guard is MASKED. This fixture forces
  # exit 2 on ONLY the `--files` invocation (a shim that delegates every rg call to
  # the real binary and overrides the exit code of the enumeration alone), so the
  # content arm stays clean and ONLY the new enumeration guard can catch it.
  # Deleting the new `rc=$?`/`-gt 1` lines turns exactly these assertions RED.
  RGD="$LEDGER_SANDBOX/rg-files-enum"; rm -rf "$RGD"; mkdir -p "$RGD/bin"
  REAL_RG=$(command -v rg)
  cat > "$RGD/bin/rg" <<'RGEOF'
#!/usr/bin/env bash
# Every rg call goes to the real binary. On a `--files` enumeration, AFTER the
# real (partial) list has been written, override the exit code to what the
# fixture asks -- exactly rg's shape when it prints what it reached and exits 2.
is_files=0
for a in "$@"; do [[ "$a" == "--files" ]] && is_files=1; done
"$TRAILHEAD_REAL_RG" "$@"; rc=$?
if [[ $is_files -eq 1 && -n "${TRAILHEAD_RG_FILES_RC:-}" ]]; then exit "$TRAILHEAD_RG_FILES_RC"; fi
exit $rc
RGEOF
  chmod +x "$RGD/bin/rg"
  rgf_run() { # <files-exit-code> <subject...> -> sets RGF_RC and RGF_OUT
    local frc="$1"; shift
    RGF_OUT=$(PATH="$RGD/bin:$PATH" TRAILHEAD_REAL_RG="$REAL_RG" TRAILHEAD_RG_FILES_RC="$frc" \
      TRAILHEAD_VAULT="$V" TRAILHEAD_CODE_ROOT="$EMPTYCODE" \
      TRAILHEAD_CLAUDE_ROOT="$CR_FIX" CLAUDE_STATE_DIR="$RGD" \
      bash "$SELF" "$@" 2>&1); RGF_RC=$?; }
  expect_rgf_rc() { if [[ $RGF_RC -eq $1 ]]; then expect "$2 (exit $1)" 0; else expect "$2 — want exit $1, got $RGF_RC" 1; fi; }
  # FIXTURE PRECONDITION, observed not assumed: the shim really forces `--files`
  # to exit 2 while a content search through it still runs clean. Without this,
  # both a fixed and an unfixed gate could pass for the wrong reason.
  PATH="$RGD/bin:$PATH" TRAILHEAD_REAL_RG="$REAL_RG" TRAILHEAD_RG_FILES_RC=2 rg --files "$V" >/dev/null 2>&1; RGF_PRE=$?
  expect "FIXTURE: the shim forces rg --files to exit 2 (got $RGF_PRE)" \
    $([[ $RGF_PRE -eq 2 ]] && echo 0 || echo 1)
  PATH="$RGD/bin:$PATH" TRAILHEAD_REAL_RG="$REAL_RG" rg -l -i --no-messages -e neutral "$V/CLAUDE.md" >/dev/null 2>&1; RGF_PREC=$?
  expect "FIXTURE: a content search through the same shim is unaffected (got $RGF_PREC)" \
    $([[ $RGF_PREC -le 1 ]] && echo 0 || echo 1)
  # The subject matches NOTHING in V, so without the enumeration guard the scope's
  # (real, non-empty) file list feeds name matching, finds no hit, and the run
  # reaches READY exit 0 over an enumeration rg said it could not finish.
  rgf_run 2 "zzzznotpresent qqqqnotpresent enumfixture"
  expect_rgf_rc 2 "a --files enumeration that exited 2 HALTS the run, never a clean READY"
  expect "and the scope names the file-enumeration failure" \
    $(grep -qi 'file-enum-error' <<< "$RGF_OUT" && echo 0 || echo 1)
  expect "so the run never prints a READY verdict over a degraded enumeration" \
    $(grep -q 'VERDICT: READY' <<< "$RGF_OUT" && echo 1 || echo 0)
  # CONTROL: the same shim, `--files` exits 0, the same clean subject. Without it
  # the block is satisfied by a gate that halts on every non-git scope, a worse
  # failure than the one it guards.
  rgf_run 0 "zzzznotpresent qqqqnotpresent enumfixture"
  expect_rgf_rc 0 "CONTROL: the same clean scope with a --files exit 0 reaches its verdict"
  expect "CONTROL: and that verdict is READY, not a manufactured halt" \
    $(grep -q 'VERDICT: READY' <<< "$RGF_OUT" && echo 0 || echo 1)

  echo "--- D33: a runaway gbrain's capture is BOUNDED, not read whole into memory (wave-2 review, finding 4) ---"
  # Prior art: claude-harness review pair chunk 8. Regression introduced by #173.
  #
  # THE DEFECT. #173 correctly stopped reading gbrain's status off a pipe, but did
  # it by capturing the WHOLE output into a shell variable (`GB_RAW=$(...)`) first.
  # A runaway gbrain (`yes x`, an unindexed loop) then balloons that variable in
  # process memory for up to the 45s deadline -- gigabytes, OOM. The fix routes the
  # output through a byte-capped `head -c` into a temp file and reads the status
  # from PIPESTATUS[0], so nothing is ever held whole in a variable while #173's
  # exit-status reading survives (that half is D24, which stays green).
  #
  # This shim floods stdout with 1 KiB lines forever, recording the running byte
  # total after every write. If the consumer reads the whole stream (the bug), the
  # total climbs without bound; if the consumer caps the read, the shim is
  # SIGPIPE-killed and the recorded total stops near the cap. The recorded number
  # is the memory the pre-fix code would have held.
  GBR="$LEDGER_SANDBOX/gbrain-runaway"; rm -rf "$GBR"; mkdir -p "$GBR/bin"
  cat > "$GBR/bin/gbrain" <<'GBREOF'
#!/usr/bin/env bash
# 8 MiB hard stop so the pre-fix path (whole-output capture, no consumer cap)
# still TERMINATES on a machine with no timeout(1) -- 8 MiB is far above the
# 2 MiB assertion bound and the 3 MiB precondition reader, so it never masks the
# distinction, it only keeps a demonstration of the bug from running forever.
line=$(head -c 1024 /dev/zero | tr '\0' x)
total=0
while printf '%s\n' "$line"; do
  total=$((total + 1025))
  printf '%s' "$total" > "$TRAILHEAD_GB_BYTES"
  [[ $total -ge 8388608 ]] && break
done
exit 1
GBREOF
  chmod +x "$GBR/bin/gbrain"
  # FIXTURE PRECONDITION: the shim CAN exceed the production cap when a consumer
  # lets it, so a bounded result in the real run is the consumer's cap doing its
  # job, not a naturally tiny shim. A 3 MiB permissive reader proves the capacity.
  GBR_BF="$GBR/bytes.pre"; : > "$GBR_BF"
  PATH="$GBR/bin:$PATH" TRAILHEAD_GB_BYTES="$GBR_BF" gbrain query x 2>/dev/null | head -c 3145728 > /dev/null
  GBR_PRE=$(cat "$GBR_BF" 2>/dev/null); GBR_PRE=${GBR_PRE:-0}
  expect "FIXTURE: the shim floods past 2 MiB when a consumer allows it (got $GBR_PRE bytes)" \
    $([[ ${GBR_PRE} -gt 2097152 ]] && echo 0 || echo 1)
  # THE REAL RUN: the gate captures this runaway. The recorded total is what the
  # pre-fix `GB_RAW=$(...)` would have held in memory; the fix bounds it.
  GBR_BF2="$GBR/bytes.run"; : > "$GBR_BF2"
  GBR_OUT=$(PATH="$GBR/bin:$PATH" TRAILHEAD_GB_BYTES="$GBR_BF2" \
    TRAILHEAD_VAULT="$T/vfull" TRAILHEAD_CODE_ROOT="$EMPTYCODE" \
    TRAILHEAD_CLAUDE_ROOT="$CR_FIX" CLAUDE_STATE_DIR="$GBR" \
    bash "$SELF" "zzzznotpresent qqqqnotpresent runawayfixture" 2>&1); GBR_RC=$?
  GBR_RUN=$(cat "$GBR_BF2" 2>/dev/null); GBR_RUN=${GBR_RUN:-0}
  expect "a runaway gbrain does NOT accumulate unboundedly: the gate's capture stays under 2 MiB (got $GBR_RUN bytes)" \
    $([[ ${GBR_RUN} -lt 2097152 ]] && echo 0 || echo 1)
  # The gate still reaches a verdict rather than hanging on the flood -- the run is
  # a clean subject, so the filesystem arms are READY; the point here is that it
  # RETURNED, capped, at all.
  expect "and the run still terminated with a verdict, not a hang on the flood" \
    $(grep -q '^VERDICT:' <<< "$GBR_OUT" && echo 0 || echo 1)

  echo "--- D34: a PRESENT gbrain that failed caveats READY; exit stays 0; ABSENT gbrain does not (wave-2 review, finding 2) ---"
  # Prior art: claude-harness review pair chunk 8; severity DISPUTED (Codex called
  # it a blocker, the edge-case stress seat called it by-design because gbrain is
  # documented OPTIONAL and the failure is disclosed). This is the dispatcher's
  # BOUNDED ruling, implemented exactly and not exceeded: a PRESENT-but-failed
  # gbrain adds a caveat line to READY so a clean READY does not read as
  # "everything ran and found nothing". It does NOT change the exit code, does NOT
  # make a crashed gbrain halt, and does NOT touch the ABSENT path. Promoting the
  # optional arm to mandatory is Drake's call, recorded in the seat-disagreements
  # ledger 2026-08-25, not this fix.
  #
  # Reuses D24's gbrain-exit shim (healthy block, then exit ${TRAILHEAD_GB_SHIM_RC}),
  # so the present-but-crashed producer is the same bytes proven at D24. The subject
  # matches nothing on the filesystem, so the filesystem arms reach READY on their own.
  GB2_OUT=$(PATH="$GBD/bin:$PATH" TRAILHEAD_GB_SHIM_RC=1 \
    TRAILHEAD_VAULT="$T/vfull" TRAILHEAD_CODE_ROOT="$EMPTYCODE" \
    TRAILHEAD_CLAUDE_ROOT="$CR_FIX" CLAUDE_STATE_DIR="$GBD" \
    bash "$SELF" "zzzznotpresent qqqqnotpresent caveatfixture" 2>&1); GB2_RC=$?
  expect "a present-but-crashed gbrain still lets READY stand (exit 0, not a halt)" \
    $([[ $GB2_RC -eq 0 ]] && echo 0 || echo 1)
  expect "and the verdict is READY" \
    $(grep -q 'VERDICT: READY' <<< "$GB2_OUT" && echo 0 || echo 1)
  expect "and READY now carries the semantic-incomplete caveat" \
    $(grep -qi 'semantic (gbrain) arm did NOT complete' <<< "$GB2_OUT" && echo 0 || echo 1)
  # CONTROL: gbrain ABSENT (shim off PATH), same clean subject. The caveat MUST
  # NOT fire when gbrain was never present -- an absent optional arm is a clean
  # READY, and firing here would promote the arm to mandatory by the back door.
  GB2C_OUT=$(TRAILHEAD_VAULT="$T/vfull" TRAILHEAD_CODE_ROOT="$EMPTYCODE" \
    TRAILHEAD_CLAUDE_ROOT="$CR_FIX" CLAUDE_STATE_DIR="$GBD" \
    bash "$SELF" "zzzznotpresent qqqqnotpresent caveatfixture" 2>&1); GB2C_RC=$?
  expect "CONTROL: an ABSENT gbrain reaches READY exit 0" \
    $([[ $GB2C_RC -eq 0 ]] && echo 0 || echo 1)
  expect "CONTROL: and prints NO semantic-incomplete caveat (absent is not failed)" \
    $(grep -qi 'semantic (gbrain) arm did NOT complete' <<< "$GB2C_OUT" && echo 1 || echo 0)

  chmod -R u+rwX "$T" 2>/dev/null; rm -rf "$T"
  echo
  if [[ $FAILS -eq 0 ]]; then echo "SELF TEST PASSED ($EXPECT expectations)"; exit 0
  else echo "SELF TEST FAILED: $FAILS of $EXPECT expectations"; exit 2; fi
fi

[[ $# -eq 0 ]] && { usage >&2; exit 3; }
SUBJECT="$*"
# THE SUBJECT IS DATA, NOT REPORT STRUCTURE (#174).
#
# Two places echo the subject back at the caller, and both used the raw string.
# The report's own lines are how a reader tells one section from another, so a
# subject carrying a newline prints a SECOND line inside the header block, and a
# line reading `VERDICT: HITS ...` there is byte-identical to the one the verdict
# block writes. The gate's output, forged by the gate's own argument.
#
# One sanitised copy, made once, used at every print site; SUBJECT itself stays
# raw because it is also an ARGV element for `gbrain query`, where a control
# character is a character and not syntax. `jesc` is the ledger's escaper and is
# not reused here: it deletes only \n\r\t (JSON's row-tearing set) and leaves
# ESC and the other C0 codes, which are exactly what repaints a terminal.
SUBJECT_SAFE=$(printf '%s' "$SUBJECT" | tr -d '[:cntrl:]')
# The ledger was armed at the top of the argument loop, so this exit and the two
# above it are recorded as USAGE. See the note there for why the arming line no
# longer lives here.

# ---------------------------------------------------------------------------
# THE LEDGER IS NOT AN OUTPUT STREAM (#80)
#
# #80 asked for the second writer first, because a hit-list line sitting inside
# the ledger is a bug with a location rather than a race with a probability.
# Measured 2026-08-20, deterministic, one command:
#
#   preflight.sh --scope <dir> "widget alpha beta" >> ~/.claude/state/trailhead-runs.jsonl
#   -> 93 lines in the ledger, 1 parseable, 92 report lines
#
# That is the writer. It is not another program: it is THIS one, with its stdout
# pointed at the record. Banners, table rows and blank lines all land in a file
# whose every line is supposed to be a JSON object, and the row this script
# appends through its own descriptor lands among them.
#
# Refusal, not a warning. The ledger is the only durable record this gate keeps
# of itself, and once a caller has aimed stdout at it nothing downstream can
# tell a torn row from a run that never happened. Exit 2 is the honest code: no
# search ran.
#
# WHAT THIS DOES NOT CLAIM: the torn rows in the 2026-08-19 file are consistent
# with this mechanism but were not reproduced by it. 48 of 173 lines were still
# unparseable on 2026-08-20 (issue text: 26 of 104). #80 stays open on the
# tearing; this closes the one writer that could be named and reproduced.
ledger_is_stdout() {
  # Cheap screen first. NOT `[[ -f /dev/fd/1 ]]`: on macOS that entry is a
  # character device in devfs and the test reports false even when stdout IS a
  # regular file, so the whole guard silently never fires. Measured 2026-08-20 --
  # it is the mistake this function shipped with for one revision. `stat`
  # follows the descriptor to the real file and reports its type.
  [[ -f "$LEDGER" ]] || return 1
  # fd 9, NOT fd 1. Inside `$(...)` fd 1 is the capture PIPE, so a check written
  # as `t=$(stat /dev/fd/1)` measures the command substitution and reports
  # "Fifo File" for every run -- the guard then never fires and reads as
  # installed. Measured 2026-08-20: that is exactly how this shipped for one
  # revision, green, over a case it could not see. Duplicate the real stdout to
  # a spare descriptor before asking anything about it.
  exec 9>&1
  local t a b
  t=$(stat -f '%HT' /dev/fd/9 2>/dev/null || stat -c '%F' /dev/fd/9 2>/dev/null)
  case "$t" in [Rr]egular*) ;; *) exec 9>&-; return 1 ;; esac
  a=$(stat -f '%i' "$LEDGER" 2>/dev/null || stat -c '%i' "$LEDGER" 2>/dev/null)
  b=$(stat -f '%i' /dev/fd/9 2>/dev/null || stat -c '%i' /dev/fd/9 2>/dev/null)
  exec 9>&-
  [[ -n "$a" && "$a" == "$b" ]] || return 1
  # INODE ONLY above, on purpose: macOS reports the devfs device for /dev/fd/1
  # and never the file's own, so `-ef` and any dev:ino pair compare unequal for
  # a file that IS stdout. Verified 2026-08-20. Inode alone can collide across
  # devices, and a false refusal here would stop an agent for nothing, so the
  # match is confirmed rather than believed: write a probe to stdout and look
  # for it IN the ledger. `command printf` is a separate process, so the bytes
  # reach the descriptor instead of sitting in this shell stdio buffer.
  local probe="trailhead-stdout-probe-$$-${RANDOM}"
  # The probe is itself a valid ledger row. If stdout IS the ledger this adds a
  # parseable line that explains itself; if stdout is a report file it adds one
  # line of JSON to a report nobody parses. A bare token would corrupt the very
  # file the check exists to protect, which is the mistake one level down.
  #
  # IT CARRIES THE SUBJECT AND THE FULL SLOT SET because, when the inode match
  # confirms, this line is THE row for the run (#174): the refusal branch below
  # disarms the EXIT trap rather than letting it append a second row for the same
  # invocation. A record that cannot say what was asked is a run the ledger
  # cannot describe, which is #80's harm in a different costume.
  #
  # The note deliberately does NOT reuse the stderr banner's wording. D16 asserts
  # that the phrase the CALLER is shown never appears inside the file being
  # protected, and that assertion has to keep meaning what it says.
  command printf '{"ts":"%s","subject":"%s","verdict":"NOT_EXECUTED","exit":2,"reached_verdict":false,"hits":null,"inspected":null,"scopes":null,"scopes_executed":null,"pid":%d,"note":"refused: the caller aimed this run at the ledger (probe %s)"}\n' \
    "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$(jesc "${SUBJECT:-}")" "$$" "$probe" 2>/dev/null
  grep -q "$probe" "$LEDGER" 2>/dev/null
}
if ledger_is_stdout; then
  # NOT `halt`: halt echoes its verdict to STDOUT, which in this branch is the
  # ledger. A refusal that prints four more lines into the file it is protecting
  # has done the thing it refused. stderr, then exit 2, and the EXIT trap
  # records the run as NOT_EXECUTED through its own descriptor.
  {
    echo
    echo "=============================================================="
    echo "VERDICT: NOT_EXECUTED — stdout is the run ledger itself:"
    echo "  $LEDGER"
    echo "Every line this script prints would land in a file whose rows must all"
    echo "be JSON. Drop the redirect, or send the report elsewhere:"
    echo "  preflight.sh \"<subject>\" > /tmp/preflight.out"
    echo "A search that did not run is not a search that found nothing. HALT."
  } >&2
  # DISARM, because on THIS path the row is already written (#174). The probe
  # above reached the ledger through the caller's own redirect and it is a
  # complete NOT_EXECUTED row. Leaving the trap armed made `exit 2` append a
  # SECOND row describing the same invocation, so one refused run left two
  # records and nothing downstream could tell that from two refused runs.
  #
  # DISCARDED: keep the trap armed and suppress the probe instead. The probe
  # cannot be suppressed -- it is the thing that CONFIRMS the inode match, and it
  # is written before the answer is known, so by the time this branch is reached
  # its bytes are in the file. Given one unavoidable writer, the fix is to stop
  # the avoidable one.
  LEDGER_ARMED=0
  exit 2
fi

# An empty or whitespace-only SUBJECT has no term of ANY length, let alone
# 4+ characters -- it belongs on the SAME usage path as "abc" below, not a new
# one. Caught up front, before `read -a RAW` ever runs: on this bash, `read -r
# -a RAW <<< ""` declares RAW with zero elements, but expanding "${RAW[@]}" in
# the loop below still trips `set -u` as an unbound variable (wave-2 edge-case
# stress seat 7b, 2026-08-25) -- exit 1, the SAME code this gate uses for
# HITS, with no VERDICT line at all. A caller following the documented
# four-state exit contract misreads that crash as prior art found. Prior art:
# none found for this defect; fixed pre-launch.
[[ "$SUBJECT" =~ [^[:space:]] ]] || { echo "empty subject; name the claim whose novelty matters: $SUBJECT_SAFE" >&2; exit 3; }

# Terms under 4 chars match everything and drown the signal. Split on every
# non-alphanumeric character, so "worker-diff" and "worker_diff" both reach
# prose that writes "worker diff". Keeping the compound as one token was a
# false-clean: the subject's own punctuation decided whether prior art existed.
read -r -a RAW <<< "$SUBJECT"
TERMS=()
# DEFENSIVE, IN ADDITION TO THE UP-FRONT REJECT ABOVE, NOT INSTEAD OF IT: the
# reject above already stops an empty/whitespace SUBJECT before this line, but
# a bare "${RAW[@]}" still `set -u`-crashes on ANY future path that reaches
# this loop with RAW declared-empty (the same bash quirk named above). The
# ${RAW+"${RAW[@]}"} guard is the identical idiom already used two lines below
# for TERMS -- an empty array expands to nothing instead of an unbound
# reference.
for w in ${RAW+"${RAW[@]}"}; do
  for p in $(tr '[:upper:]' '[:lower:]' <<< "$w" | tr -c '[:alnum:]' ' '); do
    [[ ${#p} -ge 4 ]] || continue
    dup=0
    for e in ${TERMS+"${TERMS[@]}"}; do [[ "$e" == "$p" ]] && dup=1; done
    [[ $dup -eq 0 ]] && TERMS+=("$p")
  done
done
[[ ${#TERMS[@]} -eq 0 ]] && { echo "no term of 4+ characters in: $SUBJECT_SAFE" >&2; exit 3; }

EXC=(); for e in .git node_modules .venv venv dist build .next .cache __pycache__ \
                 .claude .superpowers .remember sessions live_probe .pytest_cache \
                 .ruff_cache .obsidian .secrets .client-credentials; do
  EXC+=(--glob "!$e/")
done

# CLAUDE-CODE STATE DIRECTORIES (#162 S2, 2026-08-25).
#
# These five names are Claude Code's own state conventions -- the directory
# layout the CLI writes beside its settings, not anything a human authored:
#   projects/         one .jsonl session transcript per conversation
#   todos/            per-session todo lists
#   shell-snapshots/  captured shell environments
#   statsig/          feature-flag cache
#   logs/             the CLI's own logs
#
# WHY THEY NEED THEIR OWN LIST, extending the `.claude` entry above rather than
# joining it. The comment at the top of this file explains that the third root
# is scanned through the GIT arm, where `git ls-files` applies the repo's own
# deny-by-default .gitignore and none of this is in the corpus. That reasoning
# holds only while the third root IS a repo. Measured by the clean-room audit on
# a stock Claude-Code-shaped directory that is a plain directory instead: the
# run falls to the rg arm, sweeps the whole tree, and returns 8 hits of which 5
# are session transcripts under projects/*.jsonl, 1 a todo and 1 a shell
# snapshot. A transcript of the session that asked the question is not prior art
# -- it is the tool's memory of being asked, the same failure shape as #162 S1.
#
# APPLIED ONLY TO THE CLAUDE ROOT, and that scoping is the whole design.
# `--glob '!projects/'` in the shared EXC list matches a directory of that name
# at ANY depth under EVERY rg scope, so a vault with a top-level `projects/`
# (this machine's has one) would go silently unsearched -- a brand-new
# false-clean, which is the defect class this file exists to argue against.
# These names are only meaningful under a directory that Claude Code owns, and
# the only such directory the gate declares is TRAILHEAD_CLAUDE_ROOT. Anywhere
# else `logs/` and `projects/` are ordinary human-authored directories.
#
# DISCARDED: put the five names straight into EXC. One list instead of two, and
# it does suppress the transcripts, but it buys that by blinding the vault and
# every --scope to five common directory names. Trading a false HIT for a false
# READY is the wrong direction on this gate.
EXC_CC=(); for e in projects todos shell-snapshots statsig logs; do
  EXC_CC+=(--glob "!$e/")
done

# --- declared roots must be searchable, or the run is void --------------------
# A declared root that is missing, is a regular file, or is unreadable used to
# be skipped in silence: TRAILHEAD_VAULT pointing at a file produced a confident
# verdict over a corpus that never included the vault.
check_root() { # check_root <path> <label>
  [[ -e "$1" ]] || halt "declared $2 root does not exist: $1"
  [[ -d "$1" ]] || halt "declared $2 root is not a directory: $1"
  [[ -r "$1" && -x "$1" ]] || halt "declared $2 root is not readable: $1"
}
check_root "$VAULT" "vault"
check_root "$CODE_ROOT" "code"
check_root "$CLAUDE_ROOT" "claude"
for s in ${EXTRA_SCOPES+"${EXTRA_SCOPES[@]}"}; do check_root "$s" "--scope"; done

# --- scope discovery ---------------------------------------------------------
# Four parallel arrays, one entry per scope, all written only by add_scope:
#   SCOPES     the directory to search
#   SCOPE_KEY  identity for hit dedup (see scope_key below)
#   SCOPE_MODE deep    search the whole tree under it (every scope until #162 S3)
#              shallow search ONLY the files sitting directly in it, never its
#                      subdirectories, because those are separate scopes already
#   SCOPE_ROOT which DECLARED root this scope came from -- vault, code, claude,
#              or scope (a --scope argument). Two consumers: the arm-transparency
#              block in EXECUTION STATE, which groups by it, and search_scope,
#              which applies the Claude-Code state exclusions to the claude root
#              and to nothing else.
# SCOPE_ROOT is a LABEL, not a new root: nothing here reads or writes VAULT,
# CODE_ROOT, CLAUDE_ROOT or EXTRA_SCOPES, which stay the declared set that
# check_root and ledger_fabricates_root (#162 S1) agree on.
SCOPES=(); SCOPE_KEY=(); SCOPE_MODE=(); SCOPE_ROOT=()
add_scope() { # add_scope <dir> <key> [deep|shallow] [root-label]
  SCOPES+=("$1"); SCOPE_KEY+=("$2"); SCOPE_MODE+=("${3:-deep}"); SCOPE_ROOT+=("${4:-scope}")
}

# Identity key for hit dedup. A clone is not independent prior art, so two
# checkouts of one remote must not report the same repo-relative file twice.
scope_key() {
  local u
  u=$(git -C "$1" remote get-url origin 2>/dev/null)
  if [[ -n "$u" ]]; then u="${u%.git}"; u="${u%/}"; printf 'remote:%s' "$u"
  else printf 'path:%s' "${1%/}"; fi
}

add_scope "$VAULT" "$(scope_key "$VAULT")" deep vault
# Added second, never first: SCOPES[0] is the fallback source for the positive
# control below, and the vault holds the CLAUDE.md that control prefers.
# scope_key resolves this to the claude-harness ORIGIN, so when the ~/code clone
# is also present the two are one clone group and a file living in both is one
# candidate line, not two. The blind spot closes without inventing corroboration.
add_scope "$CLAUDE_ROOT" "$(scope_key "$CLAUDE_ROOT")" deep claude

# THE CODE ROOT'S SHAPE IS NOT ASSUMED (#162 S3, 2026-08-25).
#
# The enumerator below is `find "$CODE_ROOT" -maxdepth 1 -mindepth 1 -type d`,
# and the `-type d` is the defect: it says the code root is a CONTAINER OF
# DIRECTORIES and nothing else. Two real shapes fall through it, and both
# produced a silent false READY -- the exact failure the third root was added to
# kill, one level down.
#
#   (i)  loose files at the top level. Prior art sitting in ~/code/notes.md is
#        never inspected, and the report says "5 files inspected, READY" while
#        the file is one directory listing away. Fixed by a SHALLOW scope over
#        the code root itself: `--max-depth 1`, so the top-level files are
#        searched and the subdirectories are not searched TWICE (they are
#        already scopes of their own). The arm block says which of the three
#        things happened -- loose files scanned, none to scan, or the repo shape
#        below -- so "no loose files" is a measurement the reader is handed
#        rather than a silence they have to interpret.
#
#   (ii) the code root IS a git repo. Every subdirectory of it answers
#        `rev-parse --git-dir` -- they resolve to the PARENT's .git -- so each
#        becomes its own scope and `git -C <subdir> ls-files` lists only what is
#        under that subdir. The repo's top-level tracked files belong to no scope
#        at all: "scopes 3 of 3 executed, READY" while `git ls-files` proves the
#        hit file is tracked. Fixed by detecting the shape first and treating the
#        whole thing as ONE repo scope, whose ls-files corpus is the entire repo.
#
# DISCARDED for (ii): keep expanding the subdirectories AND add the code root, so
# nested independent repos are not lost. It doubles every file inside the outer
# repo into two candidate lines under two different keys (`sub/f.md` from the
# root scope, `f.md` from the child scope), which is manufactured corroboration
# -- the thing the D4 dedup below exists to prevent. Cost of the choice made
# instead: a git repo that CONTAINS other git repos as children loses the
# children as separate scopes. That shape is rare, and it is reported out loud in
# the arm block rather than left for a reader to infer.
CODE_ROOT_IS_REPO=0
if git -C "$CODE_ROOT" rev-parse --git-dir >/dev/null 2>&1; then
  CODE_ROOT_IS_REPO=1
  add_scope "$CODE_ROOT" "$(scope_key "$CODE_ROOT")" deep code
fi

CANDIDATES=()
[[ $CODE_ROOT_IS_REPO -eq 1 ]] || while IFS= read -r d; do
  b=$(basename "$d")
  # Hidden dirs and linked-worktree containers are deliberately skipped: each
  # sandcastle wave holds a full duplicate checkout, and five copies of one file
  # read as five independent precedents, which is worse than missing it.
  case "$b" in .*|*worktrees*|*.worktree) continue ;; esac
  if git -C "$d" rev-parse --git-dir >/dev/null 2>&1; then
    CANDIDATES+=("$d")
  else
    # Expand container directories. `inbox-cockpit-wt/` is not a repo, it HOLDS
    # checkouts; left whole it gets scanned recursively and reports the same file
    # once per child.
    child_found=0
    while IFS= read -r c; do
      if git -C "$c" rev-parse --git-dir >/dev/null 2>&1; then
        CANDIDATES+=("$c"); child_found=1
      fi
    done < <(find "$d" -maxdepth 1 -mindepth 1 -type d 2>/dev/null | sort)
    [[ $child_found -eq 0 ]] && CANDIDATES+=("$d")
  fi
done < <(find "$CODE_ROOT" -maxdepth 1 -mindepth 1 -type d 2>/dev/null | sort)

# D4 FIX — dedupe HITS, never SCOPES.
#
# Previously scopes were deduplicated by `git remote get-url origin`, keeping the
# first by sort order. Measured on this machine 2026-08-12: 45 checkouts share
# the opensilo remote and 21 share pathway, and they sit at DIFFERENT commits on
# DIFFERENT branches. Keeping one silently discarded 44 working branches, so
# prior art living on any of them was invisible while the gate printed READY.
#
# Options considered:
#   (a) keep the checkout whose HEAD is newest — cheap, but still discards the
#       other 44; it reorders the loss rather than removing it.
#   (b) keep scope dedup and PRINT what was collapsed — makes the loss visible
#       but still requires the operator to go look, which is the behaviour this
#       gate exists to stop relying on.
#   (c) search every checkout and dedupe HITS by (remote identity, repo-relative
#       path), printing every clone group.
# Chosen: (c). It is the only option with zero content loss, and it keeps the
# anti-false-corroboration property that motivated the original dedup: one
# logical file is one candidate line, annotated with how many checkouts hold it.
# Cost is measured, not assumed: full real-corpus run stays well inside budget.
for d in ${CANDIDATES+"${CANDIDATES[@]}"}; do add_scope "$d" "$(scope_key "$d")" deep code; done
# The loose top-level files, case (i) above. Two conditions, both needed.
#
# Not when the code root is a repo: its own ls-files corpus already covers those
# files, and a second scope over the same bytes would double every hit into two
# candidate lines, which is manufactured corroboration.
#
# Not when there is nothing there, and the probe has to agree with what the
# shallow scope will actually inspect. A plain `find -maxdepth 1 -type f` does
# not: rg skips hidden files by default (verified, not assumed), so a code root
# whose only top-level file is a `.DS_Store` gives find one file and rg none.
# The scope would then report an empty file list with files on disk, which
# `search_scope` correctly treats as an apparatus failure, and the whole run
# halts over a Finder artifact. `! -name '.*'` is the same rule, so discovery
# and the search agree by construction -- and `code_loose_probe` is ONE function
# used in both places, so they cannot drift apart later.
#
# DISCARDED: ask rg itself, `rg --files --max-depth 1`, which agrees with the
# searcher by definition. It costs a foreground matcher invocation during scope
# discovery, before any worker starts -- and D15 shims `rg` with a script that
# blocks for 30s to catch a killed run, so this probe would enter that shim in
# the PARENT and mark the fixture's "inside the matcher" flag before the matcher
# was reached. Measured: the suite stalled and D15's precondition stopped
# meaning what it says. A residual disagreement remains for `.ignore` or
# `.rgignore` files that hide every top-level file; its failure mode is a loud
# NOT_EXECUTED halt, never a quiet pass, which is the safe direction.
code_loose_probe() { find "$1" -maxdepth 1 -type f ! -name '.*' -print 2>/dev/null | head -1; }
CODE_LOOSE=0
if [[ $CODE_ROOT_IS_REPO -eq 0 ]] && [[ -n "$(code_loose_probe "$CODE_ROOT")" ]]; then
  CODE_LOOSE=1
  add_scope "$CODE_ROOT" "$(scope_key "$CODE_ROOT")" shallow code
fi
for s in ${EXTRA_SCOPES+"${EXTRA_SCOPES[@]}"}; do add_scope "$s" "$(scope_key "$s")" deep scope; done

[[ ${#SCOPES[@]} -eq 0 ]] && halt "no scope exists to search."

# clone groups: key -> count, for the visibility half of the D4 fix.
# NOT named GROUPS: bash pre-defines GROUPS as the supplementary-group-id ARRAY,
# so `GROUPS=$(...)` writes element 0 and `$GROUPS` reads back a gid. Caught
# 2026-08-12 by the negative control below, which is why it exists.
CLONE_GROUPS=$(for k in "${SCOPE_KEY[@]}"; do printf '%s\n' "$k"; done \
  | sort | uniq -c | sort -rn | awk '$1 > 1 { c=$1; $1=""; sub(/^ +/,""); print c "\t" $0 }')

echo "=============================================================="
echo "TRAILHEAD PREFLIGHT"
echo "  subject : $SUBJECT_SAFE"
echo "  terms   : ${TERMS[*]}"
echo "  scopes  : ${#SCOPES[@]}"
echo "=============================================================="

WORK=$(mktemp -d)
# bash allows ONE EXIT trap: registering here REPLACES the ledger trap set at the
# top rather than adding to it. Caught by the self-test, which saw the USAGE row
# (exits above this line) and no READY row. Every future EXIT handler chains here.
cleanup() { local rc="$1"; rm -rf "$WORK"; ledger_write "$rc"; }
trap 'cleanup $?' EXIT

# Search each scope. Two arms per scope, both required:
#   content — what the file says
#   name    — what the file is called. A file named completion-gate-worker-diff.md
#             whose body never says those words is prior art a content-only
#             search reports as clean. Costs one grep over a list already read.
#
# EXECUTION PROOF is per scope and independent of what was concluded:
#   * the object store must answer for HEAD (`cat-file -e HEAD^{commit}`). This
#     catches both an unborn HEAD and a .git/objects that was emptied after a
#     commit; `rev-parse --verify HEAD` catches only the first.
#   * the matcher's own exit code, taken without a pipeline in between.
#   * the file list must be non-empty. A scope that inspected zero files is
#     byte-identical to a scope that found nothing, so it is not a pass.
# Each worker writes its own report file. A missing report file means the worker
# died, which is also not a pass.
#
# WHICH ARM RAN IS PART OF THE REPORT (#162 S2, 2026-08-25). The two arms are not
# equivalent: the git arm's corpus is `git ls-files`, the repo's own curated set
# of hand-written files, while the rg arm sweeps every byte under the directory.
# Whether a scope got one or the other was decided here, in a background worker,
# and printed nowhere -- so a root that silently fell from git to rg because it
# stopped being a repo looked identical to one that never was. The arm is now
# reported back with the rest of the execution proof and rendered per declared
# root below. It is the arm that RAN, read out of the worker, not a second guess
# at the same `rev-parse` from the reporting side: a predicate evaluated twice
# can disagree with itself, and then the report is about the prediction.
#
# The report line is `status<TAB>files<TAB>why<TAB>arm<TAB>path`. Arm goes BEFORE
# the path on purpose: the reader is `read -r st n why arm path`, and a trailing
# `path` absorbs any tab a directory name might contain. A field added after it
# would be silently swallowed by such a name.

# Strip a directory prefix off every line of stdin, by comparing BYTES and never
# by matching a pattern (#172). The prefix is a path someone else chose, and a
# path is data: the moment it is interpolated into a program, a directory named
# with that program's metacharacters stops being a name and starts being syntax.
#
# It arrives through the ENVIRONMENT rather than `awk -v`, because -v processes
# backslash escapes in the value it assigns, and a Windows-ish or oddly-named
# path is not an escape sequence.
#
# A line that does not begin with the prefix is passed through UNCHANGED. rg was
# handed that very directory, so this branch is unreachable today; if some future
# arm makes it reachable, an odd-looking absolute path is a visibly wrong answer
# and a silently truncated relative one is an invisible one.
strip_prefix() { # strip_prefix <prefix>   (stdin -> stdout)
  THP="$1" awk 'BEGIN { p = ENVIRON["THP"]; n = length(p) }
                { print (substr($0, 1, n) == p ? substr($0, n + 1) : $0) }'
}

# THE NAME ARM MATCHES A PATH, SO IT MUST SAY WHICH PART OF THE PATH (#174).
#
# This used to be a bare `grep -i -e "$t"` over the repo-relative file list, and
# every line it returned was recorded as kind `N` -- the report's `name+content`,
# the strongest signal this gate can offer, meaning someone named the artefact
# after your subject. But a path is mostly DIRECTORIES. `zzqxparent/child.txt`
# came back for the term `zzqxparent` and was labelled a name match over a file
# called child.txt. Reproduced in the real vault on 2026-08-25 with
# `vault/worker/diff.txt` for the subject "worker diff".
#
# Classified, not narrowed. Basename-only matching was the other fix and is
# DISCARDED: in this corpus the directory IS how things are named
# (skills/trailhead/, docs/runbooks/), so discarding path matches would cut
# coverage and move runs toward READY. A gate built on "a false clean is the
# expensive failure" does not buy precision with recall. The hit and its
# coverage are unchanged; only the label changes, from a claim about the file's
# name to a claim about its path.
#
# Emits one line per match, the kind as a SINGLE LEADING CHARACTER and the path
# as everything after it -- deliberately not a tab-delimited pair. A tab inside a
# file name already shifts the hit record downstream (stated out loud at D23);
# adding a second place for it to do so would widen a known defect.
#   N  the term is in the BASENAME
#   P  the term is in the path but NOT in the basename, i.e. a directory
# Comparison is `index()` on lowercased text, which is what `grep -i` on an
# all-lowercase alphanumeric term did. Terms are lowercased and stripped of
# non-alphanumerics upstream, so there is no pattern here for anything to be
# interpreted as; the term still travels through ENVIRON rather than -v, for the
# reason strip_prefix does.
name_arm() { # name_arm <term> <relative-path-list> (-> stdout)
  THT="$1" awk 'BEGIN { t = tolower(ENVIRON["THT"]) }
                { b = $0; sub(/^.*\//, "", b)
                  if (index(tolower(b), t) > 0)       print "N" $0
                  else if (index(tolower($0), t) > 0) print "P" $0 }' "$2"
}

search_scope() { # search_scope <idx> <dir> <key> <mode:deep|shallow> <root-label>
  local i="$1" d="$2" key="$3" mode="${4:-deep}" root="${5:-scope}"
  local bad=0 why="" n=0 rc arm="rg"
  local hits="$WORK/hit.$i" fl="$WORK/fl.$i" g="$WORK/g.$i" raw="$WORK/raw.$i"
  : > "$hits"

  if [[ ! -r "$d" || ! -x "$d" ]]; then
    printf '%s\t%s\t%s\t%s\t%s\n' "NOT_EXECUTED" 0 "unreadable" "none" "$d" > "$WORK/rep.$i"; return
  fi

  # Every rg invocation in this worker shares one argument list, built once.
  # EXC is never empty, so the array always expands to something and bash 3.2's
  # `set -u` cannot trip over it.
  local rgx=("${EXC[@]}")
  # The Claude-Code state exclusions, and ONLY under the declared claude root.
  # See the EXC_CC comment for why they are not in the shared list. Expanded
  # through the `${a+"${a[@]}"}` guard used elsewhere in this file: bash 3.2
  # treats an EMPTY array as unset, so under `set -u` a future edit that empties
  # EXC_CC would not relax the exclusions, it would kill every worker and halt
  # the whole gate. Measured while ablating this list.
  [[ "$root" == "claude" ]] && rgx+=(${EXC_CC+"${EXC_CC[@]}"})
  # A shallow scope is the loose files of a container directory whose children
  # are already scopes of their own; descending would search them twice.
  [[ "$mode" == "shallow" ]] && rgx+=(--max-depth 1)

  # `mode != shallow` first, and not merely as an optimisation: a shallow scope
  # over a directory that happens to sit inside someone's repo must still be the
  # top-level file sweep it was created to be, never a whole-repo ls-files.
  if [[ "$mode" != "shallow" ]] && git -C "$d" rev-parse --git-dir >/dev/null 2>&1; then
    arm="git"
    if ! git -C "$d" cat-file -e 'HEAD^{commit}' 2>/dev/null; then
      bad=1; why="${why}unborn-HEAD-or-unreadable-object-store,"
    fi
    if ! git -C "$d" ls-files --cached --others --exclude-standard > "$fl" 2>/dev/null; then
      bad=1; why="${why}file-list-failed,"
    fi
    for t in "${TERMS[@]}"; do
      git -C "$d" grep -lI -i --untracked -e "$t" -- > "$g" 2>/dev/null
      rc=$?
      [[ $rc -gt 1 ]] && { bad=1; why="${why}content-arm-error($t),"; }
      awk -v t="$t" -v k="$key" -v base="${d%/}/" -v idx="$i" \
        '{print t"\t"k"|"$0"\t"base $0"\tC\t"idx}' "$g" >> "$hits"
      name_arm "$t" "$fl" > "$g" 2>/dev/null
      rc=$?
      [[ $rc -gt 1 ]] && { bad=1; why="${why}name-arm-error($t),"; }
      awk -v t="$t" -v k="$key" -v base="${d%/}/" -v idx="$i" \
        '{ knd = substr($0, 1, 1); p = substr($0, 2)
           print t"\t"k"|"p"\t"base p"\t"knd"\t"idx }' "$g" >> "$hits"
    done
  else
    # THE SCOPE'S NAME IS NOT A PROGRAM (#172). Both lists used to be trimmed
    # with `sed "s|^${d%/}/||"`, which pastes a directory name into a
    # substitution AND uses the pipe as that substitution's delimiter. A scope
    # named with a pipe closed the program early, sed died, the file list came
    # back empty over a readable tree, and the reporting code below called it
    # NOT_EXECUTED -- a could-not-inspect manufactured out of good input. `&` and
    # brackets in a name were the quieter half: no error, just the wrong path
    # printed. Fixtured at D23.
    #
    # DISCARDED: escape the path and keep sed. The delimiter, the pattern's
    # brackets and the replacement's `&` each need different escaping, so the
    # escaper is itself the kind of code this defect came from -- and it leaves
    # the class alive, one character short of the next report.
    #
    # rc IS RG'S OWN STATUS now, read from a command with no pipe after it. It
    # used to be the status of `rg | sed`, i.e. sed's unless `pipefail` was in
    # force, and sed exits 0 on empty input. rg exits 2 when it could not read
    # part of the tree while still printing partial results, and 2 is not a pass.
    # D13 is the fixture, re-anchored onto this line.
    local base="${d%/}/"
    # THE FILE-ENUMERATION ARM READS ITS STATUS TOO (wave-2 review). `rg --files`
    # exits 2 when it could not read part of the tree while still printing the
    # partial file list it did reach, exactly as the content arm below does. Left
    # uncaptured, that partial enumeration fed name matching and the scope could
    # reach READY over a degraded listing -- the same could-not-inspect-as-pass
    # the content arm's `rc` guard and the git branch's `ls-files` guard already
    # refuse. exit 1 here is "no files", i.e. an empty tree, which is not an error.
    rg --files --no-messages "${rgx[@]}" "$d" > "$raw" 2>/dev/null
    rc=$?
    [[ $rc -gt 1 ]] && { bad=1; why="${why}file-enum-error,"; }
    strip_prefix "$base" < "$raw" > "$fl"
    for t in "${TERMS[@]}"; do
      rg -l -i --no-messages "${rgx[@]}" -e "$t" "$d" > "$raw" 2>/dev/null
      rc=$?
      [[ $rc -gt 1 ]] && { bad=1; why="${why}content-arm-error($t),"; }
      strip_prefix "$base" < "$raw" > "$g"
      awk -v t="$t" -v k="$key" -v base="$base" -v idx="$i" \
        '{print t"\t"k"|"$0"\t"base $0"\tC\t"idx}' "$g" >> "$hits"
      name_arm "$t" "$fl" > "$g" 2>/dev/null
      rc=$?
      [[ $rc -gt 1 ]] && { bad=1; why="${why}name-arm-error($t),"; }
      awk -v t="$t" -v k="$key" -v base="$base" -v idx="$i" \
        '{ knd = substr($0, 1, 1); p = substr($0, 2)
           print t"\t"k"|"p"\t"base p"\t"knd"\t"idx }' "$g" >> "$hits"
    done
  fi

  n=$(wc -l < "$fl" 2>/dev/null | tr -d ' '); [[ -n "$n" ]] || n=0
  # Zero files is a result requiring a decision, never a silent default, but
  # "the directory is empty" and "the file list came back empty" are different
  # facts and must not share a verdict. Assert emptiness positively instead of
  # inferring it: ~/code/scratch is a genuinely empty directory, and halting the
  # whole gate on it would get the gate bypassed, which is the worse failure.
  local empty=0 probe=""
  if [[ "$n" -eq 0 ]]; then
    # The probe has to ask the same question the search asked. A shallow scope
    # searched one directory level, so a file three levels down is not evidence
    # that its file list was wrongly empty -- it is a file that belongs to
    # another scope. Probing the whole tree here would turn every container with
    # no loose files into a false `file-list-empty-but-files-exist` halt. Same
    # function scope discovery used to decide this scope should exist at all, so
    # the two cannot disagree about what "there is something here" means.
    if [[ "$mode" == "shallow" ]]; then
      probe=$(code_loose_probe "$d")
    else
      probe=$(find "$d" -type f -print 2>/dev/null | head -1)
    fi
    if [[ -z "$probe" ]]; then
      empty=1
    else
      bad=1; why="${why}file-list-empty-but-files-exist,"
    fi
  fi
  rm -f "$g" "$raw"
  local shape="directory holds no files"
  [[ "$mode" == "shallow" ]] && shape="no files at its top level"
  if [[ $bad -eq 1 ]]; then
    printf '%s\t%s\t%s\t%s\t%s\n' "NOT_EXECUTED" "$n" "${why%,}" "$arm" "$d" > "$WORK/rep.$i"
  elif [[ $empty -eq 1 ]]; then
    printf '%s\t%s\t%s\t%s\t%s\n' "EMPTY" 0 "$shape" "$arm" "$d" > "$WORK/rep.$i"
  else
    printf '%s\t%s\t%s\t%s\t%s\n' "OK" "$n" "-" "$arm" "$d" > "$WORK/rep.$i"
  fi
}

RUNNING=0; i=0
while [[ $i -lt ${#SCOPES[@]} ]]; do
  search_scope "$i" "${SCOPES[$i]}" "${SCOPE_KEY[$i]}" \
    "${SCOPE_MODE[$i]}" "${SCOPE_ROOT[$i]}" &
  RUNNING=$((RUNNING + 1))
  [[ $RUNNING -ge $PARALLEL ]] && { wait; RUNNING=0; }   # bash 3.2 has no `wait -n`
  i=$((i + 1))
done
wait

INSPECTED=0; DEAD=0; SILENT=0; EMPTY=0; DEADLIST=""; EMPTYLIST=""; SCOPE_ARM=()
i=0
while [[ $i -lt ${#SCOPES[@]} ]]; do
  if [[ ! -f "$WORK/rep.$i" ]]; then
    SILENT=$((SILENT + 1)); DEADLIST="$DEADLIST    $(short "${SCOPES[$i]}")  [worker produced no report]
"
    # A worker that said nothing does not get an arm attributed to it. `?` is the
    # honest value; "git" here would be the reporting side guessing.
    SCOPE_ARM+=("?")
  else
    IFS=$'\t' read -r st n why arm path < "$WORK/rep.$i"
    SCOPE_ARM+=("${arm:-?}")
    [[ -n "${n:-}" ]] || n=0
    INSPECTED=$((INSPECTED + n))
    case "$st" in
      OK) ;;
      EMPTY) EMPTY=$((EMPTY + 1)); EMPTYLIST="$EMPTYLIST    $(short "$path")
" ;;
      *) DEAD=$((DEAD + 1)); DEADLIST="$DEADLIST    $(short "$path")  [$why]
" ;;
    esac
  fi
  i=$((i + 1))
done
# The tally above is the only thing entitled to report scopes_executed. Set here
# and nowhere else, so a run killed before this point records `null` rather than
# a full house it never counted.
TALLY_DONE=1

# Rank by term coverage; do not AND. The AND was an overcorrection to a flood
# and it broke the founding case: for "completion gate worker diff",
# night_night/rulebook.py contains zero occurrences of "completion".
# Dedup is by (remote identity | repo-relative path), so one logical file is one
# line however many checkouts hold it; the copy count is printed instead.
RANKED=$(cat "$WORK"/hit.* 2>/dev/null | awk -F'\t' '
  { k=$1 FS $2
    if (!(k in seen)) { seen[k]=1; cov[$2]++ }
    if (!($2 in rep)) rep[$2]=$3
    if ($4=="N") nm[$2]=1
    if ($4=="P") pm[$2]=1
    k2=$2 FS $5
    if (!(k2 in seen2)) { seen2[k2]=1; copies[$2]++ }
  }
  # N beats P beats C. A file whose own NAME carries a term is a name match even
  # if some other term only matched a directory above it: the reader is told the
  # strongest true thing, never an average of the signals.
  END { for (f in cov) printf "%d\t%s\t%d\t%s\n", cov[f],
          (f in nm ? "N" : (f in pm ? "P" : "C")), copies[f], rep[f] }
' | sort -rn -k1,1)

MIN_COV=2; [[ ${#TERMS[@]} -lt 2 ]] && MIN_COV=1
HIT_COUNT=0; HITS_KEPT="$WORK/kept"; : > "$HITS_KEPT"
while IFS=$'\t' read -r cov kind copies f; do
  [[ -z "${cov:-}" ]] && continue
  if [[ "$cov" -ge $MIN_COV ]]; then
    printf '%s\t%s\t%s\t%s\n' "$cov" "$kind" "$copies" "$f" >> "$HITS_KEPT"
    HIT_COUNT=$((HIT_COUNT + 1))
  fi
done <<< "$RANKED"

# --- MATCHER CONTROLS, BOTH DIRECTIONS, EVERY INVOCATION ---------------------
#
# The control this replaces was `rg -q -i -e '[a-z]'` against a known file: it
# asserted that a text file contains a lowercase letter. That passes under a
# matcher that has stopped discriminating anything at all -- which is the one
# failure it was there to catch -- so it was a positive control in name only.
#
# A control that can only fire in one direction cannot detect the failure where
# the matcher matches EVERYTHING, and that failure is not hypothetical here: the
# whole hit count is an OR over terms, so a pattern that degenerates to `.*`
# inflates it silently and reads exactly like a subject with lots of prior art.
#
# So: must-hit and must-miss, run in the shipping path, never only under
# --self-test (a control wired into a self-test leg is absent from the mode that
# ships the verdict). Both use the SAME matcher invocation shape as the real
# search above -- `rg -l -i -e TERM FILE` -- because a control that exercises a
# different code path from the thing it certifies certifies nothing.
#
# DERIVED, NOT PINNED (harness non-negotiable: pin only where no oracle exists).
# The must-hit term is read out of the control file at run time -- the longest
# alphabetic token it contains -- so it cannot go stale when that file is
# edited. A pinned sentinel string would have to be maintained in lockstep with
# a document nobody edits with this script in mind. There is no cancellation
# condition to name because there is nothing pinned to retire.
# #162 S4: the ORIGINAL selector here stopped at the first preferred name that
# EXISTED, not the first one that actually held a usable token. A vault whose
# index.md is real but short (a stub, a list of links) then voided the run
# forever -- FAILED, every invocation, until a human edited that one file. A
# control silenceable by someone else's prose is not a control.
#
# So this tries every candidate in order -- the preferred names first, then
# whatever rg would have searched anyway -- and only calls it a loud failure
# when NONE of them holds a token. That residual failure stays honest: a vault
# where nothing clears the 8-letter bar is one the matcher genuinely cannot be
# proven against, and relaxing the bar to paper over it would just let a
# shorter, less discriminating token pass as proof.
CTL_FILE=""; CTL_TERM=""
# Dedup via a delimited string, not an associative array: this ships on macOS's
# stock /bin/bash (3.2, no `declare -A`), the same constraint the jesc comment
# above already calls out for this file.
CTL_SEEN="|"
ctl_try() { # ctl_try <file> -> on a usable token, sets CTL_FILE/CTL_TERM, returns 0
  local c="$1" rp t
  [[ -r "$c" ]] || return 1
  rp=$(cd "$(dirname "$c")" 2>/dev/null && pwd -P)/$(basename "$c")
  case "$CTL_SEEN" in *"|$rp|"*) return 1 ;; esac
  CTL_SEEN="${CTL_SEEN}${rp}|"
  # Longest purely alphabetic token of >=8 chars, taken from the file itself.
  t=$(tr -c '[:alpha:]' '\n' < "$c" 2>/dev/null \
      | awk '{ if (length($0) >= 8 && length($0) <= 30 && length($0) > length(best)) best=$0 }
             END { print best }')
  [[ -n "$t" ]] || return 1
  CTL_FILE="$c"; CTL_TERM="$t"
}
for c in "$VAULT/CLAUDE.md" "$VAULT/index.md" "$VAULT/README.md"; do
  [[ -f "$c" ]] && ctl_try "$c" && break
done
if [[ -z "$CTL_FILE" ]]; then
  while IFS= read -r c; do
    [[ -n "$c" ]] || continue
    ctl_try "$c" && break
  done < <(rg --files --no-messages "${EXC[@]}" "${SCOPES[0]}" 2>/dev/null)
fi
CTL_OK=0
if [[ -z "$CTL_FILE" ]]; then
  CTL_WHY="no file in the searched scope holds a token of 8+ letters to search for"
else
  # A token that cannot be present: derived from this process id, so it is never
  # the same string twice and cannot be made to pass by anything having been
  # written to disk earlier.
  CTL_MISS="zqx$$notpresentqzx"
  # A checker that cannot be made to fail on demand is not known to run, and
  # both of these are cheap enough to pass silently forever. These two knobs
  # can only make the gate REFUSE; there is no value of them that turns a
  # finding into a pass, so they are not a bypass.
  #   TRAILHEAD_FORCE_CONTROL_FAIL=hit    must-hit searches for an absent term
  #   TRAILHEAD_FORCE_CONTROL_FAIL=miss   must-miss searches for a present one
  case "${TRAILHEAD_FORCE_CONTROL_FAIL:-}" in
    hit)  CTL_TERM="zqxforced${$}absentqzx" ;;
    miss) CTL_MISS="$CTL_TERM" ;;
  esac
  ctl_hit=$(rg -l -i --no-messages -e "$CTL_TERM" "$CTL_FILE" 2>/dev/null | wc -l | tr -d ' ')
  ctl_mis=$(rg -l -i --no-messages -e "$CTL_MISS" "$CTL_FILE" 2>/dev/null | wc -l | tr -d ' ')
  if [[ "$ctl_hit" -eq 1 && "$ctl_mis" -eq 0 ]]; then
    CTL_OK=1; CTL_WHY="must-hit '$CTL_TERM' found, must-miss found nothing"
  elif [[ "$ctl_hit" -ne 1 ]]; then
    CTL_WHY="must-hit FAILED: searching for '$CTL_TERM' returned $ctl_hit file(s), want exactly 1"
  else
    CTL_WHY="must-miss FAILED: an impossible term matched, so the matcher is not selective"
  fi
fi

echo
echo "--- EXECUTION STATE (read before the hit count) ---"
printf "  %-22s %s of %s executed\n" "scopes" "$(( ${#SCOPES[@]} - DEAD - SILENT ))" "${#SCOPES[@]}"
printf "  %-22s %s\n" "files inspected" "$INSPECTED"
printf "  %-22s %s\n" "matcher controls" "$([[ $CTL_OK -eq 1 ]] && echo "BOTH PASSED on $(short "$CTL_FILE") — $CTL_WHY" || echo "FAILED — $CTL_WHY")"
printf "  %-22s %s (>= %s of %s terms)\n" "matching files" "$HIT_COUNT" "$MIN_COV" "${#TERMS[@]}"

# WHICH ARM SCANNED WHICH ROOT (#162 S2, 2026-08-25).
#
# Two arms, two different corpora, and until this block the report named neither.
# The git arm's corpus is `git ls-files` -- the repo's own curated, gitignored
# set. The rg arm's corpus is every readable byte under the directory. A root
# that IS a repo therefore reads the hand-written files; the same path as a plain
# directory reads the caches, the state files and the transcripts too. Both are
# legitimate (a notes vault is not a repo and must not halt the run), but they
# are not the same search, and the difference was invisible.
#
# Prints unconditionally, on every run, including READY. A block that appears
# only when something is wrong teaches the reader to skim past its absence, and
# absence is exactly what this file refuses to read as evidence.
#
# The gbrain arm's `SKIPPED (not installed)` line is the house pattern being
# followed: say what did not happen in the same place you say what did.
arm_tally() { # arm_tally <root-label> -> "<git> <rg> <unknown> <total>"
  local l="$1" j=0 g=0 r=0 u=0 n=0
  while [[ $j -lt ${#SCOPES[@]} ]]; do
    if [[ "${SCOPE_ROOT[$j]}" == "$l" ]]; then
      n=$((n + 1))
      case "${SCOPE_ARM[$j]}" in
        git) g=$((g + 1)) ;;
        rg)  r=$((r + 1)) ;;
        *)   u=$((u + 1)) ;;
      esac
    fi
    j=$((j + 1))
  done
  printf '%s %s %s %s' "$g" "$r" "$u" "$n"
}
# The `container` form is not cosmetic. A root whose scopes are its CHILDREN gets
# the counting phrasing even when there is exactly one of them, because the
# singular phrasing describes the ROOT ("a git repo") and would then be a claim
# about ~/code that is false whenever ~/code merely holds one checkout.
arm_render() { # arm_render <root-label> [container] -> one human phrase
  local g r u n
  read -r g r u n <<< "$(arm_tally "$1")"
  if [[ "$n" -eq 0 ]]; then printf 'no scope'
  elif [[ "$n" -eq 1 && "${2:-}" != "container" ]]; then
    if   [[ "$g" -eq 1 ]]; then printf 'git  (a git repo: corpus is git ls-files)'
    elif [[ "$r" -eq 1 ]]; then printf 'rg   (a plain directory: corpus is a whole-tree rg sweep)'
    else printf 'none (the scope produced no report)'; fi
  else
    printf '%s scope(s): %s git, %s rg' "$n" "$g" "$r"
    [[ "$u" -gt 0 ]] && printf ', %s with no report' "$u"
  fi
}
CODE_FORM=container; [[ $CODE_ROOT_IS_REPO -eq 1 ]] && CODE_FORM=single
echo "  arm per declared root (which search ran where, and why):"
printf "    %-8s %-52s %s\n" "vault"  "$(short "$VAULT")"       "$(arm_render vault)"
printf "    %-8s %-52s %s\n" "code"   "$(short "$CODE_ROOT")"   "$(arm_render code "$CODE_FORM")"
printf "    %-8s %-52s %s\n" "claude" "$(short "$CLAUDE_ROOT")" "$(arm_render claude)"
EXTRA_N=0; for s in ${EXTRA_SCOPES+"${EXTRA_SCOPES[@]}"}; do EXTRA_N=$((EXTRA_N + 1)); done
if [[ $EXTRA_N -gt 0 ]]; then
  printf "    %-8s %-52s %s\n" "--scope" "$EXTRA_N declared" "$(arm_render scope container)"
fi
# THE DEGRADATION NOTE. The third root exists because ~/.claude is the working
# tree of the harness repo, and the comment at the top of this file rests the
# whole design on it being scanned through the git arm. When it is not a repo
# that reasoning is void: the run still happens, still reaches a verdict, and is
# worth less than the report implies. Say so, in the report, every time.
read -r CR_G CR_R CR_U CR_N <<< "$(arm_tally claude)"
if [[ "$CR_R" -gt 0 ]]; then
  echo "    DEGRADED: the claude root is NOT a git repo, so it fell to the rg arm."
  echo "      Its corpus is a text sweep of the whole tree, not this repo's tracked"
  echo "      files, and Claude Code's own state directories (projects/ todos/"
  echo "      shell-snapshots/ statsig/ logs/) were excluded from it -- a session"
  echo "      transcript is the tool's memory of being asked, not prior art."
  echo "      This is not a halt: a third root that is a plain directory is a"
  echo "      legitimate shape. It is a weaker search than the git arm, reported."
fi
if [[ $CODE_ROOT_IS_REPO -eq 1 ]]; then
  echo "    NOTE: the code root is itself a git repo, so it was searched as ONE"
  echo "      repo scope (its top-level tracked files included) and its"
  echo "      subdirectories were NOT expanded into scopes of their own."
elif [[ $CODE_LOOSE -eq 1 ]]; then
  echo "    NOTE: the code root holds loose files at its top level; they are one"
  echo "      more scope, searched one level deep so its subdirectories -- which"
  echo "      are scopes already -- are not searched twice."
else
  # Said out loud, because the alternative is silence, and the defect being
  # fixed here IS silence about this exact question. "No loose files" is a
  # measurement (rg's own enumeration of the top level returned nothing), not
  # an assumption that a code root only ever holds directories.
  echo "    NOTE: the code root holds no loose files at its top level to search."
fi
# WHAT THE RG ARM NEVER LOOKED AT (#174).
#
# `rg --files` omits hidden files unless --hidden is given, and this arm does not
# give it. So every dotfile and everything under a dot-directory is outside the
# corpus of every plain-directory scope, and until this line the report described
# that corpus as if it were the whole tree. Same class as the arm question above:
# the search was narrower than the reader had any way to know.
#
# BEHAVIOUR IS UNCHANGED ON PURPOSE. Passing --hidden re-admits editor state,
# caches and .git internals to the rg arm, which is a corpus-semantics decision
# with its own costs and its own argument; it is not something to slip in under
# a disclosure. Prints only when the rg arm actually ran, so it stays a statement
# about THIS run rather than a standing disclaimer -- and the git arm, whose
# corpus is git ls-files, has no such exclusion to declare.
RG_SCOPES=0; j=0
while [[ $j -lt ${#SCOPES[@]} ]]; do
  [[ "${SCOPE_ARM[$j]}" == "rg" ]] && RG_SCOPES=$((RG_SCOPES + 1))
  j=$((j + 1))
done
if [[ $RG_SCOPES -gt 0 ]]; then
  echo "    NOTE: $RG_SCOPES scope(s) ran the rg arm, which searches VISIBLE files only."
  echo "      Hidden files and dot-directories were excluded from those scopes"
  echo "      (--hidden is not passed), so prior art kept in a dotfile is outside"
  echo "      what this run inspected. Not a fault and not a halt: turning it on"
  echo "      is a change to what the corpus MEANS, not a bug fix."
fi
if [[ $((DEAD + SILENT)) -gt 0 ]]; then
  echo "  scopes that did NOT execute:"
  printf '%s' "$DEADLIST"
fi
if [[ $EMPTY -gt 0 ]]; then
  echo "  scopes holding zero files (searched, verified empty, not a failure):"
  printf '%s' "$EMPTYLIST"
fi
if [[ -n "$CLONE_GROUPS" ]]; then
  echo "  clone groups (every checkout searched; hits deduped by repo-relative path):"
  printf '%s\n' "$CLONE_GROUPS" | head -8 | while IFS=$'\t' read -r cnt k; do
    printf "    %s checkouts of %s\n" "$cnt" "${k#remote:}"
  done
fi

# Classify one `gbrain query` transcript (stdin) into a single verdict line.
#
# WHY THIS PARSES THE HUMAN BLOCK AND NOT `--arms --json`: the JSON envelope is
# easier to parse but requires the `--arms` flag, which an older gbrain rejects
# outright, turning "arm health unknown" into "the whole call failed". The human
# arms block prints unconditionally on stdout for `query`, so an unpatched gbrain
# simply omits it and we can still say EXECUTED-but-unverified. Backwards
# compatibility is the requirement; parseability is the convenience.
#
# THE RULE IS DUPLICATED HERE ON PURPOSE. gbrain's arms record STATE; this gate
# decides what state MEANS for prior-art recall. Per harness non-negotiable 5 a
# checker must not read its decision rule from the thing it checks. Do not DRY
# these together.
#
# ACCOUNTABLE ARMS = keyword + title. Those two must work on any brain with no
# API key and no network. The four vector/relational arms depend on an embedding
# provider or a mode switch, so their absence is configuration, not a fault.
# FAILED or DEGRADED on an accountable arm is the recall fault this exists to
# catch; NOT_EXECUTED anywhere is unknown, never a pass.
gb_classify() {
  awk '
    BEGIN { seen=0; notrep=0; rows=0; total=""; ranked=0; legacy=0
            kw="ABSENT"; kwr=""; ti="ABSENT"; tir=""
            cache_rows=0; ne=0; vecbad=0; nereasons=""; nedistinct=0; nemore=0 }
    /^\[[0-9]/ { ranked++ }
    # Pre-patch gbrain warned about a dead arm on stderr only. Still honoured so
    # an old binary that DOES say something is not read as healthy.
    /arm failed/ { legacy=1 }
    $1 == "arms:" {
      seen=1
      if ($0 ~ /NOT REPORTED/) notrep=1
      if (match($0, /\(of [0-9]+\)/)) total=substr($0, RSTART+4, RLENGTH-5)
      next
    }
    seen==1 && $1 ~ /^[a-z_]+$/ && $2 ~ /^(READY|DEGRADED|FAILED|NOT_EXECUTED)$/ {
      rows++; arm=$1; st=$2; rs=""
      if (match($0, /reason=[^,]*/)) rs=substr($0, RSTART+7, RLENGTH-7)
      if (arm=="keyword") { kw=st; kwr=rs }
      else if (arm=="title") { ti=st; tir=rs }
      else if (st=="FAILED" || st=="DEGRADED") vecbad++
      if (st=="NOT_EXECUTED") {
        ne++
        if (rs=="served_from_query_cache") cache_rows++
        # Reason list capped at 2: this verdict shares one terminal line, and
        # the benign reasons are long. nemore keeps the count honest.
        if (rs!="" && index(nereasons, rs)==0) {
          if (nedistinct < 2) nereasons = (nereasons=="" ? rs : nereasons ", " rs)
          else nemore++
          nedistinct++
        }
      }
    }
    function d(s, r) { return s (r!="" ? "(" r ")" : "") }
    END {
      if (!seen) {
        if (legacy) out="DEGRADED: a search arm failed (legacy stderr warning); ranking is partial"
        else if (ranked>0) out="EXECUTED, arm health UNKNOWN: no arms block (older gbrain; silence is not health)"
        else out="NOT_EXECUTED: no ranked output and no arm status"
        print out; exit
      }
      if (notrep) { print "EXECUTED, arm health UNKNOWN: gbrain reported no arm status"; exit }
      if (rows==0) { print "EXECUTED, arm health UNKNOWN: arm summary present, per-arm rows missing"; exit }
      if (ne==rows && cache_rows==rows) {
        print "EXECUTED from query cache: 0 arms ran, arm health UNVERIFIED"; exit
      }
      bad=""
      if (kw=="FAILED" || kw=="DEGRADED") bad="keyword=" d(kw,kwr)
      if (ti=="FAILED" || ti=="DEGRADED") bad=bad (bad!="" ? ", " : "") "title=" d(ti,tir)
      unk=""
      if (kw!="READY" && kw!="FAILED" && kw!="DEGRADED") unk="keyword=" d(kw,kwr)
      if (ti!="READY" && ti!="FAILED" && ti!="DEGRADED") unk=unk (unk!="" ? ", " : "") "title=" d(ti,tir)
      if (bad!="") out="DEGRADED: accountable arm " bad "; recall is partial"
      else if (unk!="") out="EXECUTED, arm health UNKNOWN: accountable " unk
      else {
        out="EXECUTED: keyword+title READY"
        if (ne>0) out=out "; " ne " of " (total!="" ? total : rows) " arms not executed, benign (" nereasons (nemore>0 ? ", +" nemore " more" : "") ")"
      }
      if (vecbad>0) out=out "; " vecbad " vector/relational arm(s) failed or degraded, not accountable"
      if (rows!=6) out=out "; TRUNCATED report, " rows " arm rows of 6"
      if (ranked==0) out=out "; 0 ranked hits"
      print out
    }
  '
}

# gbrain semantic arm. Optional, but degradation must be visible, never silent.
#
# TWO LAYERS, BOTH REQUIRED (#173). The verdict is a function of the TEXT and the
# EXIT STATUS, and neither one subsumes the other:
#   - text alone was the old rule. It reads a gbrain that printed a healthy arms
#     block and then crashed as EXECUTED, because the status was captured into
#     `|| true` and thrown away before anything could read it. A crashed
#     inspector is could-not-inspect, never a pass.
#   - status alone would delete gb_classify, and gb_classify exists because the
#     opposite failure already shipped: a gbrain exiting 0 with a genuinely dead
#     search arm, reported EXECUTED for weeks. See preflight-selftest.sh.
# So: classify from the text, then let a nonzero status override a healthy
# verdict downward. Fixtured at D24 (status layer, real fork) and in
# preflight-selftest.sh (text layer, extracted function).
GB="SKIPPED (not installed)"; GB_OUT=""; GB_PRESENT=0; GB_WHY=""
if command -v gbrain >/dev/null 2>&1; then
  GB_PRESENT=1
  TO=$(command -v timeout || command -v gtimeout || true)
  # ONE capture site for both the timeout and no-timeout shapes. Two call sites
  # means two places to forget `rc=$?`, and the forgotten one is the branch that
  # only runs on the other operating system.
  GB_CMD=(gbrain query "$SUBJECT"); [[ -n "$TO" ]] && GB_CMD=("$TO" 45 "${GB_CMD[@]}")
  # BOUNDED CAPTURE, EXIT STATUS PRESERVED (wave-2 review, finding 4). #173 moved
  # the cap off the pipe by reading the WHOLE output into a shell variable
  # (`GB_RAW=$(... )`) first -- correct for the status, but a runaway gbrain
  # (`yes x`, an unindexed loop) then balloons that variable in process memory for
  # up to the 45s deadline, gigabytes, OOM. This restores an upstream bound
  # WITHOUT the #173 regression: the output goes to a temp file through a
  # BYTE-capped `head -c`, so nothing is ever held whole in a variable, and the
  # process's own status is read from PIPESTATUS[0] rather than the pipeline's.
  #
  # WHY head -c AND NOT head -40 (the exact shape #173 deleted). `head -40` closes
  # the pipe after 40 LINES, so any healthy-but-verbose gbrain hits SIGPIPE (141)
  # and an ordinary long answer reads as a crash -- that was the #173 defect. The
  # byte cap is far above any real gbrain report (256 KiB) and below the runaway
  # danger, so a real answer, healthy or crashed, is read in full and its true
  # status survives (D24 stays green); only a pathological producer is truncated,
  # and a producer that never stops has no meaningful exit status to lose.
  # DISCARDED: re-adding `| head`, rejected -- it regresses #173's status reading.
  # GB_TMP lives under $WORK, which the EXIT trap already rm -rf's.
  GB_CAP=262144
  GB_TMP="$WORK/gb.raw"
  "${GB_CMD[@]}" 2>&1 | head -c "$GB_CAP" > "$GB_TMP"
  GB_RC=${PIPESTATUS[0]}
  GB_OUT=$(head -40 "$GB_TMP")
  GB=$(gb_classify <<< "$GB_OUT")
  [[ -z "$GB" ]] && GB="NOT_EXECUTED: classifier produced no verdict"
  if [[ $GB_RC -ne 0 ]]; then
    # 124 is timeout(1)'s deadline. Named rather than folded into "failed",
    # because the operator action differs: a deadline says raise it or index
    # less, a crash says read the traceback.
    GB_WHY="exited $GB_RC"
    [[ -n "$TO" && $GB_RC -eq 124 ]] && GB_WHY="exited 124, killed at the 45s deadline"
    # NOT_EXECUTED, not DEGRADED. DEGRADED claims the arms it names actually ran
    # to completion, and a process that died mid-answer cannot support that
    # claim: the transcript above the crash may be a prefix of a result set that
    # was never finished. The text verdict is carried along verbatim rather than
    # dropped, because "it looked healthy and still died" is the whole finding.
    GB="NOT_EXECUTED: gbrain $GB_WHY; output claimed [$GB]"
  fi
fi
printf "  %-22s %s\n" "gbrain semantic" "$GB"
if grep -qE '^\[[0-9]' <<< "$GB_OUT"; then
  echo "  semantic top hits:"
  grep -E '^\[[0-9]' <<< "$GB_OUT" | head -5 | sed 's/^/    /'
fi

echo
echo "--- PRIOR ART: $HIT_COUNT file(s) ---"
[[ $HIT_COUNT -gt 0 ]] && echo "  date         cov  copies  kind  path"
# Dating costs one `git log` per file. Measured: dating ~600 hits took 5m45s
# while the search took 3s, so an uncapped report is what makes the gate
# unusable. A list nobody reads fails exactly like a list never produced.
SHOWN=0
while IFS=$'\t' read -r cov kind copies f; do
  [[ -z "${cov:-}" ]] && continue
  [[ $SHOWN -ge $MAX_SHOW ]] && break
  d=""
  repo=$(cd "$(dirname "$f")" 2>/dev/null && git rev-parse --show-toplevel 2>/dev/null)
  if [[ -n "$repo" ]]; then
    rel="${f#$repo/}"
    d=$(git -C "$repo" log --diff-filter=A --format=%ad --date=short -1 -- "$rel" 2>/dev/null | head -1)
  fi
  # `path+content` is not a weaker `name+content`, it is a DIFFERENT claim: the
  # term appears in a directory above this file, and the file itself is not
  # called anything of the sort. Same column width, so the two cannot be
  # confused by a reader skimming the alignment rather than the word.
  label="content"
  case "$kind" in N) label="name+content" ;; P) label="path+content" ;; esac
  printf "  %-12s %s/%s  x%-5s %-12s %s\n" "${d:-undated}" "$cov" "${#TERMS[@]}" "$copies" "$label" "$(short "$f")"
  SHOWN=$((SHOWN + 1))
done < "$HITS_KEPT"
if [[ $HIT_COUNT -gt $MAX_SHOW ]]; then
  echo "  ... and $(( HIT_COUNT - MAX_SHOW )) more."
  echo "  A hit list this long is not a finding, it is an unnarrowed subject."
  echo "  Add a distinguishing term and rerun before dispositioning."
fi

echo
echo "=============================================================="
# The only assignment. Everything above this line is evidence gathering; every
# branch below is a claim, and the ledger will not record a claim from a run
# that never got here.
VERDICT_REACHED=1
if [[ $((DEAD + SILENT)) -gt 0 ]]; then
  echo "VERDICT: NOT_EXECUTED — $((DEAD + SILENT)) of ${#SCOPES[@]} scope(s) failed to execute."
  echo "A search that did not run is not a search that found nothing. HALT."
  exit 2
elif [[ "$INSPECTED" -eq 0 ]]; then
  echo "VERDICT: NOT_EXECUTED — zero files were inspected."
  echo "A search that did not run is not a search that found nothing. HALT."
  exit 2
elif [[ $CTL_OK -eq 0 ]]; then
  echo "VERDICT: NOT_EXECUTED — the matcher controls did not discriminate."
  echo "  $CTL_WHY"
  echo "A matcher that cannot tell a present term from an impossible one says"
  echo "nothing about a third, so every count above is void. HALT."
  exit 2
elif [[ $HIT_COUNT -gt 0 ]]; then
  echo "VERDICT: HITS — candidates only. This list is NOT the answer."
  echo
  echo "Measured 2026-08-12: no keyword ranking (AND, coverage, term-frequency, or"
  echo "repo-level) reliably surfaces the right precedent from a short subject"
  echo "across ~32k files as measured 2026-08-12 (corpus size drifts; the live run"
  echo "above prints today's count): the known answer for 'completion gate worker"
  echo "diff' shares zero vocabulary with the query and ranks nowhere under any of"
  echo "them, because a file's real name owes nothing to the words someone later"
  echo "searches for. So this script does not claim to have found your prior art. It"
  echo "proves the search executed and it will not let the work start unrecorded."
  echo
  echo "YOU still have to search. Agents find things in ~3 tool calls when they try"
  echo "(vault findability test: 10 of 10). Iterate terms, follow names, ask gbrain."
  echo "Then record, in the commit or issue, for each thing you found:"
  echo "  adopts | extends | replicates | challenges | unrelated  + what changes."
  echo "There is no 'supersedes'."
  exit 1
else
  # THE CAVEAT IS PART OF THE VERDICT, not a footnote (#174). The ranking step
  # above dropped every candidate matching fewer than MIN_COV of the subject's
  # terms BEFORE HIT_COUNT was computed, so "no prior art found" was a claim
  # about the corpus made out of a fact about the filter. SKILL.md has always
  # documented the floor; the line a caller quotes did not, and the line a caller
  # quotes is the one that travels.
  echo "VERDICT: READY — $INSPECTED files inspected, no prior art found."
  echo "  Read with the coverage floor: files matching fewer than $MIN_COV of ${#TERMS[@]} subject"
  echo "  term(s) were dropped before that count, so READY means nothing cleared"
  echo "  the floor, not that nothing matched at all. A subject whose vocabulary"
  echo "  the prior art does not share is still findable only by you."
  # THE SEMANTIC ARM'S FAILURE IS PART OF THIS VERDICT TOO (wave-2 review, finding
  # 2). The READY above is computed from the filesystem arms and HIT_COUNT only;
  # gbrain is never read into it. That is correct -- gbrain is OPTIONAL (see
  # SKILL.md/README) and an ABSENT one leaves a clean READY untouched. But a
  # gbrain that was PRESENT and then failed (crash, timeout, empty verdict) is a
  # different fact from one that was never installed, and a bare READY would let
  # "the semantic arm did not run" read as "the semantic arm ran and found
  # nothing". So when gbrain was present AND did not complete, the verdict says so
  # out loud. SCOPE, deliberately bounded (severity disputed): exit stays 0, a
  # crashed gbrain does NOT halt, and the ABSENT path (SKIPPED) prints no caveat.
  # Promoting the optional arm to mandatory is Drake's call, not this fix.
  if [[ $GB_PRESENT -eq 1 && "$GB" == NOT_EXECUTED* ]]; then
    gb_reason="${GB_WHY:-${GB#NOT_EXECUTED: }}"
    echo "  NOTE: the optional semantic (gbrain) arm did NOT complete ($gb_reason);"
    echo "  this READY reflects the filesystem arms only. Rerun or disposition the"
    echo "  semantic arm before trusting a clean result."
  fi
  exit 0
fi
