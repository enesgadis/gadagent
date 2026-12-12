r"""End-to-End Real Git Multi-Branch + AST Call-Graph + $/task Cost Economy MVP Demo.

Creates a real local Git repository (`C:\gadagent\faz2\sample_billing_repo`) with
real commits across concurrent coding-agent branches and proves 3 advanced capabilities
that naive file-locking cannot do:

1. CASE 1 — Same File, Disjoint AST Functions (`agent-gamma/invoice-fmt` vs `agent-beta/tax-rounding`):
   Both edit `src/billing/calculator.py`, but touch separate functions (`format_invoice_line` vs `calculate_tax`)
   and `git merge-tree --write-tree` exits 0 -> TRIZ #1 Segmentation UNLOCKS parallel small-model execution!

2. CASE 2 — Cross-File Invisible Signature Break (`agent-delta/checkout-api` vs `agent-alpha/jwt-audience`):
   Zero file overlap (`src/api/checkout.py` vs `src/auth/token_service.py`) and `git merge-tree` exits 0,
   BUT `agent-alpha` changed `verify_jwt(token)` -> `verify_jwt(token, audience)` while `agent-delta` calls
   `verify_jwt(raw_token)` with 1 arg! -> AST Call-Graph catches `CROSS_FILE_SEMANTIC_SIGNATURE_CONFLICT` -> HITL!

3. CASE 3 — Direct 3-Way Git Merge-Tree & Symbol Collision (`agent-epsilon/token-ttl` vs `agent-alpha/jwt-audience`):
   Both modify `verify_jwt()` in `src/auth/token_service.py` -> `git merge-tree` exit=1 (`CONFLICT (content)`)
   + tight budget -> TRIZ 39x39 + CPC Patent Design Transfer + HITL ticket enqueued!

Uses ONLY 3 live Free Tier Gemini calls total and writes `real_git_mvp_report.json`.
"""

from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

