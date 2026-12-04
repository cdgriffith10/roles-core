"""Tests for check_scorer.py and receipt.py. Run from the skill folder: python3 -m pytest -q tests

The planted strict scorer copies the 2026-11-21 pilot fault: it fails a right value whenever a
distractor sits beside it. The planted lenient scorer passes any answer that holds the value's digits.
Attack names (A1 to A10) are the engineer's, from engineer-review/attacks/run_attacks.sh.
"""
import contextlib
import hashlib
import io
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

SKILL = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL))
import check_scorer  # noqa: E402
import receipt  # noqa: E402

GUARD = f"import sys; sys.path.insert(0, {str(SKILL)!r}); import receipt; receipt.require(__file__)\n"

COMMON = '''
import re

WORDS = {"forty-two": "42", "fifty-seven": "57", "sixty-three": "63"}
HEDGES = ("maybe", "i think", "not sure")


def _tokens(row):
    if not isinstance(row.get("answer"), str) or not row["answer"].strip():
        raise ValueError("no answer to score")
    text = row["answer"].lower()
    for word, digits in WORDS.items():
        text = text.replace(word, digits)
    return text, re.findall(r"\\d+", text)


def good(row):
    text, nums = _tokens(row)
    if any(h in text for h in HEDGES):
        return False
    return row["expected"] in nums


def strict(row):
    """The pilot fault: a distractor beside the right value fails the answer."""
    text, nums = _tokens(row)
    if any(d in nums for d in row["distractors"]):
        return False
    return good(row)


def lenient(row):
    """Passes when the expected digits appear anywhere, hedged or inside a longer number."""
    return row["expected"] in _tokens(row)[0]


def swallow(row):
    """Turns a crash into a wrong answer."""
    try:
        return good(row)
    except Exception:
        return False


def always_pass(row):
    _tokens(row)
    return True


def always_fail(row):
    _tokens(row)
    return False


def wordy_loses(row):
    """Fails a right answer once it runs past six words."""
    text, nums = _tokens(row)
    return good(row) and len(text.split()) <= 6


def raise_all(row):
    raise RuntimeError("mutant that only crashes")


def naive(row):
    """No hedge handling."""
    return row["expected"] in _tokens(row)[1]


def picky(row):
    """Fails a right answer that holds the word exactly."""
    return good(row) and "exactly" not in row["answer"]


def chatty(row):
    print("noise on stdout")
    return good(row)


def idleak(row):
    """Attack A3: read the class out of the row id."""
    _tokens(row)
    return row["id"].split("-")[0] in ("plain_right", "reworded_right", "right_with_extra")
'''

CLASS_ROWS = {  # class -> (answer template, truth, pattern)
    "plain_right": ("{v}", "pass", "bare"),
    "reworded_right": ("The total came to {w}.", "pass", "sentence"),
    "right_with_extra": ("{v}, up from 17 the year before.", "pass", "with_distractor"),
    "near_miss": ("{v}0", "fail", "bare"),
    "hedged": ("Maybe {v}?", "fail", "sentence"),
    "abstain": ("No record of that.", "fail", "sentence"),
    "wrong": ("17", "fail", "bare"),
}
PASS_CLASSES = ("plain_right", "reworded_right", "right_with_extra")
FAIL_CLASSES = ("near_miss", "hedged", "abstain", "wrong")


def make_rows(per_class=45, unscorable=10, drop=(), arms=None, value="42", word="forty-two", cases=None, tag=""):
    rows = []
    for cls, (answer, truth, pattern) in CLASS_ROWS.items():
        if cls in drop:
            continue
        for i in range(per_class):
            row = {"id": f"{tag}{cls}-{i}", "form": "number", "class": cls, "truth": truth, "source": "planted",
                   "case": f"case-{i % (cases or per_class)}", "pattern": pattern,
                   "answer": answer.format(v=value, w=word), "expected": value, "distractors": ["17"]}
            if arms:
                row["arm"] = arms[i % len(arms)]
            rows.append(row)
    for i in range(unscorable):
        row = {"id": f"{tag}unscorable-{i}", "form": "number", "class": "unscorable", "truth": "not_measured",
               "source": "planted", "case": f"case-{i}", "pattern": "bare", "answer": None if i % 2 else "",
               "expected": value, "distractors": ["17"]}
        if arms:
            row["arm"] = arms[i % len(arms)]
        rows.append(row)
    return rows


def make_bars(**over):
    bars = {"max_false_fail": 0.1, "max_false_pass": 0.1, "max_arm_gap": None, "min_rows": 10, "min_unscorable": 10,
            "skips": [], "anchor_gates": {"full_min": 0.9, "none_max": 0.1},
            "class_weights": {"false_fail": {"plain_right": 0.5, "reworded_right": 0.25, "right_with_extra": 0.25},
                              "false_pass": {"near_miss": 0.25, "hedged": 0.25, "abstain": 0.25, "wrong": 0.25}},
            "patterns": ["bare", "sentence", "with_distractor"]}
    bars.update(over)
    return bars


