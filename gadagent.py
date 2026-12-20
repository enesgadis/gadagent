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
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
FAZ2_DIR = ROOT_DIR / "faz2"
for _p in (str(FAZ2_DIR), str(ROOT_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from git_ast_engine import analyze_branch_pair_conflicts, inspect_git_repo
from hitl_interface import HitlManager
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


def cmd_install_hook(args: argparse.Namespace) -> int:
    """Install a real Git pre-merge-commit hook that enforces GADAgent-Gate HITL authorization."""
    repo = Path(args.repo).resolve()
    hook_path = repo / ".git" / "hooks" / "pre-merge-commit"
    hook_path.parent.mkdir(parents=True, exist_ok=True)
    script = (
        "#!/bin/sh\n"
        "# GADAgent-Gate Hard HITL Enforcement Hook\n"
        "BRANCH=$(git rev-parse --abbrev-ref HEAD)\n"
        f"python \"{ROOT_DIR / 'gadagent.py'}\" enforce \"{repo}\" \"$BRANCH\"\n"
    )
    hook_path.write_text(script, encoding="utf-8")
    print(f"Git pre-merge-commit HITL hook kuruldu: {hook_path}")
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

    p_hk = sub.add_parser("install-hook", help="Install Git pre-merge-commit HITL enforcement hook")
    p_hk.add_argument("repo", help="Path to Git repo")
    p_hk.set_defaults(func=cmd_install_hook)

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
