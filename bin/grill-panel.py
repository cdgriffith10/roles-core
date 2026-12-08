#!/usr/bin/env python3
"""Canonical multi-agent double-blind grill panel CLI and pure core library.

Supports two grill modes:
  - general:  At least 1 additional Neon subagent independently ingests material
              and generates grill questions + deeper follow-ups alongside the main agent.
  - microlab: Phase 1 compiles questions from 2 (or 3) Neon experimenter subroles.
              Phase 2 routes every compiled question to 2 experimenter + 2 analyst
              Neon subroles (or 3 + 2 when experimenter_n=3) who answer strictly
              DOUBLE-BLIND (bare question stem only: zero options, zero recommendations,
              zero main-agent picks, zero Drake answers) alongside Drake, revealed
              side-by-side only after Drake answers.

Stdlib-only; atomic state writes via temp file + os.replace under advisory flock.
"""
from __future__ import annotations

import argparse
import fcntl
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
SCHEMA_VERSION = 1

EXPERIMENTER_SUBROLES: tuple[str, ...] = (
    "experimenter-design",
    "experimenter-instrument",
    "experimenter-readout",
)
ANALYST_SUBROLES: tuple[str, ...] = (
    "analyst-objective",
    "analyst-measure",
    "analyst-fit-check",
)
GENERAL_QUESTIONER_ROLE = "analyst"
GENERAL_QUESTIONER_SUBROLE = "analyst-objective"

SUBROLE_TO_ROLE_LEAF: dict[str, tuple[str, str]] = {
    "experimenter-design": ("experimenter", "design"),
    "experimenter-instrument": ("experimenter", "instrument"),
    "experimenter-readout": ("experimenter", "readout"),
    "analyst-objective": ("analyst", "objective"),
    "analyst-measure": ("analyst", "measure"),
    "analyst-fit-check": ("analyst", "fit-check"),
}

QUESTION_TYPES: tuple[str, ...] = (
    "objective_and_design",
    "instrument_and_labels",
    "measurement_and_noise",
    "validity_and_audit",
)

QUESTION_PANEL_ROUTING: dict[str, dict[str, tuple[str, ...]]] = {
    "objective_and_design": {
        "experimenter_subroles": ("experimenter-design", "experimenter-readout"),
        "analyst_subroles": ("analyst-objective", "analyst-measure"),
    },
    "instrument_and_labels": {
        "experimenter_subroles": ("experimenter-design", "experimenter-instrument"),
        "analyst_subroles": ("analyst-objective", "analyst-measure"),
    },
    "measurement_and_noise": {
        "experimenter_subroles": ("experimenter-design", "experimenter-readout"),
        "analyst_subroles": ("analyst-measure", "analyst-fit-check"),
    },
    "validity_and_audit": {
        "experimenter_subroles": ("experimenter-instrument", "experimenter-readout"),
        "analyst_subroles": ("analyst-measure", "analyst-fit-check"),
    },
}

# --- Mode detection patterns ---

JEV_API_URL = "https://api.typesafe.ai/v1/systemone"
JEV_GRILL_MODEL = "jev-1.14.0"
DEFAULT_ENV_PATH = Path.home() / ".secrets" / "models.env"

COMPACTION_SUMMARY_RX = re.compile(
    r"(?is)(?:^\s*This session is being continued from a previous conversation\b|"
    r"\"isCompactSummary\"\s*:\s*true|\bisCompactSummary\b)"
)
TASK_NOTIFICATION_RX = re.compile(r"(?is)<task-notification\b[^>]*>|<task-id\b[^>]*>")
SUBAGENT_WRAPPER_RX = re.compile(
    r"(?is)(?:^\s*SUB-GOAL\s*\(SG-\d+\)|\[Message\]\s+timestamp=[^\n]*\bsender=)"
)

_METADATA_BLOCK_RX = re.compile(
    r"(?is)<(?:ADDITIONAL_METADATA|USER_SETTINGS_CHANGE|INSTRUCTIONS|system-reminder)\b[^>]*>"
    r".*?(?:</(?:ADDITIONAL_METADATA|USER_SETTINGS_CHANGE|INSTRUCTIONS|system-reminder)>|$)"
)
_USER_REQUEST_WRAP_RX = re.compile(r"(?is)</?USER_REQUEST\b[^>]*>")
_AGENTS_MD_HEADER_RX = re.compile(r"(?im)^#\s*AGENTS\.md\b[^\n]*$")
_FENCED_CODE_RX = re.compile(r"```[\s\S]*?```")
_INLINE_CODE_RX = re.compile(r"`[^`\n]+`")
_URL_RX = re.compile(r"(?i)https?://\S+")
_JSON_OBJECT_RX = re.compile(r"\{[^{}\n]*\"[^\"\n]+\"\s*:[^{}\n]*\}")

HARD_GRILL_TRIGGER_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("slash:/grill-me", re.compile(r"(?i)(?:^|\s)/grill-me(?:\b|$)")),
    ("slash:/grilling", re.compile(r"(?i)(?:^|\s)/grilling(?:\b|$)")),
    ("slash:/grilltest", re.compile(r"(?i)(?:^|\s)/grilltest\d*(?:\b|$)")),
    ("xml:/grilling", re.compile(r"(?is)<command-name>\s*/grilling\s*</command-name>")),
    ("xml:/grill-me", re.compile(r"(?is)<command-name>\s*/grill-me\s*</command-name>")),
    ("xml:/grilltest", re.compile(r"(?is)<command-name>\s*/grilltest\d*\s*</command-name>")),
)

EXPLICIT_GRILL_TRIGGER_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("phrase:grill me", re.compile(r"(?i)\bgrill\s+me\b")),
    ("phrase:grill us", re.compile(r"(?i)\bgrill\s+us\b")),
    ("phrase:grill this", re.compile(r"(?i)\bgrill\s+this\b")),
    ("phrase:grill my", re.compile(r"(?i)\bgrill\s+my\b")),
    ("phrase:grill on", re.compile(r"(?i)\bgrill\s+on\b")),
    ("phrase:grill about", re.compile(r"(?i)\bgrill\s+about\b")),
    ("phrase:grill-me", re.compile(r"(?i)\bgrill-me\b")),
    ("phrase:asterisk-grill", re.compile(r"(?i)\*grill\*")),
    ("phrase:want to grill", re.compile(r"(?i)\b(?:want|need|should|can|ready|continue)\s+(?:to\s+)?grill\b")),
    ("phrase:actively grill", re.compile(r"(?i)\bactively\s+grill\b")),
    ("phrase:begin grilling", re.compile(r"(?i)\bbegin\s+grilling\b")),
    ("phrase:open to grill", re.compile(r"(?i)\bopen\s+to\s+grill(?:ing)?\b")),
    ("phrase:let's grill", re.compile(r"(?i)\blet'?s\s+(?:(?:start|keep)\s+)?grill(?:ing)?\b")),
    ("phrase:run a grill", re.compile(r"(?i)\brun\s+a\s+grill\b")),
    ("phrase:start grilling", re.compile(r"(?i)\b(?:start|keep)\s+grilling\b")),
    ("phrase:start a grill", re.compile(r"(?i)\bstart\s+a\s+grill\b")),
    ("phrase:start grilling session", re.compile(r"(?i)\b(?:start|run|open|begin|do|have)\s+(?:a\s+)?grill(?:ing)?\s+(?:session|panel)s?\b")),
    ("phrase:run grilling skill", re.compile(r"(?i)\b(?:run|use|invoke|start|do)\s+(?:the\s+)?grilling\s+skill\b")),
    ("phrase:design-tree interview", re.compile(r"(?i)\bdesign[\s-]+tree\s+interview\b")),
    ("phrase:interview relentlessly", re.compile(r"(?i)\binterview\s+me\s+relentlessly\b")),
    ("phrase:interview me about", re.compile(r"(?i)\binterview\s+me\s+about\b")),
    ("phrase:clarifying questions before coding", re.compile(r"(?i)\bask\s+(?:me\s+)?clarifying\s+questions\s+before\s+(?:coding|implementing|building|starting)\b")),
    ("phrase:if questions please ask", re.compile(r"(?i)\bif\s+you\s+have\s+(?:any\s+)?questions\b[^.!?\n]{0,120}\bplease\s+ask\b")),
    ("phrase:poke holes", re.compile(r"(?i)\bpoke\s+holes\s+in\s+(?:this|my|our|the)\s+(?:spec|plan|proposal|design|rfc|architecture|idea)\b")),
    ("phrase:stress-test plan", re.compile(r"(?i)\b(?:stress|pressure)[\s-]+test\s+(?:this|my|our|the)\s+(?:spec|plan|proposal|design|rfc|architecture|thinking|idea)\b")),
    ("phrase:devils advocate", re.compile(r"(?i)\bplay\s+devil'?s\s+advocate\b")),
)

SOFT_GRILL_TRIGGER_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("phrase:grilling topic", re.compile(r"(?i)(?:^|[.!?]\s+)grilling\s+(?:the|our|my|this)\b")),
    ("phrase:grill panel", re.compile(r"(?i)\bgrill(?:ing)?[\s-]+(?:panel|session)s?\b")),
)

GRILL_TRIGGER_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    HARD_GRILL_TRIGGER_PATTERNS + EXPLICIT_GRILL_TRIGGER_PATTERNS + SOFT_GRILL_TRIGGER_PATTERNS
)