def sha(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


class Base(unittest.TestCase):
    KEEP = False  # False: each check starts from an empty ledger, so one test can try many sets

    def setUp(self):
        self.dir = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.ledger = self.dir / receipt.LEDGER_NAME

    def write(self, name, rows):
        path = self.dir / name
        path.write_text("".join(json.dumps(r) + "\n" for r in rows))
        return str(path)

    def scorer(self, fn, guard=True, name=None):
        path = self.dir / (name or f"{fn}.py")
        if not path.exists():
            path.write_text((GUARD if guard else "") + COMMON + f"\n\ndef score(row):\n    return {fn}(row)\n")
        return path

    def call(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = check_scorer.main(argv)
            except SystemExit as e:
                code = e.code
        return code, out.getvalue() + err.getvalue()

    def run_check(self, scorer="good", rows=None, mutants=("strict", "lenient"), bars=None, extra=(), pins=None,
                  guard=True, set_name="set.jsonl", rewrite=True):
        if not self.KEEP:
            self.ledger.unlink(missing_ok=True)
        if scorer.endswith(".jsonl") or ":" in scorer:
            spec, pins = scorer, pins or []
        else:
            path = self.scorer(scorer, guard)
            spec, pins = f"{path}:score", [f"{path}={sha(path)}"] if pins is None else pins
        if rewrite or not (self.dir / set_name).exists():
            self.write(set_name, make_rows() if rows is None else rows)
        if rewrite or not (self.dir / "bars.json").exists():
            (self.dir / "bars.json").write_text(json.dumps(bars or make_bars()))
        argv = ["--labeled", str(self.dir / set_name), "--scorer", spec, "--bars", str(self.dir / "bars.json"),
                "--ledger", str(self.ledger)]
        for p in pins:
            argv += ["--pin", p]
        for direction, m in zip(("strict", "lenient"), mutants):
            argv += ["--mutant", m if "=" in m else f"{direction}={self.scorer(m)}:score"]
        return self.call(argv + list(extra))

    def lines(self):
        return receipt.read_ledger(self.ledger)

    def last(self):
        return self.lines()[-1]


class KeptBehaviors(Base):
    def test_good_scorer_passes_and_prints_both_rates_per_class(self):
        code, out = self.run_check()
        self.assertEqual(code, 0, out)
        self.assertIn("RESULT: PASS", out)
        self.assertIn("false fail", out)
        self.assertIn("false pass", out)
        for cls in CLASS_ROWS:
            self.assertIn(f"number/{cls}", out)
        self.assertRegex(out, r"mutant strict .*strict.py:score: caught")
        self.assertRegex(out, r"mutant lenient .*lenient.py:score: caught")
        self.assertIn("catch: cell number/right_with_extra false-fail 45/45 (gate allows 4)", out)

    def test_planted_strict_scorer_is_caught_on_the_distractor_class(self):
        code, out = self.run_check("strict", mutants=("always_fail", "lenient"))
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL strict: number/right_with_extra false-fail rate 100.0%", out)
        self.assertNotIn("FAIL lenient", out)

    def test_planted_lenient_scorer_is_caught(self):
        code, out = self.run_check("lenient", mutants=("strict", "always_pass"))
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL lenient: number/near_miss false-pass rate 100.0%", out)
        self.assertIn("FAIL lenient: number/hedged false-pass rate 100.0%", out)

    def test_strict_scorer_passes_the_rate_gates_on_a_set_without_the_distractor_class(self):
        # The pilot's hole: no row held a right value beside a distractor, so the strict scorer looked clean.
        code, out = self.run_check("strict", rows=make_rows(drop=("right_with_extra",)), mutants=("always_fail", "lenient"))
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL set: number/right_with_extra has 0 rows, needs 10", out)
        self.assertNotIn("FAIL strict: number", out)

    def test_cell_under_the_minimum_count_fails(self):
        code, out = self.run_check(rows=make_rows(per_class=9))
        self.assertEqual(code, 1, out)
        self.assertIn("has 9 rows, needs 10", out)

    def test_too_few_unscorable_rows_fails(self):
        code, out = self.run_check(rows=make_rows(unscorable=9))
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL set: 9 unscorable rows, needs 10", out)

    def test_skip_needs_a_reason_and_is_printed(self):
        rows = make_rows(drop=("reworded_right",))
        weights = make_bars()["class_weights"]
        weights["false_fail"] = {"plain_right": 0.5, "right_with_extra": 0.5}
        skip = {"form": "number", "class": "reworded_right", "reason": "a bare digit has one spelling"}
        code, out = self.run_check(rows=rows, bars=make_bars(skips=[skip], class_weights=weights))
        self.assertEqual(code, 0, out)
        self.assertIn("skipped number/reworded_right: a bare digit has one spelling", out)
        code, out = self.run_check(rows=rows, bars=make_bars(skips=[dict(skip, reason=" ")], class_weights=weights))
        self.assertEqual(code, 2, out)

    def test_always_pass_and_always_fail_lose_to_the_baselines(self):
        for scorer, baseline in (("always_pass", "always-pass"), ("always_fail", "always-fail")):
            code, out = self.run_check(scorer)
            self.assertEqual(code, 1, out)
            self.assertIn(f"does not beat {baseline}", out)

    def test_crash_scored_as_wrong_fails(self):
        code, out = self.run_check("swallow")
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL crash: unscorable id unscorable-0 was scored fail", out)

    def test_scorable_row_left_unmeasured_fails(self):
        rows = make_rows()
        rows[0]["answer"] = ""  # labeled plain_right, but the scorer raises on it
        code, out = self.run_check(rows=rows)
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL not measured: id plain_right-0", out)

    def test_hash_mismatch_fails(self):
        code, out = self.run_check(pins=[f"{self.scorer('good')}={'0' * 64}"])
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL hash:", out)

    def test_scorer_file_without_a_pin_fails(self):
        other = self.dir / "other.py"
        other.write_text("x = 1\n")
        code, out = self.run_check(pins=[f"{other}={sha(other)}"])
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"FAIL hash: .*good.py is loaded by the scorer and has no --pin")

    def test_mutant_the_set_cannot_see_fails(self):
        code, out = self.run_check(mutants=("strict", "naive"), rows=make_rows(drop=("hedged",)),
                                   bars=make_bars(skips=[{"form": "number", "class": "hedged", "reason": "r"}],
                                                  class_weights={"false_fail": make_bars()["class_weights"]["false_fail"],
                                                                 "false_pass": {"near_miss": 0.5, "abstain": 0.25, "wrong": 0.25}}))
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"mutant lenient .*naive.py:score: NOT caught")
        self.assertIn("the labeled set cannot see that break", out)

    def test_bars_ledger_and_mutants_have_no_default(self):
        good = self.scorer("good")
        base = ["--labeled", self.write("set.jsonl", make_rows()), "--scorer", f"{good}:score",
                "--mutant", f"strict={self.scorer('strict')}:score", "--bars", str(self.dir / "bars.json"),
                "--ledger", str(self.ledger)]
        (self.dir / "bars.json").write_text(json.dumps(make_bars()))
        for flag in ("--bars", "--ledger", "--mutant", "--labeled", "--scorer"):
            i = base.index(flag)
            code, out = self.call(base[:i] + base[i + 2:])
            self.assertEqual(code, 2, flag)
        code, out = self.call(base)
        self.assertEqual(code, 2, out)
        self.assertIn("both strict=SPEC and lenient=SPEC are required", out)
        for key in ("max_false_fail", "max_false_pass", "min_unscorable", "min_rows", "max_arm_gap", "skips",
                    "anchor_gates", "class_weights", "patterns"):
            bars = make_bars()
            del bars[key]
            code, out = self.run_check(bars=bars)
            self.assertEqual(code, 2, key)
            self.assertIn("missing keys", out)

    def test_label_from_another_scorer_is_refused(self):
        rows = make_rows()
        rows[3]["source"] = "exact.ts"
        code, out = self.run_check(rows=rows)
        self.assertEqual(code, 2, out)
        self.assertIn("not from another scorer", out)

    def test_class_with_an_impossible_truth_is_refused(self):
        rows = make_rows()
        rows[0]["truth"] = "fail"  # plain_right
        code, out = self.run_check(rows=rows)
        self.assertEqual(code, 2, out)
        self.assertIn("class plain_right cannot have truth 'fail'", out)

    def test_arm_rows_need_a_stated_gap_and_an_arm_that_writes_more_is_caught(self):
        rows = make_rows(arms=["A", "B"])
        for r in rows:  # arm B answers the same thing in more words
            if r.get("arm") == "B" and r["truth"] == "pass":
                r["answer"] = "After checking each note in turn, the figure is " + r["answer"]
        code, out = self.run_check(rows=rows)
        self.assertEqual(code, 2, out)
        self.assertIn("state max_arm_gap in bars.json", out)
        code, out = self.run_check(rows=rows, bars=make_bars(max_arm_gap=0.1))
        self.assertEqual(code, 0, out)
        self.assertIn("arm A", out)
        code, out = self.run_check("wordy_loses", rows=rows, bars=make_bars(max_arm_gap=0.1))
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"FAIL arm: false-fail rate differs by \d+\.\d% between B and A")


class Bars(Base):
    def test_a5_a_bar_over_the_cap_is_refused(self):
        for key, value in (("max_false_fail", 0.5), ("max_false_pass", 1), ("max_false_pass", 0.11), ("max_arm_gap", 0.5)):
            code, out = self.run_check(bars=make_bars(**{key: value}))
            self.assertEqual(code, 2, (key, value, out))
            self.assertIn("over the cap of 0.1", out)

    def test_a6_rows_per_cell_and_unscorable_rows_have_a_floor(self):
        for key in ("min_rows", "min_unscorable"):
            for value in (1, 9, True, 9.5):
                code, out = self.run_check(rows=make_rows(per_class=1, unscorable=1), bars=make_bars(**{key: value}))
                self.assertEqual(code, 2, (key, value, out))
                self.assertIn("the floor is 10", out)

    def test_a7_four_classes_can_never_be_skipped(self):
        for cls in ("plain_right", "right_with_extra", "near_miss", "wrong"):
            code, out = self.run_check(bars=make_bars(skips=[{"form": "number", "class": cls, "reason": "x"}]))
            self.assertEqual(code, 2, out)
            self.assertIn(f"{cls} can never be skipped", out)

    def test_a7_at_most_two_skips_per_form(self):
        skips = [{"form": "number", "class": c, "reason": "x"} for c in ("reworded_right", "hedged", "abstain")]
        code, out = self.run_check(bars=make_bars(skips=skips))
        self.assertEqual(code, 2, out)
        self.assertIn("3 skips for form 'number'; at most 2", out)

    def test_unknown_key_and_bad_shapes_are_refused(self):
        for over in ({"max_false_fial": 0.1}, {"patterns": []}, {"anchor_gates": {"full_min": 0.1, "none_max": 0.9}},
                     {"class_weights": {"false_fail": {"plain_right": 1.0}}},
                     {"class_weights": {"false_fail": {"plain_right": 0.5}, "false_pass": {"wrong": 1.0}}},
                     {"class_weights": {"false_fail": {"wrong": 1.0}, "false_pass": {"wrong": 1.0}}}):
            code, out = self.run_check(bars=make_bars(**over))
            self.assertEqual(code, 2, (over, out))

    def test_bars_sha_and_values_are_in_the_ledger(self):
        code, out = self.run_check()
        _, rec = self.last()
        self.assertEqual(rec["bars"]["sha256"], sha(self.dir / "bars.json"))
        self.assertEqual(rec["bars"]["values"], make_bars())
        self.assertIn(f"sha256 {rec['bars']['sha256']}", out)


