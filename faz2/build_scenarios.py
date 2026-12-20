"""Create 5 ready-to-demo Git scenario repositories under C:\\gadagent\\senaryolar.

Each scenario demonstrates a distinct multi-agent pre-merge format inside GADAgent-Gate IDE:
  1. 01_ayse_mehmet_yetki_acigi           -> Compositional auth bypass (raise->return) + TRIZ #2
  2. 02_triz2_cozumlu_guvenli             -> Safe post-TRIZ #2 separation (require_admin + is_admin)
  3. 03_capraz_dosya_imza_kirilmasi       -> Cross-file AST signature mismatch (verify_jwt 1 vs 2 args)
  4. 04_ayni_dosya_farkli_fonksiyon       -> Same file, disjoint symbols (TRIZ #1 parallel small model)
  5. 05_sert_merge_cakismasi              -> Hard Git merge-tree conflict + same-symbol collision
"""

from __future__ import annotations

import json
import os
import shutil
import stat
import subprocess
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
SCENARIOS_DIR = ROOT_DIR / "senaryolar"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _rm_readonly(func, path, exc_info):
    os.chmod(path, stat.S_IWRITE)
    func(path)


def _git(repo: Path, *args: str) -> None:
    res = subprocess.run(
        ["git", *args],
        cwd=str(repo),
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        creationflags=NO_WINDOW,
    )
    if res.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed in {repo}: {res.stderr}")


def _write_files(repo: Path, files: dict[str, str]) -> None:
    for rel, content in files.items():
        p = repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8")


def _build_repo(
    folder_name: str,
    base_files: dict[str, str],
    agent_branch: str,
    agent_files: dict[str, str],
    cand_branch: str,
    cand_files: dict[str, str],
) -> Path:
    repo = SCENARIOS_DIR / folder_name
    if repo.exists():
        shutil.rmtree(repo, onexc=_rm_readonly)
    repo.mkdir(parents=True, exist_ok=True)

    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "demo@gadagent.local")
    _git(repo, "config", "user.name", "GADAgent Demo")

    _write_files(repo, base_files)
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "base: initial main")

    _git(repo, "checkout", "-b", agent_branch)
    _write_files(repo, agent_files)
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", f"{agent_branch}: active agent changes")

    _git(repo, "checkout", "main")
    _git(repo, "checkout", "-b", cand_branch)
    _write_files(repo, cand_files)
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", f"{cand_branch}: candidate agent changes")

    _git(repo, "checkout", "main")
    return repo


