r"""GADAgent-Gate 1-Line Terminal CLI (`git status` style pre-flight conflict & cost gate).

Usage examples:
  python C:\gadagent\gadagent.py status C:\gadagent\faz2\sample_billing_repo
  python C:\gadagent\gadagent.py ast    C:\gadagent\faz2\sample_billing_repo agent-alpha/jwt-audience cand-2/express-checkout
  python C:\gadagent\gadagent.py check  C:\gadagent\faz2\sample_billing_repo cand-2/express-checkout --summary "Add express checkout"
"""

from __future__ import annotations

import argparse
import sys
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

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