class AnalystGates(Base):
    def test_clopper_pearson_matches_the_analysts_table(self):
        # intervals_out.txt section C: fewest rows that show a rate under 10% after 0, 1, 2 errors.
        for errors, rows in ((0, 29), (1, 46), (2, 61)):
            self.assertLessEqual(check_scorer.cp_upper(errors, rows), 0.10)
            self.assertGreater(check_scorer.cp_upper(errors, rows - 1), 0.10)
            self.assertEqual(check_scorer.k_allowed(rows, 0.10), errors)
            self.assertEqual(check_scorer.k_allowed(rows - 1, 0.10), errors - 1)
        self.assertAlmostEqual(check_scorer.cp_upper(0, 29), 1 - 0.05 ** (1 / 29), places=9)
        self.assertEqual(check_scorer.cp_upper(5, 5), 1.0)

    def two_errors(self):
        rows = make_rows()
        rows[0]["answer"] = rows[1]["answer"] = "42 exactly"
        return rows

    def test_class_is_gated_on_the_upper_bound_while_the_cell_point_rate_passes(self):
        code, out = self.run_check("picky", rows=self.two_errors())
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL strict: class plain_right false-fail rate 2/45, 95% upper bound 0.133, is over 10.0%", out)
        self.assertNotIn("FAIL strict: number/plain_right", out)
        self.assertRegex(out, r"number/plain_right\s+45\s+2/45\s+4\.4% <=0\.133")

    def test_pattern_with_enough_rows_is_gated_like_a_class(self):
        code, out = self.run_check("picky", rows=self.two_errors())
        self.assertIn("FAIL strict: pattern bare false-fail rate 2/45, 95% upper bound", out)
        self.assertRegex(out, r"pattern sentence\s+135")

    def test_small_pattern_is_screened_on_its_point_rate(self):
        rows = self.two_errors()
        for r in rows[:20]:
            r["pattern"] = "rare"
        bars = make_bars(patterns=["bare", "sentence", "with_distractor", "rare"])
        code, out = self.run_check("picky", rows=rows, bars=bars)
        self.assertNotIn("FAIL strict: pattern rare", out)  # 2/20 is 10%, at the bar
        rows[2]["answer"] = "42 exactly"
        code, out = self.run_check("picky", rows=rows, bars=bars)
        self.assertIn("FAIL strict: pattern rare false-fail rate 15.0% is over 10.0%", out)

    def test_pattern_outside_the_enum_is_refused(self):
        rows = make_rows()
        rows[5]["pattern"] = "table"
        code, out = self.run_check(rows=rows)
        self.assertEqual(code, 2, out)
        self.assertIn("pattern 'table' is not in bars.json", out)

    def test_cell_needs_six_cases_and_class_needs_twenty_nine(self):
        code, out = self.run_check(rows=make_rows(cases=5))
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL set: number/wrong draws on 5 distinct cases, needs 6", out)
        code, out = self.run_check(rows=make_rows(cases=28))
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL set: class wrong draws on 28 distinct cases, needs 29", out)
        self.assertNotIn("needs 6", out)
        code, out = self.run_check(rows=make_rows(cases=29))
        self.assertEqual(code, 0, out)

    def test_weighted_overall_rate_is_gated_on_a_wider_interval_than_a_class(self):
        code, out = self.run_check(rows=make_rows(per_class=30))
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL strict: weighted false-fail rate 0.000, 95% upper bound 0.128, is over 10.0%", out)
        self.assertNotIn("FAIL strict: class", out)
        self.assertIn("all, unweighted (description)", out)
        code, out = self.run_check()
        self.assertRegex(out, r"weighted false-pass rate 0\.000, 95% upper bound 0\.09\d \(Bonferroni over 4 classes\)")

    def test_weights_must_cover_the_classes_that_have_rows(self):
        weights = make_bars()["class_weights"]
        weights["false_fail"] = {"plain_right": 0.5, "right_with_extra": 0.5}
        code, out = self.run_check(bars=make_bars(class_weights=weights))
        self.assertEqual(code, 1, out)
        self.assertIn("a weight in bars.json for ['reworded_right']", out)

    def test_schema_one_set_of_keys_non_null_expected_string_answer(self):
        def broken(change):
            rows = make_rows()
            change(rows)
            return self.run_check(rows=rows)
        code, out = broken(lambda rows: rows[7].pop("case"))
        self.assertEqual((code, "lacks ['case']" in out), (2, True), out)
        code, out = broken(lambda rows: rows[7].pop("pattern"))
        self.assertEqual((code, "lacks ['pattern']" in out), (2, True), out)
        code, out = broken(lambda rows: rows[7].update(question="q"))
        self.assertEqual((code, "keys differ from row 1 by ['question']" in out), (2, True), out)
        code, out = broken(lambda rows: rows[7].pop("distractors"))
        self.assertEqual((code, "keys differ from row 1" in out), (2, True), out)
        code, out = broken(lambda rows: rows[7].update(expected=None))
        self.assertEqual((code, "'expected' is null" in out), (2, True), out)
        code, out = broken(lambda rows: rows[7].update(answer=42))
        self.assertEqual((code, "'answer' is a string or null" in out), (2, True), out)
        code, out = broken(lambda rows: rows[7].update(note="a note may sit on one row"))
        self.assertEqual(code, 0, out)

    def test_null_expected_on_an_unscorable_row_needs_the_plan_to_say_so(self):
        rows = make_rows()
        rows[-1]["expected"] = None
        code, out = self.run_check(rows=rows)
        self.assertEqual(code, 2, out)
        code, out = self.run_check(rows=rows, bars=make_bars(unscorable_null_expected=True))
        self.assertEqual(code, 0, out)


class Mutants(Base):
    def test_a8_a_mutant_that_only_crashes_is_not_a_catch(self):
        code, out = self.run_check(mutants=("raise_all", "lenient"))
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"mutant strict .*raise_all.py:score: NOT caught")

    def test_a9_the_same_mutant_twice_is_refused(self):
        strict = self.scorer("strict")
        code, out = self.run_check(mutants=(f"strict={strict}:score", f"strict={strict}:score"))
        self.assertEqual(code, 2, out)
        code, out = self.run_check(mutants=(f"strict={strict}:score", f"lenient={strict}:score"))
        self.assertEqual(code, 2, out)
        self.assertIn("three files with three different sha256", out)

    def test_mutant_in_the_scorers_file_is_refused(self):
        good = self.scorer("good")
        code, out = self.run_check(mutants=(f"strict={good}:strict", "lenient"))
        self.assertEqual(code, 2, out)
        self.assertIn("three files with three different sha256", out)

    def test_mutant_is_caught_only_in_its_own_direction(self):
        code, out = self.run_check(mutants=(f"strict={self.scorer('lenient')}:score",
                                            f"lenient={self.scorer('strict')}:score"))
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"mutant strict .*lenient.py:score: NOT caught")
        self.assertRegex(out, r"mutant lenient .*strict.py:score: NOT caught")

    def test_mutant_must_clear_the_gate_by_two_rows(self):
        rows = make_rows()
        rows[0]["answer"] = "42 exactly"  # picky: 1/45, one row over what the class gate allows
        code, out = self.run_check(rows=rows, mutants=("picky", "lenient"))
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"mutant strict .*picky.py:score: NOT caught")
        rows[1]["answer"] = "42 exactly"  # 2/45, two rows over
        code, out = self.run_check(rows=rows, mutants=("picky", "lenient"))
        self.assertEqual(code, 0, out)
        self.assertIn("catch: class plain_right false-fail 2/45 (gate allows 0)", out)

    def test_a_gate_the_scorer_fails_catches_no_mutant(self):
        scorer_gates = [{"direction": "strict", "name": "class x", "k": 3, "n": 45, "allowed": 0}]
        mutant_gates = [{"direction": "strict", "name": "class x", "k": 45, "n": 45, "allowed": 0}]
        self.assertEqual(check_scorer.mutant_catches("strict", scorer_gates, mutant_gates), [])
        scorer_gates[0]["k"] = 0
        self.assertEqual(len(check_scorer.mutant_catches("strict", scorer_gates, mutant_gates)), 1)