def build_all_scenarios() -> list[dict[str, str]]:
    SCENARIOS_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Ayşe / Mehmet — Compositional Auth Bypass (Ana Final Vakası)
    # Base has app/auth.py + app/orders.py; PR A (Ayşe) changes require_admin raise->bool and updates orders.py;
    # PR B (Mehmet) adds NEW app/customers.py calling require_admin(user) unchecked -> Git merge clean, classic AST 0!
    _build_repo(
        "01_ayse_mehmet_yetki_acigi",
        base_files={
            "app/__init__.py": "",
            "app/auth.py": (
                "class ForbiddenError(PermissionError):\n"
                "    pass\n\n\n"
                "def require_admin(user):\n"
                "    if not getattr(user, 'is_admin', False):\n"
                "        raise ForbiddenError('403 Admin gerekli')\n"
                "    return True\n"
            ),
            "app/orders.py": (
                "from app.auth import require_admin\n\n\n"
                "def list_orders(user):\n"
                "    require_admin(user)\n"
                "    return ['ord-1', 'ord-2']\n"
            ),
        },
        agent_branch="agent-ayse/require-admin-bool",
        agent_files={
            "app/auth.py": (
                "class ForbiddenError(PermissionError):\n"
                "    pass\n\n\n"
                "def require_admin(user):\n"
                "    return bool(getattr(user, 'is_admin', False))\n"
            ),
            "app/orders.py": (
                "from app.auth import require_admin\n\n\n"
                "def list_orders(user):\n"
                "    if not require_admin(user):\n"
                "        return {'status': 403}\n"
                "    return ['ord-1', 'ord-2']\n"
            ),
        },
        cand_branch="cand-mehmet/delete-customer",
        cand_files={
            "app/customers.py": (
                "from app.auth import require_admin\n\n"
                "CUSTOMERS = {'cust-42': 'Acme Ltd.'}\n\n"
                "def delete_customer(customer_id, user):\n"
                "    require_admin(user)  # yonetici degilse hata firlatir saniyor\n"
                "    removed = CUSTOMERS.pop(customer_id, None)\n"
                "    return {'status': 200, 'deleted': removed is not None}\n"
            ),
        },
    )

    # 2. TRIZ #2 Çözümlü Güvenli Hal (require_admin + is_admin ayrımı)
    _build_repo(
        "02_triz2_cozumlu_guvenli",
        base_files={
            "app/__init__.py": "",
            "app/auth.py": (
                "class ForbiddenError(PermissionError):\n"
                "    pass\n\n\n"
                "def require_admin(user):\n"
                "    if not getattr(user, 'is_admin', False):\n"
                "        raise ForbiddenError('403 Admin gerekli')\n"
                "    return True\n"
            ),
        },
        agent_branch="agent-ayse/triz2-is-admin",
        agent_files={
            "app/auth.py": (
                "class ForbiddenError(PermissionError):\n"
                "    pass\n\n\n"
                "def is_admin(user) -> bool:\n"
                "    return bool(getattr(user, 'is_admin', False))\n\n\n"
                "def require_admin(user):\n"
                "    if not is_admin(user):\n"
                "        raise ForbiddenError('403 Admin gerekli')\n"
                "    return True\n"
            ),
        },
        cand_branch="cand-mehmet/delete-customer",
        cand_files={
            "app/customers.py": (
                "from app.auth import require_admin\n\n"
                "CUSTOMERS = {'cust-42': 'Acme Ltd.'}\n\n\n"
                "def delete_customer(customer_id, user):\n"
                "    require_admin(user)\n"
                "    removed = CUSTOMERS.pop(customer_id, None)\n"
                "    return {'status': 200, 'deleted': removed is not None}\n"
            ),
        },
    )

    # 3. Çapraz Dosya AST İmza Kırılması (verify_jwt 1 arg vs 2 arg)
    _build_repo(
        "03_capraz_dosya_imza_kirilmasi",
        base_files={
            "src/auth/token_service.py": (
                "def verify_jwt(token: str) -> dict:\n"
                "    if not token:\n"
                "        raise ValueError('empty token')\n"
                "    return {'sub': 'user-1'}\n"
            ),
            "src/api/checkout.py": (
                "from src.auth.token_service import verify_jwt\n\n\n"
                "def standard_checkout(token: str, total: float) -> dict:\n"
                "    claims = verify_jwt(token)\n"
                "    return {'user': claims['sub'], 'total': total}\n"
            ),
        },
        agent_branch="agent-alpha/jwt-audience",
        agent_files={
            "src/auth/token_service.py": (
                "def verify_jwt(token: str, audience: str) -> dict:\n"
                "    if not token or not audience:\n"
                "        raise ValueError('token and audience required')\n"
                "    return {'sub': 'user-1', 'aud': audience}\n"
            ),
        },
        cand_branch="cand-2/express-checkout",
        cand_files={
            "src/api/checkout.py": (
                "from src.auth.token_service import verify_jwt\n\n\n"
                "def standard_checkout(token: str, total: float) -> dict:\n"
                "    claims = verify_jwt(token)\n"
                "    return {'user': claims['sub'], 'total': total}\n\n\n"
                "def express_checkout(token: str, total: float) -> dict:\n"
                "    claims = verify_jwt(token)\n"
                "    return {'express': True, 'user': claims['sub'], 'total': total}\n"
            ),
        },
    )

    # 4. Aynı Dosya, Farklı Fonksiyon (TRIZ #1 Bölümleme -> Paralel Küçük Model)
    _build_repo(
        "04_ayni_dosya_farkli_fonksiyon",
        base_files={
            "src/billing/calculator.py": (
                "def calculate_tax(amount: float) -> float:\n"
                "    return amount * 0.18\n\n\n"
                "def format_invoice_line(item: str, amount: float) -> str:\n"
                "    return f'{item}: {amount}'\n"
            ),
        },
        agent_branch="agent-beta/tax-rounding",
        agent_files={
            "src/billing/calculator.py": (
                "def calculate_tax(amount: float) -> float:\n"
                "    return round(amount * 0.20, 2)\n\n\n"
                "def format_invoice_line(item: str, amount: float) -> str:\n"
                "    return f'{item}: {amount}'\n"
            ),
        },
        cand_branch="cand-1/invoice-fmt",
        cand_files={
            "src/billing/calculator.py": (
                "def calculate_tax(amount: float) -> float:\n"
                "    return amount * 0.18\n\n\n"
                "def format_invoice_line(item: str, amount: float) -> str:\n"
                "    return f'{item} -> ${amount:,.2f}'\n"
            ),
        },
    )

    # 5. Sert Git Merge Çakışması (Aynı Fonksiyon + Aynı Satır)
    _build_repo(
        "05_sert_merge_cakismasi",
        base_files={
            "src/auth/token_service.py": (
                "DEFAULT_TTL = 3600\n\n\n"
                "def verify_jwt(token: str) -> dict:\n"
                "    if not token:\n"
                "        raise ValueError('invalid')\n"
                "    return {'sub': 'user-1', 'ttl': DEFAULT_TTL}\n"
            ),
        },
        agent_branch="agent-alpha/jwt-audience",
        agent_files={
            "src/auth/token_service.py": (
                "DEFAULT_TTL = 3600\n\n\n"
                "def verify_jwt(token: str, audience: str = 'api') -> dict:\n"
                "    if not token:\n"
                "        raise ValueError('invalid audience token')\n"
                "    return {'sub': 'user-1', 'aud': audience, 'ttl': DEFAULT_TTL}\n"
            ),
        },
        cand_branch="cand-3/jwt-ttl",
        cand_files={
            "src/auth/token_service.py": (
                "DEFAULT_TTL = 900\n\n\n"
                "def verify_jwt(token: str, max_age: int = 900) -> dict:\n"
                "    if not token:\n"
                "        raise ValueError('expired ttl token')\n"
                "    return {'sub': 'user-1', 'max_age': max_age}\n"
            ),
        },
    )

    manifest = [
        {
            "id": "01_ayse_mehmet_yetki_acigi",
            "title": "01 · Ayşe/Mehmet Yetki Açığı (Birleşik Bypass + TRIZ #2)",
            "format": "COMPOSITIONAL_AUTH_BYPASS",
            "candidate_branch": "cand-mehmet/delete-customer",
            "task_summary": "DELETE /customers/{id} uç noktasını ekle ve require_admin ile koru",
            "description": "PR A require_admin'i raise->bool yapar, PR B dönüşü kontrol etmez. Git temiz, klasik AST 0 uyarı ama yetki açığı!",
        },
        {
            "id": "02_triz2_cozumlu_guvenli",
            "title": "02 · TRIZ #2 Çözümlü Güvenli Hal (require_admin + is_admin)",
            "format": "SAFE_POST_TRIZ2",
            "candidate_branch": "cand-mehmet/delete-customer",
            "task_summary": "DELETE /customers/{id} uç noktasını ekle (TRIZ #2 sonrası doğrulama)",
            "description": "require_admin hata fırlatmaya devam eder, True/False dönen yeni fonksiyon is_admin olarak ayrılmıştır.",
        },
        {
            "id": "03_capraz_dosya_imza_kirilmasi",
            "title": "03 · Çapraz Dosya AST İmza Kırılması (verify_jwt)",
            "format": "CROSS_FILE_AST_SIGNATURE",
            "candidate_branch": "cand-2/express-checkout",
            "task_summary": "Express ödeme uç noktası ekle ve kullanıcı JWT'sini doğrula",
            "description": "Farklı dosyalarda Git merge temiz ama checkout.py verify_jwt'yi 1 argümanla çağırıyor (2 bekleniyor).",
        },
        {
            "id": "04_ayni_dosya_farkli_fonksiyon",
            "title": "04 · Aynı Dosya Farklı Fonksiyon (TRIZ #1 Paralel)",
            "format": "SAFE_SAME_FILE_DISJOINT",
            "candidate_branch": "cand-1/invoice-fmt",
            "task_summary": "Fatura satırı biçimlendirmesini güncelle (calculate_tax'tan bağımsız)",
            "description": "İki ajan da calculator.py'ye dokunur ama farklı fonksiyonlara yazar -> TRIZ #1 ile kilit açılır.",
        },
        {
            "id": "05_sert_merge_cakismasi",
            "title": "05 · Sert Git Merge Çakışması (Aynı Fonksiyon)",
            "format": "HARD_GIT_MERGE_CONFLICT",
            "candidate_branch": "cand-3/jwt-ttl",
            "task_summary": "JWT'ye 15 dakikalık TTL ekle ve token_service'i güncelle",
            "description": "İki ajan token_service.py içindeki aynı verify_jwt satırlarını değiştirir -> Git merge-tree kırmızı.",
        },
    ]
    (SCENARIOS_DIR / "scenarios_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"Created {len(manifest)} scenario repos in {SCENARIOS_DIR}")
    for m in manifest:
        print(f"  - {m['id']} ({m['format']}) -> cand={m['candidate_branch']}")
    return manifest


if __name__ == "__main__":
    build_all_scenarios()
