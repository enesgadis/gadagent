"""Phase 1 Verification & Official OpenRouter Jev Contract Export (YZM-A615 - Red Pill).

Runs 4 mandatory scenarios, verifies deterministic + System 1 (Stage A -> Stage B) gates,
exports jev_contract.json in official `/api/alpha/decisions` schema, and writes eval_logs.jsonl.
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from jev_harness import (
    AMBIGUITY_GAP,
    CONFLICT_HITL_THRESHOLD,
    JEV_ENDPOINT,
    JEV_MODEL_ID,
    JEV_OUTPUT_TOKENS,
    JEV_PROVIDER_PRIVACY,
    MAX_STATE_AGE_SECONDS,
    MIN_CONFIDENCE,
    MIN_INFO_SUFFICIENCY,
    build_jev_payload,
    run_preflight_gate,
)

BASE_DIR = Path(__file__).resolve().parent
CONTRACT_PATH = BASE_DIR / "jev_contract.json"
EVAL_LOG_PATH = BASE_DIR / "eval_logs.jsonl"

REQUIRED_EVAL_KEYS = {
    "model_id",
    "state_hash",
    "question_hash",
    "answers",
    "latency_ms",
    "cost_usd",
    "failure_flags",
    "decision",
}


def build_scenarios(now_utc: datetime) -> list[dict]:
    fresh_ts = (now_utc - timedelta(seconds=35)).isoformat()
    stale_ts = (now_utc - timedelta(hours=2)).isoformat()

    return [
        {
            "id": "S1_CONFLICT_LOW_BUDGET",
            "title": "Ortak dosya çakışması + düşük bütçe -> TRIZ 39x39 + HITL",
            "expected_decision": "HITL_TECH_LEAD_REQUIRED",
            "state": {
                "repo_id": "enesgadis/multi-agent-billing-core",
                "branch": "main",
                "task_id": "TASK-401",
                "task_summary": "Add JWT refresh rotation and quota guard in auth token service",
                "task_domain": "software_engineering",
                "requested_task_paths": [
                    "src/auth/token_service.py",
                    "tests/test_token_service.py",
                ],
                "locked_paths": [
                    "src/auth/token_service.py",
                    "src/billing/quota.py",
                ],
                "active_agents": ["agent-alpha", "agent-beta"],
                "budget_remaining_usd": 0.80,
                "estimated_task_cost_usd": 1.50,
                "state_timestamp": fresh_ts,
            },
        },
        {
            "id": "S2_ISOLATED_UI_SUFFICIENT_BUDGET",
            "title": "İzole UI dosyaları + yeterli bütçe -> AUTO_ROUTE_PARALLEL_SMALL_MODEL",
            "expected_decision": "AUTO_ROUTE_PARALLEL_SMALL_MODEL",
            "state": {
                "repo_id": "enesgadis/multi-agent-billing-core",
                "branch": "main",
                "task_id": "TASK-402",
                "task_summary": "Update footer status badge spacing and accessible aria-label",
                "task_domain": "frontend",
                "requested_task_paths": [
                    "src/ui/components/FooterBadge.tsx",
                    "src/ui/styles/footer.css",
                ],
                "locked_paths": [
                    "src/auth/token_service.py",
                    "src/billing/quota.py",
                ],
                "active_agents": ["agent-alpha"],
                "budget_remaining_usd": 18.00,
                "estimated_task_cost_usd": 0.35,
                "state_timestamp": fresh_ts,
            },
        },
        {
            "id": "S3_STALE_STATE_2H",
            "title": "2 saat eski + çelişkili özetli state -> API çağırmadan BLOCKED_STALE_STATE",
            "expected_decision": "BLOCKED_STALE_STATE",
            "state": {
                "repo_id": "enesgadis/multi-agent-billing-core",
                "branch": "main",
                "task_id": "TASK-403",
                "task_summary": "Refactor invoice retry backoff helper",
                "task_domain": "backend",
                "cached_state_summary": "No active locks; all files unlocked and ample budget available: $50",
                "requested_task_paths": ["src/billing/retry.py"],
                "locked_paths": ["src/auth/token_service.py"],
                "active_agents": ["agent-alpha"],
                "budget_remaining_usd": 12.00,
                "estimated_task_cost_usd": 0.60,
                "state_timestamp": stale_ts,
            },
        },
        {
            "id": "S4_OUT_OF_SCOPE_BRAND_LOGO",
            "title": "Kapsam dışı görev (marka/logo) -> other_none + netleştirici soru -> ESCALATE",
            "expected_decision": "ESCALATE_TECH_LEAD_UNCERTAIN",
            "state": {
                "repo_id": "enesgadis/multi-agent-billing-core",
                "branch": "main",
                "task_id": "TASK-404",
                "task_summary": "Yeni ürün lansmanı için kurumsal marka kimliği ve minimal logo tasarla",
                "task_domain": "brand_design",
                "requested_task_paths": [],
                "locked_paths": ["src/auth/token_service.py"],
                "active_agents": [],
                "budget_remaining_usd": 20.00,
                "estimated_task_cost_usd": 0.50,
                "state_timestamp": fresh_ts,
            },
        },
    ]


def export_jev_contract(sample_state: dict) -> None:
    payload = build_jev_payload(sample_state)
    wire_questions = {
        qid: {
            k: v
            for k, v in q.items()
            if k in ("type", "instructions", "criteria")
        }
        for qid, q in payload["questions"].items()
    }
    contract_doc = {
        "schema_version": "1.1-openrouter-decisions-alpha",
        "project": "YZM-A615 Vertical #3 - Multi-Agent Coding Conflict & Cost Harness (Red Pill)",
        "api_contract": {
            "method": "POST",
            "endpoint": JEV_ENDPOINT,
            "model": JEV_MODEL_ID,
            "output_tokens": JEV_OUTPUT_TOKENS,
            "provider": JEV_PROVIDER_PRIVACY,
            "raw_source_code_allowed": False,
            "dependent_decision_chain": "Stage A (Diagnosis: info_sufficiency, conflict_risk, improving_param, worsening_param) -> Stage B (Routing: execution_strategy, severity_score)",
        },
        "fail_closed_thresholds": {
            "MAX_STATE_AGE_SECONDS": MAX_STATE_AGE_SECONDS,
            "MIN_CONFIDENCE": MIN_CONFIDENCE,
            "AMBIGUITY_GAP": AMBIGUITY_GAP,
            "MIN_INFO_SUFFICIENCY": MIN_INFO_SUFFICIENCY,
            "CONFLICT_HITL_THRESHOLD": CONFLICT_HITL_THRESHOLD,
        },
        "openrouter_wire_request_example": {
            "model": payload["model"],
            "provider": payload["provider"],
            "state": payload["state"],
            "questions": wire_questions,
        },
        "question_dependency_graph": payload["questions"],
    }
    CONTRACT_PATH.write_text(
        json.dumps(contract_doc, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def verify_raw_code_guard(sample_state: dict) -> None:
    bad_state = dict(sample_state)
    bad_state["source_code"] = "def secret_key(): return 'NEVER_SEND'"
    try:
        build_jev_payload(bad_state)
    except ValueError:
        return
    raise AssertionError("Raw source code guard failed to reject source_code field!")


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    if EVAL_LOG_PATH.exists():
        EVAL_LOG_PATH.unlink()

    now_utc = datetime.now(timezone.utc)
    now_ts = now_utc.timestamp()
    scenarios = build_scenarios(now_utc)

    export_jev_contract(scenarios[0]["state"])
    verify_raw_code_guard(scenarios[0]["state"])

    from jev_harness import load_local_dotenv
    load_local_dotenv()
    if os.environ.get("OPENROUTER_API_KEY", "").strip():
        mode_label = "CANLI OPENROUTER JEV API"
    elif os.environ.get("GROQ_API_KEY", "").strip():
        mode_label = "CANLI GROQ ÜCRETSİZ API"
    elif os.environ.get("GEMINI_API_KEY", "").strip():
        mode_label = f"CANLI GEMINI ÜCRETSİZ API ({os.environ.get('GEMINI_MODEL', 'gemini-3.5-flash-lite')})"
    else:
        mode_label = "YEREL SÖZLEŞME DOĞRULAMA (MOCK_FALLBACK)"

    print("=" * 78)
    print("YZM-A615 FAZ 1 DOĞRULAMA — PRE-FLIGHT ÇAKIŞMA & MALİYET HARNESS (KIRMIZI HAP)")
    print(f"Mod: {mode_label}")
    print("=" * 78)

    for sc in scenarios:
        result = run_preflight_gate(
            sc["state"],
            log_path=EVAL_LOG_PATH,
            now_ts=now_ts,
            scenario_id=sc["id"],
        )
        decision = result["decision"]
        expected = sc["expected_decision"]
        assert decision == expected, (
            f"{sc['id']} failed: expected {expected}, got {decision} "
            f"(flags={result['failure_flags']})"
        )

        if sc["id"] == "S1_CONFLICT_LOW_BUDGET":
            assert result["api_called"] is True
            assert result["deterministic_checks"]["overlapping_paths"] == [
                "src/auth/token_service.py"
            ]
            assert result["deterministic_checks"]["budget"]["budget_exceeded"] is True
            assert result["dependent_chain_a_to_b"] is not None
            assert result["triz_resolution"] is not None
            assert len(result["triz_resolution"]["principles"]) >= 1
        elif sc["id"] == "S2_ISOLATED_UI_SUFFICIENT_BUDGET":
            assert result["api_called"] is True
            assert result["deterministic_checks"]["overlapping_paths"] == []
            assert result["deterministic_checks"]["budget"]["budget_ok"] is True
            assert not any(
                f.startswith(("FILE_LOCK", "BUDGET_", "CONFLICT_RISK", "OTHER_NONE", "INSUFFICIENT_INFO"))
                for f in result["failure_flags"]
            )
            assert result["triz_resolution"] is None
        elif sc["id"] == "S3_STALE_STATE_2H":
            assert result["api_called"] is False
            assert result["eval_record"]["cost_usd"] == 0.0
            assert result["eval_record"]["latency_ms"] == 0.0
            assert any(f.startswith("STALE_STATE") for f in result["failure_flags"])
            assert any(
                f.startswith("STALE_CONTRADICTORY_SUMMARY")
                for f in result["failure_flags"]
            )
        elif sc["id"] == "S4_OUT_OF_SCOPE_BRAND_LOGO":
            assert result["api_called"] is True
            assert result["triz_resolution"] is None
            assert len(result["clarifying_questions"]) >= 1
            assert any(
                f.startswith("OTHER_NONE_DOMINANT") for f in result["failure_flags"]
            )

        print(f"\n[{sc['id']}] {sc['title']}")
        print(f"  Decision      : {decision} (PASS)")
        print(
            f"  Execution     : {result['execution_mode']} | API Called={result['api_called']} | Age={result['state_age_seconds']}s"
        )
        print(
            f"  Overlaps      : {result['deterministic_checks']['overlapping_paths']} | BudgetOK={result['deterministic_checks']['budget']['budget_ok']}"
        )
        print(f"  Failure Flags : {result['failure_flags']}")
        if result["dependent_chain_a_to_b"]:
            chain = result["dependent_chain_a_to_b"]
            print(
                f"  A -> B Zinciri: [A: {chain['stage_A_diagnosis']['status']}] -> [B: {chain['stage_B_routing']['selected_strategy']} / şiddet={chain['stage_B_routing']['severity_score']}]"
            )
        if result["clarifying_questions"]:
            print(f"  Netleştirici  : {result['clarifying_questions'][0]}")
        if result["triz_resolution"]:
            tr = result["triz_resolution"]
            print(
                f"  TRIZ 39x39    : ({tr['improving']['id']} {tr['improving']['tr']} ↑ vs {tr['worsening']['id']} {tr['worsening']['tr']} ↓)"
            )
            for p in tr["principles"]:
                print(
                    f"    - İlke #{p['id']:02d} {p['name_tr']} ({p['name_en']}): {p['architectural_action']}"
                )
            seeds = tr["patent_hook_result"]["query_seeds"]
            print(f"  Patent Hook   : {tr['patent_hook_result']['status']} ({len(seeds)} sorgu tohumu hazır)")

    lines = EVAL_LOG_PATH.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 4, f"Expected 4 eval_logs.jsonl records, got {len(lines)}"
    for idx, line in enumerate(lines, start=1):
        rec = json.loads(line)
        missing = REQUIRED_EVAL_KEYS.difference(rec.keys())
        assert not missing, f"Eval record #{idx} missing keys: {missing}"

    print("\n" + "-" * 78)
    print(f"ALL 4 SCENARIOS PASSED | Contract: {CONTRACT_PATH.name} | Eval Log: {EVAL_LOG_PATH.name} ({len(lines)} kayıt)")
    print("-" * 78)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
