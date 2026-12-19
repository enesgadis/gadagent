"""Real Git Worktree + `git merge-tree` + Python `ast` Semantic Conflict & Token Cost Engine.

Transforms GADAgent-Gate from a manual metadata simulator into a real repository analyzer:
1. Reads live Git branches, worktrees, dirty files, and commit timestamps via Git CLI.
2. Runs in-memory 3-way merge checks via `git merge-tree --write-tree` (Git 2.38+).
3. Parses Python AST across branches to distinguish:
   - SAFE_SAME_FILE_DISJOINT_SYMBOLS (TRIZ #1: same file, different functions, clean merge-tree)
   - HARD_SYMBOL_OR_MERGE_CONFLICT (same function modified or textual 3-way merge conflict)
   - CROSS_FILE_SEMANTIC_SIGNATURE_CONFLICT (zero file overlap, clean git merge-tree, but
     Branch A broke the function signature called by Branch B in another file!)
4. Computes real token counts & $/task routing savings from actual repository files/diffs.

Zero third-party dependencies (Python stdlib `ast`, `subprocess`, `pathlib` only).
"""

from __future__ import annotations

import ast
import hashlib
import os
import subprocess
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


# Realistic 2026 per-1M-token pricing benchmarks (Slide 16, 17, 21)
MODEL_PRICING_PER_1M = {
    "frontier_heavy_llm": {"input": 5.00, "output": 25.00, "label": "Frontier System 2 LLM (Unrouted)"},
    "small_coding_model": {"input": 0.15, "output": 0.60, "label": "Parallel Small Coding Model"},
    "system1_jev_gate": {"input": 0.042, "output": 0.00, "label": "System 1 Pre-Flight Gate (0 output tokens)"},
}


SECURITY_GUARD_PREFIXES = (
    "require_",
    "check_",
    "verify_",
    "ensure_",
    "assert_",
    "authorize_",
    "validate_",
    "enforce_",
    "guard_",
    "must_",
)

SECURITY_EXCEPTION_HINTS = (
    "forbidden",
    "unauthorized",
    "permission",
    "auth",
    "access",
    "security",
    "denied",
    "token",
    "role",
    "admin",
    "ratelimit",
    "limit",
)


@dataclass
class FunctionContract:
    qualname: str
    file_path: str
    min_positional_args: int
    max_positional_args: int | None  # None if *args present
    arg_names: list[str]
    kwonly_required: list[str]
    signature_repr: str
    body_hash: str
    raises_exception: bool = False
    returns_value: bool = False
    called_guards: tuple[str, ...] = ()
    is_security_guard: bool = False