META_GRILL_ARTIFACT_RX = re.compile(
    r"(?i)\b(?:"
    r"hooks?|scripts?|readme(?:\.md)?|plugins?|cli|subcommands?|"
    r"regex(?:es)?|unit\s*tests?|regression\s+tests?|test\s+suites?|"
    r"grill[\s_-]+panel(?:[\s_-]+hook)?(?:\.py)?|test_grill_panel(?:_hook)?(?:\.py)?|"
    r"grill_state\.json|detect_grill_mode|"
    r"grill(?:ing)?[\s_-]+(?:sub[\s-]?agents?|agents?|detectors?|triggers?|tooling)|"
    r"grilling\s+board|onboarding\s+interview"
    r")\b"
    r"|\b(?:aren't|are\s+not|no|without)\s+further\s+['\"]?grilling['\"]?\b"
)
META_GRILL_ACTION_RX = re.compile(
    r"(?i)(?:"
    r"\b(?:build|fix|patch|edit|update|modify|refactor|debug|implement|write|create|add|remove|delete|disable|enable|test|document)\b"
    r"(?:\s+(?:the|a|an|this|our|your|my|new))?"
    r"(?:\s+(?!in\b|with\b|via\b|during\b|through\b|before\b|after\b|for\b)[\w.-]+){0,2}"
    r"\s+\bgrill(?:ing)?(?:\s+(?:panel|session|hook|script|skill|mode|cli|detector|sub[\s-]?agent|agent|trigger)s?)?\b"
    r"|"
    r"\b(?:confirm|verify|check|inspect|audit|validate|investigate|diagnose|trace|explain|caught|noticed|saw|found)\b"
    r"(?:"
    r"\s+(?:that|whether|if|how|why)\b[^.!?\n]{0,60}\bgrill(?:ing)?\b"
    r"|"
    r"(?:\s+(?:the|a|an|this|our))?\s+\bgrill(?:ing)?[\s_-]+(?:panel|hook|script|skill|mode|cli|detector|sub[\s-]?agent|agent|trigger)s?\b"
    r")"
    r"|"
    r"\bgrill(?:ing)?[\s_-]+(?:sub[\s-]?agents?|agents?|hooks?|detectors?|triggers?|panel[\s_-]*hook)\b"
    r"[^.!?\n]{0,45}"
    r"\b(?:work(?:ing|ed|s)?|broken|buggy|failing|failed|trigger(?:ed|ing|s)?|activat(?:ed|ing|e)|fir(?:ed|ing|e)|"
    r"auto[\s-]?invok(?:ed|ing|e)|running|active|enabled|happening|occurring|occuring)\b"
    r"|"
    r"\b(?:the\s+)?grill(?:ing)?(?:\s+(?:sessions?|panels?|mode))?\s+"
    r"(?:is|are|was|were|keeps?|kept|seems?\s+to\s+be|did(?:n't|\s+not)?|does(?:n't|\s+not)?)\s+"
    r"(?:still\s+|currently\s+|actually\s+|always\s+|even\s+|not\s+|never\s+)?"
    r"(?:active|enabled|working|work|broken|buggy|failing|failed|trigger(?:ing|ed)?|activat(?:ing|ed)?|fir(?:ing|ed)?|"
    r"auto[\s-]?invok(?:ing|ed)?|running|happening|occurring|occuring)\b"
    r"|"
    r"\bnone\s+of\s+the\s+(?:[\w-]+\s+){0,3}grill(?:ing)?\b"
    r"|"
    r"\b(?:is|are|was|were)\s+(?:the\s+)?grill(?:ing)?(?:\s+(?:sessions?|panels?|sub[\s-]?agents?|agents?|hooks?|mode|detector|triggers?))?\s+"
    r"(?:still\s+|currently\s+|actually\s+|even\s+|really\s+|not\s+)?"
    r"(?:active|enabled|on|off|working|broken|buggy|running|firing|triggering|activating|auto[\s-]?invok(?:ing|ed)|installed|configured|happening|occurring|occuring)\b"
    r"|"
    r"\b(?:does|did|why\s+(?:did|does|is|are|was|were))\s+(?:the\s+)?grill(?:ing)?(?:\s+(?:sessions?|panels?|sub[\s-]?agents?|agents?|hooks?|mode|detector|triggers?))?\s+"
    r"(?:still\s+|actually\s+|even\s+|not\s+|n't\s+)?"
    r"(?:work|break|fail|trigger|activate|fire|auto[\s-]?invoke|run|happen|occur)\b"
    r"|"
    r"\b(?:add|write|run|fix|update)\s+(?:a\s+|some\s+|new\s+)?tests?\s+(?:for|on|covering)\s+(?:[\w-]+\s+){0,3}grill(?:ing)?\b"
    r"|"
    r"\bdone\s+as\s+(?:a\s+)?(?:hook|script|skill|cli|tool|plugin)\b"
    r"|"
    r"\bgrilling\s+skills?\s+(?:is|are|was|were|broken|buggy|failing|failed|missing|not)\b"
    r"|"
    r"\bnote\s+in\s+(?:the\s+)?readme\b"
    r")"
)
NEGATED_GRILL_RX = re.compile(
    r"(?i)(?:"
    r"\b(?:no|not|without|skip|stop|cancel|disable|avoid|never|hold\s+off\s+on)\s+"
    r"(?:a\s+|any\s+|more\s+|the\s+|this\s+|our\s+|my\s+)?"
    r"(?:grill(?:ing)?(?:\s+(?:sessions?|panels?))?|grill\s+(?:me|us|this))\b"
    r"|"
    r"\b(?:did(?:n't|\s+not)|do(?:n't|\s+not)|does(?:n't|\s+not)|not|never|won't|will\s+not)\s+"
    r"(?:ask\s+for|want|need|mean|request|intend|do|start|run|open|begin|have)\s+"
    r"(?:a\s+|any\s+|the\s+|this\s+|to\s+(?:do|start|run|open|begin|have)\s+(?:a\s+|the\s+)?)?"
    r"grill(?:ing)?(?:\s+(?:sessions?|panels?))?\b"
    r"|"
    r"\b(?:did(?:n't|\s+not)|do(?:n't|\s+not)|please\s+do(?:n't|\s+not))\s+grill\s+(?:me|us|this)\b"
    r"|"
    r"\bno\s+need\s+(?:to\s+(?:do\s+(?:a\s+)?|start\s+(?:a\s+)?)?|for\s+(?:a\s+)?)?grill(?:ing)?\b"
    r"|"
    r"\b(?:do(?:n't|\s+not)|no|skip|without|stop)\s+(?:ask(?:ing)?\s+)?clarifying\s+questions\b"
    r")"
)

MICROLAB_PATH_RX = re.compile(
    r"((?:~|/(?!/)[^\s'\"`()\[\]{}<>,;:]+)/Desktop/(?:Microlab|experiments)/[^\s'\"`()\[\]{}<>/,;:|]+)",
    re.IGNORECASE,
)
MICROLAB_DIR_RX = re.compile(r"(?i)(?:^|[/\s])Desktop/(?:Microlab|experiments)(?:/|\b)")

MICROLAB_SIGNAL_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("keyword:microlab", re.compile(r"(?i)\bmicrolab\b")),
    ("keyword:experimenter", re.compile(r"(?i)\bexperimenter\b")),
    ("keyword:experiment", re.compile(r"(?i)\bexperiments?\b")),
    ("keyword:study.toml", re.compile(r"(?i)\bstudy\.toml\b")),
    ("keyword:study", re.compile(r"(?i)\bstudy\b")),
    ("keyword:A/B", re.compile(r"(?i)(?:\ba/b\b|\bab[\s-]+test(?:ing)?\b)")),
    ("keyword:trial", re.compile(r"(?i)\btrials?\b")),
    ("keyword:benchmark", re.compile(r"(?i)\bbenchmarks?\b")),
    ("keyword:scorer", re.compile(r"(?i)\bscorers?\b")),
    ("keyword:readout", re.compile(r"(?i)\breadout\b")),
    ("keyword:label set", re.compile(r"(?i)\blabel[\s-]+sets?\b")),
    ("keyword:MDE", re.compile(r"(?i)\bmde\b")),
    ("keyword:CUPED", re.compile(r"(?i)\bcuped\b")),
    ("keyword:SRM", re.compile(r"(?i)\b(?:srm|sample\s+ratio\s+mismatch)\b")),
)

# --- Subrole & question-type keyword lexicons ---

QUESTIONER_LEXICON: dict[str, tuple[tuple[str, int], ...]] = {
    "experimenter-design": (
        ("null arm", 2),
        ("stopping rule", 2),
        ("scoring formula", 2),
        ("loss formula", 2),
        ("sample size", 2),
        ("effect size", 2),
        ("trade-off", 2),
        ("tradeoff", 2),
        ("arms", 1),
        ("arm", 1),
        ("control", 1),
        ("treatment", 1),
        ("decision", 1),
        ("loss", 1),
        ("utility", 1),
        ("mde", 1),
        ("power", 1),
        ("scale", 1),
        ("sizing", 1),
        ("design", 1),
        ("compare", 1),
        ("estimate", 1),
        ("randomization", 1),
        ("stratification", 1),
        ("hypothesis", 1),
    ),
    "experimenter-instrument": (
        ("label set", 2),
        ("ground truth", 2),
        ("repo source", 2),
        ("eval harness", 2),
        ("gold set", 2),
        ("scorer", 2),
        ("rubric", 2),
        ("benchmark", 1),
        ("contamination", 2),
        ("cutoff", 1),
        ("holdout", 1),
        ("kappa", 2),
        ("mutant", 2),
        ("instrument", 2),
        ("grader", 1),
        ("judge", 1),
        ("harness", 1),
        ("fixture", 1),
        ("annotation", 1),
        ("corpus", 1),
    ),
    "experimenter-readout": (
        ("env-review", 2),
        ("fit check", 2),
        ("anchor failure", 2),
        ("noise band", 2),
        ("multiple testing", 2),
        ("readout", 2),
        ("verdict", 2),
        ("confound", 2),
        ("leakage", 2),
        ("srm", 2),
        ("drift", 1),
        ("falsification", 2),
        ("tost", 2),
        ("holm", 2),
        ("fdr", 2),
        ("bias", 1),
        ("spillover", 2),
        ("cuped", 2),
        ("a/a", 2),
        ("variance", 1),
        ("audit", 1),
    ),
}

