"""GADAgent-Gate Production Stdio MCP Server (JSON-RPC 2.0).

Can be registered directly in Cursor, Claude Code, or Antigravity MCP settings so
coding agents automatically pass through our Pre-Flight Git + AST + TRIZ + Patent gate!

Tools exposed:
  1. `preflight_check_git_branch`: Full Git + merge-tree + AST + Cost + System 1 + TRIZ + Patent gate
  2. `analyze_ast_branch_conflicts`: Pure deterministic Git 3-way merge-tree + AST call-graph check ($0)
  3. `search_patents_live`: CPC/domain-filtered software concurrency patent search
  4. `resolve_triz_and_scan_patents`: Deterministic Altshuller 39x39 -> CPC Patents + Transfer Rules
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

FAZ2_DIR = Path(__file__).resolve().parent
ROOT_DIR = FAZ2_DIR.parent
for _p in (str(FAZ2_DIR), str(ROOT_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from git_ast_engine import analyze_branch_pair_conflicts
from patent_scanner import LivePatentScanner, mcp_search_patents
from repo_preflight_pipeline import run_real_repo_preflight
from triz_engine import resolve_contradiction


TOOLS_SPEC = [
    {
        "name": "preflight_check_git_branch",
        "description": "Run GADAgent-Gate pre-flight check on a real Git repository branch (git merge-tree + Python AST call-graph + real token $/task cost + System 1 + TRIZ 39x39 + CPC patents).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "repo_path": {"type": "string", "description": "Absolute path to local Git repository"},
                "candidate_branch": {"type": "string", "description": "Candidate agent branch name"},
                "task_summary": {"type": "string", "description": "Short task intent summary"},
                "base_branch": {"type": "string", "default": "main"},
                "budget_remaining_usd": {"type": "number", "default": 5.0},
            },
            "required": ["repo_path", "candidate_branch", "task_summary"],
        },
    },
    {
        "name": "analyze_ast_branch_conflicts",
        "description": "Deterministically compare two Git branches using git merge-tree --write-tree and Python AST symbol & cross-file signature analysis.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "repo_path": {"type": "string"},
                "base_branch": {"type": "string", "default": "main"},
                "active_branch": {"type": "string"},
                "candidate_branch": {"type": "string"},
            },
            "required": ["repo_path", "active_branch", "candidate_branch"],
        },
    },
    {
        "name": "search_patents_live",
        "description": "Search CPC-filtered software concurrency & version-control patents with GADAgent architectural transfer rules.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "max_results": {"type": "integer", "default": 3},
            },
            "required": ["query"],
        },
    },
    {
        "name": "resolve_triz_and_scan_patents",
        "description": "Deterministically resolve an Altshuller 39x39 contradiction pair and fetch CPC-filtered patents + transfer rules.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "improving_id": {"type": "integer", "minimum": 1, "maximum": 39},
                "worsening_id": {"type": "integer", "minimum": 1, "maximum": 39},
                "max_results_per_seed": {"type": "integer", "default": 2},
            },
            "required": ["improving_id", "worsening_id"],
        },
    },
]


def handle_jsonrpc(req: dict[str, Any]) -> dict[str, Any] | None:
    req_id = req.get("id")
    method = req.get("method", "")
    params = req.get("params") or {}

    if method == "notifications/initialized":
        return None

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {"tools": {}},
                "serverInfo": {
                    "name": "gadagent-gate-mcp",
                    "version": "2.0.0",
                },
            },
        }

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": TOOLS_SPEC}}

    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        try:
            if name == "preflight_check_git_branch":
                out = run_real_repo_preflight(
                    repo_path=args["repo_path"],
                    candidate_branch=args["candidate_branch"],
                    task_summary=args["task_summary"],
                    base_branch=args.get("base_branch", "main"),
                    budget_remaining_usd=float(args.get("budget_remaining_usd", 5.0)),
                )
            elif name == "analyze_ast_branch_conflicts":
                out = analyze_branch_pair_conflicts(
                    repo_path=args["repo_path"],
                    base_ref=args.get("base_branch", "main"),
                    active_branch=args["active_branch"],
                    candidate_branch=args["candidate_branch"],
                )
            elif name == "search_patents_live":
                out = mcp_search_patents(
                    {
                        "query": args["query"],
                        "max_results": int(args.get("max_results", 3)),
                    }
                )
            elif name == "resolve_triz_and_scan_patents":
                scanner = LivePatentScanner(
                    max_results_per_seed=int(args.get("max_results_per_seed", 2)),
                    allow_live_network=True,
                )
                out = resolve_contradiction(
                    improving_id=int(args["improving_id"]),
                    worsening_id=int(args["worsening_id"]),
                    patent_hook=scanner,
                )
            else:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32601, "message": f"Unknown tool: {name}"},
                }
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [
                        {"type": "text", "text": json.dumps(out, ensure_ascii=False, indent=2)}
                    ]
                },
            }
        except Exception as exc:  # noqa: BLE001
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "error": {"code": -32000, "message": str(exc)},
            }

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def main() -> int:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            continue
        resp = handle_jsonrpc(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
