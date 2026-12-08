"""Drift and AST tests for Tier 0 Python builder lints."""
import importlib.util
import os
import re
import tomllib
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]
RUFF_TOML = HERE / "ruff.toml"
LINTS_TXT = HERE / "lints.txt"
BUILDER_PYTHON_MD = REPO_ROOT / "subroles" / "builder" / "builder-python.md"
REVIEWER_PYTHON_MD = REPO_ROOT / "subroles" / "reviewer" / "reviewer-python.md"

SPEC = importlib.util.spec_from_file_location("python_lint_hook", HERE / "python-lint-hook.py")
assert SPEC is not None and SPEC.loader is not None
lint_hook = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(lint_hook)


def parse_lints_txt(path: Path) -> tuple[set[str], set[str]]:
    """Return (ruff_codes, custom_codes) declared in lints.txt."""
    ruff_codes: set[str] = set()
    custom_codes: set[str] = set()
    for lineno, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        code = line.split()[0]
        if "(custom)" in line:
            custom_codes.add(code)
        elif "(ruff" in line:
            ruff_codes.add(code)
        else:
            raise ValueError(f"{path}:{lineno}: missing (ruff...) or (custom) source tag: {line!r}")
    return ruff_codes, custom_codes


def load_cap_patterns(cfg: dict[str, object]) -> list[tuple[str, str]]:
    """Return (label, regex) pairs for every active plain-English cap in ruff.toml."""
    lint = cfg["lint"]
    assert isinstance(lint, dict)
    pylint = lint["pylint"]
    mccabe = lint["mccabe"]
    assert isinstance(pylint, dict) and isinstance(mccabe, dict)
    return [
        (f"complexity<={mccabe['max-complexity']}", rf"\bcomplexity<={mccabe['max-complexity']}(?!\d)"),
        (f"stmts<={pylint['max-statements']}", rf"\bstmts<={pylint['max-statements']}(?!\d)"),
        (f"args<={pylint['max-args']}", rf"\bargs<={pylint['max-args']}(?!\d)"),
        (
            f"<={pylint['max-positional-args']} positional",
            rf"<={pylint['max-positional-args']}(?!\d)`?\s+positional\b",
        ),
        (f"nesting<={pylint['max-nested-blocks']}", rf"\bnesting<={pylint['max-nested-blocks']}(?!\d)"),
    ]


def find_missing_patterns(doc: str, patterns: list[tuple[str, str]]) -> list[str]:
    return [label for label, pat in patterns if not re.search(pat, doc)]


class TestPythonLintSync(unittest.TestCase):
    def test_ruff_toml_and_lints_txt_match(self) -> None:
        # fails if ruff.toml select list drifts from lints.txt or test per-file-ignores drop PLR0917
        cfg = tomllib.loads(RUFF_TOML.read_text(encoding="utf-8"))
        ruff_select = set(cfg["lint"]["select"])
        txt_ruff, _ = parse_lints_txt(LINTS_TXT)
        self.assertEqual(ruff_select, txt_ruff)

        ignores = cfg["lint"]["per-file-ignores"]
        for glob in ("**/tests/**", "**/test_*.py", "**/conftest.py"):
            self.assertIn("PLR0917", ignores[glob], f"{glob} missing PLR0917 per-file-ignore")

    def test_builder_python_overlay_covers_all_enforced_rules_and_caps(self) -> None:
        # fails if builder-python.md omits canonical command, catalog pointer, core bans, custom AST codes, or caps
        cfg = tomllib.loads(RUFF_TOML.read_text(encoding="utf-8"))
        _, custom_codes = parse_lints_txt(LINTS_TXT)
        doc = BUILDER_PYTHON_MD.read_text(encoding="utf-8")

        for required in (
            "ruff check --config lints/builder/python/ruff.toml --ignore-noqa",
            "lints.txt",
            "except Exception",
            "Any",
            "# noqa",
        ):
            self.assertIn(required, doc)

        missing_custom = sorted(c for c in custom_codes if not re.search(rf"\b{re.escape(c)}\b", doc))
        self.assertEqual(missing_custom, [], f"builder-python.md missing custom codes: {missing_custom}")

        missing_caps = find_missing_patterns(doc, load_cap_patterns(cfg))
        self.assertEqual(missing_caps, [], f"builder-python.md missing caps: {missing_caps}")

    def test_reviewer_python_overlay_exempts_tier0_catalog_and_custom_checks(self) -> None:
        # fails if reviewer-python.md drops Tier 0 pointers, custom AST codes, or # noqa exemption
        _, custom_codes = parse_lints_txt(LINTS_TXT)
        doc = REVIEWER_PYTHON_MD.read_text(encoding="utf-8")

        for required in ("lints/builder/python/", "ruff.toml", "lints.txt", "# noqa"):
            self.assertIn(required, doc)

        missing_custom = sorted(c for c in custom_codes if not re.search(rf"\b{re.escape(c)}\b", doc))
        self.assertEqual(missing_custom, [], f"reviewer-python.md missing custom codes: {missing_custom}")

    def test_cap_boundary_rejects_prefix_match(self) -> None:
        # fails if <=3 falsely matches <=30
        patterns = [
            ("complexity<=10", r"\bcomplexity<=10(?!\d)"),
            ("<=3 positional", r"<=3(?!\d)`?\s+positional\b"),
        ]
        self.assertEqual(
            find_missing_patterns("complexity<=100 (`<=30` positional)", patterns),
            ["complexity<=10", "<=3 positional"],
        )
        self.assertEqual(find_missing_patterns("complexity<=10 (`<=3` positional)", patterns), [])

    def test_custom_ast_checks_and_agent_gating(self) -> None:
        # fails if python-lint-hook custom AST checks or agent_type gating regress
        bad = (
            "from dataclasses import dataclass\n"
            "@dataclass\n"
            "class Box:\n"
            "    x: int\n"
            "def f(items: list[int], obj: object) -> bool:\n"
            "    items.append(1)\n"
            "    return hasattr(obj, 'x')\n"
        )
        findings = "\n".join(lint_hook.custom_findings("sample.py", bad))
        self.assertIn("CUSTOM-FROZEN", findings)
        self.assertIn("CUSTOM-MUTARG", findings)
        self.assertIn("CUSTOM-PROBE", findings)

        good = (
            "from dataclasses import dataclass\n"
            "@dataclass(frozen=True, slots=True)\n"
            "class Box:\n"
            "    x: int\n"
            "def add_one(box: Box) -> Box:\n"
            "    return Box(x=box.x + 1)\n"
        )
        self.assertEqual(lint_hook.custom_findings("sample.py", good), [])

        clean_env = {k: v for k, v in os.environ.items() if k != "PY_LINT_HOOK_ALL"}
        with mock.patch.dict(os.environ, clean_env, clear=True):
            self.assertTrue(lint_hook.checked({"agent_type": "builder"}))
            self.assertTrue(lint_hook.checked({"agent_type": "builder-python"}))
            self.assertFalse(lint_hook.checked({"agent_type": "reviewer"}))

        with mock.patch.dict(os.environ, {**clean_env, "PY_LINT_HOOK_ALL": "1"}, clear=True):
            self.assertTrue(lint_hook.checked({"agent_type": "reviewer"}))


if __name__ == "__main__":
    unittest.main()