QUESTION_TYPE_LEXICON: dict[str, tuple[tuple[str, int], ...]] = {
    "objective_and_design": (
        ("null arm", 3),
        ("scoring formula", 3),
        ("score formula", 3),
        ("loss formula", 3),
        ("stopping rule", 3),
        ("trade-off", 2),
        ("tradeoff", 2),
        ("decision rule", 2),
        ("success criterion", 2),
        ("primary metric", 2),
        ("arms", 2),
        ("arm", 1),
        ("control", 2),
        ("decision", 2),
        ("loss", 2),
        ("utility", 2),
        ("mde", 2),
        ("power", 2),
        ("stopping", 2),
        ("scale", 1),
        ("treatment", 2),
        ("objective", 1),
    ),
    "instrument_and_labels": (
        ("label set", 3),
        ("ground truth", 3),
        ("repo source", 3),
        ("gold set", 2),
        ("eval harness", 2),
        ("scorer", 3),
        ("rubric", 3),
        ("benchmark", 2),
        ("contamination", 3),
        ("cutoff", 2),
        ("holdout", 2),
        ("kappa", 3),
        ("mutant", 3),
        ("mutants", 3),
        ("instrument", 2),
        ("grader", 2),
        ("labels", 1),
        ("label", 1),
        ("repo", 1),
    ),
    "measurement_and_noise": (
        ("noise band", 3),
        ("base rate", 3),
        ("cost ratio", 3),
        ("sample size", 3),
        ("standard error", 2),
        ("intra-class", 2),
        ("variance", 3),
        ("noise", 2),
        ("a/a", 3),
        ("prior", 2),
        ("sizing", 3),
        ("clustering", 3),
        ("cluster", 2),
        ("dependence", 3),
        ("distribution", 2),
        ("parameter", 2),
        ("parameters", 2),
        ("icc", 2),
        ("cuped", 2),
    ),
    "validity_and_audit": (
        ("env-review", 3),
        ("fit check", 3),
        ("anchor failure", 3),
        ("sample ratio mismatch", 3),
        ("multiple testing", 2),
        ("selection bias", 2),
        ("confound", 3),
        ("confounder", 3),
        ("confounding", 3),
        ("leakage", 3),
        ("leak", 2),
        ("srm", 3),
        ("drift", 2),
        ("falsification", 3),
        ("anchor", 2),
        ("verdict", 3),
        ("tost", 3),
        ("holm", 3),
        ("fdr", 3),
        ("bias", 2),
        ("spillover", 3),
        ("audit", 2),
        ("validity", 2),
        ("peeking", 2),
        ("attrition", 2),
    ),
}

STOPWORDS: frozenset[str] = frozenset(
    {
        "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does",
        "for", "from", "how", "if", "in", "into", "is", "it", "its", "of",
        "on", "or", "our", "should", "that", "the", "their", "this", "to",
        "use", "we", "what", "when", "where", "which", "who", "why", "will", "with",
    }
)

# --- Sanitization & leak detection regexes ---

BLOCK_HEADER_RX = re.compile(
    r"(?i)^\s*(?:#+\s*)?(?:\*{1,2})?(?:options|choices|alternatives|recommended(?:\s+option)?|"
    r"recommendation|my\s+recommendation|suggested(?:\s+pick)?|main[\s-]+agent\s+pick|"
    r"drake(?:'s)?\s+answer)\s*:(?:\*{1,2})?.*$"
)
ARROW_LINE_RX = re.compile(r"^\s*(?:[-*•]\s*)?(?:➡️|➡)\s*.*$")
EXPLICIT_OPTION_LINE_RX = re.compile(
    r"(?i)^\s*(?:[-*•]\s*)?(?:option|choice)\s+[A-Z0-9]+(?:[:.)\-\s]|$).*$"
)
LETTERED_CHOICE_LINE_RX = re.compile(r"^\s*(?:[-*•]\s*)?(?:\([A-Da-d]\)|[A-Da-d][.)])\s+\S.*$")
NUMBERED_CHOICE_LINE_RX = re.compile(r"^\s*(?:[-*•]\s*)?(?:\(\d+\)|\d+[.)])\s+\S.*$")
BULLET_LINE_RX = re.compile(r"^\s*[-*•]\s+\S.*$")
RECOMMENDED_TAG_RX = re.compile(r"(?i)\s*[\(\[]\s*recommended\s*[\)\]]")
INLINE_ARROW_RX = re.compile(r"\s*(?:➡️|➡).*$")
RECOMMENDATION_SENTENCE_RX = re.compile(
    r"(?i)(?:^|(?<=[.?!])\s+)(?:(?:i|we)\s+recommend\b|my\s+recommendation\s+is\b|"
    r"main[\s-]+agent\s+recommends\b|recommended\s*(?:option|choice|answer|pick)?\s*:|"
    r"default\s+recommendation\s*:|drake(?:'s)?\s+(?:answer(?:ed)?|picked|chose|selected|said|prefers)\b)"
    r"[^.?!\n]*(?:[.?!]|$)"
)

BLIND_LEAK_CHECKS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("recommended_label", re.compile(r"(?i)[\(\[]\s*recommended\s*[\)\]]")),
    ("recommendation_arrow", re.compile(r"➡️|➡")),
    (
        "options_or_recommendation_header",
        re.compile(
            r"(?im)^\s*(?:#+\s*)?(?:\*{1,2})?(?:options|choices|alternatives|recommended(?:\s+option)?|"
            r"recommendation|suggested(?:\s+pick)?|main[\s-]+agent\s+pick)\s*:(?:\*{1,2})?"
        ),
    ),
    (
        "explicit_option_item",
        re.compile(r"(?im)^\s*(?:[-*•]\s*)?(?:option|choice)\s+[A-Z0-9]+\s*[:.)\-]"),
    ),
    (
        "recommendation_prose",
        re.compile(
            r"(?i)\b(?:i\s+recommend|we\s+recommend|my\s+recommendation\s+is|"
            r"main[\s-]+agent\s+recommends|recommended\s+(?:option|choice|answer|pick)|"
            r"preferred\s+option|default\s+pick)\b"
        ),
    ),
    (
        "drake_answer_leak",
        re.compile(
            r"(?i)(?:\bdrake(?:'s)?\s+(?:answer(?:ed)?|picked|chose|selected|said|prefers|replied|response|choice)\b|"
            r"\buser(?:'s)?\s+answer\s*:)"
        ),
    ),
)

USER_PANEL_LEAK_CHECKS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "reveal_table_header",
        re.compile(r"(?is)(?:drake\s+vs\.?\s+experimenter|GRILL_REVEAL|\bexperimenter\s+1\b.*\bexperimenter\s+2\b)"),
    ),
    (
        "numbered_seat_attribution",
        re.compile(r"(?i)\b(?:experimenter|analyst)\s+[123]\s*(?::|\b(?:answered|said|recommends?|thinks?|argues?|suggests?|picked|concluded)\b)"),
    ),
    (
        "subrole_answer_attribution",
        re.compile(
            r"(?i)\b(?:experimenter-(?:design|instrument|readout)|analyst-(?:objective|measure|fit-check))"
            r"\s*(?::|\b(?:answered|said|recommends?|thinks?|argues?|suggests?|picked|concluded|wrote|notes?)\b)"
        ),
    ),
    (
        "blind_panel_attribution",
        re.compile(
            r"(?i)\b(?:blind\s+(?:panel|panelists?|experimenter|analyst)s?\s+"
            r"(?:answered|said|says|recommends?|recommended|picked|converged|diverged|agreed|disagreed|concluded)|"
            r"panel\s+(?:answers?|consensus)\s*:|panelist\s+\d+\s*(?::|answered|said|recommends?))"
        ),
    ),
)


# --- Pure utility functions ---


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def subrole_spec_path(subrole: str) -> str:
    """Return exact `.md` spec path for a subrole."""
    role_leaf = SUBROLE_TO_ROLE_LEAF.get(subrole)
    if role_leaf is None:
        role = subrole.split("-", 1)[0] if "-" in subrole else subrole
        installed = Path.home() / ".claude" / "roles" / role / f"{role}.md"
        if installed.is_file():
            return str(installed)
        return str(REPO_ROOT / "roles" / role / f"{role}.md")
    role, leaf = role_leaf
    installed = Path.home() / ".claude" / "subroles" / role / f"{leaf}.md"
    if installed.is_file():
        return str(installed)
    return str(REPO_ROOT / "subroles" / role / f"{leaf}.md")


def seat_to_role(seat: str) -> str:
    if seat in SUBROLE_TO_ROLE_LEAF:
        return SUBROLE_TO_ROLE_LEAF[seat][0]
    if "-" in seat:
        return seat.split("-", 1)[0]
    return seat


def _keyword_score(text_lower: str, weighted_keywords: tuple[tuple[str, int], ...]) -> int:
    total = 0
    for kw, weight in weighted_keywords:
        pattern = rf"(?<![a-z0-9_]){re.escape(kw)}(?![a-z0-9_])"
        if re.search(pattern, text_lower):
            total += weight
    return total


def _is_meta_grill_discussion(text: str) -> bool:
    """Return True when text talks about building/fixing/testing grill tooling rather than grilling."""
    return bool(META_GRILL_ARTIFACT_RX.search(text) or META_GRILL_ACTION_RX.search(text))


def _is_negated_grill_request(text: str) -> bool:
    """Return True when text explicitly declines, cancels, or negates a grill request."""
    return bool(NEGATED_GRILL_RX.search(text))


def _strip_wrappers_keep_paths(raw: str) -> str:
    """Remove Antigravity/Codex metadata blocks while preserving user text and file paths."""
    cleaned = _METADATA_BLOCK_RX.sub(" ", raw or "")
    cleaned = _USER_REQUEST_WRAP_RX.sub(" ", cleaned)
    cleaned = _AGENTS_MD_HEADER_RX.sub(" ", cleaned)
    return cleaned.strip()


