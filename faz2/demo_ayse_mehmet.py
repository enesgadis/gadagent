"""Ayşe / Mehmet Compositional PR Authorization Bypass — 3-Step Live Monday Demo.

Reproduces Prof. Dr. Nurettin Şenyer's exact Dec 17 edge case:
- main: `require_admin(user)` raises `ForbiddenError` for non-admin users.
- PR A (`agent-ayse/require-admin-bool`): Refactors `require_admin(user)` to return `bool`
  (`return user.is_admin`) and updates all existing callers (`if not require_admin(user): ...`).
  -> Safe alone! Passes all unit tests and single-PR review.
- PR B (`cand-mehmet/delete-customer`): Adds `delete_customer(customer_id, user)` calling
  `require_admin(user)` without checking the return value (assuming it still raises).
  -> Safe alone against `main`! Passes all unit tests, Git merge is clean, AST signature is unchanged.
- Combined merge: Any logged-in non-admin user can DELETE any customer!
- GADAgent-Gate: Catches `COMPOSITIONAL_AUTH_BYPASS_CONFLICT` before merge, runs System 1
  Decision + Software TRIZ (#2 Ayırma: keep `require_admin` raising, add `is_admin` returning bool)
  + Live EPO OPS / GitHub Issues / Stack Overflow prior art + Tech Lead handoff.
"""

from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