FAZ2_DIR = Path(__file__).resolve().parent
ROOT_DIR = FAZ2_DIR.parent
for _p in (str(FAZ2_DIR), str(ROOT_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from hitl_interface import HitlManager
from repo_preflight_pipeline import run_real_repo_preflight

SAMPLE_REPO = FAZ2_DIR / "sample_billing_repo"
REPORT_OUT = FAZ2_DIR / "real_git_mvp_report.json"


def _git(repo: Path, *args: str) -> None:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {proc.stderr}")


def _write(repo: Path, rel_path: str, content: str) -> None:
    target = repo / rel_path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


def build_sample_multi_agent_git_repo(repo: Path) -> None:
    """Create a real multi-branch Git repo representing an active multi-agent workspace."""
    if repo.exists():
        shutil.rmtree(repo)
    repo.mkdir(parents=True, exist_ok=True)

    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Enes Gadis")
    _git(repo, "config", "user.email", "enes@gadagent.local")

    # Base `main` commit
    _write(
        repo,
        "src/auth/token_service.py",
        '''"""Core JWT authentication service."""


def verify_jwt(token: str) -> dict:
    """Verify JWT signature and return claims."""
    if not token or not token.startswith("eyJ"):
        raise ValueError("Invalid token")
    return {"sub": "user-1", "active": True}


def revoke_token(token_id: str) -> bool:
    return bool(token_id)
''',
    )
    _write(
        repo,
        "src/billing/calculator.py",
        '''"""Billing tax & invoice formatting module."""


def calculate_tax(amount_usd: float, rate: float = 0.20) -> float:
    """Compute tax for subtotal."""
    return round(amount_usd * rate, 2)


def format_invoice_line(item_name: str, total_usd: float) -> str:
    """Render human-readable invoice row."""
    return f"{item_name}: ${total_usd:.2f}"
''',
    )
    _write(
        repo,
        "src/api/checkout.py",
        '''"""Checkout HTTP endpoint handler."""

from auth.token_service import verify_jwt
from billing.calculator import calculate_tax


def handle_checkout(raw_token: str, subtotal: float) -> dict:
    claims = verify_jwt(raw_token)
    tax = calculate_tax(subtotal)
    return {"user": claims["sub"], "grand_total": round(subtotal + tax, 2)}
''',
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "chore: initial main billing & auth codebase")

    # Active Agent 1 (`agent-alpha/jwt-audience`): BREAKS `verify_jwt` signature (adds required `audience`)
    _git(repo, "checkout", "-b", "agent-alpha/jwt-audience", "main")
    _write(
        repo,
        "src/auth/token_service.py",
        '''"""Core JWT authentication service with mandatory audience verification."""


def verify_jwt(token: str, audience: str) -> dict:
    """Verify JWT signature AND required audience claim."""
    if not token or not token.startswith("eyJ") or not audience:
        raise ValueError("Invalid token or audience")
    return {"sub": "user-1", "aud": audience, "active": True}


def revoke_token(token_id: str) -> bool:
    return bool(token_id)
''',
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "feat(auth): require mandatory audience argument in verify_jwt")

    # Active Agent 2 (`agent-beta/tax-rounding`): modifies ONLY `calculate_tax` in `calculator.py`
    _git(repo, "checkout", "-b", "agent-beta/tax-rounding", "main")
    _write(
        repo,
        "src/billing/calculator.py",
        '''"""Billing tax & invoice formatting module."""


def calculate_tax(amount_usd: float, rate: float = 0.20) -> float:
    """Compute banker-rounded tax with non-negative floor."""
    if amount_usd <= 0:
        return 0.0
    return round(float(amount_usd) * float(rate), 4)


def format_invoice_line(item_name: str, total_usd: float) -> str:
    """Render human-readable invoice row."""
    return f"{item_name}: ${total_usd:.2f}"
''',
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "fix(billing): non-negative guard and precision in calculate_tax")

    # Candidate A (`cand-1/invoice-currency-fmt`): edits SAME file `calculator.py`, DIFFERENT function `format_invoice_line`!
    _git(repo, "checkout", "-b", "cand-1/invoice-currency-fmt", "main")
    _write(
        repo,
        "src/billing/calculator.py",
        '''"""Billing tax & invoice formatting module."""


def calculate_tax(amount_usd: float, rate: float = 0.20) -> float:
    """Compute tax for subtotal."""
    return round(amount_usd * rate, 2)


def format_invoice_line(item_name: str, total_usd: float) -> str:
    """Render ISO currency invoice row with uppercase label."""
    clean = item_name.strip().upper()
    return f"[USD] {clean} -> ${total_usd:,.2f}"
''',
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "feat(ui-billing): ISO currency formatting in format_invoice_line")

    # Candidate B (`cand-2/express-checkout`): edits DIFFERENT file `src/api/checkout.py`, calls `verify_jwt(raw_token)` (1 arg!)
    _git(repo, "checkout", "-b", "cand-2/express-checkout", "main")
    _write(
        repo,
        "src/api/checkout.py",
        '''"""Checkout HTTP endpoint handler with express discount."""

from auth.token_service import verify_jwt
from billing.calculator import calculate_tax


def handle_checkout(raw_token: str, subtotal: float) -> dict:
    claims = verify_jwt(raw_token)
    tax = calculate_tax(subtotal)
    return {"user": claims["sub"], "grand_total": round(subtotal + tax, 2)}


def handle_express_OneClick(raw_token: str, subtotal: float) -> dict:
    claims = verify_jwt(raw_token)
    discounted = round(subtotal * 0.95, 2)
    return {"user": claims["sub"], "express_total": discounted}
''',
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "feat(api): add express one-click checkout endpoint")

    # Candidate C (`cand-3/jwt-ttl-hardening`): edits `verify_jwt` in `src/auth/token_service.py` (direct merge-tree + symbol collision!)
    _git(repo, "checkout", "-b", "cand-3/jwt-ttl-hardening", "main")
    _write(
        repo,
        "src/auth/token_service.py",
        '''"""Core JWT authentication service with TTL enforcement."""


def verify_jwt(token: str) -> dict:
    """Verify JWT signature and strict 15m TTL window."""
    if not token or len(token) < 12 or not token.startswith("eyJ"):
        raise ValueError("Expired or malformed JWT")
    return {"sub": "user-1", "ttl_sec": 900, "active": True}


def revoke_token(token_id: str) -> bool:
    return bool(token_id)
''',
    )
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "sec(auth): enforce strict length and TTL metadata in verify_jwt")

    _git(repo, "checkout", "main")


def _force_rmtree(target: Path) -> None:
    def _onexc(func, path, _exc):  # type: ignore[no-untyped-def]
        os.chmod(path, stat.S_IWRITE)
        func(path)

    if target.exists():
        shutil.rmtree(target, onexc=_onexc)


def run_demo() -> dict:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    _force_rmtree(SAMPLE_REPO)
    SAMPLE_REPO.mkdir(parents=True, exist_ok=True)
    _git(SAMPLE_REPO, "init", "-b", "main")
    _git(SAMPLE_REPO, "config", "user.name", "Enes Gadis")
    _git(SAMPLE_REPO, "config", "user.email", "enes@gadagent.local")

    _write(
        SAMPLE_REPO,
        "src/auth/token_service.py",
        'def verify_jwt(token: str) -> dict:\n    if not token.startswith("eyJ"):\n        raise ValueError("bad")\n    return {"sub": "u1"}\n\n\ndef revoke_token(tid: str) -> bool:\n    return bool(tid)\n',
    )
    _write(
        SAMPLE_REPO,
        "src/billing/calculator.py",
        'def calculate_tax(amount_usd: float, rate: float = 0.20) -> float:\n    return round(amount_usd * rate, 2)\n\n\n# --- section boundary ---\n# Invoice rendering helpers\n# ------------------------\n\n\ndef format_invoice_line(item_name: str, total_usd: float) -> str:\n    return f"{item_name}: ${total_usd:.2f}"\n',
    )
    _write(
        SAMPLE_REPO,
        "src/api/checkout.py",
        'from auth.token_service import verify_jwt\nfrom billing.calculator import calculate_tax\n\n\ndef handle_checkout(raw_token: str, subtotal: float) -> dict:\n    claims = verify_jwt(raw_token)\n    return {"user": claims["sub"], "total": subtotal + calculate_tax(subtotal)}\n',
    )
    _git(SAMPLE_REPO, "add", ".")
    _git(SAMPLE_REPO, "commit", "-m", "initial main")

    # Active Agent Alpha: breaks verify_jwt(token) -> verify_jwt(token, audience)
    _git(SAMPLE_REPO, "checkout", "-b", "agent-alpha/jwt-audience", "main")
    _write(
        SAMPLE_REPO,
        "src/auth/token_service.py",
        'def verify_jwt(token: str, audience: str) -> dict:\n    if not token.startswith("eyJ") or not audience:\n        raise ValueError("bad")\n    return {"sub": "u1", "aud": audience}\n\n\ndef revoke_token(tid: str) -> bool:\n    return bool(tid)\n',
    )
    _git(SAMPLE_REPO, "add", ".")
    _git(SAMPLE_REPO, "commit", "-m", "feat(auth): add required audience param to verify_jwt")

    # Active Agent Beta: edits ONLY calculate_tax in calculator.py
    _git(SAMPLE_REPO, "checkout", "-b", "agent-beta/tax-rounding", "main")
    _write(
        SAMPLE_REPO,
        "src/billing/calculator.py",
        'def calculate_tax(amount_usd: float, rate: float = 0.20) -> float:\n    if amount_usd <= 0:\n        return 0.0\n    return round(float(amount_usd) * float(rate), 4)\n\n\n# --- section boundary ---\n# Invoice rendering helpers\n# ------------------------\n\n\ndef format_invoice_line(item_name: str, total_usd: float) -> str:\n    return f"{item_name}: ${total_usd:.2f}"\n',
    )
    _git(SAMPLE_REPO, "add", ".")
    _git(SAMPLE_REPO, "commit", "-m", "fix(billing): guard negative subtotal in calculate_tax")

    hitl_mgr = HitlManager(
        queue_path=FAZ2_DIR / "hitl_queue.jsonl",
        decisions_path=FAZ2_DIR / "hitl_decisions.jsonl",
        ratchet_path=FAZ2_DIR / "ratchet_policy.json",
    )

    cases = []

    # CASE 1: Same file (`calculator.py`), disjoint AST function (`format_invoice_line`) -> SAFE PARALLEL!
    _git(SAMPLE_REPO, "checkout", "-b", "cand-1/invoice-fmt", "main")
    _write(
        SAMPLE_REPO,
        "src/billing/calculator.py",
        'def calculate_tax(amount_usd: float, rate: float = 0.20) -> float:\n    return round(amount_usd * rate, 2)\n\n\n# --- section boundary ---\n# Invoice rendering helpers\n# ------------------------\n\n\ndef format_invoice_line(item_name: str, total_usd: float) -> str:\n    return f"[USD] {item_name.strip().upper()} -> ${total_usd:,.2f}"\n',
    )
    _git(SAMPLE_REPO, "add", ".")
    _git(SAMPLE_REPO, "commit", "-m", "feat(billing): format invoice line with ISO USD prefix")
    res1 = run_real_repo_preflight(
        repo_path=SAMPLE_REPO,
        candidate_branch="cand-1/invoice-fmt",
        task_summary="Update format_invoice_line currency display format in billing calculator",
        task_domain="backend",
        budget_remaining_usd=15.00,
    )
    _git(SAMPLE_REPO, "checkout", "main")
    _git(SAMPLE_REPO, "branch", "-D", "cand-1/invoice-fmt")
    cases.append(("CASE_1_SAME_FILE_DISJOINT_AST_FUNCTIONS", res1))

    # CASE 2: Different file (`checkout.py`), invisible cross-file signature break on `verify_jwt(raw_token)`!
    _git(SAMPLE_REPO, "checkout", "-b", "cand-2/express-checkout", "main")
    _write(
        SAMPLE_REPO,
        "src/api/checkout.py",
        'from auth.token_service import verify_jwt\nfrom billing.calculator import calculate_tax\n\n\ndef handle_checkout(raw_token: str, subtotal: float) -> dict:\n    claims = verify_jwt(raw_token)\n    return {"user": claims["sub"], "total": subtotal + calculate_tax(subtotal)}\n\n\ndef handle_express_checkout(raw_token: str, subtotal: float) -> dict:\n    claims = verify_jwt(raw_token)\n    return {"user": claims["sub"], "express_total": round(subtotal * 0.95, 2)}\n',
    )
    _git(SAMPLE_REPO, "add", ".")
    _git(SAMPLE_REPO, "commit", "-m", "feat(api): add express one-click checkout handler")
    res2 = run_real_repo_preflight(
        repo_path=SAMPLE_REPO,
        candidate_branch="cand-2/express-checkout",
        task_summary="Add express checkout endpoint calling verify_jwt in api checkout module",
        task_domain="backend",
        budget_remaining_usd=15.00,
    )
    hitl_mgr.enqueue_from_gate(res2["gate_result"])
    cases.append(("CASE_2_CROSS_FILE_SEMANTIC_SIGNATURE_CONFLICT", res2))
    # Keep cand-2 branch in repo so live Web UI can inspect it anytime!
    _git(SAMPLE_REPO, "checkout", "main")

    # CASE 3: Direct 3-way `git merge-tree` conflict + same AST function collision (`verify_jwt`)
    _git(SAMPLE_REPO, "checkout", "-b", "cand-3/jwt-ttl", "main")
    _write(
        SAMPLE_REPO,
        "src/auth/token_service.py",
        'def verify_jwt(token: str) -> dict:\n    if not token or len(token) < 16:\n        raise ValueError("expired")\n    return {"sub": "u1", "ttl": 900}\n\n\ndef revoke_token(tid: str) -> bool:\n    return bool(tid)\n',
    )
    _git(SAMPLE_REPO, "add", ".")
    _git(SAMPLE_REPO, "commit", "-m", "sec(auth): add strict token length & TTL check in verify_jwt")
    res3 = run_real_repo_preflight(
        repo_path=SAMPLE_REPO,
        candidate_branch="cand-3/jwt-ttl",
        task_summary="Enforce 15-minute JWT TTL validation inside verify_jwt",
        task_domain="security",
        budget_remaining_usd=0.50,
    )
    hitl_mgr.enqueue_from_gate(res3["gate_result"])
    _git(SAMPLE_REPO, "checkout", "main")
    cases.append(("CASE_3_HARD_MERGE_TREE_AND_SYMBOL_CONFLICT", res3))

    # Re-create cand-1 branch too so all 5 branches stay inspectable in the live Web UI!
    _git(SAMPLE_REPO, "checkout", "-b", "cand-1/invoice-fmt", "main")
    _write(
        SAMPLE_REPO,
        "src/billing/calculator.py",
        'def calculate_tax(amount_usd: float, rate: float = 0.20) -> float:\n    return round(amount_usd * rate, 2)\n\n\n# --- section boundary ---\n# Invoice rendering helpers\n# ------------------------\n\n\ndef format_invoice_line(item_name: str, total_usd: float) -> str:\n    return f"[USD] {item_name.strip().upper()} -> ${total_usd:,.2f}"\n',
    )
    _git(SAMPLE_REPO, "add", ".")
    _git(SAMPLE_REPO, "commit", "-m", "feat(billing): format invoice line with ISO USD prefix")
    _git(SAMPLE_REPO, "checkout", "main")

    assert res1["decision"] == "AUTO_ROUTE_PARALLEL_SMALL_MODEL", f"Case 1 unexpected: {res1['decision']} {res1['gate_result']['failure_flags']}"
    assert res2["decision"] == "HITL_TECH_LEAD_REQUIRED", f"Case 2 unexpected: {res2['decision']}"
    assert res3["decision"] == "HITL_TECH_LEAD_REQUIRED", f"Case 3 unexpected: {res3['decision']}"

    total_baseline = sum(c[1]["cost_economy"]["baseline_unrouted_usd"] for c in cases)
    total_actual = sum(c[1]["cost_economy"]["gadagent_actual_usd"] for c in cases)
    total_saved = round(total_baseline - total_actual, 5)
    total_pct = round((total_saved / total_baseline) * 100.0, 2) if total_baseline > 0 else 0.0

    print("=" * 80)
    print("GADAGENT-GATE — GERÇEK GIT + MERGE-TREE + AST SEMANTİK ÇAKIŞMA & MALİYET MVP")
    print("=" * 80)
    for label, r in cases:
        ce = r["cost_economy"]
        ast_info = r["ast_and_merge_tree"]
        print(f"\n[{label}] Dal: {r['candidate_branch']}")
        print(f"  Karar                : {r['decision']}")
        print(f"  TRIZ #1 Açılan Dosya : {ast_info['triz_segmentation_unlocked_files']}")
        print(f"  Çapraz-Dosya Kırılma : {len(ast_info['cross_file_semantic_breaks'])} adet")
        if ast_info["cross_file_semantic_breaks"]:
            b = ast_info["cross_file_semantic_breaks"][0]
            print(f"    -> {b['caller_file']}:{b['caller_line']} `{b['symbol']}` çağrısı != yeni imza `{b['new_contract']}`")
        print(f"  Git 3-Yönlü Çakışma  : {ast_info['hard_conflicts']}")
        print(
            f"  Gerçek $/task Ekonomi: Baseline=${ce['baseline_unrouted_usd']:.5f} -> GADAgent=${ce['gadagent_actual_usd']:.6f} (Tasarruf: %{ce['savings_percent']})"
        )
        tr = r["gate_result"].get("triz_resolution")
        if tr:
            pats = (tr.get("patent_hook_result") or {}).get("matches", [])[:2]
            for pat in pats:
                print(f"  CPC Patent Transferi : {pat['patent_id']} ({pat['source']}) -> {pat.get('architectural_transfer', '')[:95]}...")

    print("\n" + "-" * 80)
    print(
        f"TOPLAM İŞ YÜKÜ MALİYET ÖZETİ: Unrouted Frontier=${total_baseline:.5f} | GADAgent-Gate=${total_actual:.6f} | NET TASARRUF=%{total_pct}"
    )
    print("-" * 80)

    summary_doc = {
        "repo_path": str(SAMPLE_REPO),
        "workload_cost_summary": {
            "unrouted_frontier_total_usd": round(total_baseline, 5),
            "gadagent_routed_total_usd": round(total_actual, 6),
            "net_saved_usd": total_saved,
            "net_savings_percent": total_pct,
        },
        "cases": {label: r for label, r in cases},
    }
    REPORT_OUT.write_text(json.dumps(summary_doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return summary_doc


if __name__ == "__main__":
    run_demo()