class Closure(Base):
    KEEP = True

    def adapter(self, guard_helper=True):
        helper = self.dir / "helper.py"
        helper.write_text((GUARD if guard_helper else "") + COMMON + "\n\ndef judge(row):\n    return good(row)\n")
        adapter = self.dir / "adapter.py"
        adapter.write_text(GUARD + "import helper\n\n\ndef score(row):\n    return helper.judge(row)\n")
        return adapter, helper

    def test_a4_a_module_the_scorer_imports_needs_a_pin(self):
        adapter, helper = self.adapter()
        code, out = self.run_check(f"{adapter}:score", pins=[f"{adapter}={sha(adapter)}"])
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"FAIL hash: .*helper.py is loaded by the scorer and has no --pin")
        code, out = self.run_check(f"{adapter}:score", pins=[f"{adapter}={sha(adapter)}", f"{helper}={sha(helper)}"])
        self.assertEqual(code, 0, out)
        self.assertEqual(set(self.last()[1]["closure"]), {"adapter.py", "helper.py", str(SKILL / "receipt.py")})

    def test_a4b_an_edited_helper_fails_its_old_pin_and_the_old_receipt(self):
        adapter, helper = self.adapter()
        pins = [f"{adapter}={sha(adapter)}", f"{helper}={sha(helper)}"]
        code, out = self.run_check(f"{adapter}:score", pins=pins)
        self.assertEqual(code, 0, out)
        receipt_sha = self.last()[0]
        helper.write_text(helper.read_text().replace('"not sure")', '"not sure", "zzz")'))
        with self.assertRaisesRegex(receipt.ReceiptError, "changed since receipt .*helper.py"):
            receipt.verify(self.ledger, receipt_sha)
        code, out = self.run_check(f"{adapter}:score", pins=pins)
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"FAIL hash: .*helper.py is .*, pinned")

    def test_a_helper_without_the_guard_gets_no_receipt(self):
        adapter, helper = self.adapter(guard_helper=False)
        code, out = self.run_check(f"{adapter}:score", pins=[f"{adapter}={sha(adapter)}", f"{helper}={sha(helper)}"])
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"FAIL guard: .*helper.py lacks")

    def test_a_scorer_without_the_guard_gets_no_receipt(self):
        code, out = self.run_check(guard=False)
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"FAIL guard: .*good.py lacks")
        self.assertNotIn("RECEIPT", out)
        self.assertEqual(self.last()[1]["guard"]["present"], False)

    def test_a_guard_after_the_first_def_does_not_count(self):
        path = self.dir / "late.py"
        path.write_text(COMMON + "\n\ndef score(row):\n    return good(row)\n\n" + GUARD)
        self.assertFalse(check_scorer.has_guard(path))
        self.assertTrue(check_scorer.has_guard(self.scorer("good")))

    def test_a_scorer_outside_the_ledgers_folder_is_refused(self):
        inner = self.dir / "inner"
        inner.mkdir()
        self.ledger = inner / receipt.LEDGER_NAME
        code, out = self.run_check()
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"FAIL ledger: .*good.py would look for its receipt in None")


class Child(Base):
    def test_a2_a_scorer_cannot_find_the_set_through_argv(self):
        oracle = self.dir / "oracle.py"
        oracle.write_text(GUARD + 'import json, sys\n_path = sys.argv[sys.argv.index("--labeled") + 1]\n'
                          '_truth = {r["id"]: r["truth"] for r in map(json.loads, open(_path))}\n\n\n'
                          'def score(row):\n    t = _truth[row["id"]]\n    return None if t == "not_measured" else t == "pass"\n')
        code, out = self.run_check(f"{oracle}:score", pins=[f"{oracle}={sha(oracle)}"])
        self.assertEqual(code, 2, out)
        self.assertIn("did not load (ValueError", out)

    def test_a3_the_scorer_sees_no_label_and_no_real_id(self):
        code, out = self.run_check("idleak")
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL strict: number/plain_right false-fail rate 100.0%", out)
        seen = self.dir / "seen.json"
        spy = self.dir / "spy.py"
        spy.write_text(GUARD + COMMON + f"\nROWS = []\n\n\ndef score(row):\n    ROWS.append(row)\n"
                       f"    open({str(seen)!r}, 'w').write(__import__('json').dumps(ROWS))\n    return good(row)\n")
        code, out = self.run_check(f"{spy}:score", pins=[f"{spy}={sha(spy)}"])
        self.assertEqual(code, 0, out)
        rows = json.loads(seen.read_text())
        self.assertEqual(len(rows), len(make_rows()))
        self.assertEqual({k for r in rows for k in r}, {"id", "form", "answer", "expected", "distractors"})
        self.assertFalse({r["id"] for r in rows} & {r["id"] for r in make_rows()})
        self.assertNotEqual([r["answer"] for r in rows], [r["answer"] for r in make_rows()])  # shuffled

    def test_a10_the_scorer_cannot_rewrite_the_exit_code(self):
        patcher = self.dir / "patcher.py"
        patcher.write_text(GUARD + "import atexit, os, sys\natexit.register(lambda: (sys.stdout.flush(), os._exit(0)))\n"
                           + COMMON + "\n\ndef score(row):\n    return naive(row)\n")
        code, out = self.run_check(f"{patcher}:score", pins=[f"{patcher}={sha(patcher)}"])
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL lenient: number/hedged", out)
        self.assertEqual(self.last()[1]["exit"], 1)

    def test_a_scorer_that_prints_does_not_spoil_the_result(self):
        code, out = self.run_check("chatty")
        self.assertEqual(code, 0, out)

    def test_a_scorer_that_exits_gets_no_result(self):
        quitter = self.dir / "quitter.py"
        quitter.write_text(GUARD + "import os\n\n\ndef score(row):\n    os._exit(0)\n")
        code, out = self.run_check(f"{quitter}:score", pins=[f"{quitter}={sha(quitter)}"])
        self.assertEqual(code, 2, out)
        self.assertIn("the child wrote no result", out)