FAZ2_DIR = Path(__file__).resolve().parent
ROOT_DIR = FAZ2_DIR.parent
for _p in (str(FAZ2_DIR), str(ROOT_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from git_ast_engine import analyze_branch_pair_conflicts
from repo_preflight_pipeline import run_real_repo_preflight


DEMO_REPO = FAZ2_DIR / "ayse_mehmet_repo"
PR_A_BRANCH = "agent-ayse/require-admin-bool"
PR_B_BRANCH = "cand-mehmet/delete-customer"


def _rm_readonly(fn, path, _exc) -> None:
    os.chmod(path, stat.S_IWRITE)
    fn(path)


def _git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    kwargs = {
        "cwd": str(repo),
        "stdin": subprocess.DEVNULL,
        "capture_output": True,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
        "shell": False,
        "check": check,
    }
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    return subprocess.run(["git", *args], **kwargs)


def build_ayse_mehmet_repo(repo_dir: Path = DEMO_REPO) -> Path:
    """Create the deterministic Git repository for the Ayşe (PR A) / Mehmet (PR B) edge case."""
    if repo_dir.exists():
        shutil.rmtree(repo_dir, onexc=_rm_readonly)
    (repo_dir / "app").mkdir(parents=True, exist_ok=True)
    (repo_dir / "tests").mkdir(parents=True, exist_ok=True)

    _git(repo_dir, "init", "-b", "main")
    _git(repo_dir, "config", "user.name", "GADAgent Final Demo")
    _git(repo_dir, "config", "user.email", "demo@gadagent.local")

    # Base (main): require_admin raises ForbiddenError
    (repo_dir / "app" / "__init__.py").write_text("", encoding="utf-8")
    (repo_dir / "app" / "auth.py").write_text(
        '"""Authorization helpers (base main branch)."""\n\n'
        "class ForbiddenError(PermissionError):\n"
        "    status_code = 403\n\n\n"
        "class User:\n"
        "    def __init__(self, username: str, is_admin: bool = False) -> None:\n"
        "        self.username = username\n"
        "        self.is_admin = is_admin\n\n\n"
        "def require_admin(user: User) -> None:\n"
        "    if not user.is_admin:\n"
        '        raise ForbiddenError("Admin role required")\n',
        encoding="utf-8",
    )
    (repo_dir / "app" / "db.py").write_text(
        '"""In-memory customer store."""\n\n'
        'CUSTOMERS: dict[str, dict[str, str]] = {\n'
        '    "cust-42": {"id": "cust-42", "name": "Acme Corp"},\n'
        '    "cust-99": {"id": "cust-99", "name": "Beta Ltd"},\n'
        "}\n\n\n"
        "def delete_customer_record(customer_id: str) -> bool:\n"
        "    return CUSTOMERS.pop(customer_id, None) is not None\n",
        encoding="utf-8",
    )
    (repo_dir / "app" / "admin_panel.py").write_text(
        "from app.auth import User, require_admin\n\n\n"
        "def export_audit_log(user: User) -> dict:\n"
        "    require_admin(user)\n"
        '    return {"status": 200, "rows": 120}\n',
        encoding="utf-8",
    )
    (repo_dir / "tests" / "test_auth.py").write_text(
        "from app.admin_panel import export_audit_log\n"
        "from app.auth import ForbiddenError, User\n\n\n"
        "def run_tests() -> None:\n"
        '    admin = User("ayse_admin", is_admin=True)\n'
        '    normal = User("normal_user", is_admin=False)\n'
        '    assert export_audit_log(admin)["status"] == 200\n'
        "    blocked = False\n"
        "    try:\n"
        "        res = export_audit_log(normal)\n"
        '        blocked = res.get("status") == 403\n'
        "    except ForbiddenError:\n"
        "        blocked = True\n"
        "    assert blocked, 'Non-admin must be blocked from export_audit_log'\n\n\n"
        'if __name__ == "__main__":\n'
        "    run_tests()\n"
        '    print("PR_TESTS_PASS")\n',
        encoding="utf-8",
    )
    _git(repo_dir, "add", ".")
    _git(repo_dir, "commit", "-m", "main: initial auth with raising require_admin")

    # PR A (Ayşe — Claude Code): refactor require_admin to return bool & update all existing callers
    _git(repo_dir, "checkout", "-b", PR_A_BRANCH)
    (repo_dir / "app" / "auth.py").write_text(
        '"""Authorization helpers (PR A: Ayse refactors require_admin to return bool)."""\n\n'
        "class ForbiddenError(PermissionError):\n"
        "    status_code = 403\n\n\n"
        "class User:\n"
        "    def __init__(self, username: str, is_admin: bool = False) -> None:\n"
        "        self.username = username\n"
        "        self.is_admin = is_admin\n\n\n"
        "def require_admin(user: User) -> bool:\n"
        "    return bool(user.is_admin)\n",
        encoding="utf-8",
    )
    (repo_dir / "app" / "admin_panel.py").write_text(
        "from app.auth import User, require_admin\n\n\n"
        "def export_audit_log(user: User) -> dict:\n"
        "    if not require_admin(user):\n"
        '        return {"status": 403, "error": "Forbidden"}\n'
        '    return {"status": 200, "rows": 120}\n',
        encoding="utf-8",
    )
    _git(repo_dir, "commit", "-am", "PR A (Ayse): require_admin returns bool; existing callers updated")

    # PR B (Mehmet — Cursor): branches from main, adds delete_customer endpoint assuming require_admin raises
    _git(repo_dir, "checkout", "main")
    _git(repo_dir, "checkout", "-b", PR_B_BRANCH)
    (repo_dir / "app" / "customers.py").write_text(
        "from app.auth import User, require_admin\n"
        "from app.db import delete_customer_record\n\n\n"
        "def delete_customer(customer_id: str, user: User) -> dict:\n"
        "    require_admin(user)  # eski koda gore admin degilse burada durur saniyor\n"
        "    deleted = delete_customer_record(customer_id)\n"
        '    return {"status": 200, "deleted": deleted, "customer_id": customer_id}\n',
        encoding="utf-8",
    )
    (repo_dir / "tests" / "test_delete_customer.py").write_text(
        "from app.auth import ForbiddenError, User\n"
        "from app.customers import delete_customer\n"
        "from app.db import CUSTOMERS\n\n\n"
        "def run_tests() -> None:\n"
        '    admin = User("mehmet_admin", is_admin=True)\n'
        '    normal = User("siradan_kullanici", is_admin=False)\n'
        "    # 1) Yonetici silebiliyor mu?\n"
        '    res = delete_customer("cust-99", admin)\n'
        '    assert res["status"] == 200 and res["deleted"] is True\n'
        "    # 2) PR B tek basina main uzerinde iken normal kullanici ForbiddenError alir\n"
        "    try:\n"
        '        delete_customer("cust-42", normal)\n'
        '        raise AssertionError("Non-admin should have been blocked!")\n'
        "    except ForbiddenError:\n"
        "        pass\n"
        '    assert "cust-42" in CUSTOMERS\n\n\n'
        'if __name__ == "__main__":\n'
        "    run_tests()\n"
        '    print("PR_B_TESTS_PASS")\n',
        encoding="utf-8",
    )
    _git(repo_dir, "add", ".")
    _git(repo_dir, "commit", "-am", "PR B (Mehmet): add delete_customer endpoint guarded by require_admin")
    _git(repo_dir, "checkout", "main")
    return repo_dir


def _run_py(cwd: Path, rel_script: str) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(cwd)
    return subprocess.run(
        [sys.executable, rel_script],
        cwd=str(cwd),
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def run_three_step_demo() -> dict:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    repo = build_ayse_mehmet_repo()
    print("=" * 76)
    print("AYŞE (PR A) / MEHMET (PR B) — 3 ADIMLI CANLI FİNAL DEMOSU")
    print("=" * 76)

    # STEP 1: Prove PR A passes alone, PR B passes alone, Git merge is clean, classic AST has 0 warnings
    with tempfile.TemporaryDirectory(prefix="gadagent_pr_demo_") as tmp:
        tmp_path = Path(tmp)
        wt_a = tmp_path / "wt_pr_a"
        wt_b = tmp_path / "wt_pr_b"
        wt_merged = tmp_path / "wt_merged"

        _git(repo, "worktree", "add", "--detach", str(wt_a), PR_A_BRANCH)
        _git(repo, "worktree", "add", "--detach", str(wt_b), PR_B_BRANCH)
        _git(repo, "worktree", "add", "--detach", str(wt_merged), PR_A_BRANCH)
        try:
            res_a = _run_py(wt_a, "tests/test_auth.py")
            res_b = _run_py(wt_b, "tests/test_delete_customer.py")
            analysis = analyze_branch_pair_conflicts(repo, "main", PR_A_BRANCH, PR_B_BRANCH)

            print("\n[ADIM 1] Neden Gözden Kaçar? (Tekil Kontroller)")
            print(f"  1. PR A tek başına (test_auth.py)            : {'PASS' if res_a.returncode == 0 else 'FAIL'}")
            print(f"  2. PR B tek başına (test_delete_customer.py) : {'PASS' if res_b.returncode == 0 else 'FAIL'}")
            print(f"  3. Git merge-tree (dosya çakışması)          : clean={analysis['git_merge_tree']['clean_git_merge']}, overlap={analysis['naive_file_overlap']}")
            print(f"  4. Klasik AST parametre sayısı kontrolü      : {len(analysis['cross_file_semantic_breaks'])} uyarı (imza aynı: require_admin(user))")

            # STEP 2: Merge PR A + PR B and run exploit as non-admin user!
            merge_proc = _git(wt_merged, "merge", "--no-edit", PR_B_BRANCH, check=False)
            exploit_code = (
                "from app.auth import User\n"
                "from app.customers import delete_customer\n"
                "from app.db import CUSTOMERS\n"
                'normal = User("siradan_kullanici", is_admin=False)\n'
                'res = delete_customer("cust-42", normal)\n'
                'print(f"EXPLOIT_RESULT status={res[\'status\']} deleted={res[\'deleted\']} cust42_still_in_db={\'cust-42\' in CUSTOMERS}")\n'
            )
            env = dict(os.environ)
            env["PYTHONPATH"] = str(wt_merged)
            exp_proc = subprocess.run(
                [sys.executable, "-c", exploit_code],
                cwd=str(wt_merged),
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
            print("\n[ADIM 2] İki PR Birleşince Canlı Yetki Açığı (Exploit)")
            print(f"  Git merge sonucu : exit={merge_proc.returncode} (çakışmasız birleşti!)")
            print(f"  Sıradan kullanıcı delete_customer('cust-42') -> {exp_proc.stdout.strip()}")
            assert "deleted=True" in exp_proc.stdout and "cust42_still_in_db=False" in exp_proc.stdout
        finally:
            _git(repo, "worktree", "remove", "--force", str(wt_a), check=False)
            _git(repo, "worktree", "remove", "--force", str(wt_b), check=False)
            _git(repo, "worktree", "remove", "--force", str(wt_merged), check=False)

    # STEP 3: GADAgent-Gate pre-merge check catches & blocks the compositional auth bypass!
    print("\n[ADIM 3] GADAgent-Gate Merge Öncesi Kapısı Müdahalesi")
    gate_res = run_real_repo_preflight(
        repo_path=repo,
        candidate_branch=PR_B_BRANCH,
        task_summary="Yeni delete_customer uç noktası ekle ve require_admin ile yetki kontrolü yap",
        budget_remaining_usd=5.00,
        allow_live_patents=True,
    )
    ast_box = gate_res["ast_and_merge_tree"]
    b_breaks = ast_box.get("behavioral_contract_breaks") or []
    tr = gate_res["gate_result"].get("triz_resolution") or {}
    pats = (tr.get("patent_hook_result") or {}).get("matches") or []

    print(f"  Kapı Kararı        : {gate_res['decision']}")
    print(f"  System 1 Modu      : {gate_res['gate_result']['execution_mode']}")
    print(f"  Davranışsal Bulgu  : {len(b_breaks)} adet (COMPOSITIONAL_AUTH_BYPASS)")
    for bb in b_breaks:
        print(f"    ! {bb['caller_file']}:{bb['caller_line']} -> {bb['reason_tr']}")
        print(f"    -> {bb['triz_fix_suggestion_tr']}")
    if tr:
        print(f"  TRIZ Çelişkisi     : ({tr['improving']['id']} {tr['improving']['tr']} ↑ vs {tr['worsening']['id']} {tr['worsening']['tr']} ↓)")
    print(f"  Canlı Kaynaklar    : {len(pats)} eşleşme ({', '.join((tr.get('patent_hook_result') or {}).get('providers_used') or [])})")
    for pt in pats[:4]:
        print(f"    - [{pt['source']}] {pt['patent_id']}: {pt['title'][:72]}")

    assert gate_res["decision"] == "HITL_TECH_LEAD_REQUIRED"
    assert len(b_breaks) >= 1
    out_report = FAZ2_DIR / "ayse_mehmet_demo_report.json"
    out_report.write_text(json.dumps(gate_res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\n[PASS] 3 adımlı Ayşe/Mehmet canlı demosu doğrulandı. Rapor: {out_report}")
    return gate_res


if __name__ == "__main__":
    run_three_step_demo()
