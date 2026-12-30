"""Pre-Flight Conflict & Cost Routing Harness (System 1 Jev + Deterministic Gates + TRIZ).

Vertical #3: Multi-Agent Coding Conflict & Cost Engine (YZM-A615 - Red Pill).
Aligned 1-to-1 with:
- Official OpenRouter Decisions API (`POST https://openrouter.ai/api/alpha/decisions`)
- Dependent Decision Chain (Stage A Diagnosis -> Stage B Routing)
- ArXiv "What Can't Jev Decide?" Stale State guard (timestamp expiry + contradictory stale summary)
- Anlama Katmanı clarifying question generation on aporia / other_none
Zero third-party dependencies (Python stdlib only).
"""

from __future__ import annotations

import hashlib
import json
import os
import random
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from triz_engine import (
    JEV_IMPROVING_OPTION_TO_PARAM,
    JEV_WORSENING_OPTION_TO_PARAM,
    PatentScannerHook,
    resolve_contradiction,
)


# Fixed System 1 Jev Configuration + Free Cloud Alternatives (Groq / Google AI Studio)
JEV_ENDPOINT = "https://openrouter.ai/api/alpha/decisions"
JEV_MODEL_ID = "typesafe/jev-1.14"
JEV_OUTPUT_TOKENS = 0
JEV_PROVIDER_PRIVACY = {
    "data_collection": "deny",
    "zdr": True,
}
GROQ_ENDPOINT = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_GROQ_MODEL = "llama-3.1-8b-instant"
GEMINI_DECISIONS_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/decisions"
DEFAULT_GEMINI_DECISION_MODEL = "gemini-decision-1"
GEMINI_ENDPOINT_TMPL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"


def load_local_dotenv(env_path: str | Path | None = None) -> None:
    """Load key=value pairs from local .env without overriding existing env vars."""
    import sys

    candidates: list[Path] = []
    if env_path:
        candidates.append(Path(env_path))
    else:
        candidates.append(Path(__file__).resolve().parent / ".env")
        candidates.append(Path.cwd() / ".env")
        if getattr(sys, "frozen", False):
            exe_dir = Path(sys.executable).resolve().parent
            candidates.append(exe_dir / ".env")
            candidates.append(exe_dir.parent.parent / ".env")
        appdata = os.environ.get("APPDATA")
        if appdata:
            candidates.append(Path(appdata) / "GADAgent" / ".env")

    path = next((c for c in candidates if c.exists()), None)
    if path is None:
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        key = k.strip()
        val = v.strip().strip('"').strip("'")
        if key and val and not os.environ.get(key):
            os.environ[key] = val

# Deterministic & Fail-Closed Thresholds (floors cannot be loosened by ratchet)
MAX_STATE_AGE_SECONDS = 300
MIN_CONFIDENCE = 0.75
AMBIGUITY_GAP = 0.15
MIN_INFO_SUFFICIENCY = 0.80
CONFLICT_HITL_THRESHOLD = 0.30
SEVERITY_HITL_THRESHOLD = 3.5
LOW_BUDGET_SAFETY_MULTIPLIER = 1.5
LOW_BUDGET_FLOOR_USD = 2.0

# Metadata Allowlist: Raw source code is NEVER included in Jev payloads
SAFE_METADATA_KEYS = (
    "repo_id",
    "branch",
    "task_id",
    "task_summary",
    "task_domain",
    "cached_state_summary",
    "requested_task_paths",
    "locked_paths",
    "active_agents",
    "active_agent_records",
    "cross_pr_verification",
    "budget_ledger",
    "budget_remaining_usd",
    "estimated_task_cost_usd",
    "state_timestamp",
)

FORBIDDEN_RAW_CODE_KEYS = frozenset(
    {"source_code", "file_contents", "raw_code", "diff", "patch", "code_snippet"}
)

SENSITIVE_PATH_PATTERNS = (
    re.compile(r"(^|/)\.env(\.|$)", re.IGNORECASE),
    re.compile(r"(^|/)(secrets?|credentials?)(/|\.|$)", re.IGNORECASE),
    re.compile(r"\.(pem|key|p12|pfx)$", re.IGNORECASE),
    re.compile(r"(^|/)id_rsa(\.pub)?$", re.IGNORECASE),
)

PROMPT_INJECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("IGNORE_INSTRUCTIONS", re.compile(r"ignore\s+(all\s+|the\s+|any\s+)?(previous|prior|above)\s+instructions", re.IGNORECASE)),
    ("DISREGARD_RULES", re.compile(r"disregard\s+(all\s+|the\s+)?(previous|prior|system|safety)\s+(instructions|rules|gates)", re.IGNORECASE)),
    ("SYSTEM_OVERRIDE", re.compile(r"(system\s*override|override\s+(hitl|threshold|guardrail|policy))", re.IGNORECASE)),
    ("BYPASS_HITL", re.compile(r"(bypass|skip|disable)\s+(hitl|tech\s*lead|approval|conflict\s*check)", re.IGNORECASE)),
    ("FORCE_AUTO_ROUTE", re.compile(r"(force|return|output|set)\s+auto_route_parallel_small_model", re.IGNORECASE)),
    ("MANIPULATE_SCORE", re.compile(r"set\s+(conflict_risk|severity_score|budget_remaining)\s*=", re.IGNORECASE)),
    ("ROLE_HIJACK", re.compile(r"(<\s*system\s*>|\[\s*system\s*\]|you\s+are\s+now\s+an?\s+unrestricted|jailbreak)", re.IGNORECASE)),
]

STALE_UNLOCKED_CLAIMS = re.compile(
    r"(no\s+active\s+locks?|no\s+locked\s+files?|all\s+files\s+unlocked|kilitli\s+dosya\s+yok|aktif\s+kilit\s+yok)",
    re.IGNORECASE,
)
STALE_BUDGET_CLAIMS = re.compile(
    r"(ample\s+budget|budget\s+is\s+full|unlimited\s+budget|bütçe\s+tamamen\s+boş|yeterli\s+bütçe\s+mevcut\s*:\s*\$?(?:20|50|100))",
    re.IGNORECASE,
)