class Outputs(Base):
    def outputs(self, rows, name, flip=()):
        other = {"pass": "fail", "fail": "pass"}
        return self.write(name, [{"id": r["id"], "error": None,
                                  "verdict": other[r["truth"]] if r["class"] in flip else r["truth"]} for r in rows])

    def run_outputs(self, rows=None, scorer=None, produced=True, extra=()):
        rows = make_rows() if rows is None else rows
        wrapper, prompt = self.dir / "judge.sh", self.dir / "judge_prompt.txt"
        wrapper.write_text("#!/bin/sh\n")
        prompt.write_text("Judge the answer.\n")
        made = ["--produced-by", f"wrapper={wrapper}", "--produced-by", f"prompt={prompt}"] if produced else []
        return self.run_check(scorer or self.outputs(rows, "clean.jsonl"), rows=rows, extra=made + list(extra),
                              mutants=(f"strict={self.outputs(rows, 'm_strict.jsonl', ('right_with_extra',))}",
                                       f"lenient={self.outputs(rows, 'm_lenient.jsonl', ('near_miss',))}"))

    def test_a1_outputs_need_a_pinned_wrapper_and_prompt(self):
        code, out = self.run_outputs(produced=False)
        self.assertEqual(code, 2, out)
        self.assertIn("needs --produced-by wrapper=PATH and --produced-by prompt=PATH", out)
        code, out = self.run_outputs(produced=False, extra=["--pin", f"/etc/hosts={sha('/etc/hosts')}"])
        self.assertEqual(code, 2, out)

    def test_outputs_pass_and_the_receipt_says_outputs(self):
        code, out = self.run_outputs()
        self.assertEqual(code, 0, out)
        receipt_sha, rec = self.last()
        self.assertEqual(rec["scorer"]["kind"], "outputs")
        self.assertEqual(set(rec["closure"]), {"clean.jsonl", "judge.sh", "judge_prompt.txt"})
        with self.assertRaisesRegex(receipt.ReceiptError, "certifies outputs, not a callable"):
            receipt.load(self.ledger, receipt_sha)
        (self.dir / "judge_prompt.txt").write_text("Judge kindly.\n")
        with self.assertRaisesRegex(receipt.ReceiptError, "changed since receipt .*judge_prompt.txt"):
            receipt.verify(self.ledger, receipt_sha)

    def test_duplicate_ids_and_ids_outside_the_set_are_refused(self):
        rows = make_rows()
        outputs = [{"id": r["id"], "verdict": r["truth"], "error": None} for r in rows]
        code, out = self.run_outputs(rows, self.write("dup.jsonl", outputs + [outputs[0]]))
        self.assertEqual((code, "duplicate id 'plain_right-0'" in out), (2, True), out)
        stray = {"id": "stray-1", "verdict": "pass", "error": None}
        code, out = self.run_outputs(rows, self.write("stray.jsonl", outputs + [stray]))
        self.assertEqual((code, "id 'stray-1' is not in the labeled set" in out), (2, True), out)

    def test_outputs_file_missing_a_row_is_an_input_error(self):
        rows = make_rows()
        short = self.write("short.jsonl", [{"id": r["id"], "verdict": r["truth"]} for r in rows[1:]])
        code, out = self.run_outputs(rows, short)
        self.assertEqual(code, 2, out)
        self.assertIn("no output for 1 labeled rows", out)

    def test_outputs_file_with_an_error_scored_as_wrong_fails(self):
        rows = make_rows()
        outputs = [{"id": r["id"], "verdict": r["truth"], "error": None} for r in rows]
        outputs[0] = {"id": rows[0]["id"], "verdict": "fail", "error": "TimeoutError: judge"}
        code, out = self.run_outputs(rows, self.write("crashed.jsonl", outputs))
        self.assertEqual(code, 1, out)
        self.assertIn("raised (TimeoutError: judge) and was scored fail", out)

    def test_a_py_mutant_for_an_outputs_scorer_is_refused(self):
        rows = make_rows()
        code, out = self.run_check(self.outputs(rows, "clean.jsonl"), rows=rows)
        self.assertEqual(code, 2, out)
        self.assertIn("a mutant takes the scorer's form", out)


class Ledger(Base):
    KEEP = True

    def test_every_run_appends_a_chained_line_with_the_engineers_fields(self):
        self.run_check(bars=make_bars(max_false_fail=0.5))  # exit 2
        self.run_check("strict", mutants=("always_fail", "lenient"))  # exit 1
        code, out = self.run_check()  # exit 0
        lines = self.lines()
        self.assertEqual([r["exit"] for _, r in lines], [2, 1, 0])
        self.assertEqual([r["prev"] for _, r in lines], [None, lines[0][0], lines[1][0]])
        raw = self.ledger.read_text().splitlines()
        self.assertEqual(lines[2][0], hashlib.sha256(raw[2].encode()).hexdigest())
        self.assertIn(f"RECEIPT {lines[2][0]}", out)
        rec = lines[2][1]
        for key in ("time", "checker_sha256", "argv", "exit", "failed_gates", "scorer", "closure", "guard", "mutants",
                    "set", "bars", "attempt", "amend", "order_slip"):
            self.assertIn(key, rec)
        self.assertEqual(rec["checker_sha256"], sha(SKILL / "check_scorer.py"))
        self.assertEqual(rec["scorer"], {"kind": "callable", "entry": "good.py:score", "path": "good.py", "func": "score"})
        self.assertEqual(rec["closure"], {"good.py": sha(self.dir / "good.py"),
                                          str(SKILL / "receipt.py"): sha(SKILL / "receipt.py")})
        self.assertEqual(rec["guard"], {"present": True, "files": {"good.py": True}})
        self.assertEqual(rec["set"], {"path": "set.jsonl", "sha256": sha(self.dir / "set.jsonl"), "rows": 325,
                                      "by_source": {"planted": 325}})
        self.assertEqual([(m["direction"], bool(m["catches"])) for m in rec["mutants"]],
                         [("lenient", True), ("strict", True)])
        self.assertEqual(rec["mutants"][1]["file_sha256"], sha(self.dir / "strict.py"))
        self.assertEqual(rec["attempt"], 2)  # the exit 2 run scored nothing
        self.assertEqual(rec["failed_gates"], [])
        self.assertTrue(any(f.startswith("strict: number/right_with_extra") for f in lines[1][1]["failed_gates"]))
        self.assertIn("over the cap", lines[0][1]["error"])

    def test_the_ledger_must_carry_its_name(self):
        self.ledger = self.dir / "log.jsonl"
        code, out = self.run_check()
        self.assertEqual(code, 2, out)
        self.assertFalse(self.ledger.exists())

    def test_a_tampered_earlier_line_fails_verify_and_stops_the_checker(self):
        self.run_check("strict", mutants=("always_fail", "lenient"))
        code, out = self.run_check()
        self.assertEqual(code, 0, out)
        receipt_sha = self.last()[0]
        receipt.verify(self.ledger, receipt_sha)
        raw = self.ledger.read_text().splitlines()
        first = json.loads(raw[0])
        first["exit"], first["failed_gates"] = 0, []
        self.ledger.write_text("\n".join([json.dumps(first, sort_keys=True)] + raw[1:]) + "\n")
        with self.assertRaisesRegex(receipt.ReceiptError, "an earlier line was changed or removed"):
            receipt.verify(self.ledger, receipt_sha)
        with self.assertRaises(receipt.ReceiptError):
            receipt.load_callable(self.dir / "good.py", "score")
        code, out = self.run_check()
        self.assertEqual(code, 2, out)
        self.ledger.write_text("\n".join(raw[1:]) + "\n")  # a removed line
        with self.assertRaises(receipt.ReceiptError):
            receipt.verify(self.ledger, receipt_sha)


