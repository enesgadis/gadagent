r"""GADAgent-Gate 1-Line Terminal CLI (`git status` style pre-flight conflict & cost gate).

Usage examples:
  python C:\gadagent\gadagent.py status C:\gadagent\faz2\sample_billing_repo
  python C:\gadagent\gadagent.py ast    C:\gadagent\faz2\sample_billing_repo agent-alpha/jwt-audience cand-2/express-checkout
  python C:\gadagent\gadagent.py check  C:\gadagent\faz2\sample_billing_repo cand-2/express-checkout --summary "Add express checkout"
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent
FAZ2_DIR = ROOT_DIR / "faz2"
for _p in (str(FAZ2_DIR), str(ROOT_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from git_ast_engine import analyze_branch_pair_conflicts, get_changed_files_between, inspect_git_repo
from hitl_interface import HitlManager
from jev_harness import run_preflight_gate
from repo_preflight_pipeline import run_real_repo_preflight


def cmd_status(args: argparse.Namespace) -> int:
    info = inspect_git_repo(args.repo, base_branch=args.base)
    print(f"Repo        : {info['repo_id']} ({info['repo_path']})")
    print(f"Current     : {info['current_branch']} | Base: {info['base_branch']}")
    print(f"Latest Time : {info['latest_commit_timestamp']}")
    print(f"Branches    : {len(info['active_agent_branches'])} aktif dal")
    for b in info["active_agent_branches"]:
        print(f"  - {b['branch']} -> {b['touched_files']}")
    return 0


def cmd_ast(args: argparse.Namespace) -> int:
    res = analyze_branch_pair_conflicts(
        args.repo,
        base_ref=args.base,
        active_branch=args.branch_a,
        candidate_branch=args.branch_b,
    )
    print("=" * 72)
    print(f"GADAGENT-GATE AST & GIT MERGE-TREE: {args.branch_a}  vs  {args.branch_b}")
    print("=" * 72)
    print(f"Verdict               : {res['verdict']}")
    print(f"Naive File Overlap    : {res['naive_file_overlap']}")
    print(f"Git 3-Way Merge Clean : {res['git_merge_tree']['clean_git_merge']} (conflicts={res['git_merge_tree']['conflict_files']})")
    print(f"Same-Symbol Collision : {res['same_symbol_collisions']}")
    print(f"Cross-File Sig Breaks : {len(res['cross_file_semantic_breaks'])}")
    for b in res["cross_file_semantic_breaks"]:
        print(f"  ! {b['caller_file']}:{b['caller_line']} `{b['symbol']}` ({b['caller_passed_positional']} arg) != {b['new_contract']}")
    return 0


def cmd_check(args: argparse.Namespace) -> int:
    res = run_real_repo_preflight(
        repo_path=args.repo,
        candidate_branch=args.branch,
        task_summary=args.summary,
        base_branch=args.base,
        budget_remaining_usd=args.budget,
    )
    ast_box = res["ast_and_merge_tree"]
    ce = res["cost_economy"]
    gate = res["gate_result"]

    print("=" * 72)
    print(f"GADAGENT-GATE PRE-FLIGHT CHECK -> {res['decision']}")
    print("=" * 72)
    print(f"Repo / Branch         : {res['git_state']['repo_id']} / {args.branch}")
    print(f"System 1 Mode         : {gate['execution_mode']}")
    print(f"TRIZ #1 Unlocked File : {ast_box['triz_segmentation_unlocked_files']}")
    print(f"Cross-File Sig Breaks : {len(ast_box['cross_file_semantic_breaks'])}")
    for b in ast_box["cross_file_semantic_breaks"]:
        print(f"  ! {b['caller_file']}:{b['caller_line']} `{b['symbol']}` != {b['new_contract']}")
    print(f"Hard Merge Conflicts  : {ast_box['hard_conflicts']}")
    print(
        f"Real $/task Economy   : Baseline=${ce['baseline_unrouted_usd']:.5f} -> GADAgent=${ce['gadagent_actual_usd']:.6f} (Tasarruf: %{ce['savings_percent']})"
    )
    tr = gate.get("triz_resolution")
    if tr:
        print(f"TRIZ 39x39            : ({tr['improving']['id']} {tr['improving']['tr']} ↑ vs {tr['worsening']['id']} {tr['worsening']['tr']} ↓)")
        for p in tr["principles"][:3]:
            print(f"  - #{p['id']} {p['name_tr']}: {p['architectural_action']}")
        for pat in (tr.get("patent_hook_result") or {}).get("matches", [])[:2]:
            print(f"  - Patent {pat['patent_id']} ({pat['source']}): {pat['title']}")
    return 0


def cmd_enforce(args: argparse.Namespace) -> int:
    """Hard HITL Enforcement Gate (exit 0 = ALLOWED, exit 2 = BLOCKED without Tech Lead signature)."""
    mgr = HitlManager(
        queue_path=FAZ2_DIR / "hitl_queue.jsonl",
        decisions_path=FAZ2_DIR / "hitl_decisions.jsonl",
        ratchet_path=FAZ2_DIR / "ratchet_policy.json",
    )
    task_id = f"GIT-{args.branch.replace('/', '-')}"
    authorized, latest = mgr.is_task_authorized(task_id)
    if authorized:
        print(f"ALLOWED (Tech Lead Onaylı): {task_id} | karar={latest['action']} | onaylayan={latest['reviewer']}")
        return 0
    if latest and latest.get("action") in ("REJECT_TASK", "REQUEST_CLARIFICATION"):
        print(f"BLOCKED (EXITED 2): {task_id} Tech Lead tarafından reddedildi/netleştirme istendi ({latest['action']}).")
        return 2

    # Check deterministically if branch has any AST/merge-tree/behavioral conflict
    info = inspect_git_repo(args.repo, base_branch=args.base)
    other = [b["branch"] for b in info["active_agent_branches"] if b["branch"] != args.branch and b["branch"].startswith("agent-")]
    conflicts = []
    for ob in other:
        c = analyze_branch_pair_conflicts(args.repo, base_ref=args.base, active_branch=ob, candidate_branch=args.branch)
        if c["verdict"] in (
            "HARD_SYMBOL_OR_MERGE_CONFLICT",
            "COMPOSITIONAL_AUTH_BYPASS_CONFLICT",
            "CROSS_FILE_SEMANTIC_SIGNATURE_CONFLICT",
        ):
            conflicts.append((ob, c["verdict"]))

    if not conflicts:
        print(f"ALLOWED (Temiz AST/Git): {task_id} — çakışma yok, paralel yürütme serbest.")
        return 0

    print(f"BLOCKED (EXITED 2): {task_id} için Tech Lead HITL onayı yok!")
    for ob, v in conflicts:
        print(f"  ! Çakışma ({ob}): {v}")
    print("  -> Devam etmek için Tech Lead panelinden onaylayın: python C:\\gadagent\\faz2\\hitl_interface.py --web")
    return 2


def _run_git_cmd(repo: Path, args: list[str]) -> tuple[int, str, str]:
    kwargs: dict[str, Any] = {
        "cwd": str(repo),
        "capture_output": True,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
        "stdin": subprocess.DEVNULL,
    }
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    proc = subprocess.run(["git", *args], **kwargs)
    return proc.returncode, proc.stdout.strip(), proc.stderr.strip()


def _create_ephemeral_staged_commit(repo: Path) -> str | None:
    """Create a temporary commit object from the Git index (staged files) without touching HEAD."""
    rc, staged_files, _ = _run_git_cmd(repo, ["diff", "--cached", "--name-only"])
    if rc != 0 or not staged_files.strip():
        return None
    rc_tree, tree_sha, _ = _run_git_cmd(repo, ["write-tree"])
    if rc_tree != 0 or not tree_sha:
        return None
    rc_head, head_sha, _ = _run_git_cmd(repo, ["rev-parse", "HEAD"])
    commit_args = ["commit-tree", tree_sha, "-m", "gadagent-pre-commit-staged-snapshot"]
    if rc_head == 0 and head_sha:
        commit_args = ["commit-tree", tree_sha, "-p", head_sha, "-m", "gadagent-pre-commit-staged-snapshot"]
    rc_c, commit_sha, _ = _run_git_cmd(repo, commit_args)
    return commit_sha if rc_c == 0 and commit_sha else None


def _parse_github_owner_repo(repo: Path, explicit: str = "") -> str:
    if explicit and "/" in explicit:
        return explicit.strip().strip("/")
    rc, url, _ = _run_git_cmd(repo, ["remote", "get-url", "origin"])
    if rc != 0 or not url:
        return ""
    m = re.search(r"github\.com[:/]([^/\s]+/[^/\s]+?)(?:\.git)?$", url.strip())
    return m.group(1) if m else ""


def _git_ref_exists(repo: Path, ref: str) -> bool:
    rc, _, _ = _run_git_cmd(repo, ["rev-parse", "--verify", "--quiet", ref])
    return rc == 0


def _discover_open_prs(
    repo: Path,
    *,
    base_branch: str,
    current_branch: str,
    github_repo: str = "",
    offline: bool = False,
) -> tuple[str, list[dict[str, Any]]]:
    """Discover pending open PRs via manifest -> gh CLI -> GitHub REST API -> local branches."""
    manifest_path = repo / ".gadagent_open_prs.json"
    if manifest_path.exists():
        try:
            raw = json.loads(manifest_path.read_text(encoding="utf-8"))
            prs = []
            for item in raw if isinstance(raw, list) else raw.get("open_prs", []):
                br = str(item.get("branch", "")).strip()
                if not br or br == current_branch or br == base_branch:
                    continue
                if _git_ref_exists(repo, br):
                    prs.append(
                        {
                            "number": int(item.get("number", len(prs) + 1)),
                            "title": str(item.get("title", br)),
                            "author": str(item.get("author", "agent")),
                            "branch": br,
                        }
                    )
            if prs:
                return "manifest:.gadagent_open_prs.json", prs
        except (OSError, ValueError, TypeError):
            pass

    if not offline and shutil.which("gh"):
        try:
            proc = subprocess.run(
                ["gh", "pr", "list", "--state", "open", "--json", "number,title,headRefName,author", "--limit", "20"],
                cwd=str(repo),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=12,
                stdin=subprocess.DEVNULL,
            )
            if proc.returncode == 0 and proc.stdout.strip():
                items = json.loads(proc.stdout)
                prs = []
                for it in items:
                    num = int(it["number"])
                    head_ref = str(it.get("headRefName", ""))
                    if head_ref == current_branch:
                        continue
                    local_ref = f"refs/gadagent-prs/pr-{num}"
                    _run_git_cmd(repo, ["fetch", "--quiet", "origin", f"pull/{num}/head:{local_ref}"])
                    ref_to_use = local_ref if _git_ref_exists(repo, local_ref) else head_ref
                    if _git_ref_exists(repo, ref_to_use):
                        author_obj = it.get("author") or {}
                        prs.append(
                            {
                                "number": num,
                                "title": str(it.get("title", head_ref)),
                                "author": str(author_obj.get("login", "github-user")),
                                "branch": ref_to_use,
                                "display_branch": head_ref or ref_to_use,
                            }
                        )
                if prs:
                    return "gh-cli (canlı GitHub PR)", prs
        except (OSError, ValueError, subprocess.SubprocessError):
            pass

    gh_slug = _parse_github_owner_repo(repo, github_repo)
    if not offline and gh_slug:
        api_url = f"https://api.github.com/repos/{gh_slug}/pulls?state=open&per_page=20"
        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "GADAgent-Gate-Hook/1.0",
        }
        gh_token = os.environ.get("GITHUB_TOKEN", "").strip()
        if gh_token:
            headers["Authorization"] = f"Bearer {gh_token}"
        try:
            req = urllib.request.Request(api_url, headers=headers)
            with urllib.request.urlopen(req, timeout=8) as resp:
                items = json.loads(resp.read().decode("utf-8"))
            prs = []
            for it in items if isinstance(items, list) else []:
                num = int(it["number"])
                head_ref = str((it.get("head") or {}).get("ref", ""))
                if head_ref == current_branch:
                    continue
                local_ref = f"refs/gadagent-prs/pr-{num}"
                _run_git_cmd(repo, ["fetch", "--quiet", "origin", f"pull/{num}/head:{local_ref}"])
                ref_to_use = local_ref if _git_ref_exists(repo, local_ref) else head_ref
                if _git_ref_exists(repo, ref_to_use):
                    prs.append(
                        {
                            "number": num,
                            "title": str(it.get("title", head_ref)),
                            "author": str((it.get("user") or {}).get("login", "github-user")),
                            "branch": ref_to_use,
                            "display_branch": head_ref or ref_to_use,
                        }
                    )
            if prs:
                return f"github-api:{gh_slug}", prs
        except (urllib.error.URLError, OSError, ValueError):
            pass

    # Fallback: local concurrent branches (pr-* or agent-* or other non-base branches)
    info = inspect_git_repo(repo, base_branch=base_branch)
    others = [b for b in info["active_agent_branches"] if b["branch"] != current_branch]
    preferred = [b for b in others if b["branch"].startswith(("pr-", "agent-"))]
    chosen = preferred if preferred else others
    prs = [
        {
            "number": idx,
            "title": f"Bekleyen dal: {b['branch']}",
            "author": b["branch"].split("/")[0],
            "branch": b["branch"],
        }
        for idx, b in enumerate(chosen, start=1)
    ]
    return "yerel-dallar", prs


def cmd_pr_check(args: argparse.Namespace) -> int:
    """Git Hook (`pre-commit` / `pre-push`) & Open-PR Compositional Conflict Gate."""
    repo = Path(args.repo).resolve()
    _, current_branch, _ = _run_git_cmd(repo, ["rev-parse", "--abbrev-ref", "HEAD"])
    current_branch = current_branch or "HEAD"

    if args.staged:
        target_ref = _create_ephemeral_staged_commit(repo)
        if not target_ref:
            print("[GADAgent-Gate Hook] Stage edilmis degisiklik yok; kontrol atlandi.")
            return 0
        target_label = f"{current_branch} (staged pre-commit)"
    else:
        target_ref = args.branch or current_branch
        target_label = target_ref

    print("=" * 74)
    print(f"GADAGENT-GATE — GIT HOOK & AÇIK PR KONTROLÜ ({target_label})")
    print("=" * 74)

    # 1) main ile tutarlilik kontrolu (tekil kontrol)
    rc_mt, _, _ = _run_git_cmd(repo, ["merge-tree", "--write-tree", args.base, target_ref])
    if rc_mt == 0:
        print(f"[1/2] `{args.base}` tutarlılığı : TEMİZ — Şu anki commit'in `{args.base}` ile tutarlılığında sorun yok.")
    else:
        print(f"[1/2] `{args.base}` tutarlılığı : ÇAKIŞMA — `{args.base}` dalı ile doğrudan merge çakışması var!")
        return 2

    # 2) Bekleyen acik PR'lari kesfet ve tek tek kiyasla
    source_label, open_prs = _discover_open_prs(
        repo,
        base_branch=args.base,
        current_branch=current_branch,
        github_repo=args.github_repo,
        offline=args.offline,
    )
    print(f"[2/2] Açık PR kontrolü    : Bekleyen {len(open_prs)} PR bulundu ({source_label}).")

    if not open_prs:
        print("\n✅ Bekleyen açık PR bulunamadı; commit/push onaylandı (EXIT 0).")
        return 0

    changed_files = get_changed_files_between(repo, args.base, target_ref)
    cand_top_dirs = {f.split("/", 1)[0] for f in changed_files if "/" in f}

    collisions: list[dict[str, Any]] = []
    for pr in open_prs:
        pr_branch = pr["branch"]
        pr_display = pr.get("display_branch") or pr_branch
        pr_files = get_changed_files_between(repo, args.base, pr_branch)
        # Multi-scenario monorepo izolasyonu (or. 01_... klasoru varsa sadece ayni klasoru kiyasla)
        if cand_top_dirs and any(re.match(r"^\d{2}_", d) for d in cand_top_dirs):
            pr_dirs = {f.split("/", 1)[0] for f in pr_files if "/" in f}
            if pr_dirs and not (cand_top_dirs & pr_dirs):
                print(f"  ✓ PR #{pr['number']} ({pr_display}) — FARKLI MODÜL (TEMİZ)")
                continue

        analysis = analyze_branch_pair_conflicts(
            repo,
            base_ref=args.base,
            active_branch=pr_branch,
            candidate_branch=target_ref,
        )
        verdict = analysis["verdict"]
        if verdict in (
            "COMPOSITIONAL_AUTH_BYPASS_CONFLICT",
            "CROSS_FILE_SEMANTIC_SIGNATURE_CONFLICT",
            "HARD_SYMBOL_OR_MERGE_CONFLICT",
        ):
            print(f"  ✖ PR #{pr['number']} ({pr_display}) — ÇAKIŞMA TESPİT EDİLDİ [{verdict}]")
            collisions.append({"pr": pr, "analysis": analysis})
        else:
            note = "TRIZ #1 ayrık fonksiyon" if verdict == "SAFE_SAME_FILE_DISJOINT_SYMBOLS" else "temiz"
            print(f"  ✓ PR #{pr['number']} ({pr_display}) — TEMİZ ({note})")

    if not collisions:
        print("\n" + "=" * 74)
        print(f"✅ GADAGENT-GATE HOOK — TÜM KONTROLLER TEMİZ (EXIT 0)")
        print("=" * 74)
        print(f"Şu anki commit `{args.base}` ve bekleyen {len(open_prs)} açık PR ile tam uyumlu. İşlem onaylandı.")
        return 0

    # System 1 (gemini-decision-1, output_tokens=0) + TRIZ 39x39 cozum onerisi
    primary = collisions[0]
    p_pr = primary["pr"]
    p_an = primary["analysis"]
    b_breaks = p_an.get("behavioral_contract_breaks") or []
    s_breaks = p_an.get("cross_file_semantic_breaks") or []
    h_confs = (p_an.get("git_merge_tree") or {}).get("conflict_files") or []

    locked_paths: list[str] = []
    req_paths: list[str] = list(changed_files)
    summary_hint = f"Check staged/commit changes against pending PR #{p_pr['number']} ({p_pr['title']})."
    if b_breaks:
        bb0 = b_breaks[0]
        lock_id = f"__behavioral_auth_contract__/{bb0['provider_file']}::{bb0['symbol']}"
        locked_paths.append(lock_id)
        req_paths.append(lock_id)
        summary_hint = (
            f"Compositional auth bypass risk with pending PR #{p_pr['number']}: "
            f"{bb0['symbol']} changed raise->bool while {bb0['caller_file']}:{bb0['caller_line']} ignores return value."
        )
    elif s_breaks:
        sb0 = s_breaks[0]
        lock_id = f"__semantic_contract__/{sb0['provider_file']}::{sb0['symbol']}"
        locked_paths.append(lock_id)
        req_paths.append(lock_id)
    elif h_confs:
        locked_paths.extend(h_confs)

    hook_state = {
        "repo_id": repo.name,
        "branch": current_branch,
        "task_id": f"HOOK-{current_branch.replace('/', '-')}",
        "task_summary": summary_hint,
        "task_domain": "software_engineering",
        "requested_task_paths": sorted(set(req_paths)) or ["app/customers.py"],
        "locked_paths": sorted(set(locked_paths)),
        "active_agents": [c["pr"]["branch"] for c in collisions],
        "cross_pr_verification": {
            "git_merge_clean": len(h_confs) == 0,
            "hard_merge_conflicts_count": len(h_confs),
            "ast_signature_breaks_count": len(s_breaks),
            "behavioral_auth_bypasses_count": len(b_breaks),
            "triz1_disjoint_same_file_verified": False,
            "all_cross_pr_contracts_satisfied": False,
        },
        "budget_remaining_usd": 5.0,
        "estimated_task_cost_usd": 0.002,
        "state_timestamp": datetime.now(timezone.utc).isoformat(),
    }

    gate_res = run_preflight_gate(
        hook_state,
        log_path=FAZ2_DIR / "real_repo_eval_logs.jsonl",
        option_order_seed=None,
        scenario_id=f"GIT_HOOK::{current_branch}",
    )
    s1 = gate_res.get("system1_summary") or {}
    tr = gate_res.get("triz_resolution") or {}

    pr_nums_str = ", ".join(f"{c['pr']['number']} nolu PR" for c in collisions)
    print("\n" + "=" * 74)
    print("🛑 GADAGENT-GATE GIT HOOK — COMMIT/PUSH ENGELLENDİ (EXIT 2)")
    print("=" * 74)
    print("GELİŞTİRİCİ ÖZETİ:")
    print(
        f"  Şu anki commit'in `{args.base}` ile tutarlılığında sorun yok; ancak PR kontrolü\n"
        f"  yaptığımda bekleyen {len(open_prs)} tane PR var. Bunları kontrol ettiğimde\n"
        f"  {pr_nums_str} içindeki değişikliğin senin yaptığın bu değişiklikle\n"
        f"  birlikte problem çıkartacağını görüyorum!"
    )
    print("")
    for col in collisions:
        cpr = col["pr"]
        can = col["analysis"]
        print(f"  ▸ Çakışan PR     : PR #{cpr['number']} — {cpr['title']} (yazar: {cpr['author']}, dal: {cpr.get('display_branch') or cpr['branch']})")
        print(f"  ▸ Çakışma Türü   : {can['verdict']}")
        for bb in can.get("behavioral_contract_breaks") or []:
            print(f"  ▸ Kod Kanıtı     : {bb['caller_file']}:{bb['caller_line']} -> {bb['reason_tr']}")
            print(f"  ▸ Önerilen Fix   : {bb['triz_fix_suggestion_tr']}")
        for sb in can.get("cross_file_semantic_breaks") or []:
            print(f"  ▸ İmza Kırılması : {sb['caller_file']}:{sb['caller_line']} `{sb['symbol']}` ({sb['caller_passed_positional']} arg) != {sb['new_contract']}")
        for hc in (can.get("git_merge_tree") or {}).get("conflict_files") or []:
            print(f"  ▸ Sert Çakışma   : {hc}")

    print("")
    print(
        f"  ▸ System 1 Karar : {gate_res.get('execution_mode')} | "
        f"Çakışma Riski={s1.get('conflict_risk', '-')} | Şiddet={s1.get('severity_score', '-')}/5 | "
        f"Kapı={gate_res.get('decision')}"
    )
    if tr.get("principles"):
        top_p = tr["principles"][0]
        print(
            f"  ▸ TRIZ Çözüm     : ({tr['improving']['id']} {tr['improving']['tr']} ↑ vs {tr['worsening']['id']} {tr['worsening']['tr']} ↓) "
            f"-> İlke #{top_p['id']} {top_p['name_tr']}: {top_p['architectural_action']}"
        )
    print("\n  -> Düzeltme yaptıktan sonra commit/push işlemini tekrarlayın (veya Tech Lead panelinden onaylayın).")
    return 2


def cmd_install_hook(args: argparse.Namespace) -> int:
    """Install real Git hooks (`pre-commit`, `post-commit`, `pre-push`, and/or `pre-merge-commit`)."""
    repo = Path(args.repo).resolve()
    hooks_dir = repo / ".git" / "hooks"
    hooks_dir.mkdir(parents=True, exist_ok=True)
    cli_posix = str(ROOT_DIR / "gadagent.py").replace("\\", "/")
    repo_posix = str(repo).replace("\\", "/")
    base_branch = getattr(args, "base", "main") or "main"
    hook_kind = getattr(args, "hook", "all") or "all"

    targets = ["pre-commit", "pre-push"] if hook_kind == "all" else [hook_kind]
    for hk in targets:
        hook_path = hooks_dir / hk
        if hk == "pre-commit":
            script = (
                "#!/bin/sh\n"
                "# GADAgent-Gate Pre-Commit Open-PR & Compositional Auth Hook\n"
                f"python \"{cli_posix}\" pr-check \"{repo_posix}\" --staged --base \"{base_branch}\"\n"
            )
        elif hk == "post-commit":
            script = (
                "#!/bin/sh\n"
                "# GADAgent-Gate Post-Commit Open-PR Advisory Check\n"
                f"python \"{cli_posix}\" pr-check \"{repo_posix}\" --base \"{base_branch}\" || true\n"
            )
        elif hk == "pre-push":
            script = (
                "#!/bin/sh\n"
                "# GADAgent-Gate Pre-Push Open-PR & Compositional Auth Hook\n"
                f"python \"{cli_posix}\" pr-check \"{repo_posix}\" --base \"{base_branch}\"\n"
            )
        else:
            script = (
                "#!/bin/sh\n"
                "# GADAgent-Gate Hard HITL Enforcement Hook\n"
                "BRANCH=$(git rev-parse --abbrev-ref HEAD)\n"
                f"python \"{cli_posix}\" enforce \"{repo_posix}\" \"$BRANCH\" --base \"{base_branch}\"\n"
            )
        hook_path.write_text(script, encoding="utf-8", newline="\n")
        try:
            os.chmod(hook_path, 0o755)
        except OSError:
            pass
        print(f"Git {hk} hook kuruldu: {hook_path}")
    return 0


def _format_github_pr_markdown(res: dict, head_branch: str, base_branch: str) -> str:
    dec = res["decision"]
    ast_box = res["ast_and_merge_tree"]
    gate = res["gate_result"]
    s1 = gate.get("system1_summary") or {}
    tr = gate.get("triz_resolution") or {}

    icon = "✅" if dec == "AUTO_ROUTE_PARALLEL_SMALL_MODEL" else "🛑"
    lines = [
        f"## {icon} GADAgent-Gate — Merge Öncesi Birleşik PR İncelemesi",
        "",
        f"- **Aday PR Dalı:** `{head_branch}` → `{base_branch}`",
        f"- **Kapı Kararı:** **`{dec}`**",
        f"- **System 1 Motoru:** `{gate.get('execution_mode', '-')}` (Risk olasılığı: `{s1.get('conflict_risk', '-')}`, Şiddet: `{s1.get('severity_score', '-')}/5`)",
        "",
    ]
    b_breaks = ast_box.get("behavioral_contract_breaks") or []
    s_breaks = ast_box.get("cross_file_semantic_breaks") or []
    h_confs = ast_box.get("hard_conflicts") or []

    if b_breaks:
        lines.append("### ⚠️ Tespit Edilen Birleşik Yetki / Davranışsal Sözleşme Açığı")
        for bb in b_breaks:
            lines.append(f"- **`{bb['caller_file']}:{bb['caller_line']}`** — {bb['reason_tr']}")
            lines.append(f"  - **Önerilen Çözüm:** {bb['triz_fix_suggestion_tr']}")
        lines.append("")
    if s_breaks:
        lines.append("### ⚠️ Çapraz-Dosya AST İmza Kırılmaları")
        for sb in s_breaks:
            lines.append(
                f"- **`{sb['caller_file']}:{sb['caller_line']}`** — `{sb['symbol']}` ({sb['caller_passed_positional']} arg) != `{sb['new_contract']}`"
            )
        lines.append("")
    if h_confs:
        lines.append(f"### ⚠️ Sert Git / Sembol Çakışmaları: `{h_confs}`")
        lines.append("")
    if not (b_breaks or s_breaks or h_confs):
        lines.append("### ✅ Çapraz-PR Sözleşme Doğrulaması: Temiz (0 yetki açığı, 0 imza kırılması, 0 merge çakışması)")
        lines.append("")

    if tr.get("principles"):
        lines.append(
            f"### 🧩 TRIZ Çözüm Yönü (`#{tr['improving']['id']} {tr['improving']['tr']} ↑` vs `#{tr['worsening']['id']} {tr['worsening']['tr']} ↓`)"
        )
        for p in tr["principles"][:3]:
            lines.append(f"- **İlke #{p['id']} {p['name_tr']}:** {p['architectural_action']}")
        lines.append("")

    pats = ((tr.get("patent_hook_result") or {}).get("matches") or [])[:4]
    if pats:
        lines.append("### 📚 Eşleşen Kaynaklar (Birincil: GitHub/SO · İkincil: EPO OPS)")
        for pt in pats:
            lines.append(f"- [`{pt['patent_id']}`]({pt['url']}) — {pt['title']}")
        lines.append("")

    return "\n".join(lines)


def cmd_github_gate(args: argparse.Namespace) -> int:
    """GitHub Actions Pre-Merge PR Gate: scans incoming PR against concurrent branches/PRs."""
    res = run_real_repo_preflight(
        repo_path=args.repo,
        candidate_branch=args.head,
        task_summary=args.summary,
        base_branch=args.base,
        budget_remaining_usd=5.0,
        allow_live_patents=not args.offline_patents,
    )
    md = _format_github_pr_markdown(res, head_branch=args.head, base_branch=args.base)
    print(md)

    if args.report_md:
        Path(args.report_md).write_text(md + "\n", encoding="utf-8")

    step_summary = os.environ.get("GITHUB_STEP_SUMMARY", "").strip()
    if step_summary:
        with Path(step_summary).open("a", encoding="utf-8") as fh:
            fh.write(md + "\n")

    gh_token = os.environ.get("GITHUB_TOKEN", "").strip()
    if gh_token and args.github_repo and args.pr_number:
        api_url = f"https://api.github.com/repos/{args.github_repo}/issues/{args.pr_number}/comments"
        req = urllib.request.Request(
            url=api_url,
            data=json.dumps({"body": md}).encode("utf-8"),
            method="POST",
            headers={
                "Authorization": f"Bearer {gh_token}",
                "Accept": "application/vnd.github+json",
                "Content-Type": "application/json",
                "User-Agent": "GADAgent-Gate-CI/1.0",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                print(f"[GitHub PR Comment Posted] HTTP {resp.status}")
        except urllib.error.URLError as exc:
            print(f"[GitHub PR Comment Warning] {exc}")

    ast_box = res["ast_and_merge_tree"]
    has_blocking_conflict = bool(
        (ast_box.get("behavioral_contract_breaks") or [])
        or (ast_box.get("cross_file_semantic_breaks") or [])
        or (ast_box.get("hard_conflicts") or [])
        or res["decision"] in ("HITL_TECH_LEAD_REQUIRED", "BLOCKED_STALE_STATE", "BLOCKED_PROMPT_INJECTION")
    )
    return 2 if has_blocking_conflict else 0


def cmd_ratchet(args: argparse.Namespace) -> int:
    """Run Karpathy Ratchet Lock-Up / Rollback check against last_good_commit."""
    mgr = HitlManager(
        queue_path=FAZ2_DIR / "hitl_queue.jsonl",
        decisions_path=FAZ2_DIR / "hitl_decisions.jsonl",
        ratchet_path=FAZ2_DIR / "ratchet_policy.json",
    )
    res = mgr.ratchet.evaluate_ratchet_version(
        candidate_score=args.score,
        candidate_commit=args.commit,
        repo_path=args.repo,
        execute_git_rollback=args.apply_rollback,
    )
    print(f"Ratchet Status   : {res['status']}")
    print(f"Rollback Applied : {res['rollback_executed']}")
    print(f"Event            : {res['event']}")
    return 0 if res["status"] == "RATCHET_LOCKED_UP" else 3


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(prog="gadagent", description="GADAgent-Gate Pre-Flight CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_stat = sub.add_parser("status", help="Inspect Git repo branches and locked files")
    p_stat.add_argument("repo", nargs="?", default=".", help="Path to Git repo")
    p_stat.add_argument("--base", default="main")
    p_stat.set_defaults(func=cmd_status)

    p_ast = sub.add_parser("ast", help="Pure deterministic Git merge-tree + Python AST conflict check ($0)")
    p_ast.add_argument("repo", help="Path to Git repo")
    p_ast.add_argument("branch_a", help="Active agent branch")
    p_ast.add_argument("branch_b", help="Candidate agent branch")
    p_ast.add_argument("--base", default="main")
    p_ast.set_defaults(func=cmd_ast)

    p_chk = sub.add_parser("check", help="Full Pre-Flight Gate (Git + AST + Cost + System 1 + TRIZ + Patent)")
    p_chk.add_argument("repo", help="Path to Git repo")
    p_chk.add_argument("branch", help="Candidate branch to check")
    p_chk.add_argument("--summary", default="Pre-flight check for candidate coding branch")
    p_chk.add_argument("--base", default="main")
    p_chk.add_argument("--budget", type=float, default=5.0)
    p_chk.set_defaults(func=cmd_check)

    p_enf = sub.add_parser("enforce", help="Hard HITL enforcement gate (exit 2 if unauthorized conflict)")
    p_enf.add_argument("repo", help="Path to Git repo")
    p_enf.add_argument("branch", help="Candidate branch to enforce")
    p_enf.add_argument("--base", default="main")
    p_enf.set_defaults(func=cmd_enforce)

    p_hk = sub.add_parser("install-hook", help="Install Git hooks (pre-commit, post-commit, pre-push, or pre-merge-commit)")
    p_hk.add_argument("repo", nargs="?", default=".", help="Path to Git repo")
    p_hk.add_argument("--hook", choices=["all", "pre-commit", "post-commit", "pre-push", "pre-merge-commit"], default="all")
    p_hk.add_argument("--base", default="main")
    p_hk.set_defaults(func=cmd_install_hook)

    p_pr = sub.add_parser("pr-check", help="Check current/staged commit against main AND all pending open PRs (Git Hook engine)")
    p_pr.add_argument("repo", nargs="?", default=".", help="Path to Git repo")
    p_pr.add_argument("--base", default="main", help="Base branch (default: main)")
    p_pr.add_argument("--branch", default="", help="Optional candidate branch/ref (defaults to HEAD)")
    p_pr.add_argument("--staged", action="store_true", help="Inspect staged index changes (used by pre-commit hook)")
    p_pr.add_argument("--github-repo", default="", help="Optional owner/repo for GitHub REST API open PR lookup")
    p_pr.add_argument("--offline", action="store_true", help="Use only local manifest/branches without network PR lookup")
    p_pr.set_defaults(func=cmd_pr_check)

    p_rat = sub.add_parser("ratchet", help="Karpathy Ratchet lock-up or rollback to last_good_commit")
    p_rat.add_argument("repo", help="Path to Git repo")
    p_rat.add_argument("--commit", required=True, help="Candidate commit hash or branch")
    p_rat.add_argument("--score", type=float, required=True, help="Candidate eval composite score")
    p_rat.add_argument("--apply-rollback", action="store_true", help="Execute git checkout to last_good_commit on regression")
    p_rat.set_defaults(func=cmd_ratchet)

    p_gh = sub.add_parser("github-gate", help="GitHub Actions Pre-Merge PR Gate (Markdown summary + PR comment + exit 2 on bypass)")
    p_gh.add_argument("repo", nargs="?", default=".", help="Path to Git repo")
    p_gh.add_argument("--base", default="main", help="Base branch (e.g. main)")
    p_gh.add_argument("--head", required=True, help="Candidate PR branch")
    p_gh.add_argument("--summary", default="Check incoming pull request against concurrent open PRs")
    p_gh.add_argument("--github-repo", default="", help="owner/repo for PR comment")
    p_gh.add_argument("--pr-number", type=int, default=0, help="Pull Request number for PR comment")
    p_gh.add_argument("--report-md", default="", help="Optional path to save Markdown review")
    p_gh.add_argument("--offline-patents", action="store_true", help="Skip external patent/issue API calls in CI")
    p_gh.set_defaults(func=cmd_github_gate)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
