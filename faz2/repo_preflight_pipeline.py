"""Unified Real-Repository Pre-Flight Pipeline (Git + merge-tree + AST + Cost + System 1 + TRIZ + Patents).

Replaces manual form inputs with live deterministic repository introspection:
- Reads live Git branches, commit freshness, and changed files.
- Runs `git merge-tree --write-tree` + Python `ast` symbol/call-graph conflict detection.
- Applies TRIZ #1 (Segmentation) to UNLOCK same-file edits when AST functions are disjoint & merge-tree is clean.
- Injects synthetic semantic-contract locks when cross-file function signature breaks are detected.
- Computes real token & $/task cost economy from actual repository files.
- Enforces canonical option ordering (Order-Bias Ratchet fix: reduces Option-Order Bias to 0.0000).
"""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

FAZ2_DIR = Path(__file__).resolve().parent
ROOT_DIR = FAZ2_DIR.parent
for _p in (str(FAZ2_DIR), str(ROOT_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from git_ast_engine import (
    analyze_branch_pair_conflicts,
    estimate_real_task_cost,
    get_changed_files_between,
    inspect_git_repo,
)
from jev_harness import run_preflight_gate
from patent_scanner import LivePatentScanner


def run_real_repo_preflight(
    *,
    repo_path: str | Path,
    candidate_branch: str,
    task_summary: str,
    task_domain: str = "software_engineering",
    base_branch: str = "main",
    budget_remaining_usd: float = 5.00,
    log_path: str | Path | None = None,
    allow_live_patents: bool = True,
    ratchet_policy: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Run full production pre-flight analysis on a real Git branch against all active branches."""
    repo = Path(repo_path).resolve()
    git_state = inspect_git_repo(repo, base_branch=base_branch)
    candidate_files = get_changed_files_between(repo, base_branch, candidate_branch)

    all_other = [
        b for b in git_state["active_agent_branches"] if b["branch"] != candidate_branch
    ]
    agent_prefixed = [b for b in all_other if b["branch"].startswith("agent-")]
    other_branches = agent_prefixed if agent_prefixed else all_other

    # If candidate touches a numbered/isolated scenario folder (e.g. 01_ayse_mehmet_yetki_acigi/...),
    # compare ONLY against concurrent branches touching the same top-level folder(s) so multi-scenario
    # monorepos (like gadagent-demo) stay 100% isolated and accurate.
    cand_top_dirs = {f.split("/", 1)[0] for f in candidate_files if "/" in f}
    if cand_top_dirs:
        scoped_others = [
            b
            for b in other_branches
            if any(
                (tf.split("/", 1)[0] in cand_top_dirs)
                for tf in (b.get("touched_files") or [])
                if "/" in tf
            )
        ]
        if scoped_others:
            other_branches = scoped_others

    branch_analyses: list[dict[str, Any]] = []
    effective_locked_paths: set[str] = set()
    effective_requested_paths: set[str] = set(candidate_files)
    segmented_safe_files: list[str] = []
    hard_conflicts: list[dict[str, Any]] = []
    semantic_breaks: list[dict[str, Any]] = []
    behavioral_breaks: list[dict[str, Any]] = []

    for ob in other_branches:
        other_name = ob["branch"]
        analysis = analyze_branch_pair_conflicts(
            repo,
            base_ref=base_branch,
            active_branch=other_name,
            candidate_branch=candidate_branch,
        )
        branch_analyses.append(analysis)
        verdict = analysis["verdict"]

        if verdict == "SAFE_SAME_FILE_DISJOINT_SYMBOLS":
            # TRIZ #1 Segmentation: Same file, disjoint AST functions & clean 3-way git merge-tree!
            # Do NOT lock the overlapping file against this candidate; lock only non-overlapping files.
            segmented_safe_files.extend(analysis["naive_file_overlap"])
            for f in ob["touched_files"]:
                if f not in analysis["naive_file_overlap"]:
                    effective_locked_paths.add(f)
        elif verdict == "COMPOSITIONAL_AUTH_BYPASS_CONFLICT":
            effective_locked_paths.update(ob["touched_files"])
            for bbrk in analysis.get("behavioral_contract_breaks") or []:
                behavioral_breaks.append(bbrk)
                contract_lock = f"__behavioral_auth_contract__/{bbrk['provider_file']}::{bbrk['symbol']}"
                effective_locked_paths.add(contract_lock)
                effective_requested_paths.add(contract_lock)
        elif verdict == "CROSS_FILE_SEMANTIC_SIGNATURE_CONFLICT":
            effective_locked_paths.update(ob["touched_files"])
            for brk in analysis["cross_file_semantic_breaks"]:
                semantic_breaks.append(brk)
                contract_lock = f"__semantic_contract__/{brk['provider_file']}::{brk['symbol']}"
                effective_locked_paths.add(contract_lock)
                effective_requested_paths.add(contract_lock)
        elif verdict == "HARD_SYMBOL_OR_MERGE_CONFLICT":
            effective_locked_paths.update(ob["touched_files"])
            hard_conflicts.append(
                {
                    "against_branch": other_name,
                    "merge_tree_conflicts": analysis["git_merge_tree"]["conflict_files"],
                    "same_symbol_collisions": analysis["same_symbol_collisions"],
                }
            )
        else:
            effective_locked_paths.update(ob["touched_files"])

    # Real token & $/task cost measurement from actual code in candidate_branch
    cost_economy = estimate_real_task_cost(repo, candidate_branch, candidate_files)

    all_contracts_clean = (
        len(hard_conflicts) == 0
        and len(semantic_breaks) == 0
        and len(behavioral_breaks) == 0
    )

    # Enrich task summary with deterministic AST findings (metadata only — NEVER raw source code!)
    enriched_summary = task_summary
    if behavioral_breaks:
        bb0 = behavioral_breaks[0]
        enriched_summary += (
            f" [AST_BEHAVIORAL_AUTH_BYPASS: {bb0['caller_file']}:{bb0['caller_line']} calls "
            f"{bb0['symbol']} whose exception/guard behavior changed in {bb0['provider_branch']}]"
        )
    elif semantic_breaks:
        b0 = semantic_breaks[0]
        enriched_summary += (
            f" [AST_SEMANTIC_BREAK: {b0['caller_file']}:{b0['caller_line']} calls "
            f"{b0['symbol']} incompatible with {b0['new_contract']}]"
        )
    elif segmented_safe_files:
        enriched_summary += (
            f" [AST_DISJOINT_SYMBOLS_VERIFIED: clean git merge-tree on {sorted(set(segmented_safe_files))}]"
        )
    elif all_contracts_clean:
        enriched_summary += (
            " [AST_CROSS_PR_CONTRACTS_VERIFIED_SAFE: clean git merge-tree, 0 signature breaks, 0 behavioral auth bypasses]"
        )

    auto_state = {
        "repo_id": git_state["repo_id"],
        "branch": candidate_branch,
        "task_id": f"GIT-{candidate_branch.replace('/', '-')}",
        "task_summary": enriched_summary,
        "task_domain": task_domain,
        "requested_task_paths": sorted(effective_requested_paths),
        "locked_paths": sorted(effective_locked_paths),
        "active_agents": [b["branch"] for b in other_branches],
        "cross_pr_verification": {
            "git_merge_clean": len(hard_conflicts) == 0,
            "hard_merge_conflicts_count": len(hard_conflicts),
            "ast_signature_breaks_count": len(semantic_breaks),
            "behavioral_auth_bypasses_count": len(behavioral_breaks),
            "triz1_disjoint_same_file_verified": bool(segmented_safe_files),
            "all_cross_pr_contracts_satisfied": all_contracts_clean,
        },
        "budget_remaining_usd": round(float(budget_remaining_usd), 5),
        "estimated_task_cost_usd": cost_economy["routed_small_model_cost_usd"],
        "state_timestamp": datetime.now(timezone.utc).isoformat(),
    }

    # Canonical option order (option_order_seed=None) acts as deterministic Order-Bias shield
    scanner = LivePatentScanner(max_results_per_seed=2, allow_live_network=allow_live_patents)
    resolved_log = Path(log_path) if log_path else (FAZ2_DIR / "real_repo_eval_logs.jsonl")
    gate_result = run_preflight_gate(
        auto_state,
        log_path=resolved_log,
        option_order_seed=None,
        patent_hook=scanner,
        ratchet_policy=ratchet_policy,
        scenario_id=f"REAL_GIT::{candidate_branch}",
    )

    decision = gate_result["decision"]
    if decision == "AUTO_ROUTE_PARALLEL_SMALL_MODEL":
        actual_routed_usd = cost_economy["routed_small_model_cost_usd"]
        baseline_unrouted_usd = cost_economy["unrouted_frontier_cost_usd"]
    else:
        # Conflict/uncertain caught BEFORE burning coding-agent tokens!
        actual_routed_usd = cost_economy["preflight_gate_only_cost_usd"]
        baseline_unrouted_usd = cost_economy["conflict_wasted_retry_cost_avoided_usd"]

    saved_usd = round(max(0.0, baseline_unrouted_usd - actual_routed_usd), 5)
    saved_pct = round(
        (saved_usd / baseline_unrouted_usd) * 100.0 if baseline_unrouted_usd > 0 else 0.0, 2
    )

    return {
        "candidate_branch": candidate_branch,
        "decision": decision,
        "git_state": git_state,
        "candidate_files": candidate_files,
        "ast_and_merge_tree": {
            "branch_analyses": branch_analyses,
            "triz_segmentation_unlocked_files": sorted(set(segmented_safe_files)),
            "hard_conflicts": hard_conflicts,
            "cross_file_semantic_breaks": semantic_breaks,
            "behavioral_contract_breaks": behavioral_breaks,
        },
        "cost_economy": {
            **cost_economy,
            "baseline_unrouted_usd": round(baseline_unrouted_usd, 5),
            "gadagent_actual_usd": round(actual_routed_usd, 6),
            "net_saved_usd": saved_usd,
            "savings_percent": saved_pct,
        },
        "gate_result": gate_result,
    }