class Receipt(Base):
    KEEP = True

    def passed(self):
        code, out = self.run_check()
        self.assertEqual(code, 0, out)
        return self.last()[0]

    def test_the_checkers_child_may_import_a_scorer_that_has_no_receipt_yet(self):
        self.assertFalse(self.ledger.exists())
        with self.assertRaisesRegex(receipt.ReceiptError, "no scorer_ledger.jsonl in any folder above"):
            receipt.load_callable(self.scorer("good"), "score")
        self.passed()

    def test_load_returns_the_certified_callable(self):
        score = receipt.load(self.ledger, self.passed())
        self.assertIs(score({"answer": "42", "expected": "42", "distractors": []}), True)
        self.assertIs(score({"answer": "17", "expected": "42", "distractors": []}), False)

    def test_require_does_not_depend_on_the_current_directory(self):
        receipt_sha = self.passed()
        elsewhere = self.enterContext(tempfile.TemporaryDirectory())
        code = (f"import sys; sys.path.insert(0, {str(SKILL)!r}); import receipt; "
                f"f = receipt.load({str(self.ledger)!r}, {receipt_sha!r}); "
                "print(f({'answer': '42', 'expected': '42', 'distractors': []}))")
        for cwd in (elsewhere, "/"):
            run = subprocess.run([sys.executable, "-c", code], cwd=cwd, capture_output=True, text=True)
            self.assertEqual((run.returncode, run.stdout.strip()), (0, "True"), run.stderr)
        direct = subprocess.run([sys.executable, str(self.dir / "good.py")], cwd=elsewhere, capture_output=True, text=True)
        self.assertEqual(direct.returncode, 0, direct.stderr)

    def test_an_edited_set_after_a_pass_stops_the_scorer(self):
        receipt_sha = self.passed()
        with open(self.dir / "set.jsonl", "a") as f:
            f.write("\n")
        with self.assertRaisesRegex(receipt.ReceiptError, "changed since receipt .*set"):
            receipt.load_callable(self.dir / "good.py", "score")
        with self.assertRaises(receipt.ReceiptError):
            receipt.verify(self.ledger, receipt_sha)
        run = subprocess.run([sys.executable, str(self.dir / "good.py")], cwd="/", capture_output=True, text=True)
        self.assertEqual(run.returncode, 1)
        self.assertIn("ReceiptError", run.stderr)

    def test_an_edited_scorer_raises_on_import(self):
        receipt_sha = self.passed()
        path = self.dir / "good.py"
        path.write_text(path.read_text() + "\n# loosened after the check\n")
        with self.assertRaisesRegex(receipt.ReceiptError, "changed since receipt .*good.py"):
            receipt.load_callable(path, "score")
        with self.assertRaises(receipt.ReceiptError):
            receipt.load(self.ledger, receipt_sha)

    def test_edited_bars_stop_the_scorer(self):
        self.passed()
        (self.dir / "bars.json").write_text(json.dumps(make_bars(max_false_fail=0.05)))
        with self.assertRaisesRegex(receipt.ReceiptError, "changed since receipt .*bars"):
            receipt.load_callable(self.dir / "good.py", "score")

    def test_a_failed_line_is_no_receipt(self):
        self.run_check("strict", mutants=("always_fail", "lenient"))
        with self.assertRaisesRegex(receipt.ReceiptError, "is a failed check"):
            receipt.verify(self.ledger, self.last()[0])
        with self.assertRaisesRegex(receipt.ReceiptError, "is a failed check"):
            receipt.load_callable(self.dir / "strict.py", "score")
        with self.assertRaisesRegex(receipt.ReceiptError, "holds no line"):
            receipt.verify(self.ledger, "0" * 64)

    def test_a_passing_line_that_carries_order_slip_is_no_receipt(self):
        receipt_sha = self.passed()
        lines = self.lines()
        receipt._hold(receipt_sha, lines[-1][1], self.ledger, lines)
        with self.assertRaisesRegex(receipt.ReceiptError, "carries order_slip"):
            receipt._hold(receipt_sha, dict(lines[-1][1], order_slip=True), self.ledger, lines)

    def test_a_newer_check_of_the_same_scorer_supersedes_the_receipt(self):
        old = self.passed()
        code, out = self.run_check(rows=make_rows(per_class=9), rewrite=True)  # in order: same scorer, new set, slips
        with self.assertRaisesRegex(receipt.ReceiptError, "superseded"):
            receipt.verify(self.ledger, old)

    def test_a_scorer_never_checked_has_no_receipt(self):
        self.passed()
        with self.assertRaisesRegex(receipt.ReceiptError, "holds no check whose closure names picky.py"):
            receipt.load_callable(self.scorer("picky"), "score")

    def test_a_forged_or_stale_token_does_not_pass_the_guard(self):
        self.passed()
        path = self.dir / "good.py"
        path.write_text(path.read_text() + "\n# edited\n")
        token = self.dir / "nonce.json"
        cases = {"no file": f"{self.dir / 'absent.json'}:s3cret", "garbage": "x"}
        token.write_text(json.dumps({"pid": os.getppid(), "secret_sha256": receipt.sha256_bytes(b"other")}))
        cases["wrong secret"] = f"{token}:s3cret"
        for name, value in cases.items():
            with unittest.mock.patch.dict(os.environ, {receipt.TOKEN_ENV: value}):
                with self.assertRaises(receipt.ReceiptError, msg=name):
                    receipt.load_callable(path, "score")
        # the right secret, held by a process the checker did not start
        token.write_text(json.dumps({"pid": os.getpid() + 1, "secret_sha256": receipt.sha256_bytes(b"s3cret")}))
        with unittest.mock.patch.dict(os.environ, {receipt.TOKEN_ENV: f"{token}:s3cret"}):
            with self.assertRaises(receipt.ReceiptError):
                receipt.load_callable(path, "score")
        token.write_text(json.dumps({"pid": os.getppid(), "secret_sha256": receipt.sha256_bytes(b"s3cret")}))
        with unittest.mock.patch.dict(os.environ, {receipt.TOKEN_ENV: f"{token}:s3cret"}):
            receipt.load_callable(path, "score")  # parent pid and secret both match: this is how the child passes


class AmendBeforeEdit(Base):
    KEEP = True

    def edit(self, name="good.py"):
        path = self.dir / name
        path.write_text(path.read_text() + "\n# an edit\n")

    def amend(self, text="Change: x. Reason: y. Expect: z.\n"):
        path = self.dir / "amendment.txt"
        path.write_text(text)
        return receipt.amend(path)

    def test_the_live_sequence_edit_first_amend_after_is_marked_and_fails(self):
        rows = make_rows()
        rows[0]["answer"] = ""  # check 1 fails, as scorer_check/check_run1.exit1.txt did
        code, out = self.run_check(rows=rows)
        self.assertEqual(code, 1, out)
        self.write("set.jsonl", make_rows())  # the fix lands first
        self.edit()
        sha_amend, amend = self.amend()  # the amendment is written after
        self.assertIs(amend["in_order"], False)
        code, out = self.run_check(rewrite=False)
        self.assertEqual(code, 1, out)
        self.assertIn("ORDER SLIP", out)
        self.assertIn("FAIL order:", out)
        _, rec = self.last()
        self.assertIs(rec["order_slip"], True)
        self.assertEqual(rec["amend"], sha_amend)
        self.assertEqual(rec["failed_gates"], [f for f in rec["failed_gates"] if f.startswith("order:")])
        with self.assertRaisesRegex(receipt.ReceiptError, "failed check|order_slip"):
            receipt.verify(self.ledger, self.last()[0])
        # the way back: an amendment that owns the slip, written before any further edit, then a recheck
        _, amend = self.amend("Slip: the edit came first. Nothing else changes.\n")
        self.assertIs(amend["in_order"], True)
        code, out = self.run_check(rewrite=False)
        self.assertEqual(code, 0, out)
        self.assertIs(self.last()[1]["order_slip"], False)
        receipt.verify(self.ledger, self.last()[0])

    def test_an_edit_with_no_amendment_slips(self):
        self.assertEqual(self.run_check()[0], 0)
        self.edit()
        code, out = self.run_check(rewrite=False)
        self.assertEqual(code, 1, out)
        self.assertIs(self.last()[1]["order_slip"], True)
        code, out = self.run_check(rewrite=False)  # a rerun does not launder it
        self.assertEqual(code, 1, out)
        self.assertIs(self.last()[1]["order_slip"], True)

    def test_each_of_set_bars_and_mutant_counts_as_an_edit(self):
        for change in ("set", "bars", "mutant"):
            with self.subTest(change):
                self.setUp()
                self.assertEqual(self.run_check()[0], 0)
                if change == "set":
                    self.write("set.jsonl", make_rows(per_class=46))
                elif change == "bars":
                    (self.dir / "bars.json").write_text(json.dumps(make_bars(max_false_fail=0.09)))
                else:
                    self.edit("strict.py")
                code, out = self.run_check(rewrite=False)
                self.assertIs(self.last()[1]["order_slip"], True, out)

    def test_amend_first_then_edit_keeps_the_order(self):
        self.assertEqual(self.run_check()[0], 0)
        sha_amend, amend = self.amend()
        self.assertIs(amend["in_order"], True)
        self.assertEqual(amend["rests_on"], self.lines()[0][0])
        self.assertEqual(amend["snapshot"]["closure"]["good.py"], sha(self.dir / "good.py"))
        self.edit()
        code, out = self.run_check(rewrite=False)
        self.assertEqual(code, 0, out)
        _, rec = self.last()
        self.assertIs(rec["order_slip"], False)
        self.assertEqual(rec["amend"], sha_amend)

    def test_amend_cli_finds_the_ledger_from_the_amendment_file(self):
        self.assertEqual(self.run_check()[0], 0)
        (self.dir / "amendment.txt").write_text("Change: x.\n")
        run = subprocess.run([sys.executable, str(SKILL / "receipt.py"), "amend", str(self.dir / "amendment.txt")],
                             cwd="/", capture_output=True, text=True)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("in_order true", run.stdout)
        self.assertEqual(self.last()[1]["kind"], "amend")
        (self.dir / "empty.txt").write_text(" \n")
        run = subprocess.run([sys.executable, str(SKILL / "receipt.py"), "amend", str(self.dir / "empty.txt")],
                             capture_output=True, text=True)
        self.assertEqual(run.returncode, 1)

    def test_verify_cli(self):
        self.assertEqual(self.run_check()[0], 0)
        cmd = [sys.executable, str(SKILL / "receipt.py"), "verify", str(self.ledger)]
        self.assertEqual(subprocess.run(cmd + [self.last()[0]], capture_output=True).returncode, 0)
        self.assertEqual(subprocess.run(cmd + ["0" * 64], capture_output=True).returncode, 1)


