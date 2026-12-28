"""Live End-to-End Git Hook (`pre-commit` / `pre-push`) + 3 Open PRs Demo.

Demonstrates Prof. Nurettin Senyer's Dec 28, 2026 practical developer workflow:
1. Creates a real Git repository with `main` + 3 pending open PRs (PR #1, PR #2, PR #3).
2. Installs real `.git/hooks/pre-commit` and `.git/hooks/pre-push` via `gadagent.py install-hook`.
3. Test A (BLOCKED): Developer runs `git commit` on `feat/mehmet-delete-customer` with an unchecked
   `require_admin(user)` call. Git automatically runs the hook -> confirms `main` is clean ->
   scans 3 pending PRs -> catches PR #2 (`ayse-require-admin-bool`) with `gemini-decision-1`
   (`output_tokens=0`) + TRIZ #2 -> ABORTS `git commit` (exit != 0)!
4. Test B (ALLOWED): Developer guards the auth check and runs `git commit` again -> hook scans
   all 3 pending PRs -> 0 conflicts -> `git commit` SUCCEEDS (exit == 0)!
"""

from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DEMO_REPO = ROOT_DIR / "senaryolar" / "06_git_hook_acik_pr_demosu"


def _on_rm_error(func, path, exc_info):
    os.chmod(path, stat.S_IWRITE)
    func(path)