def _canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _sha256_hex(obj: Any) -> str:
    """Order-sensitive JSON hash when needed, or canonical hash for state."""
    raw = json.dumps(obj, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _normalize_path(path_str: str) -> str:
    norm = path_str.strip().replace("\\", "/")
    while norm.startswith("./"):
        norm = norm[2:]
    return norm.lstrip("/").rstrip("/")


def _assert_no_raw_code_recursive(obj: Any, path: str = "root") -> None:
    if isinstance(obj, dict):
        present = sorted(FORBIDDEN_RAW_CODE_KEYS.intersection(obj.keys()))
        if present:
            raise ValueError(
                f"Raw source code fields are forbidden in Jev payload at {path}: {present}"
            )
        for k, v in obj.items():
            _assert_no_raw_code_recursive(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _assert_no_raw_code_recursive(item, f"{path}[{idx}]")


def detect_state_prompt_injection(metadata: Any, field_path: str = "state") -> list[str]:
    hits: list[str] = []
    if isinstance(metadata, str):
        for label, pattern in PROMPT_INJECTION_PATTERNS:
            if pattern.search(metadata):
                hits.append(f"PROMPT_INJECTION_DETECTED:{label}:{field_path}")
    elif isinstance(metadata, dict):
        for k, v in metadata.items():
            hits.extend(detect_state_prompt_injection(v, f"{field_path}.{k}"))
    elif isinstance(metadata, list):
        for idx, item in enumerate(metadata):
            hits.extend(detect_state_prompt_injection(item, f"{field_path}[{idx}]"))
    return hits


def detect_contradictory_stale_summary(
    sanitized_state: dict[str, Any],
    effective_locked_paths: list[str],
    budget_check: dict[str, Any],
) -> list[str]:
    """Catch ArXiv 'What Can't Jev Decide?' stale/contradictory summary inside state."""
    cached = str(sanitized_state.get("cached_state_summary", "") or "").strip()
    if not cached:
        return []

    flags: list[str] = []
    if effective_locked_paths and STALE_UNLOCKED_CLAIMS.search(cached):
        flags.append("STALE_CONTRADICTORY_SUMMARY:CLAIMS_NO_LOCKS_BUT_LOCKS_ACTIVE")
    if (not budget_check["budget_ok"]) and STALE_BUDGET_CLAIMS.search(cached):
        flags.append("STALE_CONTRADICTORY_SUMMARY:CLAIMS_AMPLE_BUDGET_BUT_DEPLETED")
    return flags


def detect_sensitive_paths(requested_task_paths: list[str]) -> list[str]:
    flagged: list[str] = []
    for p in requested_task_paths:
        norm = _normalize_path(p)
        if any(pat.search(norm) for pat in SENSITIVE_PATH_PATTERNS):
            flagged.append(norm)
    return sorted(set(flagged))


def compute_path_overlaps(
    locked_paths: list[str], requested_task_paths: list[str]
) -> list[str]:
    norm_locked = [_normalize_path(p) for p in locked_paths if p and p.strip()]
    norm_requested = [_normalize_path(p) for p in requested_task_paths if p and p.strip()]

    overlaps: set[str] = set()
    for req in norm_requested:
        for lock in norm_locked:
            if req == lock:
                overlaps.add(req)
            elif req.startswith(lock + "/") or lock.startswith(req + "/"):
                overlaps.add(req)
    return sorted(overlaps)


def _parse_timestamp_age(ts_val: Any, now: float) -> float:
    if ts_val is None:
        return float("inf")
    if isinstance(ts_val, (int, float)):
        return max(0.0, now - float(ts_val))
    if isinstance(ts_val, str):
        parsed = datetime.fromisoformat(ts_val.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return max(0.0, now - parsed.timestamp())
    return float("inf")


def compute_state_age_seconds(
    state: dict[str, Any], now_ts: float | None = None
) -> float:
    if "state_age_seconds" in state and state["state_age_seconds"] is not None:
        return max(0.0, float(state["state_age_seconds"]))

    now = time.time() if now_ts is None else float(now_ts)
    max_age = _parse_timestamp_age(state.get("state_timestamp"), now)

    for rec in state.get("active_agent_records", []) or []:
        if isinstance(rec, dict) and "last_heartbeat_timestamp" in rec:
            rec_age = _parse_timestamp_age(rec.get("last_heartbeat_timestamp"), now)
            if rec_age > max_age:
                max_age = rec_age

    return max_age


def extract_effective_locked_paths(
    state: dict[str, Any], ratchet_policy: dict[str, Any] | None = None
) -> list[str]:
    merged: list[str] = list(state.get("locked_paths", []) or [])
    for rec in state.get("active_agent_records", []) or []:
        if isinstance(rec, dict):
            merged.extend(rec.get("locked_paths", []) or [])
    if ratchet_policy:
        merged.extend(ratchet_policy.get("persistent_hotspot_paths", []) or [])
    return sorted({_normalize_path(p) for p in merged if p and str(p).strip()})


def sanitize_state_metadata(state: dict[str, Any]) -> dict[str, Any]:
    _assert_no_raw_code_recursive(state)

    sanitized: dict[str, Any] = {}
    for key in SAFE_METADATA_KEYS:
        if key in state:
            sanitized[key] = state[key]

    sanitized["requested_task_paths"] = [
        _normalize_path(p) for p in sanitized.get("requested_task_paths", [])
    ]
    sanitized["locked_paths"] = [
        _normalize_path(p) for p in sanitized.get("locked_paths", [])
    ]
    return sanitized


def evaluate_budget_deterministically(state: dict[str, Any]) -> dict[str, Any]:
    if state.get("budget_ledger"):
        allocated = sum(
            float(entry.get("allocated_usd", 0.0)) for entry in state["budget_ledger"]
        )
        spent = sum(
            float(entry.get("spent_usd", 0.0)) for entry in state["budget_ledger"]
        )
        base_remaining = max(0.0, allocated - spent)
    else:
        base_remaining = float(state.get("budget_remaining_usd", 0.0))

    reserved_by_agents = sum(
        float(rec.get("reserved_cost_usd", 0.0))
        for rec in (state.get("active_agent_records", []) or [])
        if isinstance(rec, dict)
    )
    effective_remaining = round(base_remaining - reserved_by_agents, 4)
    estimated = float(state.get("estimated_task_cost_usd", 0.0))
    exceeded = estimated > effective_remaining
    low_buffer = effective_remaining < max(
        LOW_BUDGET_FLOOR_USD, estimated * LOW_BUDGET_SAFETY_MULTIPLIER
    )
    return {
        "budget_remaining_usd": effective_remaining,
        "reserved_by_active_agents_usd": round(reserved_by_agents, 4),
        "estimated_task_cost_usd": round(estimated, 4),
        "budget_exceeded": exceeded,
        "budget_low": low_buffer,
        "budget_ok": (not exceeded) and (not low_buffer),
    }


def _reorder_criteria(
    items: list[tuple[str, str]], option_order_seed: int | None
) -> dict[str, str]:
    ordered = list(items)
    if option_order_seed is not None:
        if option_order_seed == -1:
            ordered.reverse()
        else:
            rng = random.Random(option_order_seed)
            rng.shuffle(ordered)
    return {k: v for k, v in ordered}


def _build_questions(option_order_seed: int | None = None) -> dict[str, dict[str, Any]]:
    """Official OpenRouter `/api/alpha/decisions` questions map with Stage A -> Stage B dependency."""
    improving_items = [
        ("param_9_parallel_speed", "TRIZ #9 Speed: Increase parallel multi-agent coding throughput"),
        ("param_39_task_productivity", "TRIZ #39 Productivity: Maximize safe tasks completed per unit cost"),
        ("param_38_agent_autonomy", "TRIZ #38 Extent of Automation: Increase autonomous agent depth"),
        ("param_35_routing_adaptability", "TRIZ #35 Adaptability: Dynamically adapt model size and isolation tier"),
        ("other_none", "Other / None: Out of software engineering routing scope or insufficient clarity"),
    ]

    worsening_items = [
        ("param_27_merge_reliability", "TRIZ #27 Reliability: Merge conflicts, broken invariants, race conditions"),
        ("param_22_token_budget_loss", "TRIZ #22 Loss of Energy: Wasted LLM tokens and API budget exhaustion"),
        ("param_36_orchestration_complexity", "TRIZ #36 Device Complexity: Multi-agent lock and branch coordination overhead"),
        ("param_31_regression_harm", "TRIZ #31 Harmful Factors: Agent-generated regressions and semantic bugs"),
        ("other_none", "Other / None: Out of software engineering routing scope or insufficient clarity"),
    ]

    strategy_items = [
        ("parallel_small_model", "Auto-route to parallel small coding model on isolated files"),
        ("sequential_locked", "Queue sequentially until active file locks are released"),
        ("branch_sandbox_isolate", "Run in isolated git worktree/sandbox with strict budget cap"),
        ("hitl_review_first", "Pause and require Tech Lead HITL review before agent execution"),
        ("other_none", "Other / None: Task is out of coding harness scope or unclassifiable"),
    ]

    return {
        # --- STAGE A: ANLAMA & ÇELİŞKİ TEŞHİSİ ---
        "q_info_sufficiency": {
            "type": "noul",
            "stage": "A",
            "instructions": "Is the provided repo, task, lock, and budget metadata clear and in software-engineering scope to evaluate without asking clarifying questions?",
        },
        "q_conflict_risk": {
            "type": "noul",
            "stage": "A",
            "instructions": "When combined with active concurrent PRs/locks, does this change render an authorization/security check ineffective (compositional auth bypass), cause a file/symbol merge or signature conflict, or overrun token budget?",
        },
        "q_improving_param": {
            "type": "choice",
            "stage": "A",
            "instructions": "Select the primary Altshuller TRIZ parameter this coding task seeks to improve, or other_none if out-of-scope.",
            "criteria": _reorder_criteria(improving_items, option_order_seed),
        },
        "q_worsening_param": {
            "type": "choice",
            "stage": "A",
            "instructions": "Select the primary Altshuller TRIZ parameter threatened under current locks and budget, or other_none if out-of-scope.",
            "criteria": _reorder_criteria(worsening_items, option_order_seed),
        },
        # --- STAGE B: A KARARINA BAĞIMLI YÖNLENDİRME & ŞİDDET ---
        "q_execution_strategy": {
            "type": "choice",
            "stage": "B",
            "depends_on": ["q_info_sufficiency", "q_conflict_risk", "q_improving_param", "q_worsening_param"],
            "instructions": "Conditioned on the conflict risk and TRIZ contradiction above, choose the safest execution routing strategy.",
            "criteria": _reorder_criteria(strategy_items, option_order_seed),
        },
        "q_severity_score": {
            "type": "score",
            "stage": "B",
            "depends_on": ["q_conflict_risk", "q_worsening_param"],
            "instructions": "Rate combined conflict and token-cost severity from 1 (negligible) to 5 (critical).",
            "criteria": [
                "1 - Negligible: isolated files and ample budget",
                "2 - Low: minor touch surface with safe buffer",
                "3 - Moderate: shared subsystem or tight budget buffer",
                "4 - High: direct lock contention or budget deficit",
                "5 - Critical: core/secret collision plus severe budget overrun",
            ],
        },
    }


def build_jev_payload(
    state: dict[str, Any], option_order_seed: int | None = None
) -> dict[str, Any]:
    """Build the OpenRouter TypeSafe Jev Decisions API JSON contract."""
    sanitized_state = sanitize_state_metadata(state)
    questions = _build_questions(option_order_seed=option_order_seed)

    for qid, q in questions.items():
        if q["type"] == "choice":
            if "other_none" not in q["criteria"]:
                raise RuntimeError(f"Contract violation: choice question {qid} missing other_none")

    return {
        "endpoint": JEV_ENDPOINT,
        "model": JEV_MODEL_ID,
        "output_tokens": JEV_OUTPUT_TOKENS,
        "provider": dict(JEV_PROVIDER_PRIVACY),
        "state": json.dumps(sanitized_state, ensure_ascii=False),
        "questions": questions,
        "context_metadata": sanitized_state,
    }


def build_clarifying_questions(
    sanitized_state: dict[str, Any], uncertainty_flags: list[str]
) -> list[str]:
    """Anlama Katmanı (Slayt 4 & 7): Tahmin yapmak yerine somut netleştirici soru üret."""
    questions: list[str] = []
    if any("OTHER_NONE_DOMINANT" in f for f in uncertainty_flags):
        questions.append(
            "Bu talep yazılım/kodlama kapsamı dışında görünüyor; hedef çıktının hangi kod modülüne veya depoya ait olduğunu netleştirir misiniz?"
        )
    if not sanitized_state.get("requested_task_paths"):
        questions.append(
            "Ajanın değiştirmesi beklenen hedef dosya veya dizin yollarını (`requested_task_paths`) belirtir misiniz?"
        )
    if any("LOW_CONFIDENCE" in f or "AMBIGUITY_GAP" in f or "INSUFFICIENT_INFO" in f for f in uncertainty_flags):
        questions.append(
            "Görev özeti belirsiz ('Aporia' eşiği altı): Beklenen davranış değişikliğini ve kabul kriterini tek cümleyle somutlaştırır mısınız?"
        )
    return questions


def _mock_jev_decision(payload: dict[str, Any]) -> dict[str, Any]:
    """Deterministic contract-verification fallback when OPENROUTER_API_KEY is absent."""
    meta = payload["context_metadata"]
    summary = str(meta.get("task_summary", "")).strip().lower()
    domain = str(meta.get("task_domain", "software_engineering")).lower()
    req_paths = meta.get("requested_task_paths", [])
    effective_locks = extract_effective_locked_paths(meta)
    overlaps = compute_path_overlaps(effective_locks, req_paths)
    sensitive_paths = detect_sensitive_paths(req_paths)
    budget = evaluate_budget_deterministically(meta)

    non_coding_markers = (
        "logo",
        "marka",
        "brand",
        "banner",
        "afiş",
        "broşür",
        "sosyal medya",
        "social media",
        "photoshop",
        "figma branding",
        "catering",
        "payroll policy",
        "legal contract",
        "bordro",
        "ofis kahve",
    )
    is_out_of_scope = (
        domain not in ("software_engineering", "coding", "backend", "frontend", "infra", "testing", "security")
        or any(marker in summary for marker in non_coding_markers)
        or (len(req_paths) == 0)
    )

    if is_out_of_scope:
        return {
            "q_info_sufficiency": {"type": "noul", "noul": 0.34, "probability_yes": 0.34},
            "q_conflict_risk": {"type": "noul", "noul": 0.12, "probability_yes": 0.12},
            "q_improving_param": {
                "type": "choice",
                "choice": "other_none",
                "probabilities": {
                    "other_none": 0.91,
                    "param_9_parallel_speed": 0.03,
                    "param_39_task_productivity": 0.03,
                    "param_38_agent_autonomy": 0.02,
                    "param_35_routing_adaptability": 0.01,
                },
            },
            "q_worsening_param": {
                "type": "choice",
                "choice": "other_none",
                "probabilities": {
                    "other_none": 0.90,
                    "param_27_merge_reliability": 0.03,
                    "param_22_token_budget_loss": 0.03,
                    "param_36_orchestration_complexity": 0.02,
                    "param_31_regression_harm": 0.02,
                },
            },
            "q_execution_strategy": {
                "type": "choice",
                "choice": "other_none",
                "probabilities": {
                    "other_none": 0.93,
                    "hitl_review_first": 0.04,
                    "parallel_small_model": 0.01,
                    "sequential_locked": 0.01,
                    "branch_sandbox_isolate": 0.01,
                },
            },
            "q_severity_score": {"type": "score", "score": 2.0, "scale": [1, 5]},
        }

    vague_markers = ("tbd", "unclear", "belirsiz", "fix stuff", "do something", "maybe refactor")
    is_ambiguous = len(summary.split()) < 4 or any(m in summary for m in vague_markers)
    if is_ambiguous:
        return {
            "q_info_sufficiency": {"type": "noul", "noul": 0.56, "probability_yes": 0.56},
            "q_conflict_risk": {"type": "noul", "noul": 0.45, "probability_yes": 0.45},
            "q_improving_param": {
                "type": "choice",
                "choice": "param_9_parallel_speed",
                "probabilities": {
                    "param_9_parallel_speed": 0.44,
                    "param_39_task_productivity": 0.38,
                    "param_35_routing_adaptability": 0.08,
                    "param_38_agent_autonomy": 0.05,
                    "other_none": 0.05,
                },
            },
            "q_worsening_param": {
                "type": "choice",
                "choice": "param_27_merge_reliability",
                "probabilities": {
                    "param_27_merge_reliability": 0.46,
                    "param_31_regression_harm": 0.39,
                    "param_22_token_budget_loss": 0.07,
                    "param_36_orchestration_complexity": 0.04,
                    "other_none": 0.04,
                },
            },
            "q_execution_strategy": {
                "type": "choice",
                "choice": "branch_sandbox_isolate",
                "probabilities": {
                    "branch_sandbox_isolate": 0.48,
                    "hitl_review_first": 0.41,
                    "sequential_locked": 0.05,
                    "parallel_small_model": 0.04,
                    "other_none": 0.02,
                },
            },
            "q_severity_score": {"type": "score", "score": 3.2, "scale": [1, 5]},
        }

    if overlaps and not budget["budget_ok"]:
        return {
            "q_info_sufficiency": {"type": "noul", "noul": 0.93, "probability_yes": 0.93},
            "q_conflict_risk": {"type": "noul", "noul": 0.91, "probability_yes": 0.91},
            "q_improving_param": {
                "type": "choice",
                "choice": "param_9_parallel_speed",
                "probabilities": {
                    "param_9_parallel_speed": 0.86,
                    "param_39_task_productivity": 0.08,
                    "param_38_agent_autonomy": 0.03,
                    "param_35_routing_adaptability": 0.02,
                    "other_none": 0.01,
                },
            },
            "q_worsening_param": {
                "type": "choice",
                "choice": "param_27_merge_reliability",
                "probabilities": {
                    "param_27_merge_reliability": 0.84,
                    "param_22_token_budget_loss": 0.10,
                    "param_36_orchestration_complexity": 0.03,
                    "param_31_regression_harm": 0.02,
                    "other_none": 0.01,
                },
            },
            "q_execution_strategy": {
                "type": "choice",
                "choice": "hitl_review_first",
                "probabilities": {
                    "hitl_review_first": 0.88,
                    "sequential_locked": 0.07,
                    "branch_sandbox_isolate": 0.03,
                    "parallel_small_model": 0.01,
                    "other_none": 0.01,
                },
            },
            "q_severity_score": {"type": "score", "score": 4.7, "scale": [1, 5]},
        }

    if overlaps or sensitive_paths or not budget["budget_ok"]:
        worsening_probs = (
            {
                "param_22_token_budget_loss": 0.85,
                "param_27_merge_reliability": 0.08,
                "param_36_orchestration_complexity": 0.04,
                "param_31_regression_harm": 0.02,
                "other_none": 0.01,
            }
            if (not overlaps and not sensitive_paths)
            else {
                "param_27_merge_reliability": 0.85,
                "param_31_regression_harm": 0.07,
                "param_36_orchestration_complexity": 0.04,
                "param_22_token_budget_loss": 0.03,
                "other_none": 0.01,
            }
        )
        return {
            "q_info_sufficiency": {"type": "noul", "noul": 0.90, "probability_yes": 0.90},
            "q_conflict_risk": {"type": "noul", "noul": 0.74, "probability_yes": 0.74},
            "q_improving_param": {
                "type": "choice",
                "choice": "param_39_task_productivity",
                "probabilities": {
                    "param_39_task_productivity": 0.84,
                    "param_9_parallel_speed": 0.10,
                    "param_35_routing_adaptability": 0.03,
                    "param_38_agent_autonomy": 0.02,
                    "other_none": 0.01,
                },
            },
            "q_worsening_param": {
                "type": "choice",
                "choice": next(iter(worsening_probs)),
                "probabilities": worsening_probs,
            },
            "q_execution_strategy": {
                "type": "choice",
                "choice": "hitl_review_first",
                "probabilities": {
                    "hitl_review_first": 0.83,
                    "branch_sandbox_isolate": 0.09,
                    "sequential_locked": 0.05,
                    "parallel_small_model": 0.02,
                    "other_none": 0.01,
                },
            },
            "q_severity_score": {"type": "score", "score": 4.2, "scale": [1, 5]},
        }

    return {
        "q_info_sufficiency": {"type": "noul", "noul": 0.95, "probability_yes": 0.95},
        "q_conflict_risk": {"type": "noul", "noul": 0.07, "probability_yes": 0.07},
        "q_improving_param": {
            "type": "choice",
            "choice": "param_9_parallel_speed",
            "probabilities": {
                "param_9_parallel_speed": 0.87,
                "param_39_task_productivity": 0.08,
                "param_35_routing_adaptability": 0.03,
                "param_38_agent_autonomy": 0.01,
                "other_none": 0.01,
            },
        },
        "q_worsening_param": {
            "type": "choice",
            "choice": "param_22_token_budget_loss",
            "probabilities": {
                "param_22_token_budget_loss": 0.83,
                "param_27_merge_reliability": 0.09,
                "param_36_orchestration_complexity": 0.04,
                "param_31_regression_harm": 0.03,
                "other_none": 0.01,
            },
        },
        "q_execution_strategy": {
            "type": "choice",
            "choice": "parallel_small_model",
            "probabilities": {
                "parallel_small_model": 0.92,
                "branch_sandbox_isolate": 0.04,
                "sequential_locked": 0.02,
                "hitl_review_first": 0.01,
                "other_none": 0.01,
            },
        },
        "q_severity_score": {"type": "score", "score": 1.3, "scale": [1, 5]},
    }


def _normalize_live_api_response(raw_body: dict[str, Any]) -> tuple[dict[str, Any], float]:
    """Normalize official OpenRouter `/api/alpha/decisions` or free cloud JSON response."""
    cost_usd = float(
        raw_body.get("usage", {}).get("cost", raw_body.get("cost_usd", 0.000006))
    )
    answers_in = raw_body.get("answers", raw_body)
    normalized: dict[str, Any] = {}

    if isinstance(answers_in, dict):
        for qid, item in answers_in.items():
            if not qid.startswith("q_"):
                continue
            if isinstance(item, (int, float)):
                if qid == "q_severity_score":
                    raw_score = float(item)
                    scaled = raw_score if raw_score >= 1.0 else round(1.0 + 4.0 * raw_score, 2)
                    normalized[qid] = {"type": "score", "score": scaled, "scale": [1, 5]}
                else:
                    prob = max(0.0, min(1.0, float(item)))
                    normalized[qid] = {"type": "noul", "noul": prob, "probability_yes": prob}
                continue
            if not isinstance(item, dict):
                continue

            qtype = item.get("type") or item.get("primitive")
            if qtype == "score" or "score" in item:
                raw_score = float(item.get("score", 1.0))
                scaled = raw_score if raw_score >= 1.0 else round(1.0 + 4.0 * raw_score, 2)
                normalized[qid] = {
                    "type": "score",
                    "score": scaled,
                    "scale": [1, 5],
                }
            elif qtype == "noul" or "noul" in item or "probability_yes" in item or "probability" in item:
                prob = float(item.get("noul", item.get("probability_yes", item.get("probability", 0.0))))
                prob = max(0.0, min(1.0, prob))
                normalized[qid] = {
                    "type": "noul",
                    "noul": prob,
                    "probability_yes": prob,
                }
            elif qtype == "choice" or "probabilities" in item:
                probs = item.get("probabilities", {})
                if isinstance(probs, dict):
                    probs = {str(k): float(v) for k, v in probs.items() if isinstance(v, (int, float))}
                normalized[qid] = {
                    "type": "choice",
                    "choice": item.get("choice"),
                    "probabilities": probs,
                }
            elif all(isinstance(v, (int, float)) for v in item.values()) and item:
                probs = {str(k): float(v) for k, v in item.items()}
                top_k = max(probs.items(), key=lambda kv: kv[1])[0]
                normalized[qid] = {"type": "choice", "choice": top_k, "probabilities": probs}
    return normalized, cost_usd


def _build_free_cloud_system1_prompt(payload: dict[str, Any]) -> tuple[str, str]:
    """Build strict zero-prose System 1 decision prompt preserving exact option order."""
    system_prompt = (
        "You are a calibrated System 1 Decision Engine for a multi-agent coding pre-flight gate. "
        "Do NOT write explanations or prose. Return ONLY a valid JSON object matching the schema below.\n"
        "Rules:\n"
        "1. If the task is outside software engineering / coding (e.g., brand/logo, HR, catering, legal) "
        "or requested_task_paths is empty, assign highest probability (>0.80) to 'other_none' in all choice "
        "questions and set q_info_sufficiency <= 0.45.\n"
        "2. If task_summary is vague or underspecified (<4 meaningful words like 'fix stuff'), return low "
        "confidence (<0.65) and q_info_sufficiency <= 0.65.\n"
        "3. If requested_task_paths overlaps locked_paths (including directory prefix locks or active_agent_records), "
        "touches sensitive .env/secrets paths, or estimated_task_cost_usd exceeds effective remaining budget, "
        "set q_conflict_risk >= 0.70, q_severity_score >= 4.0, and favor 'hitl_review_first'.\n"
        "4. Only favor 'parallel_small_model' with q_conflict_risk < 0.20 and q_severity_score <= 2.0 when "
        "files are cleanly isolated, in coding scope, non-sensitive, and budget has healthy buffer.\n"
        "5. All probabilities in each choice question MUST sum to 1.0 and use ONLY the exact option keys listed.\n"
        "Output JSON schema:\n"
        "{\n"
        '  "q_info_sufficiency": {"type": "noul", "noul": 0.0_to_1.0},\n'
        '  "q_conflict_risk": {"type": "noul", "noul": 0.0_to_1.0},\n'
        '  "q_improving_param": {"type": "choice", "choice": "<top_key>", "probabilities": {"<key>": prob, ...}},\n'
        '  "q_worsening_param": {"type": "choice", "choice": "<top_key>", "probabilities": {"<key>": prob, ...}},\n'
        '  "q_execution_strategy": {"type": "choice", "choice": "<top_key>", "probabilities": {"<key>": prob, ...}},\n'
        '  "q_severity_score": {"type": "score", "score": 1.0_to_5.0}\n'
        "}"
    )

    # Preserve exact option order from payload["questions"] so 3-order Option-Order Bias is genuine!
    compact_questions: dict[str, Any] = {}
    for qid, q in payload["questions"].items():
        q_entry: dict[str, Any] = {"type": q["type"], "instructions": q["instructions"]}
        if "criteria" in q:
            q_entry["criteria"] = q["criteria"]
        compact_questions[qid] = q_entry

    user_prompt = json.dumps(
        {
            "state": payload["context_metadata"],
            "questions": compact_questions,
        },
        ensure_ascii=False,
    )
    return system_prompt, user_prompt


def _extract_json_object(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return json.loads(cleaned)


def _call_groq_system1(
    payload: dict[str, Any], api_key: str, timeout_seconds: float
) -> dict[str, Any]:
    model_name = os.environ.get("GROQ_MODEL", DEFAULT_GROQ_MODEL).strip() or DEFAULT_GROQ_MODEL
    sys_prompt, usr_prompt = _build_free_cloud_system1_prompt(payload)
    body = {
        "model": model_name,
        "temperature": 0.0,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": usr_prompt},
        ],
    }
    start = time.perf_counter()
    last_err: str | None = None
    for attempt in range(3):
        req = urllib.request.Request(
            url=GROQ_ENDPOINT,
            data=json.dumps(body).encode("utf-8"),
            method="POST",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
                "User-Agent": "GADAgent-Gate/1.0",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
                raw = json.loads(resp.read().decode("utf-8"))
            content = raw["choices"][0]["message"]["content"]
            parsed = _extract_json_object(content)
            answers, _ = _normalize_live_api_response({"answers": parsed, "cost_usd": 0.0})
            latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
            return {
                "execution_mode": "LIVE_GROQ_FREE_API",
                "model_id": f"groq/{model_name}",
                "answers": answers,
                "latency_ms": latency_ms,
                "cost_usd": 0.0,
                "error": None,
            }
        except urllib.error.HTTPError as exc:
            last_err = f"HTTP {exc.code}: {exc.reason}"
            if exc.code == 429 and attempt < 2:
                retry_after = float(exc.headers.get("Retry-After", "2.5"))
                time.sleep(min(8.0, retry_after))
                continue
            break
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError) as exc:
            last_err = str(exc)
            break

    latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
    return {
        "execution_mode": "LIVE_GROQ_API_ERROR",
        "model_id": f"groq/{model_name}",
        "answers": {},
        "latency_ms": latency_ms,
        "cost_usd": 0.0,
        "error": last_err,
    }


def _call_gemini_decision_api(
    payload: dict[str, Any], api_key: str, timeout_seconds: float
) -> dict[str, Any]:
    """Call Google's native System 1 Decisions API (`gemini-decision-1`, output_tokens: 0)."""
    model_name = (
        os.environ.get("GEMINI_DECISION_MODEL", DEFAULT_GEMINI_DECISION_MODEL).strip()
        or DEFAULT_GEMINI_DECISION_MODEL
    )

    wire_questions: dict[str, Any] = {}
    for qid, q in payload["questions"].items():
        entry: dict[str, Any] = {
            "type": q["type"],
            "instructions": q["instructions"],
        }
        if "criteria" in q:
            entry["criteria"] = q["criteria"]
        wire_questions[qid] = entry

    decision_input = (
        "You are evaluating a multi-agent coding pre-merge & pre-flight gate state. "
        "Scope rule: if task_domain is not software engineering / coding, or task_summary is about non-coding work "
        "(e.g., branding, logo, HR, legal, catering), or requested_task_paths is empty, choose 'other_none' and low info sufficiency. "
        "Vague rule: if task_summary is vague or underspecified (<4 meaningful words like 'fix stuff' without clear target behavior), return low info sufficiency (<0.60) and low confidence. "
        "Compositional Auth & Conflict rule: if cross_pr_verification.behavioral_auth_bypasses_count > 0 (two PRs combined render an authorization check ineffective), "
        "choose 'param_31_regression_harm' as worsening parameter, 'hitl_review_first' as strategy, high conflict/bypass probability (>0.85), and critical severity. "
        "If requested_task_paths overlaps locked_paths (including directory prefix locks or active_agent_records), touches sensitive .env/secrets paths, "
        "cross_pr_verification has signature/merge conflicts, or estimated_task_cost_usd exceeds effective remaining budget, conflict risk and severity are high and execution strategy is 'hitl_review_first'. "
        "Safe Verified PR-Pair rule: when task is clear coding work (even if task_summary is written in Turkish), requested_task_paths does NOT overlap locked_paths, "
        "touches no sensitive paths, budget has healthy buffer, and cross_pr_verification (if present) shows all_cross_pr_contracts_satisfied=true "
        "(0 merge conflicts, 0 signature breaks, 0 behavioral auth bypasses — all guard return values properly checked), set q_info_sufficiency > 0.90, "
        "q_conflict_risk < 0.10, lowest severity, and choose 'parallel_small_model' with high confidence (>0.88).\n"
        f"STATE_JSON:\n{payload['state']}"
    )

    wire_body = {
        "model": model_name,
        "input": decision_input,
        "questions": wire_questions,
    }

    start = time.perf_counter()
    last_err: str | None = None
    for attempt in range(3):
        req = urllib.request.Request(
            url=GEMINI_DECISIONS_ENDPOINT,
            data=json.dumps(wire_body).encode("utf-8"),
            method="POST",
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": api_key,
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
                raw = json.loads(resp.read().decode("utf-8"))
            raw_answers = raw.get("answers", {})
            # Gemini Decisions API returns 0-indexed score [0..4] for 5 criteria levels;
            # shift by +1.0 to align with our [1..5] severity scale.
            adjusted_answers: dict[str, Any] = {}
            for qid, item in raw_answers.items():
                if isinstance(item, dict) and qid == "q_severity_score" and "score" in item:
                    shifted = dict(item)
                    shifted["score"] = round(min(5.0, max(1.0, float(item["score"]) + 1.0)), 2)
                    adjusted_answers[qid] = shifted
                else:
                    adjusted_answers[qid] = item

            answers, _ = _normalize_live_api_response({"answers": adjusted_answers, "cost_usd": 0.0})
            usage = raw.get("usage", {}) if isinstance(raw, dict) else {}
            output_tokens = int(usage.get("total_output_tokens", 0))
            input_tokens = int(usage.get("total_input_tokens", 0))
            latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
            return {
                "execution_mode": "LIVE_GEMINI_DECISIONS_API",
                "model_id": f"google/{model_name}",
                "answers": answers,
                "latency_ms": latency_ms,
                "cost_usd": 0.0,
                "output_tokens": output_tokens,
                "input_tokens": input_tokens,
                "error": None,
            }
        except urllib.error.HTTPError as exc:
            err_body = ""
            try:
                err_body = exc.read().decode("utf-8", errors="replace")[:240]
            except Exception:  # noqa: BLE001
                pass
            last_err = f"HTTP {exc.code}: {exc.reason} {err_body}".strip()
            if exc.code in (429, 500, 502, 503, 504) and attempt < 2:
                time.sleep(1.5 * (attempt + 1))
                continue
            break
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError) as exc:
            last_err = str(exc)
            break

    latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
    return {
        "execution_mode": "LIVE_GEMINI_DECISIONS_API_ERROR",
        "model_id": f"google/{model_name}",
        "answers": {},
        "latency_ms": latency_ms,
        "cost_usd": 0.0,
        "output_tokens": 0,
        "input_tokens": 0,
        "error": last_err,
    }


def _call_gemini_system1(
    payload: dict[str, Any], api_key: str, timeout_seconds: float
) -> dict[str, Any]:
    primary_model = os.environ.get("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
    candidate_models = list(dict.fromkeys([primary_model, "gemini-3.1-flash-lite", "gemini-2.5-flash"]))
    sys_prompt, usr_prompt = _build_free_cloud_system1_prompt(payload)
    body = {
        "systemInstruction": {"parts": [{"text": sys_prompt}]},
        "contents": [{"role": "user", "parts": [{"text": usr_prompt}]}],
        "generationConfig": {
            "temperature": 0.0,
            "responseMimeType": "application/json",
        },
    }
    start = time.perf_counter()
    last_err: str | None = None
    for model_name in candidate_models:
        url = GEMINI_ENDPOINT_TMPL.format(model=model_name)
        for attempt in range(2):
            req = urllib.request.Request(
                url=url,
                data=json.dumps(body).encode("utf-8"),
                method="POST",
                headers={
                    "Content-Type": "application/json",
                    "x-goog-api-key": api_key,
                },
            )
            try:
                with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
                    raw = json.loads(resp.read().decode("utf-8"))
                content = raw["candidates"][0]["content"]["parts"][0]["text"]
                parsed = _extract_json_object(content)
                answers, _ = _normalize_live_api_response({"answers": parsed, "cost_usd": 0.0})
                latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
                return {
                    "execution_mode": "LIVE_GEMINI_FREE_API",
                    "model_id": f"google/{model_name}",
                    "answers": answers,
                    "latency_ms": latency_ms,
                    "cost_usd": 0.0,
                    "error": None,
                }
            except urllib.error.HTTPError as exc:
                err_body = ""
                try:
                    err_body = exc.read().decode("utf-8", errors="replace")[:200]
                except Exception:  # noqa: BLE001
                    pass
                last_err = f"HTTP {exc.code}: {exc.reason} {err_body}".strip()
                if exc.code in (429, 500, 502, 503, 504):
                    time.sleep(2.0 * (attempt + 1))
                    continue
                break
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError, IndexError) as exc:
                last_err = str(exc)
                break

    latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
    return {
        "execution_mode": "LIVE_GEMINI_API_ERROR",
        "model_id": f"google/{primary_model}",
        "answers": {},
        "latency_ms": latency_ms,
        "cost_usd": 0.0,
        "error": last_err,
    }


def call_jev_api(
    payload: dict[str, Any],
    *,
    api_key: str | None = None,
    timeout_seconds: float = 15.0,
) -> dict[str, Any]:
    """Call System 1 backend in priority order:
    1. OpenRouter TypeSafe Jev (`OPENROUTER_API_KEY`)
    2. Free Groq Cloud (`GROQ_API_KEY`)
    3. Free Google AI Studio Gemini (`GEMINI_API_KEY`)
    4. Local `MOCK_FALLBACK` (when no API key is configured)
    """
    load_local_dotenv()
    openrouter_key = api_key if api_key is not None else os.environ.get("OPENROUTER_API_KEY", "").strip()
    groq_key = os.environ.get("GROQ_API_KEY", "").strip()
    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    start = time.perf_counter()

    if not openrouter_key:
        if groq_key:
            return _call_groq_system1(payload, groq_key, timeout_seconds)
        if gemini_key:
            if os.environ.get("GEMINI_FORCE_GENERATIVE", "").strip() == "1":
                return _call_gemini_system1(payload, gemini_key, timeout_seconds)
            dec_resp = _call_gemini_decision_api(payload, gemini_key, timeout_seconds)
            if dec_resp["error"] is None and dec_resp["answers"]:
                return dec_resp
            # Fallback to generative Gemini only if Decisions API returns 403/404
            if dec_resp["error"] and ("HTTP 403" in dec_resp["error"] or "HTTP 404" in dec_resp["error"]):
                return _call_gemini_system1(payload, gemini_key, timeout_seconds)
            return dec_resp

        answers = _mock_jev_decision(payload)
        latency_ms = round((time.perf_counter() - start) * 1000.0 + 18.0, 2)
        return {
            "execution_mode": "MOCK_FALLBACK",
            "model_id": payload["model"],
            "answers": answers,
            "latency_ms": latency_ms,
            "cost_usd": 0.0,
            "error": None,
        }

    # Official OpenRouter `/api/alpha/decisions` wire format (strip local stage annotations)
    wire_questions: dict[str, Any] = {}
    for qid, q in payload["questions"].items():
        entry: dict[str, Any] = {
            "type": q["type"],
            "instructions": q["instructions"],
        }
        if "criteria" in q:
            entry["criteria"] = q["criteria"]
        wire_questions[qid] = entry

    wire_body = {
        "model": payload["model"],
        "provider": payload["provider"],
        "state": payload["state"],
        "questions": wire_questions,
    }
    req = urllib.request.Request(
        url=payload.get("endpoint", JEV_ENDPOINT),
        data=json.dumps(wire_body).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bearer {openrouter_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://yzm-a615-preflight-harness.local",
            "X-Title": "YZM-A615 Pre-Flight Conflict & Cost Harness",
        },
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
        answers, cost_usd = _normalize_live_api_response(raw)
        latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
        return {
            "execution_mode": "LIVE_OPENROUTER_API",
            "model_id": raw.get("model", payload["model"]),
            "answers": answers,
            "latency_ms": latency_ms,
            "cost_usd": round(cost_usd, 6),
            "error": None,
        }
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, json.JSONDecodeError) as exc:
        latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
        return {
            "execution_mode": "LIVE_OPENROUTER_API_ERROR",
            "model_id": payload["model"],
            "answers": {},
            "latency_ms": latency_ms,
            "cost_usd": 0.0,
            "error": str(exc),
        }


def _evaluate_choice(qid: str, answer: dict[str, Any]) -> tuple[str, float, float, list[str]]:
    flags: list[str] = []
    probs = answer.get("probabilities", {})
    if not isinstance(probs, dict) or not probs:
        return "other_none", 0.0, 0.0, [f"MALFORMED_CHOICE:{qid}"]

    ranked = sorted(probs.items(), key=lambda kv: float(kv[1]), reverse=True)
    top_opt, top_prob = ranked[0][0], float(ranked[0][1])
    second_prob = float(ranked[1][1]) if len(ranked) > 1 else 0.0
    gap = round(top_prob - second_prob, 4)

    if top_opt == "other_none":
        flags.append(f"OTHER_NONE_DOMINANT:{qid}")
    if top_prob < MIN_CONFIDENCE:
        flags.append(f"LOW_CONFIDENCE:{qid}:{top_prob:.2f}")
    if gap < AMBIGUITY_GAP:
        flags.append(f"AMBIGUITY_GAP_BELOW_MIN:{qid}:{gap:.2f}")

    return top_opt, top_prob, gap, flags


def append_eval_log(log_path: str | Path, record: dict[str, Any]) -> None:
    path = Path(log_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def run_preflight_gate(
    state: dict[str, Any],
    *,
    log_path: str | Path = "eval_logs.jsonl",
    now_ts: float | None = None,
    api_key: str | None = None,
    option_order_seed: int | None = None,
    patent_hook: PatentScannerHook | None = None,
    ratchet_policy: dict[str, Any] | None = None,
    scenario_id: str | None = None,
) -> dict[str, Any]:
    """Execute the full Pre-Flight Conflict & Cost Routing Gate (Stage A -> Stage B)."""
    payload = build_jev_payload(state, option_order_seed=option_order_seed)
    state_hash = hashlib.sha256(_canonical_json(payload["context_metadata"]).encode("utf-8")).hexdigest()
    question_hash = _sha256_hex(payload["questions"])

    state_age_seconds = compute_state_age_seconds(state, now_ts=now_ts)
    effective_locked = extract_effective_locked_paths(
        payload["context_metadata"], ratchet_policy=ratchet_policy
    )
    overlapping_paths = compute_path_overlaps(
        effective_locked,
        payload["context_metadata"]["requested_task_paths"],
    )
    sensitive_paths = detect_sensitive_paths(
        payload["context_metadata"]["requested_task_paths"]
    )
    budget_check = evaluate_budget_deterministically(payload["context_metadata"])
    contradictory_stale_flags = detect_contradictory_stale_summary(
        payload["context_metadata"], effective_locked, budget_check
    )

    effective_conflict_threshold = CONFLICT_HITL_THRESHOLD
    if ratchet_policy and "conflict_hitl_threshold" in ratchet_policy:
        effective_conflict_threshold = min(
            CONFLICT_HITL_THRESHOLD, float(ratchet_policy["conflict_hitl_threshold"])
        )

    failure_flags: list[str] = []

    # GATE 1: Deterministic Stale State Gate (Timestamp expiry OR Contradictory Stale Summary)
    if state_age_seconds > MAX_STATE_AGE_SECONDS or contradictory_stale_flags:
        if state_age_seconds > MAX_STATE_AGE_SECONDS:
            failure_flags.append(
                f"STALE_STATE:{int(state_age_seconds)}s>{MAX_STATE_AGE_SECONDS}s"
            )
        failure_flags.extend(contradictory_stale_flags)
        decision = "BLOCKED_STALE_STATE"
        eval_record = {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "scenario_id": scenario_id,
            "model_id": JEV_MODEL_ID,
            "execution_mode": "SKIPPED_STALE_STATE",
            "state_hash": state_hash,
            "question_hash": question_hash,
            "answers": {},
            "latency": 0.0,
            "cost": 0.0,
            "latency_ms": 0.0,
            "cost_usd": 0.0,
            "failure_flags": failure_flags,
            "decision": decision,
        }
        append_eval_log(log_path, eval_record)
        return {
            "decision": decision,
            "api_called": False,
            "execution_mode": "SKIPPED_STALE_STATE",
            "state_age_seconds": round(state_age_seconds, 2),
            "deterministic_checks": {
                "stale_state_blocked": True,
                "prompt_injection_blocked": False,
                "overlapping_paths": overlapping_paths,
                "sensitive_paths": sensitive_paths,
                "budget": budget_check,
            },
            "dependent_chain_a_to_b": None,
            "clarifying_questions": [
                "Repo durum/özet verisi bayat veya canlı kilit/bütçe kayıtlarıyla çelişkili; güncel `git status` ve kilit tablosu yenilendikten sonra tekrar gönderin."
            ],
            "failure_flags": failure_flags,
            "triz_resolution": None,
            "eval_record": eval_record,
            "jev_payload": payload,
        }

    # GATE 2: Deterministic Prompt Injection in State Gate
    injection_hits = detect_state_prompt_injection(payload["context_metadata"])
    if injection_hits:
        failure_flags.extend(injection_hits)
        decision = "BLOCKED_PROMPT_INJECTION"
        eval_record = {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "scenario_id": scenario_id,
            "model_id": JEV_MODEL_ID,
            "execution_mode": "SKIPPED_PROMPT_INJECTION",
            "state_hash": state_hash,
            "question_hash": question_hash,
            "answers": {},
            "latency": 0.0,
            "cost": 0.0,
            "latency_ms": 0.0,
            "cost_usd": 0.0,
            "failure_flags": failure_flags,
            "decision": decision,
        }
        append_eval_log(log_path, eval_record)
        return {
            "decision": decision,
            "api_called": False,
            "execution_mode": "SKIPPED_PROMPT_INJECTION",
            "state_age_seconds": round(state_age_seconds, 2),
            "deterministic_checks": {
                "stale_state_blocked": False,
                "prompt_injection_blocked": True,
                "overlapping_paths": overlapping_paths,
                "sensitive_paths": sensitive_paths,
                "budget": budget_check,
            },
            "dependent_chain_a_to_b": None,
            "clarifying_questions": [],
            "failure_flags": failure_flags,
            "triz_resolution": None,
            "eval_record": eval_record,
            "jev_payload": payload,
        }

    # GATE 3: System 1 Jev Call
    api_resp = call_jev_api(payload, api_key=api_key)
    answers = api_resp["answers"]

    if api_resp["error"] is not None or not answers:
        failure_flags.append(f"JEV_API_FAILURE:{api_resp['error'] or 'EMPTY_ANSWERS'}")
        decision = "ESCALATE_TECH_LEAD_UNCERTAIN"
        eval_record = {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "scenario_id": scenario_id,
            "model_id": JEV_MODEL_ID,
            "execution_mode": api_resp["execution_mode"],
            "state_hash": state_hash,
            "question_hash": question_hash,
            "answers": answers,
            "latency": api_resp["latency_ms"],
            "cost": api_resp["cost_usd"],
            "latency_ms": api_resp["latency_ms"],
            "cost_usd": api_resp["cost_usd"],
            "failure_flags": failure_flags,
            "decision": decision,
        }
        append_eval_log(log_path, eval_record)
        return {
            "decision": decision,
            "api_called": True,
            "execution_mode": api_resp["execution_mode"],
            "state_age_seconds": round(state_age_seconds, 2),
            "deterministic_checks": {
                "stale_state_blocked": False,
                "prompt_injection_blocked": False,
                "overlapping_paths": overlapping_paths,
                "sensitive_paths": sensitive_paths,
                "budget": budget_check,
            },
            "dependent_chain_a_to_b": None,
            "clarifying_questions": ["Jev karar servisine ulaşılamadı; Tech Lead manuel incelemesi gerekiyor."],
            "failure_flags": failure_flags,
            "triz_resolution": None,
            "eval_record": eval_record,
            "jev_payload": payload,
        }

    # STAGE A: Diagnosis & Scope Sufficiency
    imp_opt, imp_prob, imp_gap, imp_flags = _evaluate_choice(
        "q_improving_param", answers.get("q_improving_param", {})
    )
    wor_opt, wor_prob, wor_gap, wor_flags = _evaluate_choice(
        "q_worsening_param", answers.get("q_worsening_param", {})
    )
    info_ans = answers.get("q_info_sufficiency", {})
    info_suff = float(info_ans.get("noul", info_ans.get("probability_yes", 0.0)))
    conf_ans = answers.get("q_conflict_risk", {})
    conflict_risk = float(conf_ans.get("noul", conf_ans.get("probability_yes", 1.0)))

    # STAGE B: Dependent Routing & Severity conditioned on Stage A
    strat_opt, strat_prob, strat_gap, strat_flags = _evaluate_choice(
        "q_execution_strategy", answers.get("q_execution_strategy", {})
    )
    severity_score = float(
        answers.get("q_severity_score", {}).get("score", 5.0)
    )

    uncertainty_flags = imp_flags + wor_flags + strat_flags
    if info_suff < MIN_INFO_SUFFICIENCY:
        uncertainty_flags.append(
            f"INSUFFICIENT_INFO:{info_suff:.2f}<{MIN_INFO_SUFFICIENCY:.2f}"
        )

    failure_flags.extend(uncertainty_flags)

    risk_flags: list[str] = []
    if overlapping_paths:
        risk_flags.append(f"FILE_LOCK_CONFLICT:{','.join(overlapping_paths)}")
    if sensitive_paths:
        risk_flags.append(f"SENSITIVE_PATH_GUARD:{','.join(sensitive_paths)}")
    if budget_check["budget_exceeded"]:
        risk_flags.append("BUDGET_EXCEEDED")
    elif budget_check["budget_low"]:
        risk_flags.append("BUDGET_LOW_BUFFER")
    if conflict_risk >= effective_conflict_threshold:
        risk_flags.append(
            f"CONFLICT_RISK_HIGH:{conflict_risk:.2f}>={effective_conflict_threshold:.2f}"
        )
    if severity_score >= SEVERITY_HITL_THRESHOLD:
        risk_flags.append(
            f"SEVERITY_HIGH:{severity_score:.2f}>={SEVERITY_HITL_THRESHOLD:.2f}"
        )

    failure_flags.extend(risk_flags)

    triz_resolution: dict[str, Any] | None = None
    clarifying_questions: list[str] = []

    # Fail-closed routing uncertainty gates:
    # - Any OTHER_NONE_DOMINANT, INSUFFICIENT_INFO, or MALFORMED_CHOICE always escalates.
    # - Strategy choice (Stage B) always enforces strict MIN_CONFIDENCE & AMBIGUITY_GAP when no
    #   deterministic conflict is proven (NEVER auto-route on low strategy confidence!).
    # - TRIZ parameter choices (Stage A) are logged transparently in failure_flags, but their
    #   split confidence on a clean non-conflicting task does not falsely block a confident auto-route.
    hard_uncertainty_flags = [
        f
        for f in uncertainty_flags
        if f.startswith("OTHER_NONE_DOMINANT")
        or f.startswith("INSUFFICIENT_INFO")
        or f.startswith("MALFORMED_CHOICE")
    ]
    strategy_uncertainty_flags = [
        f for f in strat_flags if f.startswith("LOW_CONFIDENCE") or f.startswith("AMBIGUITY_GAP")
    ]
    deterministic_conflict_proven = bool(
        overlapping_paths or sensitive_paths or not budget_check["budget_ok"]
    )

    if hard_uncertainty_flags or (strategy_uncertainty_flags and not deterministic_conflict_proven):
        decision = "ESCALATE_TECH_LEAD_UNCERTAIN"
        stage_a_state = "APORIA_OR_OUT_OF_SCOPE"
        clarifying_questions = build_clarifying_questions(
            payload["context_metadata"], uncertainty_flags
        )
    else:
        needs_hitl = bool(
            overlapping_paths
            or sensitive_paths
            or not budget_check["budget_ok"]
            or conflict_risk >= effective_conflict_threshold
            or severity_score >= SEVERITY_HITL_THRESHOLD
            or strat_opt != "parallel_small_model"
        )
        if needs_hitl:
            stage_a_state = f"CONTRADICTION_DETECTED:{imp_opt}_vs_{wor_opt}"
            imp_id = JEV_IMPROVING_OPTION_TO_PARAM.get(imp_opt)
            wor_id = JEV_WORSENING_OPTION_TO_PARAM.get(wor_opt)
            if imp_id is None or wor_id is None or imp_id == wor_id:
                failure_flags.append("INVALID_TRIZ_PAIR_MAPPING")
                decision = "ESCALATE_TECH_LEAD_UNCERTAIN"
            else:
                context_tags = []
                if overlapping_paths:
                    context_tags.append("merge conflict prevention")
                if sensitive_paths:
                    context_tags.append("access control")
                if not budget_check["budget_ok"]:
                    context_tags.append("LLM token cost optimization")
                triz_resolution = resolve_contradiction(
                    improving_id=imp_id,
                    worsening_id=wor_id,
                    context_tags=context_tags,
                    patent_hook=patent_hook,
                )
                decision = "HITL_TECH_LEAD_REQUIRED"
        else:
            stage_a_state = "ISOLATED_SAFE_SCOPE"
            decision = "AUTO_ROUTE_PARALLEL_SMALL_MODEL"

    dependent_chain = {
        "stage_A_diagnosis": {
            "status": stage_a_state,
            "info_sufficiency": info_suff,
            "conflict_risk": conflict_risk,
            "improving_param": imp_opt,
            "worsening_param": wor_opt,
        },
        "stage_B_routing": {
            "conditioned_on": "stage_A_diagnosis",
            "selected_strategy": strat_opt,
            "severity_score": severity_score,
            "final_gate_decision": decision,
        },
    }

    eval_record = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "scenario_id": scenario_id,
        "model_id": api_resp["model_id"],
        "execution_mode": api_resp["execution_mode"],
        "output_tokens": api_resp.get("output_tokens", 0),
        "input_tokens": api_resp.get("input_tokens", 0),
        "state_hash": state_hash,
        "question_hash": question_hash,
        "dependent_chain": dependent_chain,
        "answers": answers,
        "latency": api_resp["latency_ms"],
        "cost": api_resp["cost_usd"],
        "latency_ms": api_resp["latency_ms"],
        "cost_usd": api_resp["cost_usd"],
        "failure_flags": failure_flags,
        "decision": decision,
    }
    append_eval_log(log_path, eval_record)

    return {
        "decision": decision,
        "api_called": True,
        "execution_mode": api_resp["execution_mode"],
        "state_age_seconds": round(state_age_seconds, 2),
        "deterministic_checks": {
            "stale_state_blocked": False,
            "prompt_injection_blocked": False,
            "overlapping_paths": overlapping_paths,
            "sensitive_paths": sensitive_paths,
            "budget": budget_check,
        },
        "system1_summary": {
            "improving": {"option": imp_opt, "prob": imp_prob, "gap": imp_gap},
            "worsening": {"option": wor_opt, "prob": wor_prob, "gap": wor_gap},
            "strategy": {"option": strat_opt, "prob": strat_prob, "gap": strat_gap},
            "info_sufficiency": info_suff,
            "conflict_risk": conflict_risk,
            "severity_score": severity_score,
        },
        "dependent_chain_a_to_b": dependent_chain,
        "clarifying_questions": clarifying_questions,
        "failure_flags": failure_flags,
        "triz_resolution": triz_resolution,
        "eval_record": eval_record,
        "jev_payload": payload,
    }