def _strip_non_intent_text(raw: str) -> str:
    """Strip wrappers, code blocks, URLs, and JSON blobs before grill-trigger scanning."""
    cleaned = _strip_wrappers_keep_paths(raw)
    cleaned = _FENCED_CODE_RX.sub(" ", cleaned)
    cleaned = _INLINE_CODE_RX.sub(" ", cleaned)
    cleaned = _URL_RX.sub(" ", cleaned)
    cleaned = _JSON_OBJECT_RX.sub(" ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def _is_non_user_wrapper(raw: str) -> bool:
    """Return True for compaction summaries, task notifications, and subagent packets."""
    text = raw or ""
    return bool(
        COMPACTION_SUMMARY_RX.search(text)
        or TASK_NOTIFICATION_RX.search(text)
        or SUBAGENT_WRAPPER_RX.search(text)
    )


def detect_grill_mode(
    text: str,
    cwd: str = "",
    workflow: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Detect whether grilling is active and classify mode as general | microlab | none."""
    raw = text or ""
    reasons: list[str] = []
    wf = workflow if isinstance(workflow, dict) else {}

    if _is_non_user_wrapper(raw):
        return {
            "is_grill": False,
            "mode": "none",
            "reasons": [],
            "study_dir": "",
        }

    raw_no_meta = _strip_wrappers_keep_paths(raw)
    intent_text = _strip_non_intent_text(raw)

    hard_reasons: list[str] = []
    explicit_reasons: list[str] = []
    soft_reasons: list[str] = []

    for label, rx in HARD_GRILL_TRIGGER_PATTERNS:
        if rx.search(intent_text):
            hard_reasons.append(label)

    wf_mode = str(wf.get("mode") or "").strip().lower()
    if wf_mode == "grill" or wf.get("grill") is True:
        hard_reasons.append("workflow:mode=grill")

    for label, rx in EXPLICIT_GRILL_TRIGGER_PATTERNS:
        if rx.search(intent_text):
            explicit_reasons.append(label)

    for label, rx in SOFT_GRILL_TRIGGER_PATTERNS:
        if rx.search(intent_text):
            soft_reasons.append(label)

    if hard_reasons:
        reasons.extend(hard_reasons)
        reasons.extend(explicit_reasons)
        reasons.extend(soft_reasons)
    elif not _is_negated_grill_request(intent_text) and not _is_meta_grill_discussion(intent_text):
        if explicit_reasons:
            reasons.extend(explicit_reasons)
            reasons.extend(soft_reasons)
        elif soft_reasons:
            reasons.extend(soft_reasons)

    if not reasons:
        return {
            "is_grill": False,
            "mode": "none",
            "reasons": [],
            "study_dir": "",
        }

    # Check microlab / experimenter signals
    study_dir, microlab_reasons = _detect_microlab_signals(raw_no_meta, intent_text, cwd, wf)
    reasons.extend(microlab_reasons)
    mode = "microlab" if microlab_reasons else "general"
    return {
        "is_grill": True,
        "mode": mode,
        "reasons": reasons,
        "study_dir": study_dir,
    }


def _detect_microlab_signals(
    raw_no_meta: str,
    intent_text: str,
    cwd: str,
    wf: dict[str, Any],
) -> tuple[str, list[str]]:
    """Extract study_dir and microlab-signal reason tags from prompt, cwd, and workflow."""
    study_dir = ""
    ml_reasons: list[str] = []
    wf_mode = str(wf.get("mode") or "").strip().lower()
    wf_study = str(wf.get("study_dir") or wf.get("studyDir") or "").strip()
    if wf_study:
        study_dir = wf_study
        ml_reasons.append("workflow:study_dir")

    if wf_mode == "microlab" or wf.get("microlab") is True or "microlab" in str(wf.get("domain") or "").lower():
        ml_reasons.append("workflow:microlab")

    for src_label, candidate in (("prompt", raw_no_meta), ("cwd", cwd or "")):
        m = MICROLAB_PATH_RX.search(candidate)
        if m:
            if not study_dir:
                study_dir = m.group(1).rstrip("/.,;:?!")
            ml_reasons.append(f"{src_label}:microlab_path")
        elif MICROLAB_DIR_RX.search(candidate):
            if not study_dir and src_label == "cwd" and candidate:
                study_dir = candidate
            ml_reasons.append(f"{src_label}:microlab_dir")

    if cwd and os.path.isfile(os.path.join(cwd, "study.toml")):
        if not study_dir:
            study_dir = cwd
        ml_reasons.append("cwd:study.toml")

    for label, rx in MICROLAB_SIGNAL_PATTERNS:
        if rx.search(intent_text):
            ml_reasons.append(label)

    return study_dir, ml_reasons


JEV_GRILL_QUESTIONS: dict[str, Any] = {
    "grill_intent": {
        "type": "choice",
        "instructions": (
            "Classify whether the user is genuinely asking the assistant to grill/interview them "
            "or stress-test a plan/spec/experiment right now, versus non-grill work or meta-discussion "
            "about grill hooks, skills, scripts, compaction summaries, or background notifications."
        ),
        "criteria": {
            "grill_general": (
                "User asks to be grilled, interviewed, questioned, or have holes poked in a general "
                "plan, RFC, architecture, or proposal. Examples: "
                "(1) 'I want to grill about this architecture plan before coding'; "
                "(2) 'We can actively grill about this now - poke holes in this spec and play devil's advocate'; "
                "(3) 'Ask me clarifying questions before coding'; "
                "(4) 'If you have any questions about what's included in this proposal, please ask'; "
                "(5) 'Run the grilling skill on my rollout plan'."
            ),
            "grill_microlab": (
                "User asks to be grilled or interviewed specifically about a Microlab study, experiment, "
                "A/B test, study.toml, experimenter/analyst readout, MDE, CUPED, SRM, or scorer/label set. Examples: "
                "(1) 'Grill me about this experimenter spec in ~/Desktop/Microlab/prompt-eval-v2 before launch'; "
                "(2) 'Let's do a grilling session on our A/B trial MDE, CUPED readout, and scorer label set'."
            ),
            "not_grill": (
                "Not a request to grill the user: normal coding/debugging, meta-discussion about fixing/testing "
                "grill hooks/skills/subagents, explicit negations, UI boards/recipes, task notifications, or compaction summaries. Examples: "
                "(1) 'Another agent caught that NONE of the grilling subagents were working - fix the grill hook'; "
                "(2) 'When grilling about an experimenter inside microlab, I want this done as a hook or script with a README note'; "
                "(3) 'Don't ask clarifying questions, just build src/interview/machine.ts'; "
                "(4) 'Update the Grilling Board layout and check /grilled-chicken-recipe; there aren't further grilling steps'; "
                "(5) '<task-notification> background test finished </task-notification> This session is being continued from a previous conversation'."
            ),
        },
    }
}


def load_typesafe_api_key(env_path: Path | None = None) -> str:
    """Load TYPESAFE_API_KEY from environment or ~/.secrets/models.env."""
    env_key = os.environ.get("TYPESAFE_API_KEY", "").strip()
    if env_key:
        return env_key
    p = (env_path or DEFAULT_ENV_PATH).expanduser()
    if not p.is_file():
        return ""
    try:
        for raw_line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("export "):
                line = line[len("export "):].strip()
            if "=" not in line:
                continue
            k, v = line.split("=", 1)
            if k.strip() == "TYPESAFE_API_KEY":
                val = v.strip()
                if len(val) >= 2 and val[0] == val[-1] and val[0] in {"'", '"'}:
                    val = val[1:-1]
                return val.strip()
    except OSError:
        return ""
    return ""


def prompt_hash(text: str) -> str:
    """Return a short deterministic SHA-256 prefix for prompt deduplication."""
    return hashlib.sha256((text or "").strip().encode("utf-8", errors="replace")).hexdigest()[:16]


def classify_grill_with_jev(
    prompt: str,
    cwd: str = "",
    workflow: dict[str, Any] | None = None,
    timeout_s: float = 1.2,
) -> dict[str, Any]:
    """Classify grill intent with Jev (jev-1.14.0), falling back offline to detect_grill_mode()."""
    raw = prompt or ""
    det = detect_grill_mode(raw, cwd=cwd, workflow=workflow)

    def _fallback(reason: str, latency_ms: int = 0) -> dict[str, Any]:
        choice = (
            "grill_microlab"
            if det["mode"] == "microlab"
            else ("grill_general" if det["is_grill"] else "not_grill")
        )
        return {
            "is_grill": bool(det["is_grill"]),
            "mode": str(det["mode"]),
            "choice": choice,
            "source": "offline_fallback",
            "reason": reason,
            "latency_ms": latency_ms,
            "study_dir": str(det.get("study_dir") or ""),
            "reasons": list(det.get("reasons") or []),
        }

    if os.environ.get("GRILL_JEV_DISABLED") == "1":
        return _fallback("jev_disabled")

    api_key = load_typesafe_api_key()
    if not api_key:
        return _fallback("missing_api_key")

    cleaned = _strip_wrappers_keep_paths(raw)[:2000].strip()
    if not cleaned:
        return _fallback("empty_prompt")

    body = {
        "state": cleaned,
        "model": JEV_GRILL_MODEL,
        "questions": JEV_GRILL_QUESTIONS,
    }
    req = urllib.request.Request(
        JEV_API_URL,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "roles-core-grill-panel/1.0",
        },
        method="POST",
    )
    t0 = time.monotonic()
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            status = resp.status
            resp_raw = resp.read().decode("utf-8", "replace")
    except (OSError, urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError) as exc:
        latency_ms = int((time.monotonic() - t0) * 1000)
        return _fallback(f"http_error:{type(exc).__name__}", latency_ms=latency_ms)

    latency_ms = int((time.monotonic() - t0) * 1000)
    if status != 200:
        return _fallback(f"http_status:{status}", latency_ms=latency_ms)

    try:
        payload = json.loads(resp_raw)
        choice = str(payload["answers"]["grill_intent"]["choice"]).strip()
        if choice not in {"grill_general", "grill_microlab", "not_grill"}:
            raise ValueError(f"unexpected Jev choice: {choice!r}")
    except (ValueError, KeyError, TypeError) as exc:
        return _fallback(f"bad_reply:{type(exc).__name__}", latency_ms=latency_ms)

    is_grill = choice in {"grill_general", "grill_microlab"}
    mode = "microlab" if choice == "grill_microlab" else ("general" if choice == "grill_general" else "none")
    study_dir = ""
    if is_grill:
        wf = workflow if isinstance(workflow, dict) else {}
        study_dir, ml_reasons = _detect_microlab_signals(
            _strip_wrappers_keep_paths(raw),
            _strip_non_intent_text(raw),
            cwd,
            wf,
        )
        if ml_reasons or det["mode"] == "microlab":
            mode = "microlab"
        if not study_dir:
            study_dir = str(det.get("study_dir") or "")
    return {
        "is_grill": is_grill,
        "mode": mode,
        "choice": choice,
        "source": "jev",
        "reason": "jev_classified",
        "latency_ms": latency_ms,
        "study_dir": study_dir,
        "reasons": [f"jev:{choice}"],
    }


def select_questioner_subroles(topic_and_material_text: str, experimenter_n: int = 2) -> list[str]:
    """Select 2 (or 3) experimenter subroles for Phase 1 question generation."""
    n = max(1, min(int(experimenter_n), len(EXPERIMENTER_SUBROLES)))
    if n >= len(EXPERIMENTER_SUBROLES):
        return list(EXPERIMENTER_SUBROLES)

    lower = (topic_and_material_text or "").lower()
    scored: list[tuple[int, int, str]] = []
    for idx, subrole in enumerate(EXPERIMENTER_SUBROLES):
        score = _keyword_score(lower, QUESTIONER_LEXICON[subrole])
        scored.append((-score, idx, subrole))
    scored.sort()
    chosen = {item[2] for item in scored[:n]}
    return [sr for sr in EXPERIMENTER_SUBROLES if sr in chosen]


def classify_question_type(question_text: str) -> str:
    """Deterministically classify a question into one of 4 microlab panel types."""
    lower = (question_text or "").lower()
    best_type = QUESTION_TYPES[0]
    best_score = -1
    for qtype in QUESTION_TYPES:
        score = _keyword_score(lower, QUESTION_TYPE_LEXICON[qtype])
        if score > best_score:
            best_score = score
            best_type = qtype
    return best_type


def route_question_panel(question_text: str, experimenter_n: int = 2) -> dict[str, Any]:
    """Route a question to 2 (or 3) experimenter subroles + 2 analyst subroles."""
    qtype = classify_question_type(question_text)
    spec = QUESTION_PANEL_ROUTING[qtype]
    if int(experimenter_n) >= 3:
        exp_subroles = list(EXPERIMENTER_SUBROLES)
    else:
        exp_subroles = list(spec["experimenter_subroles"])
    return {
        "question_type": qtype,
        "experimenter_subroles": exp_subroles,
        "analyst_subroles": list(spec["analyst_subroles"]),
    }


def sanitize_question_blind(text: str) -> str:
    """Strip options, choices, (Recommended) labels, arrows, recommendations, and Drake answers."""
    if not text:
        return ""
    lines = text.replace("\r\n", "\n").split("\n")
    kept: list[str] = []
    in_options_block = False

    # Count bare bullets after a question mark so standalone option bullet lists are stripped
    saw_question_mark = False
    for idx, raw_line in enumerate(lines):
        stripped = raw_line.strip()
        if not stripped:
            if in_options_block:
                in_options_block = False
                continue
            if kept and kept[-1] != "":
                kept.append("")
            continue

        if BLOCK_HEADER_RX.match(raw_line):
            in_options_block = True
            continue

        if ARROW_LINE_RX.match(raw_line):
            continue

        if EXPLICIT_OPTION_LINE_RX.match(raw_line):
            in_options_block = True
            continue

        if LETTERED_CHOICE_LINE_RX.match(raw_line) or NUMBERED_CHOICE_LINE_RX.match(raw_line):
            in_options_block = True
            continue

        if in_options_block:
            if BULLET_LINE_RX.match(raw_line) or raw_line.startswith(("  ", "\t")):
                continue
            in_options_block = False

        if BULLET_LINE_RX.match(raw_line):
            # Strip bullet if it looks like an option (recommended tag, or consecutive bullets after a question)
            next_is_bullet = idx + 1 < len(lines) and bool(BULLET_LINE_RX.match(lines[idx + 1]))
            prev_is_bullet = idx > 0 and bool(BULLET_LINE_RX.match(lines[idx - 1]))
            if (
                RECOMMENDED_TAG_RX.search(raw_line)
                or ARROW_LINE_RX.search(raw_line)
                or (saw_question_mark and (next_is_bullet or prev_is_bullet))
            ):
                continue

        cleaned = RECOMMENDED_TAG_RX.sub("", raw_line)
        cleaned = INLINE_ARROW_RX.sub("", cleaned)
        cleaned = RECOMMENDATION_SENTENCE_RX.sub("", cleaned)
        cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
        if cleaned:
            if "?" in cleaned:
                saw_question_mark = True
            kept.append(cleaned)

    result = "\n".join(kept).strip()
    result = re.sub(r"\n{3,}", "\n\n", result)
    return result


def detect_blind_leak(prompt_text: str) -> list[str]:
    """Return list of blind-protocol leakage violations found in a [grill-blind: ...] prompt."""
    if not prompt_text:
        return []
    leaks: list[str] = []
    for label, rx in BLIND_LEAK_CHECKS:
        if rx.search(prompt_text):
            leaks.append(label)

    lettered_lines = re.findall(r"(?m)^\s*(?:[-*•]\s*)?(?:\([A-Da-d]\)|[A-Da-d][.)])\s+\S", prompt_text)
    if len(lettered_lines) >= 2:
        leaks.append("lettered_choice_list")

    numbered_lines = re.findall(r"(?m)^\s*(?:\(\d+\)|\d+[.)])\s+\S", prompt_text)
    if len(numbered_lines) >= 2:
        leaks.append("numbered_choice_list")

    return leaks


def _flatten_strings(obj: Any) -> list[str]:
    out: list[str] = []
    if isinstance(obj, str):
        out.append(obj)
    elif isinstance(obj, dict):
        for v in obj.values():
            out.extend(_flatten_strings(v))
    elif isinstance(obj, (list, tuple)):
        for item in obj:
            out.extend(_flatten_strings(item))
    return out


def detect_panel_leak_to_user(ask_payload: Any) -> list[str]:
    """Detect whether blind panel answers are leaked into ask_question / AskUserQuestion args."""
    combined = "\n".join(_flatten_strings(ask_payload))
    if not combined.strip():
        return []
    leaks: list[str] = []
    for label, rx in USER_PANEL_LEAK_CHECKS:
        if rx.search(combined):
            leaks.append(label)
    return leaks


# --- Deduplication helpers ---


def _normalize_tokens(text: str) -> set[str]:
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    return {t for t in tokens if len(t) > 1 and t not in STOPWORDS}


def _near_duplicate(stem_a: str, stem_b: str) -> bool:
    norm_a = re.sub(r"[^a-z0-9]+", " ", stem_a.lower()).strip()
    norm_b = re.sub(r"[^a-z0-9]+", " ", stem_b.lower()).strip()
    if not norm_a or not norm_b:
        return False
    if norm_a == norm_b:
        return True
    tok_a = _normalize_tokens(norm_a)
    tok_b = _normalize_tokens(norm_b)
    if len(tok_a) < 3 or len(tok_b) < 3:
        return False
    inter = len(tok_a & tok_b)
    union = len(tok_a | tok_b)
    return (inter / union) >= 0.72


# --- State management (atomic + advisory flock) ---


def make_empty_round(round_num: int, topic: str = "", questioner_seats: list[str] | None = None) -> dict[str, Any]:
    return {
        "round": int(round_num),
        "topic": topic,
        "questioner_seats_required": list(questioner_seats or []),
        "questioners_dispatched": [],
        "questions": [],
        "blind_seats_required": [],
        "blind_dispatched": [],
        "answers": {},
        "drake_answers": {},
        "asked_user": False,
        "drake_answered": False,
        "revealed": False,
    }


def make_initial_state(
    mode: str,
    topic: str = "",
    materials: list[str] | None = None,
    experimenter_n: int = 2,
    study_dir: str = "",
) -> dict[str, Any]:
    now = utc_now_iso()
    exp_n = 3 if int(experimenter_n) >= 3 else 2
    mats = [str(m) for m in (materials or []) if str(m).strip()]
    if mode == "microlab":
        q_seats = select_questioner_subroles(f"{topic} {' '.join(mats)} {study_dir}", experimenter_n=exp_n)
    else:
        q_seats = [GENERAL_QUESTIONER_SUBROLE]
    return {
        "version": SCHEMA_VERSION,
        "active": True,
        "mode": mode,
        "study_dir": study_dir,
        "topic": topic,
        "materials": mats,
        "experimenter_n": exp_n,
        "current_round": 1,
        "created_at": now,
        "updated_at": now,
        "rounds": {
            "1": make_empty_round(1, topic=topic, questioner_seats=q_seats),
        },
    }


def ensure_round(state: dict[str, Any], round_num: int) -> dict[str, Any]:
    rounds = state.setdefault("rounds", {})
    key = str(int(round_num))
    if key not in rounds or not isinstance(rounds[key], dict):
        mode = str(state.get("mode") or "general")
        exp_n = int(state.get("experimenter_n") or 2)
        if mode == "microlab":
            q_seats = select_questioner_subroles(
                f"{state.get('topic', '')} {' '.join(state.get('materials') or [])} {state.get('study_dir', '')}",
                experimenter_n=exp_n,
            )
        else:
            q_seats = [GENERAL_QUESTIONER_SUBROLE]
        rounds[key] = make_empty_round(int(round_num), topic=str(state.get("topic") or ""), questioner_seats=q_seats)
    return rounds[key]


def advance_round_if_answered(state: dict[str, Any]) -> bool:
    """Advance to round k+1 when round k was asked/answered (and revealed in microlab)."""
    if not state or not state.get("active"):
        return False
    k = int(state.get("current_round") or 1)
    r = ensure_round(state, k)
    mode = str(state.get("mode") or "general")
    answered = bool(r.get("asked_user") or r.get("drake_answered") or r.get("drake_answers"))
    if not answered:
        return False
    if mode == "microlab" and not r.get("revealed"):
        return False
    new_round = k + 1
    state["current_round"] = new_round
    exp_n = int(state.get("experimenter_n") or 2)
    topic = str(state.get("topic") or "")
    if mode == "microlab":
        q_seats = select_questioner_subroles(
            f"{topic} {' '.join(state.get('materials') or [])} {state.get('study_dir', '')}",
            experimenter_n=exp_n,
        )
    else:
        q_seats = [GENERAL_QUESTIONER_SUBROLE]
    state.setdefault("rounds", {})[str(new_round)] = make_empty_round(
        new_round, topic=topic, questioner_seats=q_seats
    )
    return True


def load_state(state_path: Path) -> dict[str, Any] | None:
    if not state_path.is_file():
        return None
    try:
        data = json.loads(state_path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def save_state_atomic(state_path: Path, state: dict[str, Any]) -> None:
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state["updated_at"] = utc_now_iso()
    tmp_path = state_path.with_name(f".{state_path.name}.{os.getpid()}.{time.time_ns()}.tmp")
    tmp_path.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp_path, state_path)


def mutate_state(state_path: Path, fn: Any) -> Any:
    """Atomically read-modify-write state_path under an advisory flock."""
    state_path.parent.mkdir(parents=True, exist_ok=True)
    lock_path = state_path.with_suffix(state_path.suffix + ".lock")
    with open(lock_path, "a+", encoding="utf-8") as lf:
        fcntl.flock(lf.fileno(), fcntl.LOCK_EX)
        try:
            st = load_state(state_path)
            new_st, result = fn(st)
            if new_st is not None:
                save_state_atomic(state_path, new_st)
            return result
        finally:
            fcntl.flock(lf.fileno(), fcntl.LOCK_UN)


# --- Brief & Packet Builders ---


def build_questioner_briefs(state: dict[str, Any], round_num: int) -> list[dict[str, Any]]:
    mode = str(state.get("mode") or "general")
    r = ensure_round(state, round_num)
    topic = str(r.get("topic") or state.get("topic") or "").strip()
    materials = list(state.get("materials") or [])
    study_dir = str(state.get("study_dir") or "").strip()
    if study_dir and study_dir not in materials:
        materials = [study_dir, *materials]

    seats: list[str] = list(r.get("questioner_seats_required") or [])
    if not seats:
        if mode == "microlab":
            seats = select_questioner_subroles(
                f"{topic} {' '.join(materials)}",
                experimenter_n=int(state.get("experimenter_n") or 2),
            )
        else:
            seats = [GENERAL_QUESTIONER_SUBROLE]
        r["questioner_seats_required"] = seats

    n_seats = len(seats)
    route_mode = "heterogeneous" if n_seats > 1 else "single"
    briefs: list[dict[str, Any]] = []
    mat_block = "\n".join(f"- {m}" for m in materials) if materials else "- (see conversation materials)"

    for subrole in seats:
        role = seat_to_role(subrole)
        spec_path = subrole_spec_path(subrole)
        jev_tag = f"[jev-routed: {role} | {subrole} | {route_mode} n={n_seats}]"
        grill_tag = f"[grill-questioner: round={round_num} role={role} subrole={subrole}]"
        round_label = "initial frontier" if round_num == 1 else f"deeper follow-up round {round_num}"
        prompt = (
            f"{jev_tag}\n"
            f"{grill_tag}\n"
            f"Model: inherit (Neon; Claude Code: opus/fable — NEVER flash/flash_lite/haiku/sonnet)\n"
            f"Subrole spec (open first): {spec_path}\n\n"
            f"Role: Independent Neon grill questioner ({subrole}) for {round_label}.\n"
            f"Topic: {topic or '(current grill topic)'}\n\n"
            f"Grounded materials:\n{mat_block}\n\n"
            f"Task:\n"
            f"Independently read the grounded materials from your `{subrole}` lens and generate "
            f"sharp, high-leverage grill questions (plus deeper follow-up questions) that resolve "
            f"genuine ambiguities, hidden failure modes, or unstated trade-offs. "
            f"Do NOT ask anything already answered in the materials. "
            f"Return structured JSON items `[{{title, question, source: \"{subrole}\"}}]`."
        )
        briefs.append(
            {
                "round": round_num,
                "seat": subrole,
                "role": role,
                "subrole": subrole,
                "model_antigravity": "inherit",
                "model_claude_code": "opus",
                "spec_path": spec_path,
                "jev_tag": jev_tag,
                "grill_tag": grill_tag,
                "prompt": prompt,
            }
        )
    return briefs


def compile_round_questions(
    state: dict[str, Any],
    round_num: int,
    raw_questions: list[dict[str, Any]],
) -> dict[str, Any]:
    """Deduplicate, sanitize, classify, and route compiled questions for round_num."""
    mode = str(state.get("mode") or "general")
    exp_n = int(state.get("experimenter_n") or 2)
    r = ensure_round(state, round_num)

    compiled: list[dict[str, Any]] = []
    dedup_count = 0

    for item in raw_questions:
        if not isinstance(item, dict):
            continue
        raw_q = str(item.get("question") or item.get("text") or item.get("stem") or "").strip()
        if not raw_q:
            continue
        bare = sanitize_question_blind(raw_q)
        if not bare:
            bare = raw_q
        src = str(item.get("source") or "main").strip()
        title = str(item.get("title") or "").strip()
        options = item.get("options") if isinstance(item.get("options"), list) else []
        rec = str(item.get("recommendation") or "").strip()

        merged = False
        for existing in compiled:
            if _near_duplicate(existing["bare_question"], bare):
                if src and src not in existing["sources"]:
                    existing["sources"].append(src)
                if options and not existing["options"]:
                    existing["options"] = options
                if rec and not existing["recommendation"]:
                    existing["recommendation"] = rec
                dedup_count += 1
                merged = True
                break
        if merged:
            continue

        entry: dict[str, Any] = {
            "id": str(item.get("id") or "").strip(),
            "title": title,
            "question": raw_q,
            "bare_question": bare,
            "sources": [src] if src else ["main"],
            "options": options,
            "recommendation": rec,
        }
        if mode == "microlab":
            routing = route_question_panel(bare, experimenter_n=exp_n)
            entry["question_type"] = routing["question_type"]
            entry["experimenter_subroles"] = routing["experimenter_subroles"]
            entry["analyst_subroles"] = routing["analyst_subroles"]
        compiled.append(entry)

    # Ensure unique sequential QIDs
    used_ids: set[str] = set()
    next_idx = 1
    for entry in compiled:
        qid = entry["id"]
        if not qid or qid in used_ids:
            while f"Q{next_idx}" in used_ids:
                next_idx += 1
            qid = f"Q{next_idx}"
            next_idx += 1
        entry["id"] = qid
        used_ids.add(qid)

    # Required blind seats union (canonical ordering: experimenters then analysts)
    blind_seats: list[str] = []
    if mode == "microlab":
        seat_set: set[str] = set()
        for entry in compiled:
            seat_set.update(entry.get("experimenter_subroles") or [])
            seat_set.update(entry.get("analyst_subroles") or [])
        canonical = list(EXPERIMENTER_SUBROLES) + list(ANALYST_SUBROLES)
        blind_seats = [s for s in canonical if s in seat_set]

    r["questions"] = compiled
    r["blind_seats_required"] = blind_seats

    return {
        "round": round_num,
        "mode": mode,
        "input_count": len(raw_questions),
        "compiled_count": len(compiled),
        "deduplicated_count": dedup_count,
        "blind_seats_required": blind_seats,
        "questions": compiled,
    }


def render_queue_markdown(state: dict[str, Any], round_num: int) -> str:
    r = ensure_round(state, round_num)
    mode = str(state.get("mode") or "general")
    lines = [
        f"# Grill Question Queue — Round {round_num} ({mode})",
        "",
        f"- **Topic:** {r.get('topic') or state.get('topic') or '(unspecified)'}",
        f"- **Questions:** {len(r.get('questions') or [])}",
    ]
    if mode == "microlab":
        lines.append(f"- **Required blind seats:** {', '.join(r.get('blind_seats_required') or []) or '(none)'}")
    lines.append("")

    for q in r.get("questions") or []:
        header = f"## {q['id']}"
        if q.get("title"):
            header += f": {q['title']}"
        lines.append(header)
        lines.append(f"- **Sources:** {', '.join(q.get('sources') or [])}")
        if mode == "microlab":
            lines.append(f"- **Type:** `{q.get('question_type', '')}`")
            lines.append(
                f"- **Blind panel:** {', '.join(q.get('experimenter_subroles') or [])} + "
                f"{', '.join(q.get('analyst_subroles') or [])}"
            )
        lines.append(f"- **Bare stem (blind-safe):** {q['bare_question']}")
        if q.get("options"):
            lines.append("- **Options (for Drake only — NEVER sent to blind panel):**")
            for opt in q["options"]:
                lines.append(f"  - {opt}")
        if q.get("recommendation"):
            lines.append(f"- **Main-agent note (for Drake only):** {q['recommendation']}")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def build_blind_packets(state: dict[str, Any], round_num: int) -> dict[str, Any]:
    """Build sanitized, option-free, recommendation-free blind dispatch packets grouped by seat."""
    mode = str(state.get("mode") or "general")
    r = ensure_round(state, round_num)
    if mode != "microlab":
        return {
            "round": round_num,
            "mode": mode,
            "seat_count": 0,
            "verified_leak_free": True,
            "note": "Blind answering panel is only required in microlab mode.",
            "packets": [],
        }

    questions = list(r.get("questions") or [])
    by_seat: dict[str, list[dict[str, str]]] = {}
    for q in questions:
        qid = str(q["id"])
        bare = sanitize_question_blind(str(q.get("bare_question") or q.get("question") or ""))
        seats = list(q.get("experimenter_subroles") or []) + list(q.get("analyst_subroles") or [])
        for seat in seats:
            by_seat.setdefault(seat, []).append({"id": qid, "bare_question": bare})

    canonical = list(EXPERIMENTER_SUBROLES) + list(ANALYST_SUBROLES)
    ordered_seats = [s for s in canonical if s in by_seat] + [s for s in by_seat if s not in canonical]

    materials = list(state.get("materials") or [])
    study_dir = str(state.get("study_dir") or "").strip()
    if study_dir and study_dir not in materials:
        materials = [study_dir, *materials]
    mat_block = "\n".join(f"- {m}" for m in materials) if materials else "- (see study workspace materials)"

    total_seats = len(ordered_seats)
    packets: list[dict[str, Any]] = []
    for seat in ordered_seats:
        role = seat_to_role(seat)
        spec_path = subrole_spec_path(seat)
        assigned = by_seat[seat]
        qids = [item["id"] for item in assigned]
        qids_csv = ",".join(qids)
        jev_tag = f"[jev-routed: {role} | {seat} | heterogeneous n={max(total_seats, 4)}]"
        blind_tag = f"[grill-blind: round={round_num} role={role} subrole={seat} qids={qids_csv}]"

        q_sections = [f"### {item['id']}\n{item['bare_question']}" for item in assigned]
        prompt = (
            f"{jev_tag}\n"
            f"{blind_tag}\n"
            f"Model: inherit (Neon; Claude Code: opus/fable)\n"
            f"Subrole spec (open first): {spec_path}\n\n"
            f"You are serving as an independent double-blind grill panelist (`{seat}`).\n"
            f"Read the grounded materials and answer each bare question below generally in your own words "
            f"from first principles. You are intentionally given bare question stems only under the "
            f"double-blind protocol; give a direct, concrete position and concise rationale for every QID.\n\n"
            f"Grounded materials:\n{mat_block}\n\n"
            f"Questions:\n\n"
            + "\n\n".join(q_sections)
            + "\n\nReturn JSON mapping each QID to your concise answer: `{\"Q1\": \"...\", ...}`."
        )

        leaks = detect_blind_leak(prompt)
        if leaks:
            raise ValueError(f"Blind packet for seat `{seat}` failed leak check: {', '.join(leaks)}")

        packets.append(
            {
                "round": round_num,
                "seat": seat,
                "role": role,
                "subrole": seat,
                "qids": qids,
                "model_antigravity": "inherit",
                "model_claude_code": "opus",
                "spec_path": spec_path,
                "jev_tag": jev_tag,
                "grill_tag": blind_tag,
                "prompt": prompt,
            }
        )

    return {
        "round": round_num,
        "mode": mode,
        "seat_count": len(packets),
        "verified_leak_free": True,
        "packets": packets,
    }


def _md_cell(text: str) -> str:
    cleaned = re.sub(r"\s+", " ", (text or "").strip())
    return cleaned.replace("|", "\\|")


def _token_overlap(a: str, b: str) -> float:
    ta = _normalize_tokens(a)
    tb = _normalize_tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def render_reveal_markdown(state: dict[str, Any], round_num: int) -> str:
    r = ensure_round(state, round_num)
    questions = list(r.get("questions") or [])
    answers = r.get("answers") or {}
    drake_answers = r.get("drake_answers") or {}

    # Determine if any question has 3 experimenter seats
    has_exp3 = int(state.get("experimenter_n") or 2) >= 3 or any(
        len(q.get("experimenter_subroles") or []) >= 3 for q in questions
    )

    # Also support QIDs that have answers even if questions list was not populated via compile
    q_rows: list[dict[str, Any]] = list(questions)
    known_qids = {str(q["id"]) for q in q_rows}
    extra_qids = sorted((set(drake_answers.keys()) | set(answers.keys())) - known_qids)
    for eq in extra_qids:
        q_rows.append({"id": eq, "bare_question": eq, "experimenter_subroles": [], "analyst_subroles": []})

    headers = ["QID", "Question", "Drake", "Experimenter 1", "Experimenter 2"]
    if has_exp3:
        headers.append("Experimenter 3")
    headers.extend(["Analyst 1", "Analyst 2"])

    lines = [
        f"# Double-Blind Grill Reveal — Round {round_num}",
        "",
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(["---"] * len(headers)) + " |",
    ]

    divergence_notes: list[str] = []

    for q in q_rows:
        qid = str(q["id"])
        stem = str(q.get("bare_question") or q.get("question") or qid)
        d_ans = str(drake_answers.get(qid) or "").strip()
        q_ans = answers.get(qid) if isinstance(answers.get(qid), dict) else {}

        exp_seats = list(q.get("experimenter_subroles") or [])
        if not exp_seats:
            exp_seats = sorted(k for k in q_ans if k.startswith("experimenter"))
        ana_seats = list(q.get("analyst_subroles") or [])
        if not ana_seats:
            ana_seats = sorted(k for k in q_ans if k.startswith("analyst"))

        exp_slots = 3 if has_exp3 else 2
        row_cells = [qid, _md_cell(stem), _md_cell(d_ans or "*(no answer)*")]

        panel_texts: list[tuple[str, str]] = []
        missing_seats: list[str] = []

        for idx in range(exp_slots):
            if idx < len(exp_seats):
                seat = exp_seats[idx]
                ans = str(q_ans.get(seat) or "").strip()
                if ans:
                    panel_texts.append((seat, ans))
                    row_cells.append(_md_cell(f"**{seat}**: {ans}"))
                else:
                    missing_seats.append(seat)
                    row_cells.append(_md_cell(f"**{seat}**: *(pending)*"))
            else:
                row_cells.append("—")

        for idx in range(2):
            if idx < len(ana_seats):
                seat = ana_seats[idx]
                ans = str(q_ans.get(seat) or "").strip()
                if ans:
                    panel_texts.append((seat, ans))
                    row_cells.append(_md_cell(f"**{seat}**: {ans}"))
                else:
                    missing_seats.append(seat)
                    row_cells.append(_md_cell(f"**{seat}**: *(pending)*"))
            else:
                row_cells.append("—")

        lines.append("| " + " | ".join(row_cells) + " |")

        # Divergence summary entry
        overlaps = [
            (seat, round(_token_overlap(d_ans, ans), 2))
            for seat, ans in panel_texts
            if d_ans and ans
        ]
        if overlaps:
            low = [f"{seat} ({score:.2f})" for seat, score in overlaps if score < 0.25]
            high = [f"{seat} ({score:.2f})" for seat, score in overlaps if score >= 0.25]
            status = "divergent with " + ", ".join(low) if low else "aligned across panel"
            if high and low:
                status += f"; closer to {', '.join(high)}"
        else:
            status = "insufficient paired answers to compare"
        if missing_seats:
            status += f" (missing: {', '.join(missing_seats)})"
        divergence_notes.append(f"- **{qid}:** {status}")

    lines.extend(["", "## Divergence Summary", ""])
    lines.extend(divergence_notes or ["- (no questions recorded)"])
    lines.append("")
    return "\n".join(lines)


def get_status_dict(state: dict[str, Any] | None) -> dict[str, Any]:
    if not state or not state.get("active"):
        return {
            "active": False,
            "mode": str((state or {}).get("mode") or "none"),
            "study_dir": str((state or {}).get("study_dir") or ""),
            "current_round": int((state or {}).get("current_round") or 0),
            "experimenter_n": int((state or {}).get("experimenter_n") or 2),
            "questioner_seats_required": [],
            "questioners_dispatched": [],
            "compiled_questions": 0,
            "question_ids": [],
            "blind_seats_required": [],
            "blind_seats_dispatched": [],
            "asked_user": False,
            "drake_answered": False,
            "revealed": False,
        }
    k = int(state.get("current_round") or 1)
    r = ensure_round(state, k)
    q_dispatched = sorted({str(d.get("seat") or d.get("subrole") or d.get("role") or "") for d in r.get("questioners_dispatched") or [] if isinstance(d, dict)} - {""})
    b_dispatched = sorted({str(d.get("seat") or d.get("subrole") or d.get("role") or "") for d in r.get("blind_dispatched") or [] if isinstance(d, dict)} - {""})
    qs = r.get("questions") or []
    return {
        "active": True,
        "mode": str(state.get("mode") or "general"),
        "study_dir": str(state.get("study_dir") or ""),
        "current_round": k,
        "experimenter_n": int(state.get("experimenter_n") or 2),
        "questioner_seats_required": list(r.get("questioner_seats_required") or []),
        "questioners_dispatched": q_dispatched,
        "compiled_questions": len(qs),
        "question_ids": [str(q.get("id") or "") for q in qs],
        "blind_seats_required": list(r.get("blind_seats_required") or []),
        "blind_seats_dispatched": b_dispatched,
        "asked_user": bool(r.get("asked_user")),
        "drake_answered": bool(r.get("drake_answered") or r.get("drake_answers")),
        "revealed": bool(r.get("revealed")),
    }


# --- CLI command handlers ---


def _read_json_arg(path_or_dash: str) -> Any:
    if path_or_dash == "-":
        raw = sys.stdin.read()
    else:
        raw = Path(path_or_dash).expanduser().read_text(encoding="utf-8")
    return json.loads(raw)


def _format_briefs_markdown(title: str, briefs: list[dict[str, Any]]) -> str:
    lines = [f"# {title}", ""]
    for b in briefs:
        lines.append(f"## Seat: `{b['seat']}` (role=`{b['role']}`, model=Neon/`{b['model_antigravity']}`)")
        lines.append(f"- Spec: `{b['spec_path']}`")
        lines.append(f"- Tags: `{b['jev_tag']}` `{b['grill_tag']}`")
        lines.append("")
        lines.append("```text")
        lines.append(b["prompt"])
        lines.append("```")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def cmd_init(args: argparse.Namespace) -> int:
    state_path = Path(args.state).expanduser()
    exp_n = 3 if str(args.experimenter_n).lower() in {"3", "all"} else 2
    state = make_initial_state(
        mode=args.mode,
        topic=args.topic or "",
        materials=args.materials or [],
        experimenter_n=exp_n,
        study_dir=args.study_dir or "",
    )
    briefs = build_questioner_briefs(state, 1)
    save_state_atomic(state_path, state)

    out = {
        "state_path": str(state_path),
        "mode": state["mode"],
        "current_round": 1,
        "experimenter_n": exp_n,
        "questioner_briefs": briefs,
    }
    if args.format == "markdown":
        sys.stdout.write(_format_briefs_markdown(f"Grill Init — Round 1 ({state['mode']})", briefs))
    else:
        sys.stdout.write(json.dumps(out, indent=2) + "\n")
    return 0


def cmd_compile(args: argparse.Namespace) -> int:
    state_path = Path(args.state).expanduser()
    payload = _read_json_arg(args.questions_json)
    if isinstance(payload, dict) and isinstance(payload.get("questions"), list):
        raw_questions = payload["questions"]
    elif isinstance(payload, list):
        raw_questions = payload
    else:
        sys.stderr.write("Error: --questions-json must be a JSON list or {questions: [...]}\n")
        return 2

    def _op(st: dict[str, Any] | None) -> tuple[dict[str, Any], dict[str, Any]]:
        if st is None:
            st = make_initial_state(mode="general")
        rnum = int(args.round) if args.round is not None else int(st.get("current_round") or 1)
        summary = compile_round_questions(st, rnum, raw_questions)
        queue_path = state_path.parent / "GRILL_QUEUE.md"
        queue_path.parent.mkdir(parents=True, exist_ok=True)
        queue_path.write_text(render_queue_markdown(st, rnum), encoding="utf-8")
        summary["queue_path"] = str(queue_path)
        return st, summary

    summary = mutate_state(state_path, _op)
    sys.stdout.write(json.dumps(summary, indent=2) + "\n")
    return 0


def cmd_blind_packets(args: argparse.Namespace) -> int:
    state_path = Path(args.state).expanduser()
    st = load_state(state_path)
    if st is None:
        sys.stderr.write(f"Error: state file not found: {state_path}\n")
        return 2
    rnum = int(args.round) if args.round is not None else int(st.get("current_round") or 1)
    result = build_blind_packets(st, rnum)
    if args.format == "markdown":
        sys.stdout.write(_format_briefs_markdown(f"Double-Blind Panel Packets — Round {rnum}", result["packets"]))
    else:
        sys.stdout.write(json.dumps(result, indent=2) + "\n")
    return 0


def _parse_answers_batch(data: Any) -> list[tuple[str, str, str]]:
    records: list[tuple[str, str, str]] = []
    if isinstance(data, list):
        for item in data:
            if isinstance(item, dict):
                qid = str(item.get("qid") or item.get("id") or "").strip()
                seat = str(item.get("seat") or "").strip()
                ans = str(item.get("answer") or "").strip()
                if qid and seat:
                    records.append((qid, seat, ans))
    elif isinstance(data, dict):
        if "seat" in data and isinstance(data.get("answers"), dict):
            seat = str(data["seat"]).strip()
            for qid, ans in data["answers"].items():
                records.append((str(qid).strip(), seat, str(ans).strip()))
        else:
            for qid, seat_map in data.items():
                if isinstance(seat_map, dict):
                    for seat, ans in seat_map.items():
                        records.append((str(qid).strip(), str(seat).strip(), str(ans).strip()))
    return records


def cmd_record_answer(args: argparse.Namespace) -> int:
    state_path = Path(args.state).expanduser()
    records: list[tuple[str, str, str]] = []
    if args.answers_json:
        records.extend(_parse_answers_batch(_read_json_arg(args.answers_json)))
    if args.qid and args.seat:
        records.append((args.qid.strip(), args.seat.strip(), (args.answer or "").strip()))
    if not records:
        sys.stderr.write("Error: provide (--qid, --seat, --answer) or --answers-json\n")
        return 2

    def _op(st: dict[str, Any] | None) -> tuple[dict[str, Any], dict[str, Any]]:
        if st is None:
            st = make_initial_state(mode="microlab")
        rnum = int(args.round) if args.round is not None else int(st.get("current_round") or 1)
        r = ensure_round(st, rnum)
        for qid, seat, ans in records:
            if seat.lower() == "drake":
                r.setdefault("drake_answers", {})[qid] = ans
                r["drake_answered"] = True
            else:
                r.setdefault("answers", {}).setdefault(qid, {})[seat] = ans
        return st, {
            "round": rnum,
            "recorded": len(records),
            "drake_answered": bool(r.get("drake_answered")),
            "drake_qids": sorted((r.get("drake_answers") or {}).keys()),
        }

    summary = mutate_state(state_path, _op)
    sys.stdout.write(json.dumps(summary, indent=2) + "\n")
    return 0


def cmd_reveal(args: argparse.Namespace) -> int:
    state_path = Path(args.state).expanduser()
    st = load_state(state_path)
    if st is None:
        sys.stderr.write(f"Error: state file not found: {state_path}\n")
        return 2
    rnum = int(args.round) if args.round is not None else int(st.get("current_round") or 1)
    r = ensure_round(st, rnum)
    has_drake = bool(r.get("drake_answers")) or bool(r.get("drake_answered"))
    if not has_drake and not args.force:
        sys.stderr.write(
            f"Refusing to reveal round {rnum}: Drake has not recorded answers yet (double-blind invariant). "
            f"Record Drake's answers with `record-answer --seat drake` first, or pass --force.\n"
        )
        return 2

    md = render_reveal_markdown(st, rnum)
    reveal_path = state_path.parent / f"GRILL_REVEAL_R{rnum}.md"
    reveal_path.parent.mkdir(parents=True, exist_ok=True)
    reveal_path.write_text(md, encoding="utf-8")

    def _mark(cur: dict[str, Any] | None) -> tuple[dict[str, Any] | None, None]:
        if cur is None:
            return None, None
        ensure_round(cur, rnum)["revealed"] = True
        return cur, None

    mutate_state(state_path, _mark)
    sys.stdout.write(md)
    return 0


def cmd_next_round(args: argparse.Namespace) -> int:
    state_path = Path(args.state).expanduser()

    def _op(st: dict[str, Any] | None) -> tuple[dict[str, Any], dict[str, Any]]:
        if st is None:
            raise FileNotFoundError(f"state file not found: {state_path}")
        new_round = int(st.get("current_round") or 1) + 1
        st["current_round"] = new_round
        mode = str(st.get("mode") or "general")
        exp_n = int(st.get("experimenter_n") or 2)
        topic = args.topic or str(st.get("topic") or "")
        if mode == "microlab":
            q_seats = select_questioner_subroles(
                f"{topic} {' '.join(st.get('materials') or [])} {st.get('study_dir', '')}",
                experimenter_n=exp_n,
            )
        else:
            q_seats = [GENERAL_QUESTIONER_SUBROLE]
        st.setdefault("rounds", {})[str(new_round)] = make_empty_round(
            new_round, topic=topic, questioner_seats=q_seats
        )
        briefs = build_questioner_briefs(st, new_round)
        return st, {
            "state_path": str(state_path),
            "mode": mode,
            "current_round": new_round,
            "questioner_briefs": briefs,
        }

    try:
        out = mutate_state(state_path, _op)
    except FileNotFoundError as exc:
        sys.stderr.write(f"Error: {exc}\n")
        return 2

    if args.format == "markdown":
        sys.stdout.write(
            _format_briefs_markdown(
                f"Grill Next Round — Round {out['current_round']} ({out['mode']})",
                out["questioner_briefs"],
            )
        )
    else:
        sys.stdout.write(json.dumps(out, indent=2) + "\n")
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    state_path = Path(args.state).expanduser()
    st = load_state(state_path)
    sys.stdout.write(json.dumps(get_status_dict(st), indent=2) + "\n")
    return 0


def cmd_reset(args: argparse.Namespace) -> int:
    state_path = Path(args.state).expanduser()
    inactive = {
        "version": SCHEMA_VERSION,
        "active": False,
        "mode": "none",
        "study_dir": "",
        "topic": "",
        "materials": [],
        "experimenter_n": 2,
        "current_round": 0,
        "created_at": utc_now_iso(),
        "updated_at": utc_now_iso(),
        "rounds": {},
    }
    save_state_atomic(state_path, inactive)
    sys.stdout.write(json.dumps({"state_path": str(state_path), "active": False, "reset": True}, indent=2) + "\n")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Multi-agent double-blind grill panel CLI")
    sub = p.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init", help="Initialize grill state and emit round-1 Neon questioner briefs")
    p_init.add_argument("--state", required=True, help="Path to grill_state.json")
    p_init.add_argument("--mode", required=True, choices=["general", "microlab"])
    p_init.add_argument("--topic", default="", help="Grill topic or prompt summary")
    p_init.add_argument("--materials", nargs="*", default=[], help="Grounded file/directory paths")
    p_init.add_argument("--experimenter-n", default="2", choices=["2", "3", "all"], help="Experimenter subrole count")
    p_init.add_argument("--study-dir", default="", help="Microlab study directory path")
    p_init.add_argument("--format", default="json", choices=["json", "markdown"])
    p_init.set_defaults(func=cmd_init)

    p_comp = sub.add_parser("compile", help="Compile, deduplicate, classify, and route questions")
    p_comp.add_argument("--state", required=True)
    p_comp.add_argument("--round", type=int, default=None)
    p_comp.add_argument("--questions-json", required=True, help="JSON file path or - for stdin")
    p_comp.set_defaults(func=cmd_compile)

    p_blind = sub.add_parser("blind-packets", help="Generate leak-free blind answering dispatch briefs")
    p_blind.add_argument("--state", required=True)
    p_blind.add_argument("--round", type=int, default=None)
    p_blind.add_argument("--format", default="json", choices=["json", "markdown"])
    p_blind.set_defaults(func=cmd_blind_packets)

    p_rec = sub.add_parser("record-answer", help="Record blind panelist or Drake answer(s)")
    p_rec.add_argument("--state", required=True)
    p_rec.add_argument("--round", type=int, default=None)
    p_rec.add_argument("--qid", default="")
    p_rec.add_argument("--seat", default="")
    p_rec.add_argument("--answer", default="")
    p_rec.add_argument("--answers-json", default="", help="Batch answers JSON file or - for stdin")
    p_rec.set_defaults(func=cmd_record_answer)

    p_rev = sub.add_parser("reveal", help="Render double-blind side-by-side comparison table")
    p_rev.add_argument("--state", required=True)
    p_rev.add_argument("--round", type=int, default=None)
    p_rev.add_argument("--force", action="store_true", help="Reveal even if Drake has not answered")
    p_rev.set_defaults(func=cmd_reveal)

    p_next = sub.add_parser("next-round", help="Advance to round k+1 and emit fresh Neon questioner briefs")
    p_next.add_argument("--state", required=True)
    p_next.add_argument("--topic", default="")
    p_next.add_argument("--format", default="json", choices=["json", "markdown"])
    p_next.set_defaults(func=cmd_next_round)

    p_st = sub.add_parser("status", help="Show grill panel status JSON")
    p_st.add_argument("--state", required=True)
    p_st.set_defaults(func=cmd_status)

    p_rst = sub.add_parser("reset", help="Deactivate and reset grill state")
    p_rst.add_argument("--state", required=True)
    p_rst.set_defaults(func=cmd_reset)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
