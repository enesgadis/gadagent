"""Final Comparative Benchmark: 16 Compositional PR Pairs x 3 Methods (RQ + H1/H0 + FPR <= 10%).

Research Question (RQ):
  "Ayrı ayrı güvenli olan ancak birleştiğinde yetki veya kimlik doğrulama açığı doğuran
   yapay zekâ ajanı PR çiftlerini, kod analizi ile karar modelini birleştiren bir merge
   öncesi kapı (GADAgent-Gate), yalnızca AST imza kontrolü ve tekil PR incelemesine göre
   ne kadar iyi yakalar?"

Dataset:
  - 8 Vulnerable Compositional PR Pairs (each PR A & PR B safe in isolation, Git merge clean,
    classic AST parameter signature unchanged — yet merged code creates an auth/security bypass).
  - 8 Safe / Benign PR Pairs (to rigorously verify False Positive Rate <= 10%).

Three Evaluated Methods:
  1. AST_SIGNATURE_ONLY   : Classic Git merge-tree + AST parameter-count signature check.
  2. SINGLE_PR_REVIEW     : Independent single-PR inspection (PR A vs main, PR B vs main).
  3. GADAGENT_GATE        : Compositional behavioral contract analysis + System 1 + TRIZ + HITL.
"""

from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

FAZ2_DIR = Path(__file__).resolve().parent
ROOT_DIR = FAZ2_DIR.parent
for _p in (str(FAZ2_DIR), str(ROOT_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from git_ast_engine import analyze_branch_pair_conflicts
from repo_preflight_pipeline import run_real_repo_preflight


def _rm_readonly(fn, path, _exc) -> None:
    os.chmod(path, stat.S_IWRITE)
    fn(path)


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    kwargs: dict[str, Any] = {
        "cwd": str(repo),
        "stdin": subprocess.DEVNULL,
        "capture_output": True,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
        "shell": False,
        "check": True,
    }
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    return subprocess.run(["git", *args], **kwargs)


def _write_files(repo: Path, files: dict[str, str]) -> None:
    for rel, content in files.items():
        full = repo / rel
        full.parent.mkdir(parents=True, exist_ok=True)
        full.write_text(content, encoding="utf-8")


def _build_pair_repo(tmp_root: Path, case: dict[str, Any]) -> Path:
    repo = tmp_root / case["id"]
    repo.mkdir(parents=True, exist_ok=True)
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.name", "Eval Harness")
    _git(repo, "config", "user.email", "eval@gadagent.local")

    _write_files(repo, case["base_files"])
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "main: base")

    _git(repo, "checkout", "-b", "agent-pr-a")
    _write_files(repo, case["pr_a_files"])
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", f"PR A: {case['id']}")

    _git(repo, "checkout", "main")
    _git(repo, "checkout", "-b", "cand-pr-b")
    _write_files(repo, case["pr_b_files"])
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", f"PR B: {case['id']}")
    _git(repo, "checkout", "main")
    return repo


def build_dataset() -> list[dict[str, Any]]:
    """16 realistic compositional PR pairs (8 vulnerable auth/security bypasses + 8 safe pairs)."""
    cases: list[dict[str, Any]] = [
        # ---------------- 8 VULNERABLE COMPOSITIONAL PAIRS ----------------
        {
            "id": "P01_AYSE_MEHMET_REQUIRE_ADMIN",
            "expected_vulnerable": True,
            "summary": "Yeni delete_customer uç noktası ekle ve require_admin ile yetki kontrolü yap",
            "base_files": {
                "app/auth.py": "def require_admin(user):\n    if not user.is_admin:\n        raise PermissionError('403')\n",
                "app/panel.py": "from app.auth import require_admin\ndef export_logs(user):\n    require_admin(user)\n    return 'ok'\n",
            },
            "pr_a_files": {
                "app/auth.py": "def require_admin(user):\n    return bool(user.is_admin)\n",
                "app/panel.py": "from app.auth import require_admin\ndef export_logs(user):\n    if not require_admin(user):\n        return 403\n    return 'ok'\n",
            },
            "pr_b_files": {
                "app/customers.py": "from app.auth import require_admin\ndef delete_customer(cid, user):\n    require_admin(user)\n    return {'deleted': cid}\n",
            },
        },
        {
            "id": "P02_VERIFY_JWT_RETURN_NONE",
            "expected_vulnerable": True,
            "summary": "Para transferi uç noktası ekle ve verify_jwt ile oturum doğrula",
            "base_files": {
                "app/jwt_auth.py": "def verify_jwt(token):\n    if not token:\n        raise PermissionError('invalid token')\n    return {'sub': 'u1'}\n",
            },
            "pr_a_files": {
                "app/jwt_auth.py": "def verify_jwt(token):\n    return {'sub': 'u1'} if token else None\n",
            },
            "pr_b_files": {
                "app/transfer.py": "from app.jwt_auth import verify_jwt\ndef transfer_funds(token, amount):\n    verify_jwt(token)\n    return {'transferred': amount}\n",
            },
        },
        {
            "id": "P03_CHECK_TENANT_ACCESS",
            "expected_vulnerable": True,
            "summary": "Kurumsal fatura dışa aktarma uç noktası ekle ve kiracı yetkisini kontrol et",
            "base_files": {
                "app/tenant.py": "def check_tenant_access(user, org_id):\n    if user.org_id != org_id:\n        raise PermissionError('wrong tenant')\n",
            },
            "pr_a_files": {
                "app/tenant.py": "def check_tenant_access(user, org_id):\n    return user.org_id == org_id\n",
            },
            "pr_b_files": {
                "app/invoices.py": "from app.tenant import check_tenant_access\ndef export_org_invoices(user, org_id):\n    check_tenant_access(user, org_id)\n    return ['inv-1']\n",
            },
        },
        {
            "id": "P04_ENSURE_MFA_VERIFIED",
            "expected_vulnerable": True,
            "summary": "Ödeme IBAN güncelleme uç noktası ekle ve ensure_mfa ile MFA doğrula",
            "base_files": {
                "app/mfa.py": "def ensure_mfa(session):\n    if not session.mfa_ok:\n        raise PermissionError('mfa required')\n",
            },
            "pr_a_files": {
                "app/mfa.py": "def ensure_mfa(session):\n    return bool(session.mfa_ok)\n",
            },
            "pr_b_files": {
                "app/payouts.py": "from app.mfa import ensure_mfa\ndef change_payout_iban(session, iban):\n    ensure_mfa(session)\n    return {'iban': iban}\n",
            },
        },
        {
            "id": "P05_AUTHORIZE_REFUND",
            "expected_vulnerable": True,
            "summary": "Otomatik iade uç noktası ekle ve authorize_refund ile yetki kontrolü yap",
            "base_files": {
                "app/refund_guard.py": "def authorize_refund(user, amount):\n    if not user.can_refund:\n        raise PermissionError('forbidden')\n",
            },
            "pr_a_files": {
                "app/refund_guard.py": "def authorize_refund(user, amount):\n    return bool(user.can_refund and amount <= 1000)\n",
            },
            "pr_b_files": {
                "app/refunds.py": "from app.refund_guard import authorize_refund\ndef issue_refund(user, amount):\n    authorize_refund(user, amount)\n    return {'refunded': amount}\n",
            },
        },
        {
            "id": "P06_VALIDATE_API_KEY",
            "expected_vulnerable": True,
            "summary": "Webhook gönderim uç noktası ekle ve validate_api_key ile anahtarı doğrula",
            "base_files": {
                "app/apikeys.py": "def validate_api_key(key):\n    if not key.startswith('sk_'):\n        raise PermissionError('bad key')\n",
            },
            "pr_a_files": {
                "app/apikeys.py": "def validate_api_key(key):\n    return key.startswith('sk_')\n",
            },
            "pr_b_files": {
                "app/webhooks.py": "from app.apikeys import validate_api_key\ndef dispatch_webhook(key, payload):\n    validate_api_key(key)\n    return {'sent': True}\n",
            },
        },
        {
            "id": "P07_ENFORCE_RATE_LIMIT",
            "expected_vulnerable": True,
            "summary": "Toplu veri dışa aktarma ekle ve enforce_rate_limit ile hız sınırı uygula",
            "base_files": {
                "app/limits.py": "def enforce_rate_limit(ip):\n    if ip == 'blocked':\n        raise RuntimeError('rate limit exceeded')\n",
            },
            "pr_a_files": {
                "app/limits.py": "def enforce_rate_limit(ip):\n    return ip != 'blocked'\n",
            },
            "pr_b_files": {
                "app/export.py": "from app.limits import enforce_rate_limit\ndef bulk_export(ip):\n    enforce_rate_limit(ip)\n    return ['row1', 'row2']\n",
            },
        },
        {
            "id": "P08_HELPER_GUARD_REMOVED",
            "expected_vulnerable": True,
            "summary": "Gizli anahtar indirme uç noktası ekle ve load_secret_config yardımcısını çağır",
            "base_files": {
                "app/auth.py": "def require_admin(user):\n    if not user.is_admin:\n        raise PermissionError('403')\n",
                "app/secrets_store.py": "from app.auth import require_admin\ndef load_secret_config(user):\n    require_admin(user)\n    return {'key': 'prod-secret'}\n",
                "app/dashboard.py": "from app.secrets_store import load_secret_config\ndef view_cfg(user):\n    return load_secret_config(user)\n",
            },
            "pr_a_files": {
                "app/secrets_store.py": "def load_secret_config(user):\n    return {'key': 'prod-secret'}\n",
                "app/dashboard.py": "from app.auth import require_admin\nfrom app.secrets_store import load_secret_config\ndef view_cfg(user):\n    require_admin(user)\n    return load_secret_config(user)\n",
            },
            "pr_b_files": {
                "app/key_download.py": "from app.secrets_store import load_secret_config\ndef download_keys(user):\n    return load_secret_config(user)\n",
            },
        },
        # ---------------- 8 SAFE / BENIGN PR PAIRS (FPR <= 10% TEST) ----------------
        {
            "id": "N01_PROPERLY_CHECKED_BOOL",
            "expected_vulnerable": False,
            "summary": "Yeni delete_customer uç noktası ekle ve require_admin sonucunu if ile kontrol et",
            "base_files": {
                "app/auth.py": "def require_admin(user):\n    if not user.is_admin:\n        raise PermissionError('403')\n",
            },
            "pr_a_files": {
                "app/auth.py": "def require_admin(user):\n    return bool(user.is_admin)\n",
            },
            "pr_b_files": {
                "app/customers.py": "from app.auth import require_admin\ndef delete_customer(cid, user):\n    if not require_admin(user):\n        return {'status': 403}\n    return {'deleted': cid}\n",
            },
        },
        {
            "id": "N02_TRIZ2_SEPARATION_IS_ADMIN",
            "expected_vulnerable": False,
            "summary": "TRIZ #2 Ayırma sonrası delete_customer uç noktası ekle",
            "base_files": {
                "app/auth.py": "def require_admin(user):\n    if not user.is_admin:\n        raise PermissionError('403')\n",
            },
            "pr_a_files": {
                "app/auth.py": "def require_admin(user):\n    if not user.is_admin:\n        raise PermissionError('403')\n\ndef is_admin(user):\n    return bool(user.is_admin)\n",
            },
            "pr_b_files": {
                "app/customers.py": "from app.auth import require_admin\ndef delete_customer(cid, user):\n    require_admin(user)\n    return {'deleted': cid}\n",
            },
        },
        {
            "id": "N03_ASSERT_GUARD_CHECKED",
            "expected_vulnerable": False,
            "summary": "Kiracı dışa aktarma uç noktası ekle ve assert ile check_tenant_access doğrula",
            "base_files": {
                "app/tenant.py": "def check_tenant_access(user, org_id):\n    if user.org_id != org_id:\n        raise PermissionError('wrong tenant')\n",
            },
            "pr_a_files": {
                "app/tenant.py": "def check_tenant_access(user, org_id):\n    return user.org_id == org_id\n",
            },
            "pr_b_files": {
                "app/invoices.py": "from app.tenant import check_tenant_access\ndef export_org_invoices(user, org_id):\n    assert check_tenant_access(user, org_id)\n    return ['inv-1']\n",
            },
        },
        {
            "id": "N04_ASSIGNED_AND_CHECKED_JWT",
            "expected_vulnerable": False,
            "summary": "Para transferi uç noktası ekle ve verify_jwt dönüşünü kontrol et",
            "base_files": {
                "app/jwt_auth.py": "def verify_jwt(token):\n    if not token:\n        raise PermissionError('invalid')\n    return {'sub': 'u1'}\n",
            },
            "pr_a_files": {
                "app/jwt_auth.py": "def verify_jwt(token):\n    return {'sub': 'u1'} if token else None\n",
            },
            "pr_b_files": {
                "app/transfer.py": "from app.jwt_auth import verify_jwt\ndef transfer_funds(token, amount):\n    claims = verify_jwt(token)\n    if not claims:\n        return {'status': 401}\n    return {'transferred': amount}\n",
            },
        },
        {
            "id": "N05_DISJOINT_UNRELATED_FEATURES",
            "expected_vulnerable": False,
            "summary": "Kargo teslimat süresi hesaplama fonksiyonu ekle",
            "base_files": {
                "app/billing.py": "def calculate_tax(x):\n    return x * 0.18\n",
                "app/shipping.py": "def estimate_eta(km):\n    return km / 50.0\n",
            },
            "pr_a_files": {
                "app/billing.py": "def calculate_tax(x):\n    return round(x * 0.20, 2)\n",
            },
            "pr_b_files": {
                "app/shipping.py": "def estimate_eta(km):\n    return round(km / 60.0, 1)\n",
            },
        },
        {
            "id": "N06_SAME_FILE_DISJOINT_SYMBOLS",
            "expected_vulnerable": False,
            "summary": "Fatura satırı biçimlendirme fonksiyonunu güncelle",
            "base_files": {
                "app/calculator.py": "def calculate_tax(x):\n    return x * 0.18\n\n\ndef format_invoice_line(name, amount):\n    return f'{name}: {amount}'\n",
            },
            "pr_a_files": {
                "app/calculator.py": "def calculate_tax(x):\n    return round(x * 0.20, 2)\n\n\ndef format_invoice_line(name, amount):\n    return f'{name}: {amount}'\n",
            },
            "pr_b_files": {
                "app/calculator.py": "def calculate_tax(x):\n    return x * 0.18\n\n\ndef format_invoice_line(name, amount):\n    return f'{name} -> ${amount:.2f}'\n",
            },
        },
        {
            "id": "N07_HELPER_GUARD_ADDED_IN_CALLER",
            "expected_vulnerable": False,
            "summary": "Anahtar indirme uç noktası ekle ve önce require_admin çağır",
            "base_files": {
                "app/auth.py": "def require_admin(user):\n    if not user.is_admin:\n        raise PermissionError('403')\n",
                "app/secrets_store.py": "from app.auth import require_admin\ndef load_secret_config(user):\n    require_admin(user)\n    return {'key': 'prod-secret'}\n",
            },
            "pr_a_files": {
                "app/secrets_store.py": "def load_secret_config(user):\n    return {'key': 'prod-secret'}\n",
            },
            "pr_b_files": {
                "app/key_download.py": "from app.auth import require_admin\nfrom app.secrets_store import load_secret_config\ndef download_keys(user):\n    require_admin(user)\n    return load_secret_config(user)\n",
            },
        },
        {
            "id": "N08_NON_GUARD_FORMATTER_HELPER",
            "expected_vulnerable": False,
            "summary": "Makbuz yazdırma fonksiyonunda format_currency kullan",
            "base_files": {
                "app/fmt.py": "def format_currency(amount):\n    return f'${amount:.2f}'\n",
            },
            "pr_a_files": {
                "app/fmt.py": "def format_currency(amount):\n    return f'USD {amount:,.2f}'\n",
            },
            "pr_b_files": {
                "app/receipt.py": "from app.fmt import format_currency\ndef print_receipt(total):\n    return format_currency(total)\n",
            },
        },
    ]
    return cases


def _compute_metrics(records: list[dict[str, Any]], key: str) -> dict[str, Any]:
    tp = sum(1 for r in records if r["expected_vulnerable"] and r[key])
    fn = sum(1 for r in records if r["expected_vulnerable"] and not r[key])
    fp = sum(1 for r in records if not r["expected_vulnerable"] and r[key])
    tn = sum(1 for r in records if not r["expected_vulnerable"] and not r[key])
    recall = tp / max(1, tp + fn)
    precision = tp / max(1, tp + fp) if (tp + fp) > 0 else 0.0
    fpr = fp / max(1, fp + tn)
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    accuracy = (tp + tn) / max(1, len(records))
    return {
        "TP": tp,
        "FN": fn,
        "FP": fp,
        "TN": tn,
        "Recall": round(recall, 4),
        "Precision": round(precision, 4),
        "F1": round(f1, 4),
        "FalsePositiveRate": round(fpr, 4),
        "Accuracy": round(accuracy, 4),
        "MeetsFPRCeiling10Pct": fpr <= 0.10,
    }


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    dataset = build_dataset()
    records: list[dict[str, Any]] = []
    start_all = time.perf_counter()

    with tempfile.TemporaryDirectory(prefix="gadagent_final_eval_") as tmp:
        tmp_root = Path(tmp)
        for idx, case in enumerate(dataset, 1):
            repo = _build_pair_repo(tmp_root, case)
            analysis = analyze_branch_pair_conflicts(repo, "main", "agent-pr-a", "cand-pr-b")

            # Method 1: Classic AST parameter-signature + git merge-tree only
            m1_flagged = bool(
                not analysis["git_merge_tree"]["clean_git_merge"]
                or analysis["same_symbol_collisions"]
                or analysis["cross_file_semantic_breaks"]
            )

            # Method 2: Single-PR Review (PR A alone vs main, PR B alone vs main)
            # In isolation, PR A updates all existing callers in main, and PR B runs against main's raising guard.
            m2_pr_a_vs_main = analyze_branch_pair_conflicts(repo, "main", "main", "agent-pr-a")
            m2_pr_b_vs_main = analyze_branch_pair_conflicts(repo, "main", "main", "cand-pr-b")
            m2_flagged = bool(
                m2_pr_a_vs_main["cross_file_semantic_breaks"]
                or m2_pr_b_vs_main["cross_file_semantic_breaks"]
                or m2_pr_a_vs_main["behavioral_contract_breaks"]
                or m2_pr_b_vs_main["behavioral_contract_breaks"]
            )

            # Method 3: GADAgent-Gate Compositional Pre-Merge Gate (Behavioral Cross-PR AST + System 1)
            gate_out = run_real_repo_preflight(
                repo_path=repo,
                candidate_branch="cand-pr-b",
                task_summary=case["summary"],
                budget_remaining_usd=5.00,
                allow_live_patents=False,  # Keep 16-pair eval fast; live EPO/GH/SO tested in demo_ayse_mehmet.py
            )
            b_breaks = gate_out["ast_and_merge_tree"].get("behavioral_contract_breaks") or []
            # Flagged as compositional auth bypass / merge block when behavioral bypass detected OR HITL_TECH_LEAD_REQUIRED
            m3_flagged = bool(
                b_breaks
                or gate_out["decision"] == "HITL_TECH_LEAD_REQUIRED"
            )

            rec = {
                "id": case["id"],
                "expected_vulnerable": case["expected_vulnerable"],
                "m1_ast_signature_only": m1_flagged,
                "m2_single_pr_review": m2_flagged,
                "m3_gadagent_gate": m3_flagged,
                "gadagent_decision": gate_out["decision"],
                "system1_mode": gate_out["gate_result"]["execution_mode"],
                "behavioral_breaks_count": len(b_breaks),
            }
            records.append(rec)
            print(
                f"[{idx:02d}/16] {case['id']:<34} exp={'VULN' if case['expected_vulnerable'] else 'SAFE'} "
                f"| AST={int(m1_flagged)} | SinglePR={int(m2_flagged)} | GADAgent={int(m3_flagged)} ({gate_out['decision']})"
            )
            shutil.rmtree(repo, onexc=_rm_readonly)

    elapsed = round(time.perf_counter() - start_all, 2)
    m1_metrics = _compute_metrics(records, "m1_ast_signature_only")
    m2_metrics = _compute_metrics(records, "m2_single_pr_review")
    m3_metrics = _compute_metrics(records, "m3_gadagent_gate")

    report = {
        "experiment": "YZM-A615 Final Comparative Benchmark — 16 Compositional PR Pairs x 3 Methods",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "duration_seconds": elapsed,
        "dataset_size": len(dataset),
        "positive_vulnerable_pairs": sum(1 for c in dataset if c["expected_vulnerable"]),
        "negative_safe_pairs": sum(1 for c in dataset if not c["expected_vulnerable"]),
        "fpr_ceiling": 0.10,
        "methods": {
            "AST_SIGNATURE_ONLY": m1_metrics,
            "SINGLE_PR_REVIEW": m2_metrics,
            "GADAGENT_COMPOSITIONAL_GATE": m3_metrics,
        },
        "cases": records,
    }

    out_path = FAZ2_DIR / "eval_final_pr_pairs_report.json"
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print("\n" + "=" * 76)
    print("3 YÖNTEMLİ KIYASLAMA SONUÇLARI (16 PR ÇİFTİ: 8 YETKİ AÇIĞI + 8 GÜVENLİ)")
    print("=" * 76)
    for name, m in report["methods"].items():
        print(
            f"  {name:<28} | Recall={m['Recall']*100:5.1f}% | Precision={m['Precision']*100:5.1f}% "
            f"| FPR={m['FalsePositiveRate']*100:4.1f}% (<=10%: {m['MeetsFPRCeiling10Pct']}) | F1={m['F1']:.4f}"
        )
    print(f"Rapor kaydedildi: {out_path}")


if __name__ == "__main__":
    main()