def _run(cmd: list[str], cwd: Path, check: bool = True) -> subprocess.CompletedProcess:
    proc = subprocess.run(
        cmd,
        cwd=str(cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        stdin=subprocess.DEVNULL,
    )
    if check and proc.returncode != 0:
        raise RuntimeError(f"Command failed ({proc.returncode}): {' '.join(cmd)}\n{proc.stdout}\n{proc.stderr}")
    return proc


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def setup_demo_repo() -> Path:
    if DEMO_REPO.exists():
        shutil.rmtree(DEMO_REPO, onerror=_on_rm_error)
    DEMO_REPO.mkdir(parents=True, exist_ok=True)

    _run(["git", "init", "-b", "main"], DEMO_REPO)
    _run(["git", "config", "user.name", "Enes Gadis"], DEMO_REPO)
    _run(["git", "config", "user.email", "enes@gadagent.local"], DEMO_REPO)

    _write(DEMO_REPO / "app" / "__init__.py", "")
    _write(
        DEMO_REPO / "app" / "auth.py",
        "class ForbiddenError(PermissionError):\n"
        "    pass\n\n"
        "def require_admin(user: dict) -> bool:\n"
        "    if not user.get('is_admin', False):\n"
        "        raise ForbiddenError('Admin yetkisi gerekli')\n"
        "    return True\n",
    )
    _write(
        DEMO_REPO / "app" / "orders.py",
        "from app.auth import require_admin\n\n"
        "def cancel_order(order_id: str, user: dict) -> dict:\n"
        "    require_admin(user)\n"
        "    return {'cancelled': order_id}\n",
    )
    _write(
        DEMO_REPO / "app" / "billing.py",
        "def calculate_tax(amount: float) -> float:\n"
        "    return amount * 0.18\n",
    )
    _write(
        DEMO_REPO / ".gitignore",
        ".gadagent_open_prs.json\n",
    )
    _run(["git", "add", "."], DEMO_REPO)
    _run(["git", "commit", "-m", "init: main base (auth, orders, billing)"], DEMO_REPO)

    # PR #1 — Temiz billing degisikligi
    _run(["git", "checkout", "-b", "pr-1/tax-rounding", "main"], DEMO_REPO)
    _write(
        DEMO_REPO / "app" / "billing.py",
        "def calculate_tax(amount: float) -> float:\n"
        "    return round(amount * 0.18, 2)\n",
    )
    _run(["git", "add", "."], DEMO_REPO)
    _run(["git", "commit", "-m", "pr-1: round tax to 2 decimals"], DEMO_REPO)

    # PR #2 — Ayse (Claude Code): require_admin raise -> bool donusumu
    _run(["git", "checkout", "-b", "pr-2/ayse-require-admin-bool", "main"], DEMO_REPO)
    _write(
        DEMO_REPO / "app" / "auth.py",
        "class ForbiddenError(PermissionError):\n"
        "    pass\n\n"
        "def require_admin(user: dict) -> bool:\n"
        "    # PR #2 (Ayse): Hata firlatmak yerine True/False dondur\n"
        "    return bool(user.get('is_admin', False))\n",
    )
    _write(
        DEMO_REPO / "app" / "orders.py",
        "from app.auth import require_admin\n\n"
        "def cancel_order(order_id: str, user: dict) -> dict:\n"
        "    if not require_admin(user):\n"
        "        return {'status': 403, 'error': 'forbidden'}\n"
        "    return {'cancelled': order_id}\n",
    )
    _run(["git", "add", "."], DEMO_REPO)
    _run(["git", "commit", "-m", "pr-2: refactor require_admin to return bool and update orders.py"], DEMO_REPO)

    # PR #3 — Temiz raporlama yardimcisi
    _run(["git", "checkout", "-b", "pr-3/reporting-helper", "main"], DEMO_REPO)
    _write(
        DEMO_REPO / "app" / "reporting.py",
        "def summarize_daily_total(values: list[float]) -> float:\n"
        "    return round(sum(values), 2)\n",
    )
    _run(["git", "add", "."], DEMO_REPO)
    _run(["git", "commit", "-m", "pr-3: add daily reporting helper"], DEMO_REPO)

    # Gelistiricinin kendi dali: feat/mehmet-delete-customer
    _run(["git", "checkout", "-b", "feat/mehmet-delete-customer", "main"], DEMO_REPO)

    # Bekleyen 3 acik PR manifesti (gh pr list / GitHub API yoksa yerel simülasyon kaynagi)
    open_prs = [
        {
            "number": 1,
            "title": "Round tax calculation to 2 decimals",
            "author": "agent-billing (Cursor)",
            "branch": "pr-1/tax-rounding",
        },
        {
            "number": 2,
            "title": "Refactor require_admin to return bool instead of raising",
            "author": "Ayse (Claude Code)",
            "branch": "pr-2/ayse-require-admin-bool",
        },
        {
            "number": 3,
            "title": "Add daily reporting helper",
            "author": "agent-reports (Antigravity)",
            "branch": "pr-3/reporting-helper",
        },
    ]
    _write(DEMO_REPO / ".gadagent_open_prs.json", json.dumps(open_prs, indent=2, ensure_ascii=False) + "\n")

    # Gercek Git pre-commit ve pre-push hook kurulumu
    _run([sys.executable, str(ROOT_DIR / "gadagent.py"), "install-hook", str(DEMO_REPO), "--hook", "all", "--base", "main"], ROOT_DIR)
    return DEMO_REPO


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    repo = setup_demo_repo()
    print(f"\n[DEMO REPO HAZIR] {repo}")
    print("[KURULU HOOKLAR]  .git/hooks/pre-commit ve .git/hooks/pre-push\n")

    # =========================================================================
    # TEST A: Mehmet donus degerini kontrol etmeden `git commit` atar -> ENGELLENMELI!
    # =========================================================================
    print(">>> TEST A: Mehmet donus degerini kontrol etmeden `git commit` calistiriyor...")
    _write(
        repo / "app" / "customers.py",
        "from app.auth import require_admin\n\n"
        "def delete_customer(customer_id: str, user: dict) -> dict:\n"
        "    require_admin(user)  # main'de hata firlatiyor saniyor!\n"
        "    return {'deleted': customer_id}\n",
    )
    _run(["git", "add", "app/customers.py"], repo)
    res_a = _run(["git", "commit", "-m", "feat: add delete_customer endpoint"], repo, check=False)
    print(res_a.stdout)
    if res_a.stderr.strip():
        print(res_a.stderr)
    print(f"[TEST A SONUC] git commit exit code = {res_a.returncode} (beklenen: != 0, commit engellendi)\n")

    # =========================================================================
    # TEST B: Mehmet donus degerini acikca kontrol eder ve tekrar `git commit` atar -> GECMELI!
    # =========================================================================
    print(">>> TEST B: Mehmet yetki kontrolunu guvenli hale getirip tekrar `git commit` calistiriyor...")
    _write(
        repo / "app" / "customers.py",
        "from app.auth import ForbiddenError, require_admin\n\n"
        "def delete_customer(customer_id: str, user: dict) -> dict:\n"
        "    if not require_admin(user):\n"
        "        raise ForbiddenError('Admin yetkisi gerekli')\n"
        "    return {'deleted': customer_id}\n",
    )
    _run(["git", "add", "app/customers.py"], repo)
    res_b = _run(["git", "commit", "-m", "feat: add delete_customer with explicit auth guard"], repo, check=False)
    print(res_b.stdout)
    if res_b.stderr.strip():
        print(res_b.stderr)
    print(f"[TEST B SONUC] git commit exit code = {res_b.returncode} (beklenen: 0, commit onaylandi)\n")

    if res_a.returncode == 0 or res_b.returncode != 0:
        print("HATA: Hook testi beklenen davranisi vermedi!")
        return 1

    print("✅ CANLI GIT HOOK DEMOSU BASARIYLA DOGRULANDI (Test A: BLOCKED, Test B: ALLOWED).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