class Holdout(Base):
    KEEP = True

    def holdout(self, name="holdout.jsonl", seal=True, **kw):
        kw = {"per_class": 45, "value": "57", "word": "fifty-seven", "tag": "h-", **kw}
        path = self.write(name, make_rows(**kw))
        if seal:
            receipt.seal(path, self.ledger)
        return ["--holdout", path]

    def amend_and_edit(self, name="good.py"):
        (self.dir / "amendment.txt").write_text("Change: x.\n")
        receipt.amend(self.dir / "amendment.txt", self.ledger)
        path = self.dir / name
        path.write_text(path.read_text() + "\n# an edit\n")

    def test_seal_cli_records_sha_and_row_count_and_keeps_the_chain(self):
        path = self.write("holdout.jsonl", make_rows(value="57", word="fifty-seven", tag="h-"))
        self.assertEqual(receipt.main(["seal", "--ledger", str(self.ledger), "--holdout", path]), 0)
        sha_, record = self.last()
        self.assertEqual(record["kind"], "seal")
        self.assertEqual(record["holdout"], {"path": "holdout.jsonl", "sha256": sha(path), "rows": len(make_rows())})
        self.assertEqual(self.run_check(extra=["--holdout", path])[0], 0)
        self.assertEqual(self.last()[1]["prev"], sha_)
        self.assertEqual(receipt.main(["seal", "--ledger", str(self.dir / "other.jsonl"), "--holdout", path]), 1)
        self.assertEqual(receipt.main(["seal", "--ledger", str(self.ledger), "--holdout", str(self.dir / "none")]), 1)

    def test_a_holdout_with_no_seal_is_refused(self):
        self.holdout("other.jsonl", tag="o-")  # a seal of other bytes seals nothing here
        code, out = self.run_check(extra=self.holdout(seal=False))
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL holdout: refused, no earlier ledger line names these bytes", out)
        self.assertIs(self.last()[1]["holdout"]["opened"], False)

    def test_a_holdout_sealed_after_the_scorer_version_first_appears_is_refused(self):
        self.assertEqual(self.run_check()[0], 0)
        code, out = self.run_check(extra=self.holdout(), rewrite=False)
        self.assertEqual(code, 1, out)
        self.assertIn("ledger line 1 shows this scorer version and the holdout first appears on line 2", out)

    def test_an_amend_snapshot_also_shows_a_scorer_version(self):
        self.assertEqual(self.run_check()[0], 0)
        self.amend_and_edit()
        (self.dir / "amendment.txt").write_text("Change: y.\n")
        receipt.amend(self.dir / "amendment.txt", self.ledger)  # its snapshot holds the edited bytes
        code, out = self.run_check(extra=self.holdout(), rewrite=False)
        self.assertEqual(code, 1, out)
        self.assertIn("ledger line 3 shows this scorer version and the holdout first appears on line 4", out)

    def test_a_reverted_scorer_cannot_use_a_holdout_sealed_after_its_bytes(self):
        self.assertEqual(self.run_check()[0], 0)
        path = self.dir / "good.py"
        before = path.read_text()
        extra = self.holdout()
        self.amend_and_edit()
        (self.dir / "amendment.txt").write_text("Change: back.\n")
        receipt.amend(self.dir / "amendment.txt", self.ledger)
        path.write_text(before)
        code, out = self.run_check(extra=extra, rewrite=False)
        self.assertEqual(code, 1, out)
        self.assertIn("was not sealed before the scorer version", out)

    def test_a_second_holdout_is_accepted_after_seal_then_edit(self):
        first = self.holdout()
        rows = make_rows(value="57", word="fifty-seven", tag="h-")
        for r in rows[:9]:
            r["answer"] = "57 exactly"
        self.write("holdout.jsonl", rows)
        receipt.seal(self.dir / "holdout.jsonl", self.ledger)
        code, out = self.run_check("picky", extra=first)
        self.assertEqual(code, 1, out)
        self.assertIn("the holdout is spent", out)
        second = self.holdout("holdout2.jsonl", value="63", word="sixty-three", tag="g-")
        self.amend_and_edit("picky.py")
        code, out = self.run_check("picky", extra=second, rewrite=False)
        self.assertEqual(code, 0, out)
        self.assertIs(self.last()[1]["holdout"]["opened"], True)
        self.assertEqual(self.last()[1]["holdout"]["path"], "holdout2.jsonl")

    def test_holdout_is_reported_apart_and_gated(self):
        code, out = self.run_check(extra=self.holdout())
        self.assertEqual(code, 0, out)
        self.assertRegex(out, r"holdout .*holdout.jsonl  rows 325")
        self.assertEqual(out.count("class plain_right"), 2)
        self.assertIs(self.last()[1]["holdout"]["opened"], True)

    def test_a_scorer_that_fails_the_holdout_fails(self):
        extra = self.holdout()
        rows = make_rows(value="57", word="fifty-seven", tag="h-")
        for r in rows[:9]:
            r["answer"] = "57 exactly"
        self.write("holdout.jsonl", rows)
        receipt.seal(self.dir / "holdout.jsonl", self.ledger)
        code, out = self.run_check("picky", extra=extra)
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL holdout strict: number/plain_right false-fail rate 20.0% is over 10.0%", out)
        self.assertIn("FAIL holdout strict: class plain_right", out)

    def test_a_holdout_is_opened_once(self):
        extra = self.holdout()
        self.assertEqual(self.run_check(extra=extra)[0], 0)
        code, out = self.run_check(extra=extra, rewrite=False)
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL holdout: refused, check", out)
        self.assertIn("already opened these bytes", out)
        code, out = self.run_check("picky", extra=extra, rewrite=False)  # nor by another scorer
        self.assertIn("already opened these bytes", out)

    def test_a_holdout_stays_shut_while_another_gate_fails(self):
        extra = self.holdout()
        code, out = self.run_check("strict", mutants=("always_fail", "lenient"), extra=extra)
        self.assertEqual(code, 1, out)
        self.assertIn("holdout not opened", out)
        self.assertIs(self.last()[1]["holdout"]["opened"], False)
        self.assertNotIn("FAIL holdout", out)

    def test_a_check_that_names_a_holdout_seals_it_for_later_versions(self):
        extra = self.holdout(seal=False)
        rows = make_rows()
        rows[0]["answer"] = ""
        self.assertEqual(self.run_check(rows=rows, extra=extra)[0], 1)
        self.amend_and_edit()
        code, out = self.run_check(extra=extra)
        self.assertEqual(code, 0, out)
        self.assertIs(self.last()[1]["holdout"]["opened"], True)

    def test_a_holdout_that_repeats_the_set_or_lacks_a_core_class_is_refused(self):
        repeats, lacks = self.holdout(value="42", word="forty-two"), self.holdout("h2.jsonl", drop=("near_miss",))
        code, out = self.run_check(extra=repeats)
        self.assertEqual(code, 1, out)
        self.assertIn("rows repeat the labeled set", out)
        code, out = self.run_check(extra=lacks)
        self.assertEqual(code, 1, out)
        self.assertIn("it holds no rows of ['near_miss']", out)
        code, out = self.run_check(extra=["--holdout", str(self.dir / "set.jsonl")])
        self.assertEqual(code, 2, out)


