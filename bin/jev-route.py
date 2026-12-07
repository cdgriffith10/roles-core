#!/usr/bin/env python3
"""Ad-hoc role, sub-role, and team router backed by TypeSafe's Jev classifier.

Usage:
    withkeys models -- ~/.claude/bin/jev-route.py "<request>" [--n N] [--timeout 5]
    ~/.claude/bin/jev-route "<request>" [--n N]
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
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

DEFAULT_URL = "https://api.typesafe.ai/v1/systemone"
DEFAULT_MODEL = "jev-1.14.0"
DEFAULT_TIMEOUT_S = 5.0
KEY_ENV = "TYPESAFE_API_KEY"

SECRET_TOKEN_RX = re.compile(
    r"\b(?:sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|xox[baprs]-[A-Za-z0-9-]{10,}|AKIA[0-9A-Z]{16})\b"
)

ROLE_CRITERIA = {
    "analyst": "Data analysis, statistical inference (IID, MoM, MLE, CIs), probability modeling, causal inference, regression, forecasting, queuing/simulation, or defining/auditing study loss and objective formulas (use analyst even when asked to run blind analysts to audit an objective/loss).",
    "ml": "Training, tuning, evaluating, or diagnosing a predictive ML model that must generalize to future data (tabular, pretrained/LoRA, conformal intervals, shift).",
    "experimenter": "Designing, sizing, running, or reading out a randomized experiment, A/B test, prompt/model trial, or microlab compare/estimate study with a null arm.",
    "builder": "Implementing a GitHub ticket, writing code and tests, or refactoring in a repository worktree (Rust, Python, TypeScript/JavaScript).",
    "reviewer": "Reviewing a PR/diff/repo for defects, opening and queueing a PR, or running a session retrospective without editing code.",
    "engineer": "Simplifying, deleting unnecessary steps, or cutting cycle time from a spec, workflow, role file, or process.",
    "scout": "Read-only sizing of tickets before a build wave: tier, write_set, verify_command, and missed dependency edges.",
    "recon": "Fast read-only broad codebase or file sweep returning grounded counts, paths, and conclusions.",
    "verify": "Adversarial re-derivation of a producer's claim, PR check, measurement, or worker report from scratch ignoring producer evidence (only when no specific role like analyst or experimenter was named).",
    "none": "None of the specialized roles fit; handle directly in the main session.",
}

SUBROLE_CRITERIA = {
    "analyst-objective": "Write the study score/loss formula, symbol table, and sizing formula before reading data.",
    "analyst-measure": "Estimate a world quantity (noise s2/w2, base rate, label error, cost ratio) with an interval.",
    "analyst-fit-check": "Test whether a proposed model/loss form fits the data using a pre-registered failure check.",
    "ml-tune": "Choose a grid of settings, indifference margin, and tie rule against a frozen loss.",
    "ml-fit": "Train a predictive model (linear -> trees -> neural/pretrained) on the explore/train split only.",
    "ml-evaluate": "Own held-out splits, leak checks, calibration/intervals, and scoring a model it did not train.",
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
    "heterogeneous": "Run N DIFFERENT complementary subtypes on orthogonal slices or epistemic duties (e.g., analyst-objective + analyst-measure + analyst-fit-check, Set B+ builder-model/core/edge/verify, PR-adaptive reviewer-model/core/edge/verify/spec, or analyst + ml + experimenter).",
}

BUILDER_LANGUAGE_OVERLAYS = {"builder-rust", "builder-python", "builder-ts-js"}
REVIEWER_LANGUAGE_OVERLAYS = {"reviewer-rust", "reviewer-python", "reviewer-ts-js"}
TIER2_LANGUAGE_OVERLAYS = BUILDER_LANGUAGE_OVERLAYS | REVIEWER_LANGUAGE_OVERLAYS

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
    "experimenter": ["experimenter", "analyst", "ml"],
    "builder": ["builder-model", "builder-core", "builder-edge", "builder-verify"],
    "reviewer": ["reviewer-model", "reviewer-core", "reviewer-edge", "reviewer-verify", "reviewer-spec"],
    "engineer": ["engineer", "analyst", "verify"],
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


def fallback_route(request_text: str, explicit_n: int | None = None, reason: str = "") -> dict:
    low = request_text.lower()
    if any(w in low for w in ("a/b", "experiment", "null arm", "microlab", "study.toml", "power", "verdict")):
        role = "experimenter"
    elif any(w in low for w in ("train", "fine-tune", "lora", "xgboost", "classifier", "conformal", "generalization", "hyperparameter", "grid")):
        role = "ml"
    elif any(w in low for w in ("iid", "mle", "method of moments", "regression", "causal", "probability", "gaussian", "distribution", "statistic", "dataset", "loss formula", "noise")):
        role = "analyst"
    elif any(w in low for w in ("review pr", "pr review", "code review", "review this", "review diff", "reviewer", "defect", "queue pr")):
        role = "reviewer"
    elif any(w in low for w in ("simplify", "cut steps", "reduce", "cycle time")):
        role = "engineer"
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
    if role == "analyst":
        if any(w in low for w in ("loss", "objective", "formula", "scoring")):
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
    elif role == "reviewer" and len(selected_subroles) >= 2 and not re.search(r"\b(?:five|four|three|two|pair)\b|\b[2345](?:\s+|-)", low):
        n = len(selected_subroles)
        mode = "heterogeneous"
    elif asks_panel or (role == "reviewer" and asks_diff):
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
        selected_subroles=selected_subroles if (role == "reviewer" and mode == "heterogeneous" and len(selected_subroles) >= 2) else None,
        reason=reason,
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
) -> dict:
    # Enforce role <-> subrole ownership so an independent Jev subrole pick cannot contradict role.
    if subrole != "none" and not subrole.startswith(f"{role}-"):
        subrole = "none"

    active_overlays = list(overlays or [])
    if n <= 1:
        mode = "single"
        subroles = [subrole] if subrole != "none" else ([role] if role != "none" else [])
        comms_protocol = "direct"
    elif mode == "heterogeneous":
        pool = list(selected_subroles) if selected_subroles else list(HETEROGENEOUS_SETS.get(role, [role, "recon", "verify"]))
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

    body = {
        "state": request_text,
        "model": model,
        "questions": QUESTIONS,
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

    return build_output(
        source="jev",
        model=payload.get("model") or model,
        latency_ms=latency_ms,
        role=role,
        subrole=subrole,
        mode=mode,
        n=n,
        reason="",
    )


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