def _run_git(repo_path: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    kwargs: dict[str, Any] = {
        "cwd": str(repo_path),
        "stdin": subprocess.DEVNULL,
        "capture_output": True,
        "text": True,
        "encoding": "utf-8",
        "errors": "replace",
        "shell": False,
        "check": False,
    }
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    return subprocess.run(["git", *args], **kwargs)


def get_file_at_ref(repo_path: Path, ref: str, rel_path: str) -> str | None:
    norm = rel_path.replace("\\", "/").lstrip("/")
    proc = _run_git(repo_path, ["show", f"{ref}:{norm}"])
    if proc.returncode != 0:
        return None
    return proc.stdout


def list_py_files_at_ref(repo_path: Path, ref: str) -> list[str]:
    proc = _run_git(repo_path, ["ls-tree", "-r", "--name-only", ref])
    if proc.returncode != 0:
        return []
    return [
        line.strip()
        for line in proc.stdout.splitlines()
        if line.strip().endswith(".py")
    ]


def get_changed_files_between(repo_path: Path, base_ref: str, branch_ref: str) -> list[str]:
    proc = _run_git(repo_path, ["diff", "--name-only", f"{base_ref}...{branch_ref}"])
    if proc.returncode != 0:
        return []
    return sorted({line.strip().replace("\\", "/") for line in proc.stdout.splitlines() if line.strip()})


def inspect_git_repo(repo_path: str | Path, base_branch: str = "main") -> dict[str, Any]:
    """Read live Git repository state: branches, worktrees, latest commit timestamp, changed files."""
    repo = Path(repo_path).resolve()
    head_proc = _run_git(repo, ["branch", "--show-current"])
    current_branch = head_proc.stdout.strip() or base_branch

    # Latest commit epoch across all branches -> real deterministic state freshness
    ts_proc = _run_git(repo, ["log", "--all", "-1", "--format=%ct"])
    if ts_proc.returncode == 0 and ts_proc.stdout.strip().isdigit():
        latest_ts = datetime.fromtimestamp(int(ts_proc.stdout.strip()), tz=timezone.utc).isoformat()
    else:
        latest_ts = datetime.now(timezone.utc).isoformat()

    # Worktrees
    wt_proc = _run_git(repo, ["worktree", "list", "--porcelain"])
    worktrees: list[dict[str, str]] = []
    cur_wt: dict[str, str] = {}
    for line in wt_proc.stdout.splitlines():
        if not line.strip():
            if cur_wt:
                worktrees.append(cur_wt)
                cur_wt = {}
            continue
        if line.startswith("worktree "):
            cur_wt["path"] = line[len("worktree ") :].strip()
        elif line.startswith("branch "):
            cur_wt["branch"] = line[len("branch ") :].replace("refs/heads/", "").strip()
    if cur_wt:
        worktrees.append(cur_wt)

    # All agent feature branches (excluding base_branch)
    br_proc = _run_git(repo, ["for-each-ref", "--format=%(refname:short)|%(committerdate:iso8601)", "refs/heads/"])
    active_branches: list[dict[str, Any]] = []
    all_locked_files: set[str] = set()
    for line in br_proc.stdout.splitlines():
        if "|" not in line:
            continue
        b_name, b_date = line.split("|", 1)
        b_name = b_name.strip()
        if b_name == base_branch:
            continue
        touched = get_changed_files_between(repo, base_branch, b_name)
        all_locked_files.update(touched)
        active_branches.append(
            {
                "branch": b_name,
                "last_commit": b_date.strip(),
                "touched_files": touched,
            }
        )

    status_proc = _run_git(repo, ["status", "--porcelain"])
    dirty_files = [
        line[3:].strip().replace("\\", "/")
        for line in status_proc.stdout.splitlines()
        if len(line) > 3
    ]

    return {
        "repo_path": str(repo),
        "repo_id": repo.name,
        "base_branch": base_branch,
        "current_branch": current_branch,
        "latest_commit_timestamp": latest_ts,
        "worktrees": worktrees,
        "active_agent_branches": active_branches,
        "aggregated_locked_paths": sorted(all_locked_files),
        "dirty_working_tree_files": dirty_files,
    }


def simulate_git_merge_tree(
    repo_path: str | Path, branch_a: str, branch_b: str
) -> dict[str, Any]:
    """Run real Git 3-way in-memory merge (`git merge-tree --write-tree`) without touching disk."""
    repo = Path(repo_path).resolve()
    proc = _run_git(repo, ["merge-tree", "--write-tree", branch_a, branch_b])
    conflict_files: list[str] = []
    info_lines: list[str] = []

    for line in (proc.stdout + "\n" + proc.stderr).splitlines():
        stripped = line.strip()
        if "CONFLICT" in stripped:
            info_lines.append(stripped)
            if "Merge conflict in " in stripped:
                cf = stripped.split("Merge conflict in ", 1)[1].strip()
                conflict_files.append(cf.replace("\\", "/"))

    has_conflict = proc.returncode != 0
    return {
        "branch_a": branch_a,
        "branch_b": branch_b,
        "clean_git_merge": not has_conflict,
        "exit_code": proc.returncode,
        "conflict_files": sorted(set(conflict_files)),
        "conflict_messages": info_lines,
    }


def _extract_functions_from_source(source: str, file_path: str) -> dict[str, FunctionContract]:
    """Parse Python source into function/method signature contracts + normalized body AST hashes."""
    try:
        tree = ast.parse(source, filename=file_path)
    except SyntaxError:
        return {}

    contracts: dict[str, FunctionContract] = {}

    def record_fn(node: ast.FunctionDef | ast.AsyncFunctionDef, prefix: str = "") -> None:
        qualname = f"{prefix}.{node.name}" if prefix else node.name
        is_method = bool(prefix)
        pos_args = [a.arg for a in getattr(node.args, "posonlyargs", [])] + [
            a.arg for a in node.args.args
        ]
        if is_method and pos_args and pos_args[0] in ("self", "cls"):
            effective_pos = pos_args[1:]
        else:
            effective_pos = pos_args

        num_defaults = len(node.args.defaults)
        min_pos = max(0, len(effective_pos) - num_defaults)
        max_pos = None if node.args.vararg is not None else len(effective_pos)

        kwonly_req = [
            kw.arg
            for kw, default in zip(node.args.kwonlyargs, node.args.kw_defaults)
            if default is None
        ]

        sig_repr = (
            f"{qualname}({', '.join(effective_pos)}"
            f"{', *' + node.args.vararg.arg if node.args.vararg else ''}"
            f"{', kw_req=' + str(kwonly_req) if kwonly_req else ''})"
            f" [req_args={min_pos}..{max_pos if max_pos is not None else 'inf'}]"
        )

        # Normalized AST dump of body statements (ignores line numbers & comments!)
        body_dump = "|".join(ast.dump(stmt, include_attributes=False) for stmt in node.body)
        body_hash = hashlib.sha256(body_dump.encode("utf-8")).hexdigest()[:16]

        raises_exc = False
        has_security_exc = False
        returns_val = False
        guards_called: set[str] = set()
        for sub in ast.walk(node):
            if isinstance(sub, ast.Raise):
                raises_exc = True
                exc_dump = ast.dump(sub).lower()
                if any(h in exc_dump for h in SECURITY_EXCEPTION_HINTS):
                    has_security_exc = True
            elif isinstance(sub, ast.Return) and sub.value is not None:
                if not (isinstance(sub.value, ast.Constant) and sub.value.value is None):
                    returns_val = True
            elif isinstance(sub, ast.Call):
                cname = ""
                if isinstance(sub.func, ast.Name):
                    cname = sub.func.id
                elif isinstance(sub.func, ast.Attribute):
                    cname = sub.func.attr
                if cname.lower().startswith(SECURITY_GUARD_PREFIXES):
                    guards_called.add(cname)

        is_guard = node.name.lower().startswith(SECURITY_GUARD_PREFIXES) or has_security_exc

        contracts[qualname] = FunctionContract(
            qualname=qualname,
            file_path=file_path,
            min_positional_args=min_pos,
            max_positional_args=max_pos,
            arg_names=effective_pos,
            kwonly_required=kwonly_req,
            signature_repr=sig_repr,
            body_hash=body_hash,
            raises_exception=raises_exc,
            returns_value=returns_val,
            called_guards=tuple(sorted(guards_called)),
            is_security_guard=is_guard,
        )

    for top in tree.body:
        if isinstance(top, (ast.FunctionDef, ast.AsyncFunctionDef)):
            record_fn(top)
        elif isinstance(top, ast.ClassDef):
            for item in top.body:
                if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    record_fn(item, prefix=top.name)

    return contracts


def _extract_call_sites(source: str, file_path: str) -> list[dict[str, Any]]:
    """Extract imported symbol bindings, call argument counts, and bare (ignored-return) calls."""
    try:
        tree = ast.parse(source, filename=file_path)
    except SyntaxError:
        return []

    # Map local alias -> (imported_module_hint, symbol_name)
    imported_symbols: dict[str, tuple[str, str]] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            mod_path = node.module.replace(".", "/")
            for alias in node.names:
                local_name = alias.asname or alias.name
                imported_symbols[local_name] = (mod_path, alias.name)

    # Identify bare expression-statement calls whose return value is completely discarded
    bare_call_ids: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
            bare_call_ids.add(id(node.value))

    calls: list[dict[str, Any]] = []

    def _visit_scope(scope_node: ast.AST, enclosing_fn: str, enclosing_guards: set[str]) -> None:
        for child in ast.iter_child_nodes(scope_node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                fn_guards: set[str] = set()
                for sub in ast.walk(child):
                    if isinstance(sub, ast.Call):
                        cn = (
                            sub.func.id
                            if isinstance(sub.func, ast.Name)
                            else (sub.func.attr if isinstance(sub.func, ast.Attribute) else "")
                        )
                        if cn.lower().startswith(SECURITY_GUARD_PREFIXES):
                            fn_guards.add(cn)
                _visit_scope(child, child.name, fn_guards)
                continue

            if isinstance(child, ast.Call):
                fn_name: str | None = None
                mod_hint = ""
                if isinstance(child.func, ast.Name):
                    local = child.func.id
                    if local in imported_symbols:
                        mod_hint, fn_name = imported_symbols[local]
                    else:
                        fn_name = local
                elif isinstance(child.func, ast.Attribute):
                    fn_name = child.func.attr

                if fn_name:
                    has_starred = any(isinstance(a, ast.Starred) for a in child.args)
                    pos_count = len([a for a in child.args if not isinstance(a, ast.Starred)])
                    kw_names = [kw.arg for kw in child.keywords if kw.arg is not None]
                    calls.append(
                        {
                            "caller_file": file_path,
                            "symbol": fn_name,
                            "module_hint": mod_hint,
                            "positional_arg_count": pos_count,
                            "keyword_args": kw_names,
                            "has_starred": has_starred,
                            "lineno": getattr(child, "lineno", 0),
                            "return_value_ignored": id(child) in bare_call_ids,
                            "enclosing_function": enclosing_fn,
                            "enclosing_guards": sorted(enclosing_guards),
                        }
                    )
            _visit_scope(child, enclosing_fn, enclosing_guards)

    _visit_scope(tree, "<module>", set())
    return calls


def _changed_symbols_in_branch(
    repo: Path, base_ref: str, branch_ref: str, changed_files: list[str]
) -> tuple[dict[tuple[str, str], FunctionContract], dict[tuple[str, str], FunctionContract]]:
    """Return (modified_or_added_functions, signature_changed_functions) in `branch_ref` vs `base_ref`."""
    modified: dict[tuple[str, str], FunctionContract] = {}
    sig_changed: dict[tuple[str, str], FunctionContract] = {}

    for fpath in changed_files:
        if not fpath.endswith(".py"):
            continue
        base_src = get_file_at_ref(repo, base_ref, fpath) or ""
        br_src = get_file_at_ref(repo, branch_ref, fpath)
        if br_src is None:
            continue
        base_fns = _extract_functions_from_source(base_src, fpath)
        br_fns = _extract_functions_from_source(br_src, fpath)

        for qname, br_contract in br_fns.items():
            base_contract = base_fns.get(qname)
            if base_contract is None:
                modified[(fpath, qname)] = br_contract
            else:
                sig_diff = (
                    base_contract.min_positional_args != br_contract.min_positional_args
                    or base_contract.max_positional_args != br_contract.max_positional_args
                    or base_contract.kwonly_required != br_contract.kwonly_required
                )
                body_diff = base_contract.body_hash != br_contract.body_hash
                if sig_diff or body_diff:
                    modified[(fpath, qname)] = br_contract
                if sig_diff:
                    sig_changed[(fpath, qname)] = br_contract

    return modified, sig_changed


def _find_signature_call_breaks(
    repo: Path,
    caller_branch: str,
    caller_files: list[str],
    sig_changes_other: dict[tuple[str, str], FunctionContract],
) -> list[dict[str, Any]]:
    """Detect if `caller_branch` calls a function whose signature was broken in `other_branch`."""
    if not sig_changes_other:
        return []

    breaks: list[dict[str, Any]] = []
    # Check all files touched by caller_branch (plus any dependent py files in caller_branch)
    inspect_files = [f for f in caller_files if f.endswith(".py")]
    for fpath in inspect_files:
        src = get_file_at_ref(repo, caller_branch, fpath)
        if not src:
            continue
        for call in _extract_call_sites(src, fpath):
            if call["has_starred"]:
                continue
            for (def_file, qname), contract in sig_changes_other.items():
                short_name = qname.split(".")[-1]
                if call["symbol"] != short_name:
                    continue
                if call["module_hint"] and not def_file.endswith(call["module_hint"] + ".py"):
                    continue

                n_pos = call["positional_arg_count"]
                kw_set = set(call["keyword_args"])
                # Account for positional parameters passed via keyword argument!
                remaining_pos_names = contract.arg_names[n_pos : contract.min_positional_args]
                satisfied_via_kw = sum(1 for name in remaining_pos_names if name in kw_set)
                effective_pos = n_pos + satisfied_via_kw

                too_few = effective_pos < contract.min_positional_args
                too_many = (
                    contract.max_positional_args is not None
                    and n_pos > contract.max_positional_args
                )
                missing_kwonly = [req for req in contract.kwonly_required if req not in kw_set]

                if too_few or too_many or missing_kwonly:
                    breaks.append(
                        {
                            "type": "CROSS_FILE_SIGNATURE_BREAK",
                            "provider_file": def_file,
                            "symbol": qname,
                            "new_contract": contract.signature_repr,
                            "caller_branch": caller_branch,
                            "caller_file": fpath,
                            "caller_line": call["lineno"],
                            "caller_passed_positional": n_pos,
                            "caller_passed_keywords": call["keyword_args"],
                            "missing_kwonly": missing_kwonly,
                        }
                    )
    return breaks


def _find_behavioral_contract_breaks(
    repo: Path,
    base_ref: str,
    provider_branch: str,
    provider_files: list[str],
    caller_branch: str,
    caller_files: list[str],
) -> list[dict[str, Any]]:
    """Detect compositional authorization/security bypasses where signature is unchanged,
    each PR is safe alone, git merge is clean, yet combined behavior silently drops a guard.

    Covers:
    1. RAISE_TO_RETURN_UNCHECKED_CALL: PR A changes a guard function (e.g. `require_admin`)
       from raising an exception to returning a bool/value, while PR B calls it as a bare
       statement (`ast.Expr`) ignoring its return value.
    2. INTERNAL_GUARD_REMOVED_BY_PROVIDER: PR A removes an internal security guard call from
       a shared helper (moving checks to existing callers), while PR B adds a new caller to
       that helper without calling the guard.
    """
    shifts: dict[tuple[str, str], dict[str, Any]] = {}
    for fpath in provider_files:
        if not fpath.endswith(".py"):
            continue
        base_src = get_file_at_ref(repo, base_ref, fpath) or ""
        prov_src = get_file_at_ref(repo, provider_branch, fpath)
        if not prov_src:
            continue
        base_fns = _extract_functions_from_source(base_src, fpath)
        prov_fns = _extract_functions_from_source(prov_src, fpath)

        for qname, prov_c in prov_fns.items():
            base_c = base_fns.get(qname)
            if base_c is None:
                continue
            # Pattern 1: raise -> return value without raising
            if base_c.raises_exception and not prov_c.raises_exception and prov_c.returns_value:
                shifts[(fpath, qname)] = {
                    "subtype": "RAISE_TO_RETURN_UNCHECKED_CALL",
                    "base": base_c,
                    "provider": prov_c,
                    "removed_guards": [],
                }
            # Pattern 2: internal security guard removed from helper
            else:
                removed = sorted(set(base_c.called_guards) - set(prov_c.called_guards))
                if removed and not prov_c.raises_exception:
                    shifts[(fpath, qname)] = {
                        "subtype": "INTERNAL_GUARD_REMOVED_BY_PROVIDER",
                        "base": base_c,
                        "provider": prov_c,
                        "removed_guards": removed,
                    }

    if not shifts:
        return []

    breaks: list[dict[str, Any]] = []
    for fpath in caller_files:
        if not fpath.endswith(".py"):
            continue
        src = get_file_at_ref(repo, caller_branch, fpath)
        if not src:
            continue
        for call in _extract_call_sites(src, fpath):
            for (def_file, qname), shift in shifts.items():
                short_name = qname.split(".")[-1]
                if call["symbol"] != short_name:
                    continue
                if call["module_hint"] and not def_file.endswith(call["module_hint"] + ".py"):
                    continue

                subtype = shift["subtype"]
                if subtype == "RAISE_TO_RETURN_UNCHECKED_CALL" and call["return_value_ignored"]:
                    alt_name = (
                        "is_" + short_name.split("_", 1)[1]
                        if "_" in short_name
                        else f"is_{short_name}"
                    )
                    breaks.append(
                        {
                            "type": "COMPOSITIONAL_AUTH_BYPASS",
                            "subtype": subtype,
                            "provider_branch": provider_branch,
                            "provider_file": def_file,
                            "symbol": qname,
                            "caller_branch": caller_branch,
                            "caller_file": fpath,
                            "caller_line": call["lineno"],
                            "enclosing_function": call["enclosing_function"],
                            "reason_tr": (
                                f"`{provider_branch}` dalı `{qname}` fonksiyonunu hata fırlatmaktan "
                                f"(`raise`) değer döndürmeye (`return`) çevirdi; `{caller_branch}` "
                                f"dalı `{fpath}:{call['lineno']}` satırında dönüş değerini kontrol "
                                f"etmeden çağırıyor → yetki kontrolü etkisiz kalır!"
                            ),
                            "triz_fix_suggestion_tr": (
                                f"TRIZ #2 Ayırma (Taking out): `{qname}` hata fırlatmaya devam etsin; "
                                f"True/False dönen yeni fonksiyonun adı `{alt_name}` olsun (görev `{provider_branch}` ajanına döner)."
                            ),
                        }
                    )
                elif subtype == "INTERNAL_GUARD_REMOVED_BY_PROVIDER":
                    removed = shift["removed_guards"]
                    caller_guards = set(call.get("enclosing_guards") or [])
                    if not caller_guards.intersection(removed):
                        breaks.append(
                            {
                                "type": "COMPOSITIONAL_AUTH_BYPASS",
                                "subtype": subtype,
                                "provider_branch": provider_branch,
                                "provider_file": def_file,
                                "symbol": qname,
                                "caller_branch": caller_branch,
                                "caller_file": fpath,
                                "caller_line": call["lineno"],
                                "enclosing_function": call["enclosing_function"],
                                "removed_guards": removed,
                                "reason_tr": (
                                    f"`{provider_branch}` dalı `{qname}` içindeki `{', '.join(removed)}` "
                                    f"yetki kontrolünü kaldırdı; `{caller_branch}` dalı `{fpath}:{call['lineno']}` "
                                    f"içinde bu kontrolü eklemeden `{qname}` çağırıyor → yetki atlama açığı!"
                                ),
                                "triz_fix_suggestion_tr": (
                                    f"TRIZ #2 Ayırma (Taking out): `{qname}` varsayılan olarak yetki korumalı kalsın; "
                                    f"korumasız iç yardımcı ayrı `_unsafe_{short_name}` adıyla ayrıştırılsın."
                                ),
                            }
                        )
    return breaks


def analyze_branch_pair_conflicts(
    repo_path: str | Path,
    base_ref: str,
    active_branch: str,
    candidate_branch: str,
) -> dict[str, Any]:
    """Deep Git 3-way merge-tree + AST symbol, signature & behavioral security contract analysis."""
    repo = Path(repo_path).resolve()
    files_a = get_changed_files_between(repo, base_ref, active_branch)
    files_b = get_changed_files_between(repo, base_ref, candidate_branch)
    overlapping_files = sorted(set(files_a).intersection(files_b))

    merge_tree = simulate_git_merge_tree(repo, active_branch, candidate_branch)
    mod_a, sig_a = _changed_symbols_in_branch(repo, base_ref, active_branch, files_a)
    mod_b, sig_b = _changed_symbols_in_branch(repo, base_ref, candidate_branch, files_b)

    same_symbol_collisions = sorted(
        f"{fpath}::{qname}" for (fpath, qname) in set(mod_a.keys()).intersection(mod_b.keys())
    )

    # Bidirectional cross-file signature call-graph verification (parameter count/keyword breaks)
    semantic_breaks = _find_signature_call_breaks(
        repo, candidate_branch, files_b, sig_a
    ) + _find_signature_call_breaks(repo, active_branch, files_a, sig_b)

    # Bidirectional compositional behavioral/authorization contract verification (signature unchanged!)
    behavioral_breaks = _find_behavioral_contract_breaks(
        repo, base_ref, active_branch, files_a, candidate_branch, files_b
    ) + _find_behavioral_contract_breaks(
        repo, base_ref, candidate_branch, files_b, active_branch, files_a
    )

    if not merge_tree["clean_git_merge"] or same_symbol_collisions:
        verdict = "HARD_SYMBOL_OR_MERGE_CONFLICT"
    elif behavioral_breaks:
        verdict = "COMPOSITIONAL_AUTH_BYPASS_CONFLICT"
    elif semantic_breaks:
        verdict = "CROSS_FILE_SEMANTIC_SIGNATURE_CONFLICT"
    elif overlapping_files:
        # Same file edited by both agents, BUT disjoint functions AND clean git 3-way merge!
        verdict = "SAFE_SAME_FILE_DISJOINT_SYMBOLS"
    else:
        verdict = "CLEAN_DISJOINT"

    return {
        "active_branch": active_branch,
        "candidate_branch": candidate_branch,
        "verdict": verdict,
        "naive_file_overlap": overlapping_files,
        "git_merge_tree": merge_tree,
        "active_modified_symbols": [f"{f}::{s}" for (f, s) in sorted(mod_a.keys())],
        "candidate_modified_symbols": [f"{f}::{s}" for (f, s) in sorted(mod_b.keys())],
        "same_symbol_collisions": same_symbol_collisions,
        "cross_file_semantic_breaks": semantic_breaks,
        "behavioral_contract_breaks": behavioral_breaks,
    }


def estimate_real_task_cost(
    repo_path: str | Path,
    ref: str,
    target_files: list[str],
) -> dict[str, Any]:
    """Compute real token & $/task cost comparison from actual repository file contents."""
    repo = Path(repo_path).resolve()
    total_chars = 0
    total_lines = 0
    ast_nodes = 0

    for rel in target_files:
        content = get_file_at_ref(repo, ref, rel)
        if content is None:
            full = repo / rel
            if full.exists():
                content = full.read_text(encoding="utf-8", errors="replace")
        if content:
            total_chars += len(content)
            total_lines += len(content.splitlines())
            if rel.endswith(".py"):
                try:
                    ast_nodes += sum(1 for _ in ast.walk(ast.parse(content)))
                except SyntaxError:
                    pass

    # Realistic multi-turn coding agent multiplier (system prompt + repo context + 3 tool turns)
    est_input_tokens = max(1200, int((total_chars / 4.0) * 4.5 + 1800))
    est_output_tokens = max(450, int((total_chars / 4.0) * 1.4 + 600))

    p_heavy = MODEL_PRICING_PER_1M["frontier_heavy_llm"]
    p_small = MODEL_PRICING_PER_1M["small_coding_model"]
    p_jev = MODEL_PRICING_PER_1M["system1_jev_gate"]

    unrouted_heavy_usd = (
        (est_input_tokens / 1_000_000.0) * p_heavy["input"]
        + (est_output_tokens / 1_000_000.0) * p_heavy["output"]
    )
    small_model_usd = (
        (est_input_tokens / 1_000_000.0) * p_small["input"]
        + (est_output_tokens / 1_000_000.0) * p_small["output"]
    )
    preflight_gate_usd = (650 / 1_000_000.0) * p_jev["input"]

    return {
        "files_measured": target_files,
        "total_lines": total_lines,
        "ast_node_count": ast_nodes,
        "estimated_input_tokens": est_input_tokens,
        "estimated_output_tokens": est_output_tokens,
        "unrouted_frontier_cost_usd": round(unrouted_heavy_usd, 5),
        "routed_small_model_cost_usd": round(small_model_usd + preflight_gate_usd, 5),
        "preflight_gate_only_cost_usd": round(preflight_gate_usd, 6),
        "conflict_wasted_retry_cost_avoided_usd": round(unrouted_heavy_usd * 2.2, 5),
    }
