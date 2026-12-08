#!/usr/bin/env python3
"""Ad-hoc role, sub-role, and team router backed by TypeSafe's Jev classifier.

Usage:
    ~/.claude/bin/jev-route "<request>" [--n N]
    TYPESAFE_API_KEY=... ~/.claude/bin/jev-route.py "<request>" [--n N] [--timeout 5]
    ~/.claude/bin/jev-route.py --table

Returns strict JSON:
    {
      "source": "jev" | "fallback",
      "model": "jev-1.14.0",
      "latency_ms": 180,
      "role": "analyst",
      "subroles": ["analyst-objective", "analyst-measure", "analyst-fit-check"],
      "mode": "heterogeneous",
      "n": 3,
      "comms_protocol": "blind-commit-then-1-round-comms",
      "reason": ""
    }

Keeps role/sub-role catalogs out of the calling agent's context window. When Jev
is unreachable, unconfigured, or exceeds timeout_s (default 5s per microlab SPEC 7),
falls back deterministically without failing.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

DEFAULT_URL = "https://api.typesafe.ai/v1/systemone"
DEFAULT_MODEL = "jev-1.14.0"
DEFAULT_TIMEOUT_S = 5.0
KEY_ENV = "TYPESAFE_API_KEY"
DEFAULT_SHADOW_LOG_PATH = os.path.expanduser(
    "~/Desktop/experiments/2026-12-07-comms-plan-grill-routing/shadow_log/jev5q_shadow.jsonl"
)

SECRET_TOKEN_RX = re.compile(
    r"\b(?:sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|xox[baprs]-[A-Za-z0-9-]{10,}|AKIA[0-9A-Z]{16})\b"
)

ROLE_CRITERIA = {
    "analyst": "Data analysis, statistical inference (IID, MoM, MLE, CIs), probability modeling, causal inference, regression, forecasting, queuing/simulation, defining/auditing study loss and objective formulas, or post-close causal attribution of why a closed/read-out experiment succeeded, failed, or was cut (use analyst even when asked to run blind analysts to audit an objective/loss or run post-close attribution).",
    "ml": "Training, tuning, evaluating, or diagnosing a predictive ML model that must generalize to future data (tabular, pretrained/LoRA, conformal intervals, shift).",
    "experimenter": "Designing, sizing, running, reading out, or running a post-close methodology postmortem on a randomized experiment, A/B test, prompt/model trial, or microlab compare/estimate study with a null arm.",
    "builder": "Implementing a GitHub ticket, writing code and tests, or refactoring in a repository worktree (Rust, Python, TypeScript/JavaScript).",
    "reviewer": "Reviewing a PR/diff/repo for defects, opening and queueing a PR, or running a session retrospective without editing code.",
    "engineer": "Simplifying, deleting unnecessary steps, or cutting cycle time from a spec, workflow, role file, or process.",
    "scout": "Read-only sizing of tickets before a build wave: tier, write_set, verify_command, and missed dependency edges.",
    "recon": "Fast read-only broad codebase or file sweep returning grounded counts, paths, and conclusions.",
    "finder": "Public web search or web lookup for external docs, papers, APIs, or current facts (Carbon/Sonnet tier; zero disk/vault access).",
    "verify": "Adversarial re-derivation of a producer's claim, PR check, measurement, or worker report from scratch ignoring producer evidence (only when no specific role like analyst or experimenter was named).",
    "none": "None of the specialized roles fit; handle directly in the main session.",
}

SUBROLE_CRITERIA = {
    "analyst-objective": "Write the study score/loss formula, symbol table, and sizing formula before reading data.",
    "analyst-measure": "Estimate a world quantity (noise s2/w2, base rate, label error, cost ratio) with an interval.",
    "analyst-fit-check": "Test whether a proposed model/loss form fits the data using a pre-registered failure check.",
    "analyst-attribution": "Post-close / post-readout blind causal attribution of why a completed, closed, cut, dropped, archived, or superseded Microlab experiment succeeded or failed using the 16 canonical ledger taxonomy codes (H1-P1), citing evidence paths, sample sizes, effect sizes, and costs for downstream SUMMARY.md and ledger.py upsert (never pre-CP-3).",
    "ml-tune": "Choose a grid of settings, indifference margin, and tie rule against a frozen loss.",
    "ml-fit": "Train a predictive model (linear -> trees -> neural/pretrained) on the explore/train split only.",
    "ml-evaluate": "Own held-out splits, leak checks, calibration/intervals, and scoring a model it did not train.",
    "experimenter-design": "Own pre-run experimental protocol: decision served, arms, control, mandatory null arm (Q66), A/A noise pair, randomization unit, pairing/blocking/CUPED, scale, MDE/power/sample size, and frozen stopping/verdict rules.",
    "experimenter-instrument": "Own measurement apparatus independence: benchmark/repo sourcing and contamination/cutoff audit (source-check), audited label sets with double-blind kappa (label-set), mutant-checked scorers, and sealed holdouts (scorer-build).",
    "experimenter-readout": "Own fresh-context preflight audit (env-review.json SPEC 11a) and frozen-rule readout/inference: IID/cluster/time-drift, SRM (p < 0.001), A/A noise band, TOST equivalence (cut vs unresolved), Holm/BH-FDR, planted-score checks, and scorer-first anchor-failure diagnosis.",
    "experimenter-postmortem": "Post-close / post-readout blind experimental-design and methodology postmortem of a completed, closed, cut, dropped, archived, or superseded Microlab study: audit hypothesis, variable/constraint boundaries, controls/blinding, instrumentation, power/MDE sizing, pre-registered decision rule, and cost-efficiency against the 16 ledger taxonomy codes (H1-P1) to extract reusable design lessons (never pre-CP-3).",
    "builder-model": "Define domain algebra, closed ADTs, invariant-enforcing constructors, summary monoids, effect ADTs, and schema evolution.",
    "builder-core": "Implement referentially transparent pure core logic, step(state, event) transitions, 2-caller abstractions, and single-pass fusion.",
    "builder-edge": "Implement deep public interfaces, untrusted boundary parsing, effect ADT interpretation, bracketed resource safety, and crash-safe persistence.",
    "builder-verify": "Write mock-free literal core tests, algebraic law / Proved finite-domain checks, 1-worker deadlock tests, and benchmark gates.",
    "builder-rust": "Build or refactor Rust code with clippy/cargo checks (Tier 2 overlay).",
    "builder-python": "Build or refactor Python code with ruff/pytest checks (Tier 2 overlay).",
    "builder-ts-js": "Build or refactor TypeScript or JavaScript code with ESLint checks (Tier 2 overlay).",
    "reviewer-model": "Audit domain algebra, closed ADTs, smart constructors, summary monoids, effect ADTs, and persisted/wire schema evolution.",
    "reviewer-core": "Audit referential transparency, pure step(state, event) transitions, parametricity, stack safety, sequencing/fusion, and APOSD cohesion.",
    "reviewer-edge": "Audit deep interfaces, boundary parsing, effect interpretation, D8 error boundaries, resource/concurrency/persistence safety, security checklist, and FFI seams.",
    "reviewer-verify": "Audit test integrity/anti-gaming, mock-free literal core tests, effect-interpreter tests, algebraic laws, 1-worker deadlock/cleanup checks, D9 benchmarks, and comment hygiene.",
    "reviewer-spec": "Audit diff adherence strictly against the branch blueprint or multi-box ticket Done-when criteria without mixing design/style smells.",
    "reviewer-rust": "Audit Rust semantic ownership, cancellation safety, serde DTO boundaries, and unsafe soundness without repeating Tier 0 lints (Tier 2 overlay).",
    "reviewer-python": "Audit Python semantic immutability, typing discipline, C-extension boundaries, asyncio TaskGroup, and test hygiene without repeating Tier 0 lints (Tier 2 overlay).",
    "reviewer-ts-js": "Audit TypeScript/JavaScript semantic narrowing, async backpressure, Map serialization, ESM/CJS hygiene, and plain-JS safety without repeating Tier 0 lints (Tier 2 overlay).",
    "none": "Use the top-level role directly without a narrower sub-role.",
}

MODE_CRITERIA = {
    "single": "One focused specialist is sufficient; no multi-agent panel or parallel synthesis is needed.",
    "homogeneous": "Run N identical independent blind agents of ONE role or ONE same subtype (e.g., 3x analyst-measure, 3x ml-evaluate, or 3x experimenter) on the SAME prompt then synthesize (Parallel Synthesis) for high-variance single-objective judgment, PR defect hunting, or spec auditing.",
    "heterogeneous": "Run N DIFFERENT complementary subtypes on orthogonal slices or epistemic duties (e.g., analyst-objective + analyst-measure + analyst-fit-check, experimenter-design/instrument/readout, post-close analyst-attribution + experimenter-postmortem, Set B+ builder-model/core/edge/verify, PR-adaptive reviewer-model/core/edge/verify/spec, or analyst + ml + experimenter).",
}

BUILDER_LANGUAGE_OVERLAYS = {"builder-rust", "builder-python", "builder-ts-js"}
REVIEWER_LANGUAGE_OVERLAYS = {"reviewer-rust", "reviewer-python", "reviewer-ts-js"}
TIER2_LANGUAGE_OVERLAYS = BUILDER_LANGUAGE_OVERLAYS | REVIEWER_LANGUAGE_OVERLAYS
POST_CLOSE_SUBROLES = {"analyst-attribution", "experimenter-postmortem"}

TEAM_SIZE_CRITERIA = {
    "1": "Single agent (routine, tiny <150 LOC single-layer PR, or focused task).",
    "2": "Two agents (e.g., analyst + experimenter handoff, builder + adversarial verifier, or 2-surface PR review).",
    "3": "Three agents (standard Parallel Synthesis panel, 3-part epistemic split, or 3-surface PR review).",
    "4": "Four agents (Set B+ 4-seat builder split or 4-surface PR review).",
    "5": "Five agents (full Set B+ reviewer split: model, core, edge, verify + orthogonal spec).",
}

HETEROGENEOUS_SETS = {
    "analyst": ["analyst-objective", "analyst-measure", "analyst-fit-check"],
    "ml": ["ml-tune", "ml-fit", "ml-evaluate"],
    "experimenter": ["experimenter-design", "experimenter-instrument", "experimenter-readout"],
    "builder": ["builder-model", "builder-core", "builder-edge", "builder-verify"],
    "reviewer": ["reviewer-model", "reviewer-core", "reviewer-edge", "reviewer-verify", "reviewer-spec"],
    "engineer": ["engineer", "analyst", "verify"],
    "post-close": ["analyst-attribution", "experimenter-postmortem", "verify"],
}

QUESTIONS = {
    "role": {
        "type": "choice",
        "instructions": "Pick the primary top-level agent role for this request.",
        "criteria": ROLE_CRITERIA,
    },
    "subrole": {
        "type": "choice",
        "instructions": "Pick the narrowest specialist sub-role if one clearly fits, else none.",
        "criteria": SUBROLE_CRITERIA,
    },
    "mode": {
        "type": "choice",
        "instructions": "Choose single, homogeneous (N identical blind agents + synthesizer), or heterogeneous (distinct complementary sub-roles).",
        "criteria": MODE_CRITERIA,
    },
    "team_size": {
        "type": "choice",
        "instructions": "Pick the team size (1, 2, 3, 4, or 5). Use 1 unless the request asks for a panel/team or clearly benefits from parallel synthesis or epistemic separation (4 for Set B+ builder split; PR-adaptive 1-5 for reviewer split).",
        "criteria": TEAM_SIZE_CRITERIA,
    },
}

SESSION_PHASE_CRITERIA = {
    "grill": (
        "User asks to plan, design, architect, spec, scope, brainstorm, grill, "
        "compare approaches, or outlines a multi-step goal with unsettled decisions "
        "(including /plan or 'let us plan ...')."
    ),
    "execute": (
        "User requests concrete execution against an already-frozen GOAL.md, "
        "verified ticket/blueprint, explicit CLI/lab stage, or narrow bugfix with "
        "unambiguous acceptance criteria."
    ),
    "direct_qa": (
        "Single-turn factual question, file/status lookup, count, or explanation "
        "requiring neither a grilling session nor multi-seat execution."
    ),
}

SESSION_PHASE_QUESTION = {
    "type": "choice",
    "instructions": (
        "Classify whether this request needs an interactive grilling/scoping session "
        "before execution, is ready to execute immediately against settled requirements, "
        "or is a direct single-turn Q&A/lookup."
    ),
    "criteria": SESSION_PHASE_CRITERIA,
}


def _shadow_5q_enabled() -> bool:
    raw = os.environ.get("JEV_SHADOW_5Q")
    if raw is not None and raw.strip() != "":
        return raw.strip().lower() not in {"0", "false", "no", "off"}
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return False
    return True


def _detect_caller(request_text: str) -> str:
    env_caller = os.environ.get("JEV_CALLER", "").strip()
    if env_caller == "subagent_hook":
        return "subagent_hook"
    if env_caller:
        return env_caller
    try:
        proc = subprocess.run(
            ["ps", "-o", "args=", "-p", str(os.getppid())],
            capture_output=True,
            text=True,
            timeout=0.5,
            check=False,
        )
        if proc.returncode == 0 and "jev_router_hook" in (proc.stdout or ""):
            return "subagent_hook"
    except Exception:
        pass
    if re.search(r"^(?:\[Message\]\s+timestamp=|SUB-GOAL\s*\(SG-\d+\))", (request_text or "").lstrip()):
        return "subagent_hook"
    return "user_cli"


def _append_shadow_log(
    *,
    request_text: str,
    out: dict,
    session_phase: str | None,
) -> None:
    try:
        if out.get("source") != "jev":
            return
        if has_secret(request_text):
            return
        env_log_path = os.environ.get("JEV_SHADOW_LOG_PATH", "").strip()
        if os.environ.get("PYTEST_CURRENT_TEST") and not env_log_path:
            return
        log_path = os.path.expanduser(env_log_path or DEFAULT_SHADOW_LOG_PATH)
        parent_dir = os.path.dirname(log_path)
        if parent_dir:
            os.makedirs(parent_dir, exist_ok=True)
        collapsed = re.sub(r"\s+", " ", request_text or "").strip()[:240]
        record = {
            "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "prompt_sha256": hashlib.sha256((request_text or "").encode("utf-8", "replace")).hexdigest(),
            "prompt_preview": collapsed,
            "prompt_len": len(request_text or ""),
            "session_phase": session_phase,
            "role": out.get("role"),
            "subroles": out.get("subroles"),
            "mode": out.get("mode"),
            "n": out.get("n"),
            "model": out.get("model"),
            "latency_ms": out.get("latency_ms"),
            "source": out.get("source"),
            "caller": _detect_caller(request_text),
        }
        line = (json.dumps(record, separators=(",", ":"), ensure_ascii=False) + "\n").encode("utf-8")
        fd = os.open(log_path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
        try:
            os.write(fd, line)
        finally:
            os.close(fd)
    except Exception:
        pass


def has_secret(text: str) -> bool:
    return bool(SECRET_TOKEN_RX.search(text or ""))


def post_jev(url: str, key: str, body: dict, timeout_s: float) -> tuple[int, str]:
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {key}",
            "Content-Type": "application/json",
            "User-Agent": "drake-jev-route/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            return resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read().decode("utf-8", "replace")


def _classify_post_close_signals(request_text: str) -> tuple[bool, bool, bool]:
    """Return (is_attribution, is_postmortem, is_post_close) signals from request_text."""
    low = (request_text or "").lower()
    is_attribution = any(
        w in low
        for w in (
            "analyst-attribution",
            "causal attribution",
            "attribution",
            "ledger taxonomy",
            "taxonomy code",
            "ledger.py",
            "experiment-ledger",
        )
    )
    is_postmortem = any(
        w in low
        for w in (
            "experimenter-postmortem",
            "postmortem",
            "post-mortem",
            "methodology postmortem",
            "design postmortem",
            "reusable design lessons",
            "design lessons",
            "in hindsight",
        )
    )
    is_post_close = any(w in low for w in ("post-close", "post close", "post-readout", "post readout"))
    return is_attribution, is_postmortem, is_post_close


def fallback_route(request_text: str, explicit_n: int | None = None, reason: str = "") -> dict:
    low = request_text.lower()
    is_attribution, is_postmortem, is_post_close = _classify_post_close_signals(request_text)
    post_close_pair = is_attribution and is_postmortem

    if is_attribution and not is_postmortem:
        role = "analyst"
    elif is_postmortem and not is_attribution:
        role = "experimenter"
    elif post_close_pair:
        role = "experimenter" if ("experimenter" in low and "analyst" not in low) else "analyst"
    elif any(w in low for w in ("a/b", "experiment", "null arm", "microlab", "study.toml", "power", "verdict", "env-review", "a/a", "scorer", "label set", "label-set", "source-check", "scorer-build", "check_scorer", "planted-score", "planted score", "anchor failure", "anchor-failure", "contamination")) or re.search(r"\b(?:srm|tost|cuped|mde)\b", low):
        role = "experimenter"
    elif any(w in low for w in ("train", "fine-tune", "lora", "xgboost", "classifier", "conformal", "generalization", "hyperparameter", "grid")):
        role = "ml"
    elif any(w in low for w in ("iid", "mle", "method of moments", "regression", "causal", "probability", "gaussian", "distribution", "statistic", "dataset", "loss formula", "noise")):
        role = "analyst"
    elif any(w in low for w in ("review pr", "pr review", "code review", "review this", "review diff", "reviewer", "defect", "queue pr")):
        role = "reviewer"
    elif any(w in low for w in ("simplify", "cut steps", "reduce", "cycle time")):
        role = "engineer"
    elif any(w in low for w in ("finder", "web search", "web lookup", "search the web", "webfetch", "websearch", "look up online", "public web", "find online")):
        role = "finder"
    elif any(w in low for w in ("size tickets", "write_set", "tier")):
        role = "scout"
    elif any(w in low for w in ("verify", "re-derive", "adversarial", "attack the claim")):
        role = "verify"
    elif any(w in low for w in ("sweep", "grep", "count files", "recon")):
        role = "recon"
    elif any(w in low for w in ("ticket", "implement", "build", "refactor", "rust", "python", "typescript", "javascript", "adt", "smart constructor", "transducer")):
        role = "builder"
    else:
        role = "none"

    asks_panel = bool(re.search(r"\b(panel|team|swarm|synthesis|comms|groupchat|pair|two|three|four|five|set\s+b\+?)\b|\b[2345](?:\s+|-)", low))
    asks_diff = any(w in low for w in ("different", "heterogeneous", "split", "objective and measure", "analyst and ml", "pipeline", "set b", "model, core", "distinct", "adaptive"))

    overlays: list[str] = []
    if role in ("builder", "reviewer"):
        prefix = role
        if "rust" in low or ".rs" in low:
            overlays.append(f"{prefix}-rust")
        if "python" in low or ".py" in low:
            overlays.append(f"{prefix}-python")
        if any(w in low for w in ("typescript", "javascript", ".ts", ".js")):
            overlays.append(f"{prefix}-ts-js")

    subrole = "none"
    selected_subroles: list[str] = []
    if post_close_pair:
        subrole = "experimenter-postmortem" if role == "experimenter" else "analyst-attribution"
        asks_diff = True
    elif is_post_close and asks_diff and role in ("analyst", "experimenter") and not is_attribution and not is_postmortem:
        subrole = "experimenter-postmortem" if role == "experimenter" else "analyst-attribution"
    elif role == "analyst":
        if is_attribution:
            subrole = "analyst-attribution"
        elif any(w in low for w in ("loss", "objective", "formula", "scoring")):
            subrole = "analyst-objective"
        elif any(w in low for w in ("fit check", "residual", "misspecified", "does not fit")):
            subrole = "analyst-fit-check"
        elif any(w in low for w in ("measure", "estimate", "noise", "base rate", "mle", "mom")):
            subrole = "analyst-measure"
    elif role == "ml":
        if any(w in low for w in ("grid", "tune", "threshold", "hyperparameter")):
            subrole = "ml-tune"
        elif any(w in low for w in ("evaluate", "held-out", "leak", "calibration", "conformal")):
            subrole = "ml-evaluate"
        elif any(w in low for w in ("train", "fit", "lora")):
            subrole = "ml-fit"
    elif role == "experimenter":
        if is_postmortem:
            subrole = "experimenter-postmortem"
        else:
            if any(w in low for w in ("design", "null arm", "stopping", "randomiz", "scale-pick", "study-design", "experiment-design", "experimenter-design")) or re.search(r"\b(?:arms?|null|mde|power|cuped)\b|a/a", low):
                selected_subroles.append("experimenter-design")
            if any(w in low for w in ("instrument", "scorer", "label", "contamination", "benchmark", "cutoff", "kappa", "mutant", "holdout", "source-check", "label-set", "scorer-build", "check_scorer", "experimenter-instrument")):
                selected_subroles.append("experimenter-instrument")
            if any(w in low for w in ("readout", "env-review", "p-value", "p value", "anchor", "planted", "multiplicity", "time-drift", "preflight", "experimenter-readout")) or re.search(r"\b(?:srm|tost|iid|holm|fdr)\b|\bverdict\b(?!\s+rule)", low):
                selected_subroles.append("experimenter-readout")

            if len(selected_subroles) == 1 and not asks_diff:
                subrole = selected_subroles[0]
            elif len(selected_subroles) >= 2:
                asks_diff = True
    elif role == "builder":
        if asks_diff:
            subrole = "none"
        elif any(w in low for w in ("domain algebra", "closed adt", "smart constructor", "summary monoid", "schema evolution", "builder-model")):
            subrole = "builder-model"
        elif any(w in low for w in ("referential transparency", "step(state", "single-pass fusion", "pull transducer", "builder-core")):
            subrole = "builder-core"
        elif any(w in low for w in ("boundary parsing", "effect interpreter", "bracketed resource", "crash-safe persistence", "builder-edge")):
            subrole = "builder-edge"
        elif any(w in low for w in ("mock-free", "algebraic law", "1-worker", "shrinking generator", "builder-verify")):
            subrole = "builder-verify"
        elif len(overlays) == 1:
            subrole = overlays[0]
    elif role == "reviewer":
        if any(w in low for w in ("schema", "adt", "monoid", "smart constructor", "domain algebra", "reviewer-model")):
            selected_subroles.append("reviewer-model")
        if any(w in low for w in ("referential transparency", "pure core", "step(state", "fusion", "transducer", "cohesion", "aposd", "reviewer-core")):
            selected_subroles.append("reviewer-core")
        if any(w in low for w in ("edge", "boundary", "persistence", "concurrency", "async", "auth", "secret", "ffi", "d8", "reviewer-edge")):
            selected_subroles.append("reviewer-edge")
        if any(w in low for w in ("test", "law", "deadlock", "benchmark", "anti-gaming", "comment hygiene", "reviewer-verify")):
            selected_subroles.append("reviewer-verify")
        if any(w in low for w in ("blueprint", "done when", "spec adherence", "scope creep", "reviewer-spec")):
            selected_subroles.append("reviewer-spec")

        if len(selected_subroles) == 1 and not asks_panel and not asks_diff:
            subrole = selected_subroles[0]
        elif len(selected_subroles) >= 2:
            asks_diff = True
        elif not asks_diff and not asks_panel and len(overlays) == 1:
            subrole = overlays[0]

    if explicit_n is not None and explicit_n > 1:
        n = explicit_n
        mode = "heterogeneous" if asks_diff else "homogeneous"
    elif post_close_pair and explicit_n is None and not re.search(r"\b(?:five|four|three|two|pair)\b|\b[2345](?:\s+|-)", low):
        n = 2
        mode = "heterogeneous"
    elif role in ("reviewer", "experimenter") and len(selected_subroles) >= 2 and not re.search(r"\b(?:five|four|three|two|pair)\b|\b[2345](?:\s+|-)", low):
        n = len(selected_subroles)
        mode = "heterogeneous"
    elif asks_panel or post_close_pair or (role in ("reviewer", "experimenter") and asks_diff):
        if re.search(r"\bfive\b|\b5(?:\s+|-)", low):
            n = 5
        elif (role in ("builder", "reviewer") and asks_diff and not re.search(r"\b(?:two|three|pair)\b|\b[23](?:\s+|-)", low)) or re.search(r"\b(?:four|set\s+b\+?)\b|\b4(?:\s+|-)", low):
            n = 5 if (role == "reviewer" and "spec" in low) else 4
        elif re.search(r"\b(?:two|pair)\b|\b2(?:\s+|-)", low):
            n = 2
        else:
            n = 3
        mode = "heterogeneous" if asks_diff else "homogeneous"
    else:
        n = 1
        mode = "single"

    return build_output(
        source="fallback",
        model=DEFAULT_MODEL,
        latency_ms=0,
        role=role,
        subrole=subrole,
        mode=mode,
        n=n,
        overlays=overlays if (role in ("builder", "reviewer") and (mode == "heterogeneous" or (subrole != "none" and subrole not in TIER2_LANGUAGE_OVERLAYS))) else [],
        selected_subroles=selected_subroles if (role in ("reviewer", "experimenter") and mode == "heterogeneous" and len(selected_subroles) >= 2) else None,
        reason=reason,
        request_text=request_text,
    )


def build_output(
    *,
    source: str,
    model: str,
    latency_ms: int,
    role: str,
    subrole: str,
    mode: str,
    n: int,
    overlays: list[str] | None = None,
    selected_subroles: list[str] | None = None,
    reason: str = "",
    request_text: str = "",
) -> dict:
    raw_subrole = subrole
    is_cross_role_post_close = (
        role in ("analyst", "experimenter") and raw_subrole in POST_CLOSE_SUBROLES
    )
    # Enforce role <-> subrole ownership so an independent Jev subrole pick cannot contradict role,
    # while preserving post-close subroles across analyst/experimenter.
    if subrole != "none" and not subrole.startswith(f"{role}-") and not is_cross_role_post_close:
        subrole = "none"

    is_attribution, is_postmortem, is_post_close = _classify_post_close_signals(request_text)
    has_post_close_signal = is_attribution or is_postmortem or is_post_close

    active_overlays = list(overlays or [])
    if n <= 1:
        mode = "single"
        if is_cross_role_post_close:
            role = subrole.split("-", 1)[0]
        subroles = [subrole] if subrole != "none" else ([role] if role != "none" else [])
        comms_protocol = "direct"
    elif mode == "heterogeneous":
        if selected_subroles:
            pool = list(selected_subroles)
        elif subrole in POST_CLOSE_SUBROLES:
            pool = list(HETEROGENEOUS_SETS["post-close"])
        elif has_post_close_signal and role in ("analyst", "experimenter"):
            pool = list(HETEROGENEOUS_SETS["post-close"])
            subrole = "none"
        else:
            pool = list(HETEROGENEOUS_SETS.get(role, [role, "recon", "verify"]))
        if subrole in TIER2_LANGUAGE_OVERLAYS and role in ("builder", "reviewer"):
            if subrole not in active_overlays:
                active_overlays.append(subrole)
        elif subrole != "none" and subrole not in pool:
            pool.insert(0, subrole)
        subroles = pool[:n]
        n = len(subroles)
        comms_protocol = "blind-commit-then-evidence-gated-union" if role == "reviewer" else "blind-commit-then-1-round-comms"
    else:
        mode = "homogeneous"
        if is_cross_role_post_close:
            role = subrole.split("-", 1)[0]
        unit = subrole if subrole != "none" else role
        subroles = [unit] if unit != "none" else []
        comms_protocol = "blind-parallel-then-synthesize"

    out = {
        "source": source,
        "model": model,
        "latency_ms": latency_ms,
        "role": role,
        "subroles": subroles,
        "mode": mode,
        "n": n,
        "comms_protocol": comms_protocol,
        "reason": reason,
    }
    if active_overlays:
        out["overlays"] = sorted(set(active_overlays))
    return out


def route_request(
    request_text: str,
    *,
    explicit_n: int | None = None,
    url: str = DEFAULT_URL,
    model: str = DEFAULT_MODEL,
    timeout_s: float = DEFAULT_TIMEOUT_S,
    post=post_jev,
    api_key: str | None = None,
) -> dict:
    if has_secret(request_text):
        return fallback_route(request_text, explicit_n, reason="secret_withheld")
    key = api_key if api_key is not None else os.environ.get(KEY_ENV, "")
    if not key:
        return fallback_route(request_text, explicit_n, reason="not_configured")

    shadow_enabled = _shadow_5q_enabled()
    questions = {**QUESTIONS, "session_phase": SESSION_PHASE_QUESTION} if shadow_enabled else QUESTIONS
    body = {
        "state": request_text,
        "model": model,
        "questions": questions,
    }
    t0 = time.monotonic()
    try:
        status, raw = post(url, key, body, timeout_s)
    except (OSError, urllib.error.URLError, ValueError) as exc:
        return fallback_route(request_text, explicit_n, reason=f"call_failed:{type(exc).__name__}")
    latency_ms = int((time.monotonic() - t0) * 1000)

    if status != 200:
        return fallback_route(request_text, explicit_n, reason=f"http_{status}")
    try:
        payload = json.loads(raw)
        answers = payload["answers"]
        role = answers["role"]["choice"]
        subrole = answers["subrole"]["choice"]
        mode = answers["mode"]["choice"]
        size_choice = answers["team_size"]["choice"]
        if role not in ROLE_CRITERIA or subrole not in SUBROLE_CRITERIA or mode not in MODE_CRITERIA or size_choice not in TEAM_SIZE_CRITERIA:
            raise ValueError("unknown choice in Jev reply")
        n = explicit_n if explicit_n is not None else int(size_choice)
    except (ValueError, KeyError, TypeError) as exc:
        return fallback_route(request_text, explicit_n, reason=f"bad_reply:{type(exc).__name__}")

    session_phase: str | None = None
    if shadow_enabled:
        sp_entry = answers.get("session_phase")
        if isinstance(sp_entry, dict):
            sp_choice = sp_entry.get("choice")
            if sp_choice in SESSION_PHASE_CRITERIA:
                session_phase = sp_choice

    out = build_output(
        source="jev",
        model=payload.get("model") or model,
        latency_ms=latency_ms,
        role=role,
        subrole=subrole,
        mode=mode,
        n=n,
        reason="",
        request_text=request_text,
    )
    if shadow_enabled:
        _append_shadow_log(
            request_text=request_text,
            out=out,
            session_phase=session_phase,
        )
    return out


def print_table() -> None:
    print("Roles:")
    for k, v in ROLE_CRITERIA.items():
        print(f"  - {k}: {v}")
    print("\nSub-roles:")
    for k, v in SUBROLE_CRITERIA.items():
        print(f"  - {k}: {v}")
    print("\nModes:")
    for k, v in MODE_CRITERIA.items():
        print(f"  - {k}: {v}")
    print("\nTeam sizes:")
    for k, v in TEAM_SIZE_CRITERIA.items():
        print(f"  - {k}: {v}")
    print("\nHeterogeneous sets:")
    for k, v in HETEROGENEOUS_SETS.items():
        print(f"  - {k}: {', '.join(v)}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Route an ad-hoc prompt to role/sub-roles/mode/n via Jev.")
    parser.add_argument("request", nargs="?", help="Plain-English request to route.")
    parser.add_argument("--n", type=int, default=None, help="Explicit team size override.")
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT_S, help="Jev HTTP timeout in seconds.")
    parser.add_argument("--url", default=os.environ.get("JEV_URL", DEFAULT_URL))
    parser.add_argument("--model", default=os.environ.get("JEV_MODEL", DEFAULT_MODEL))
    parser.add_argument("--table", action="store_true", help="Print the routing catalog without calling Jev.")
    args = parser.parse_args(argv)

    if args.table:
        print_table()
        return 0
    if not args.request:
        parser.error("provide a request string or --table")
    result = route_request(
        args.request,
        explicit_n=args.n,
        url=args.url,
        model=args.model,
        timeout_s=args.timeout,
    )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