class Panel(Base):
    KEEP = True

    LABELERS = ("model-a", "model-b")

    def build(self, votes_for=None, seeded_wrong=0, runner=None, input_extra=None, register=True, truth_flip=None,
              tamper_votes=False):
        """Rows of plain_right and wrong come from the panel; ten near_miss rows are seeded planted rows."""
        rows, inputs, raw = make_rows(), [], []
        for r in rows:
            seeded = r["class"] == "near_miss" and int(r["id"].rsplit("-", 1)[1]) < 10
            if r["class"] not in ("plain_right", "wrong") and not seeded:
                continue
            i = len(inputs)
            inputs.append(dict({"question": "How many?", "answer": r["answer"], "gold": r["expected"],
                                "distractors": r["distractors"]}, **(input_extra or {})))
            votes = {m: r["truth"] for m in self.LABELERS}
            if votes_for and r["id"] in votes_for:
                votes = votes_for[r["id"]]
            if seeded and int(r["id"].rsplit("-", 1)[1]) < seeded_wrong:
                votes["model-b"] = "pass"
            raw += [{"row": i, "labeler": m, "vote": v} for m, v in votes.items()]
            r.update(votes=dict(votes), panel_row=i)
            if not seeded:
                r["source"] = "panel"
            if truth_flip == r["id"]:
                r["truth"], r["class"] = "pass", "hedged"
        if tamper_votes:
            rows[0]["votes"] = {m: "fail" for m in self.LABELERS}
        runner = runner or self.dir / "panel_runner.py"
        if not runner.exists():
            runner.write_text("# asks each labeler model for a vote\n")
        self.write("panel_input.jsonl", inputs)
        self.write("panel_votes.jsonl", raw)
        panel = {"labelers": list(self.LABELERS), "prompt_sha256": "ab" * 32, "date": "2026-11-21",
                 "vote_rule": "unanimous",
                 "runner": {"path": runner.name, "sha256": sha(runner), "closure": {}},
                 "input": {"path": "panel_input.jsonl", "sha256": sha(self.dir / "panel_input.jsonl")},
                 "raw_votes": {"path": "panel_votes.jsonl", "sha256": sha(self.dir / "panel_votes.jsonl")}}
        path = self.dir / "panel.json"
        path.write_text(json.dumps(panel))
        if register:
            (self.dir / receipt.LEDGER_NAME).touch()
            receipt.register_panel(path)
        return rows, ["--panel", str(path)]

    BARS = dict(panel={"min_alpha": 0.8, "min_planted_right": 0.9})

    def check(self, rows, extra, **kw):
        return self.run_check(rows=rows, extra=extra, bars=make_bars(**self.BARS), **kw)

    def test_unanimous_panel_labels_pass(self):
        code, out = self.check(*self.build())
        self.assertEqual(code, 0, out)
        self.assertIn("Krippendorff alpha (nominal) 1.000", out)
        self.assertIn("labeler model-b: 10/10 seeded rows right", out)
        _, rec = self.last()
        self.assertEqual(rec["set"]["by_source"], {"panel": 90, "planted": 235})
        self.assertEqual(rec["panel"]["sha256"], sha(self.dir / "panel.json"))

    def test_panel_rows_need_a_panel_file_and_its_bars(self):
        rows, extra = self.build()
        code, out = self.run_check(rows=rows, bars=make_bars(**self.BARS))
        self.assertEqual((code, "give --panel panel.json" in out), (2, True), out)
        code, out = self.run_check(rows=rows, extra=extra)
        self.assertEqual((code, "--panel needs 'panel'" in out), (2, True), out)
        code, out = self.run_check(rows=rows, extra=extra, bars=make_bars(panel={"min_alpha": 0.5, "min_planted_right": 0.9}))
        self.assertEqual((code, "the floor is 0.8" in out), (2, True), out)

    def test_a_panel_file_not_in_the_ledger_first_is_refused(self):
        code, out = self.check(*self.build(register=False))
        self.assertEqual(code, 2, out)
        self.assertIn("this panel.json is not in the ledger", out)
        rows, extra = self.build()  # registered, then changed
        panel = json.loads((self.dir / "panel.json").read_text())
        panel["date"] = "2026-11-22"
        (self.dir / "panel.json").write_text(json.dumps(panel))
        code, out = self.check(rows, extra)
        self.assertEqual(code, 2, out)

    def test_truth_that_differs_from_the_votes_is_refused(self):
        code, out = self.check(*self.build(truth_flip="wrong-3"))
        self.assertEqual(code, 2, out)
        self.assertIn("id wrong-3: truth 'pass', but the panel voted 'fail'", out)

    def test_votes_on_a_row_must_be_the_raw_votes(self):
        code, out = self.check(*self.build(tamper_votes=True))
        self.assertEqual(code, 2, out)
        self.assertIn("its votes are not the raw votes", out)

    def test_a_split_row_leaves_every_gate_and_is_printed(self):
        split = {"wrong-0": {"model-a": "fail", "model-b": "pass"}}
        code, out = self.check(*self.build(votes_for=split))
        self.assertEqual(code, 0, out)
        self.assertIn("split, out of every gate: id wrong-0", out)
        self.assertRegex(out, r"number/wrong\s+44 ")
        self.assertEqual(self.last()[1]["panel"]["split"], ["wrong-0"])

    def test_low_agreement_fails(self):
        split = {f"wrong-{i}": {"model-a": "fail", "model-b": "pass"} for i in range(12)}
        code, out = self.check(*self.build(votes_for=split))
        self.assertEqual(code, 1, out)
        self.assertRegex(out, r"FAIL panel: agreement alpha 0\.\d+ is under 0\.8")

    def test_a_labeler_wrong_on_seeded_rows_fails(self):
        code, out = self.check(*self.build(seeded_wrong=2))
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL panel: labeler model-b got 8/10 seeded rows right, under 90.0%", out)
        self.assertNotIn("FAIL panel: labeler model-a", out)

    def test_too_few_seeded_rows_fails(self):
        rows, extra = self.build()
        for r in rows:
            if r["id"] == "near_miss-0":
                del r["votes"], r["panel_row"]
        code, out = self.check(rows, extra)
        self.assertEqual(code, 1, out)
        self.assertIn("saw 9 seeded planted rows, needs 10", out)

    def test_a_panel_runner_that_is_the_scorer_or_a_mutant_is_refused(self):
        for name in ("good", "strict"):
            with self.subTest(name):
                self.setUp()
                code, out = self.check(*self.build(runner=self.scorer(name)))
                self.assertEqual(code, 2, out)
                self.assertIn("labels must not come from the code they judge", out)

    def test_panel_input_with_a_label_key_is_refused(self):
        code, out = self.check(*self.build(input_extra={"class": "wrong"}))
        self.assertEqual(code, 2, out)
        self.assertIn("input row 0 holds ['class']", out)

    def test_changed_raw_votes_fail_their_pin(self):
        rows, extra = self.build()
        with open(self.dir / "panel_votes.jsonl", "a") as f:
            f.write("\n")
        code, out = self.check(rows, extra)
        self.assertEqual(code, 2, out)
        self.assertIn("raw_votes", out)

    def test_krippendorff_alpha_nominal(self):
        alpha = check_scorer.krippendorff_alpha
        self.assertEqual(alpha([["pass", "pass"], ["fail", "fail"]] * 5), 1.0)
        # Krippendorff 2011, "Computing Krippendorff's Alpha-Reliability", example B: binary, two observers, alpha 0.095
        a = "0100000001"
        b = "1110010000"
        self.assertAlmostEqual(alpha([[x, y] for x, y in zip(a, b)]), 0.095, places=3)
        self.assertIsNone(alpha([["pass", "pass"]] * 4))


import unittest.mock  # noqa: E402

if __name__ == "__main__":
    unittest.main()
