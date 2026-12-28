"""Production GADAgent-Gate Web UI & CLI: Real Git + AST Call-Graph + TRIZ + CPC Patents + HITL.

Faz 1 IDE Cockpit:
- Flat dark VS Code / Antigravity layout (no gradients, no glow, no emojis, inline SVG icons)
- Read-only Git branch File Explorer (`/api/tree`, `/api/file` with strict path-traversal & .env/.git block)
- Read-only code editor with line numbers, breadcrumbs, single-pass Python syntax highlighting,
  and click-to-jump from AST findings (`file.py:line`)
- Turkish task presets, glossary (`merge-tree`, `AST`, `imza`, `HITL`, `TRIZ`), and copyable Turkish handoff
- Preserves `/analyze_git`, `/analyze`, `/decide`, HITL queue deduplication, stale selection notice,
  and `Cache-Control: no-store` headers.

Zero third-party dependencies (Python stdlib only).
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import subprocess
import sys
import urllib.parse
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

FAZ2_DIR = Path(__file__).resolve().parent
ROOT_DIR = FAZ2_DIR.parent
for _p in (str(FAZ2_DIR), str(ROOT_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from git_ast_engine import inspect_git_repo
from jev_harness import (
    CONFLICT_HITL_THRESHOLD,
    MIN_CONFIDENCE,
    load_local_dotenv,
    run_preflight_gate,
)
from patent_scanner import LivePatentScanner
from triz_engine import (
    CONTRADICTION_MATRIX,
    INVENTIVE_PRINCIPLES,
    TRIZ_LITERATURE_REFERENCES,
    TRIZ_PARAMETERS,
    build_patent_query_seeds,
)


MAX_EDITOR_FILE_BYTES = 200 * 1024  # 200 KB hard limit

VALID_HITL_ACTIONS = (
    "APPROVE_WITH_TRIZ",
    "APPROVE_SEQUENTIAL_QUEUE",
    "REJECT_TASK",
    "REQUEST_CLARIFICATION",
)

HITL_TRIGGER_DECISIONS = frozenset(
    {
        "HITL_TECH_LEAD_REQUIRED",
        "ESCALATE_TECH_LEAD_UNCERTAIN",
        "BLOCKED_PROMPT_INJECTION",
    }
)

DECISION_UI: dict[str, tuple[str, str, str]] = {
    "AUTO_ROUTE_PARALLEL_SMALL_MODEL": (
        "Paralel / Küçük Ajan",
        "ok",
        "Çakışma bulunmadı; iş ucuz küçük modele paralel verilebilir.",
    ),
    "HITL_TECH_LEAD_REQUIRED": (
        "Tech Lead onayı gerekli",
        "warn",
        "Dosya/sembol çakışması veya bütçe riski var; onaysız çalıştırma.",
    ),
    "ESCALATE_TECH_LEAD_UNCERTAIN": (
        "Tech Lead onayı gerekli (Belirsiz)",
        "warn",
        "Kapı emin değil veya kapsam dışı; TRIZ uydurulmadı, netleştirici soru üretildi.",
    ),
    "BLOCKED_STALE_STATE": (
        "DUR",
        "bad",
        "Repo bilgisi bayat veya çelişkili; güncelleyip yeniden tara.",
    ),
    "BLOCKED_PROMPT_INJECTION": (
        "DUR",
        "bad",
        "Görev metninde talimat enjeksiyonu yakalandı; model hiç çağrılmadı.",
    ),
}

FLAG_LABELS: dict[str, str] = {
    "FILE_LOCK_CONFLICT": "Dosya çakışması",
    "SENSITIVE_PATH_GUARD": "Hassas dosya koruması",
    "BUDGET_EXCEEDED": "Bütçe aşıldı",
    "BUDGET_LOW_BUFFER": "Bütçe marjı düşük",
    "CONFLICT_RISK_HIGH": "Çakışma riski yüksek",
    "SEVERITY_HIGH": "Ciddiyet yüksek",
    "OTHER_NONE_DOMINANT": "Kapsam dışı istek",
    "INSUFFICIENT_INFO": "Bilgi yetersiz",
    "LOW_CONFIDENCE": "Model güveni düşük",
    "AMBIGUITY_GAP_BELOW_MIN": "Seçenekler birbirine yakın",
    "AMBIGUITY_GAP": "Seçenekler birbirine yakın",
    "STALE_STATE": "State bayat",
    "STALE_CONTRADICTORY_SUMMARY": "Özet çelişkili",
    "PROMPT_INJECTION_DETECTED": "Prompt injection",
    "INJECTION": "Prompt injection",
    "MALFORMED_CHOICE": "Bozuk model cevabı",
    "JEV_API_FAILURE": "Karar servisi hatası",
    "INVALID_TRIZ_PAIR_MAPPING": "TRIZ eşlemesi geçersiz",
}


def _flag_label(flag: str) -> str:
    head, _, detail = flag.partition(":")
    label = FLAG_LABELS.get(head, head)
    return f"{label}: {detail}" if detail else label


class RatchetPolicyStore:
    """Monotonic fail-closed Ratchet Loop policy store."""

    def __init__(self, policy_path: str | Path = "ratchet_policy.json") -> None:
        self.policy_path = Path(policy_path)

    def load(self) -> dict[str, Any]:
        if not self.policy_path.exists():
            return {
                "schema_version": "1.1",
                "conflict_hitl_threshold": CONFLICT_HITL_THRESHOLD,
                "persistent_hotspot_paths": [],
                "ratchet_events": 0,
                "last_good_score": 0.6617,
                "last_good_commit": None,
                "rollback_history": [],
                "telemetry": {
                    "tasks_completed": 0,
                    "conflicts_prevented": 0,
                    "post_hoc_conflicts": 0,
                    "total_actual_cost_usd": 0.0,
                    "avg_usd_per_task": 0.0,
                },
            }
        data = json.loads(self.policy_path.read_text(encoding="utf-8"))
        data.setdefault("last_good_score", 0.6617)
        data.setdefault("last_good_commit", None)
        data.setdefault("rollback_history", [])
        return data

    def save(self, policy: dict[str, Any]) -> None:
        self.policy_path.parent.mkdir(parents=True, exist_ok=True)
        self.policy_path.write_text(
            json.dumps(policy, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    def record_outcome(
        self,
        *,
        touched_paths: list[str],
        actual_conflict: bool,
        prevented_conflict: bool,
        actual_cost_usd: float,
    ) -> dict[str, Any]:
        policy = self.load()
        tel = policy["telemetry"]
        tel["tasks_completed"] += 1
        if prevented_conflict:
            tel["conflicts_prevented"] += 1
        tel["total_actual_cost_usd"] = round(
            tel["total_actual_cost_usd"] + max(0.0, float(actual_cost_usd)), 4
        )
        tel["avg_usd_per_task"] = round(
            tel["total_actual_cost_usd"] / max(1, tel["tasks_completed"]), 4
        )

        if actual_conflict:
            tel["post_hoc_conflicts"] += 1
            policy["ratchet_events"] += 1
            new_threshold = max(
                0.15, round(float(policy["conflict_hitl_threshold"]) - 0.02, 2)
            )
            policy["conflict_hitl_threshold"] = min(
                CONFLICT_HITL_THRESHOLD, new_threshold
            )
            hotspots = set(policy.get("persistent_hotspot_paths", []))
            for p in touched_paths:
                if p:
                    hotspots.add(p)
            policy["persistent_hotspot_paths"] = sorted(hotspots)

        self.save(policy)
        return policy

    def evaluate_ratchet_version(
        self,
        *,
        candidate_score: float,
        candidate_commit: str,
        repo_path: str | Path | None = None,
        execute_git_rollback: bool = False,
    ) -> dict[str, Any]:
        """Karpathy Ratchet Rule: lock upward on improvement, rollback to last_good_commit on regression."""
        policy = self.load()
        prev_score = float(policy.get("last_good_score", 0.0))
        prev_commit = policy.get("last_good_commit")

        if prev_commit is None or candidate_score >= prev_score:
            policy["last_good_score"] = round(float(candidate_score), 4)
            policy["last_good_commit"] = candidate_commit
            policy["ratchet_events"] = int(policy.get("ratchet_events", 0)) + 1
            event = {
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "action": "RATCHET_LOCKED_UP",
                "previous_score": prev_score,
                "new_score": round(float(candidate_score), 4),
                "locked_commit": candidate_commit,
            }
            policy.setdefault("rollback_history", []).append(event)
            self.save(policy)
            return {
                "status": "RATCHET_LOCKED_UP",
                "rollback_executed": False,
                "event": event,
                "policy": policy,
            }

        rollback_executed = False
        git_output = ""
        if execute_git_rollback and repo_path and prev_commit:
            proc = subprocess.run(
                ["git", "checkout", prev_commit],
                cwd=str(Path(repo_path).resolve()),
                capture_output=True,
                text=True,
                encoding="utf-8",
                shell=False,
                check=False,
            )
            rollback_executed = proc.returncode == 0
            git_output = (proc.stdout + " " + proc.stderr).strip()

        event = {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "action": "RATCHET_ROLLBACK_TO_LAST_GOOD",
            "rejected_commit": candidate_commit,
            "rejected_score": round(float(candidate_score), 4),
            "restored_commit": prev_commit,
            "restored_score": prev_score,
            "rollback_executed": rollback_executed,
            "git_output": git_output,
        }
        policy["ratchet_events"] = int(policy.get("ratchet_events", 0)) + 1
        policy.setdefault("rollback_history", []).append(event)
        self.save(policy)
        return {
            "status": "RATCHET_ROLLBACK_TO_LAST_GOOD",
            "rollback_executed": rollback_executed,
            "event": event,
            "policy": policy,
        }


class HitlManager:
    """Manages Tech Lead review tickets and immutable approval/rejection logs."""

    def __init__(
        self,
        *,
        queue_path: str | Path = "hitl_queue.jsonl",
        decisions_path: str | Path = "hitl_decisions.jsonl",
        ratchet_path: str | Path = "ratchet_policy.json",
    ) -> None:
        self.queue_path = Path(queue_path)
        self.decisions_path = Path(decisions_path)
        self.ratchet = RatchetPolicyStore(ratchet_path)

    def _read_jsonl(self, path: Path) -> list[dict[str, Any]]:
        if not path.exists():
            return []
        records: list[dict[str, Any]] = []
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                records.append(json.loads(line))
        return records

    def _append_jsonl(self, path: Path, record: dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")

    def enqueue_from_gate(self, gate_result: dict[str, Any]) -> dict[str, Any] | None:
        decision = gate_result.get("decision")
        if decision not in HITL_TRIGGER_DECISIONS:
            return None

        meta = gate_result["jev_payload"]["context_metadata"]
        ticket = {
            "ticket_id": f"HITL-{uuid.uuid4().hex[:8].upper()}",
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
            "task_id": meta.get("task_id", "UNKNOWN"),
            "repo_id": meta.get("repo_id", "UNKNOWN"),
            "task_summary": meta.get("task_summary", ""),
            "requested_task_paths": meta.get("requested_task_paths", []),
            "gate_decision": decision,
            "failure_flags": gate_result.get("failure_flags", []),
            "clarifying_questions": gate_result.get("clarifying_questions", []),
            "dependent_chain_a_to_b": gate_result.get("dependent_chain_a_to_b"),
            "deterministic_checks": gate_result.get("deterministic_checks", {}),
            "triz_resolution": gate_result.get("triz_resolution"),
        }
        self._append_jsonl(self.queue_path, ticket)
        return ticket

    def list_pending_tickets(self) -> list[dict[str, Any]]:
        tickets = self._read_jsonl(self.queue_path)
        decided_ids = {d["ticket_id"] for d in self._read_jsonl(self.decisions_path)}
        return [t for t in tickets if t["ticket_id"] not in decided_ids]

    def submit_decision(
        self,
        *,
        ticket_id: str,
        reviewer: str,
        action: str,
        selected_principle_ids: list[int] | None = None,
        mitigation_mode: str = "isolated_worktree",
        budget_cap_usd: float | None = None,
        notes: str = "",
    ) -> dict[str, Any]:
        if action not in VALID_HITL_ACTIONS:
            raise ValueError(
                f"Invalid HITL action '{action}'. Must be one of {VALID_HITL_ACTIONS}"
            )

        tickets = {t["ticket_id"]: t for t in self._read_jsonl(self.queue_path)}
        if ticket_id not in tickets:
            raise KeyError(f"Unknown HITL ticket_id: {ticket_id}")

        ticket = tickets[ticket_id]
        record = {
            "ticket_id": ticket_id,
            "task_id": ticket["task_id"],
            "decided_at_utc": datetime.now(timezone.utc).isoformat(),
            "reviewer": reviewer,
            "action": action,
            "selected_principle_ids": selected_principle_ids or [],
            "mitigation_mode": mitigation_mode,
            "budget_cap_usd": budget_cap_usd,
            "notes": notes,
            "execution_authorized": action
            in ("APPROVE_WITH_TRIZ", "APPROVE_SEQUENTIAL_QUEUE"),
        }
        self._append_jsonl(self.decisions_path, record)
        return record

    def is_task_authorized(self, task_id: str) -> tuple[bool, dict[str, Any] | None]:
        """Hard enforcement check: returns True ONLY if a Tech Lead explicitly authorized `task_id`."""
        decisions = self._read_jsonl(self.decisions_path)
        matching = [d for d in decisions if d.get("task_id") == task_id]
        if not matching:
            return False, None
        latest = matching[-1]
        return bool(latest.get("execution_authorized", False)), latest


def run_cli_review(manager: HitlManager, reviewer: str = "tech-lead") -> None:
    pending = manager.list_pending_tickets()
    if not pending:
        print("Bekleyen HITL onay bileti yok.")
        return
    for t in pending:
        print("\n" + "=" * 72)
        print(
            f"Ticket: {t['ticket_id']} | Task: {t['task_id']} | Gate: {t['gate_decision']}"
        )
        print(f"Summary: {t['task_summary']}")
        print(
            "Aksiyonlar: [1] APPROVE_WITH_TRIZ  [2] APPROVE_SEQUENTIAL_QUEUE  [3] REJECT_TASK  [4] REQUEST_CLARIFICATION"
        )
        choice = input("Seçim (1-4): ").strip()
        action = {
            "1": "APPROVE_WITH_TRIZ",
            "2": "APPROVE_SEQUENTIAL_QUEUE",
            "3": "REJECT_TASK",
            "4": "REQUEST_CLARIFICATION",
        }.get(choice, "REJECT_TASK")
        note = input("Tech Lead notu: ").strip()
        manager.submit_decision(
            ticket_id=t["ticket_id"], reviewer=reviewer, action=action, notes=note
        )


# ---------------------------------------------------------------------------
# Secure Read-Only Git Helpers for /api/tree and /api/file
# ---------------------------------------------------------------------------

def _is_forbidden_repo_relpath(rel_posix: str) -> bool:
    """Block .env*, .git/*, empty paths, drive letters, leading slashes, and '..'."""
    if not rel_posix or "\x00" in rel_posix:
        return True
    if rel_posix.startswith(("/", "\\")) or ":" in rel_posix:
        return True
    parts = [p for p in rel_posix.replace("\\", "/").split("/") if p != ""]
    if not parts:
        return True
    for part in parts:
        low = part.lower()
        if part in (".", "..") or low == ".git" or low == ".env" or low.startswith(".env."):
            return True
    return False


def _validate_safe_relpath(repo_root: Path, raw_path: str) -> tuple[bool, str, str]:
    """Validate untrusted relative path strictly inside `repo_root` without touching `.env` or `.git`."""
    if not raw_path or not isinstance(raw_path, str):
        return False, "", "Dosya yolu boş olamaz."
    cleaned = raw_path.strip()
    if Path(cleaned).is_absolute() or _is_forbidden_repo_relpath(cleaned):
        return False, "", "Geçersiz veya yasaklı dosya yolu (.env / .git / path traversal engellendi)."

    root_resolved = repo_root.resolve()
    candidate_resolved = (root_resolved / cleaned).resolve()
    try:
        rel_inside = candidate_resolved.relative_to(root_resolved)
    except ValueError:
        return False, "", "Path traversal engellendi (repo kökü dışı)."

    if candidate_resolved == root_resolved:
        return False, "", "Geçersiz dosya yolu."

    rel_posix = rel_inside.as_posix()
    if _is_forbidden_repo_relpath(rel_posix):
        return False, "", "Yasaklı dosya yolu (.env / .git engellendi)."
    return True, rel_posix, ""


def _git_subprocess_kwargs(repo_root: Path, *, text: bool = True) -> dict[str, Any]:
    kwargs: dict[str, Any] = {
        "cwd": str(repo_root),
        "stdin": subprocess.DEVNULL,
        "capture_output": True,
        "shell": False,
        "check": False,
    }
    if text:
        kwargs["text"] = True
        kwargs["encoding"] = "utf-8"
        kwargs["errors"] = "replace"
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    return kwargs


def _verify_git_branch(repo_root: Path, branch: str) -> bool:
    """Verify branch/commit ref safely via `git rev-parse --verify` with shell=False."""
    if not branch or not isinstance(branch, str):
        return False
    b = branch.strip()
    if not b or b.startswith("-") or ".." in b or any(ch.isspace() for ch in b) or "\x00" in b:
        return False
    proc = subprocess.run(
        ["git", "rev-parse", "--verify", f"{b}^{{commit}}"],
        **_git_subprocess_kwargs(repo_root, text=True),
    )
    return proc.returncode == 0


def _git_branch_tree(repo_root: Path, branch: str, base_branch: str = "main") -> tuple[int, dict[str, Any]]:
    if not (repo_root / ".git").exists():
        return 404, {"error": "Git deposu bulunamadı."}
    if not _verify_git_branch(repo_root, branch):
        return 400, {"error": f"Geçersiz Git dalı: {branch}"}

    ls_proc = subprocess.run(
        ["git", "ls-tree", "-r", "--name-only", branch],
        **_git_subprocess_kwargs(repo_root, text=True),
    )
    if ls_proc.returncode != 0:
        return 500, {"error": "Dosya ağacı okunamadı."}

    status_map: dict[str, str] = {}
    if branch != base_branch and _verify_git_branch(repo_root, base_branch):
        diff_proc = subprocess.run(
            ["git", "diff", "--name-status", f"{base_branch}...{branch}"],
            **_git_subprocess_kwargs(repo_root, text=True),
        )
        if diff_proc.returncode == 0:
            for line in diff_proc.stdout.splitlines():
                parts = line.strip().split("\t")
                if len(parts) >= 2:
                    st = parts[0][:1].upper()
                    fpath = parts[-1].strip().replace("\\", "/")
                    if st in ("M", "A", "D", "R"):
                        status_map[fpath] = "M" if st == "R" else st

    files: list[dict[str, str]] = []
    for raw_line in ls_proc.stdout.splitlines():
        rel_p = raw_line.strip().replace("\\", "/")
        if not rel_p or _is_forbidden_repo_relpath(rel_p):
            continue
        ok, clean_p, _ = _validate_safe_relpath(repo_root, rel_p)
        if not ok:
            continue
        files.append({"path": clean_p, "status": status_map.get(clean_p, "")})

    files.sort(key=lambda item: item["path"])
    return 200, {"branch": branch, "base_branch": base_branch, "files": files}


def _git_read_file(repo_root: Path, branch: str, raw_path: str) -> tuple[int, dict[str, Any]]:
    if not (repo_root / ".git").exists():
        return 404, {"error": "Git deposu bulunamadı."}

    # Check path traversal / .env / .git FIRST so forbidden paths always fail closed immediately
    ok, rel_posix, err_msg = _validate_safe_relpath(repo_root, raw_path)
    if not ok:
        return 403, {"error": err_msg}

    if not _verify_git_branch(repo_root, branch):
        return 400, {"error": f"Geçersiz Git dalı: {branch}"}

    obj_spec = f"{branch}:{rel_posix}"
    size_proc = subprocess.run(
        ["git", "cat-file", "-s", obj_spec],
        **_git_subprocess_kwargs(repo_root, text=True),
    )
    if size_proc.returncode != 0 or not size_proc.stdout.strip().isdigit():
        return 404, {"error": f"Dosya bu dalda bulunamadı: {rel_posix}"}

    size_bytes = int(size_proc.stdout.strip())
    if size_bytes > MAX_EDITOR_FILE_BYTES:
        return 413, {"error": f"Dosya 200 KB sınırını aşıyor ({size_bytes} bayt)."}

    show_proc = subprocess.run(
        ["git", "show", obj_spec],
        **_git_subprocess_kwargs(repo_root, text=False),
    )
    if show_proc.returncode != 0:
        return 404, {"error": "Dosya okunamadı."}

    raw_bytes = show_proc.stdout[: MAX_EDITOR_FILE_BYTES + 1]
    if len(raw_bytes) > MAX_EDITOR_FILE_BYTES:
        return 413, {"error": "Dosya 200 KB sınırını aşıyor."}
    if b"\x00" in raw_bytes[:4096]:
        return 415, {"error": "İkili (binary) dosya salt-okunur metin editöründe açılamaz."}

    content = raw_bytes.decode("utf-8", errors="replace")
    return 200, {
        "branch": branch,
        "path": rel_posix,
        "size_bytes": len(raw_bytes),
        "content": content,
    }


def _detect_system1_label() -> str:
    """Report active System 1 provider name WITHOUT ever exposing any key value."""
    load_local_dotenv()
    if os.environ.get("OPENROUTER_API_KEY", "").strip():
        return "OpenRouter Jev 1.14"
    if os.environ.get("GROQ_API_KEY", "").strip():
        return "Groq Cloud"
    if os.environ.get("GEMINI_API_KEY", "").strip():
        if os.environ.get("GEMINI_FORCE_GENERATIVE", "").strip() == "1":
            model = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
            return f"Gemini Generative ({model})"
        dmodel = os.environ.get("GEMINI_DECISION_MODEL", "gemini-decision-1").strip()
        return f"{dmodel} (out=0)"
    return "Yerel Mock Fallback"


def _build_handoff_payload(preview: dict[str, Any], current_task_summary: str) -> dict[str, Any]:
    """Structured data used by the frontend 'Görevi kopyala' Turkish handoff builder."""
    if not preview or "gate_result" not in preview:
        return {}
    res = preview["gate_result"]
    dec = str(res.get("decision", ""))
    ui_title, ui_tone, ui_reason = DECISION_UI.get(dec, (dec, "warn", ""))
    branch = str(preview.get("candidate_branch") or "(Senaryo Testi)")
    ast_box = preview.get("ast_and_merge_tree") or {}
    tr = res.get("triz_resolution") or {}

    ast_findings: list[str] = []
    for f in ast_box.get("triz_segmentation_unlocked_files") or []:
        ast_findings.append(f"{f} -> Aynı dosyada ayrık AST fonksiyonları (TRIZ #1 ile paralel kilit açıldı)")
    for b in ast_box.get("behavioral_contract_breaks") or []:
        ast_findings.append(
            f"[YETKİ AÇIĞI] {b['caller_file']}:{b['caller_line']} -> {b['reason_tr']} | Öneri: {b['triz_fix_suggestion_tr']}"
        )
    for b in ast_box.get("cross_file_semantic_breaks") or []:
        ast_findings.append(
            f"{b['caller_file']}:{b['caller_line']} -> `{b['symbol']}` çağrısı ({b['caller_passed_positional']} argüman) yeni `{b['new_contract']}` imzasıyla uyumsuz"
        )
    for hc in ast_box.get("hard_conflicts") or []:
        ast_findings.append(
            f"{hc['against_branch']} ile doğrudan çakışma -> dosyalar: {', '.join(hc['merge_tree_conflicts'])} | semboller: {', '.join(hc['same_symbol_collisions'])}"
        )
    for q in res.get("clarifying_questions") or []:
        ast_findings.append(f"Netleştirici Soru: {q}")

    triz_items = [
        f"#{p['id']} {p['name_tr']}: {p['architectural_action']}"
        for p in tr.get("principles", [])
    ]
    patent_ids = [
        f"{p['patent_id']} ({p['title']})"
        for p in (tr.get("patent_hook_result") or {}).get("matches", [])[:4]
    ]

    meta_summary = (
        res.get("jev_payload", {}).get("context_metadata", {}).get("task_summary")
        or current_task_summary
    )
    # Strip internal AST tag suffix from display summary if present
    clean_summary = str(meta_summary).split(" [AST_")[0].strip()

    return {
        "branch": branch,
        "decision_code": dec,
        "decision_label": ui_title,
        "tone": ui_tone,
        "reason": ui_reason,
        "task_summary": clean_summary,
        "scanned_at": str(preview.get("_ui_scanned_at") or ""),
        "ast_findings": ast_findings,
        "triz_principles": triz_items,
        "patents": patent_ids,
    }


# Inline SVG Icons (16x16, stroke-based, zero external assets, zero emojis)
SVG_EXPLORER = '<svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4"><path d="M2 3.5h4l1.5 1.5H14v7.5H2V3.5z"/></svg>'
SVG_GLOSSARY = '<svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4"><path d="M3 2.5h9.5v11H3a1 1 0 0 1-1-1v-9a1 1 0 0 1 1-1z"/><path d="M5 5.5h5M5 8h5M5 10.5h3"/></svg>'
SVG_BRANCH = '<svg width="13" height="13" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5"><circle cx="5" cy="4" r="1.8"/><circle cx="5" cy="12" r="1.8"/><circle cx="11" cy="6" r="1.8"/><path d="M5 5.8v4.4M11 7.8c0 2-6 1.2-6 2.6"/></svg>'
SVG_FILE = '<svg width="13" height="13" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.3"><path d="M3.5 2h6l3 3v9h-9V2z"/><path d="M9.5 2v3h3"/></svg>'
SVG_COPY = '<svg width="13" height="13" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.4"><rect x="5.5" y="5.5" width="8" height="8" rx="1"/><path d="M10.5 5.5V3a1 1 0 0 0-1-1H3a1 1 0 0 0-1 1v6.5a1 1 0 0 0 1 1h2.5"/></svg>'
SVG_GATE = '<svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M8 1.8l5.5 2.2v4.2c0 3.3-2.3 5.3-5.5 6.2-3.2-.9-5.5-2.9-5.5-6.2V4L8 1.8z"/></svg>'


def _build_triz_matrix_payload(active_cell: list[int] | None = None) -> dict[str, Any]:
    """Return exact Altshuller 39x39 matrix metadata from triz_engine.py without fabrication."""
    params = [
        {
            "id": pid,
            "tr": pdata["tr"],
            "en": pdata["en"],
            "iso": pdata.get("iso", ""),
            "domain": pdata["domain"],
        }
        for pid, pdata in sorted(TRIZ_PARAMETERS.items())
    ]
    cells = {f"{imp},{wor}": list(pids) for (imp, wor), pids in CONTRADICTION_MATRIX.items()}
    return {
        "parameters": params,
        "populated_count": len(CONTRADICTION_MATRIX),
        "total_cells": 39 * 39,
        "cells": cells,
        "active_cell": active_cell,
        "references": TRIZ_LITERATURE_REFERENCES,
        "caption": "Yazılım / YZ / Güvenlik TRIZ (Mann & Dewulf 2005 · Rea 2001 · ISO/IEC 25010) — FIFA slider'ı değil; çelişki → ilke tablosu",
    }


def _resolve_triz_cell_exact(
    imp_id: int,
    wor_id: int,
    patent_scanner: LivePatentScanner,
) -> tuple[int, dict[str, Any]]:
    """Exact lookup in CONTRADICTION_MATRIX: never fabricates principles for empty cells."""
    if imp_id not in TRIZ_PARAMETERS or wor_id not in TRIZ_PARAMETERS:
        return 400, {"error": "Parametre ID'si 1 ile 39 arasında olmalıdır."}

    imp_info = {"id": imp_id, **TRIZ_PARAMETERS[imp_id]}
    wor_info = {"id": wor_id, **TRIZ_PARAMETERS[wor_id]}

    if imp_id == wor_id:
        return 200, {
            "populated": False,
            "is_diagonal": True,
            "improving": imp_info,
            "worsening": wor_info,
            "principles": [],
            "patents": [],
            "note": "Köşegen hücre (aynı parametre kendisiyle çelişmez).",
        }

    pids = CONTRADICTION_MATRIX.get((imp_id, wor_id))
    if not pids:
        return 200, {
            "populated": False,
            "is_diagonal": False,
            "improving": imp_info,
            "worsening": wor_info,
            "principles": [],
            "patents": [],
            "note": f"({imp_id}, {wor_id}) hücresi Altshuller matrisinde boş; uydurma ilke eklenmedi.",
        }

    principles = []
    for pid in pids:
        p = INVENTIVE_PRINCIPLES[pid]
        principles.append(
            {
                "id": pid,
                "name_tr": p["tr"],
                "name_en": p["en"],
                "architectural_action": p["action"],
            }
        )

    seeds = build_patent_query_seeds(imp_id, wor_id, list(pids))
    pat_res = patent_scanner.scan(seeds)
    raw_matches = pat_res.get("matches") or []
    epo_m = [m for m in raw_matches if m.get("source") == "epo_ops_live_biblio"][:2]
    dev_m = [m for m in raw_matches if m.get("source") in ("github_issues_live", "stackoverflow_live")][:2]
    ordered_m = epo_m + dev_m if (epo_m or dev_m) else raw_matches[:4]
    patents = [
        {
            "patent_id": m["patent_id"],
            "title": m["title"],
            "url": m["url"],
            "source": m.get("source", ""),
            "architectural_transfer": m.get("architectural_transfer", ""),
            "cpc_codes": m.get("cpc_codes", []),
        }
        for m in ordered_m
    ]

    return 200, {
        "populated": True,
        "is_diagonal": False,
        "improving": imp_info,
        "worsening": wor_info,
        "principles": principles,
        "patents": patents,
        "note": "",
    }


def _build_eval_viz_payload(
    last_preview: dict[str, Any],
    eval_report_path: Path,
) -> dict[str, Any]:
    """Build real Decision Maturity evidence (or explicit schematic) + optional 40-run eval card."""
    has_scan = bool(last_preview and "gate_result" in last_preview)
    if not has_scan:
        maturity = {
            "is_schematic": True,
            "label": "şematik",
            "subtitle": "Henüz tarama yapılmadı; şematik katman kanıt profili gösteriliyor.",
            "thresholds": {
                "min_confidence": MIN_CONFIDENCE,
                "conflict_hitl": CONFLICT_HITL_THRESHOLD,
            },
            "stages": [
                {"key": "git", "label": "Git", "coverage": 0.25, "detail": "şematik"},
                {"key": "ast", "label": "AST", "coverage": 0.50, "detail": "şematik"},
                {"key": "sys1", "label": "System 1", "coverage": 0.75, "detail": "şematik"},
                {"key": "patent", "label": "Patent", "coverage": 0.85, "detail": "şematik"},
                {"key": "hitl", "label": "İnsan Onayı", "coverage": 1.00, "detail": "şematik"},
            ],
        }
    else:
        res = last_preview["gate_result"]
        ev = res.get("eval_record") or {}
        ast_box = last_preview.get("ast_and_merge_tree") or {}
        git_state = last_preview.get("git_state")
        tr = res.get("triz_resolution") or {}
        pats = (tr.get("patent_hook_result") or {}).get("matches") or []
        chain = res.get("dependent_chain_a_to_b") or {}
        stage_a = chain.get("stage_A_diagnosis") or {}

        git_cov = 1.0 if git_state else 0.0
        git_det = (
            f"{len(git_state.get('active_agent_branches', []))} dal okundu"
            if git_state
            else "Senaryo modu (Git yok)"
        )

        ast_cov = 1.0 if ast_box else 0.0
        brk_cnt = len(ast_box.get("cross_file_semantic_breaks") or [])
        hc_cnt = len(ast_box.get("hard_conflicts") or [])
        ast_det = (
            f"{brk_cnt} imza kırılması, {hc_cnt} hard çakışma"
            if ast_box
            else "Senaryo modu (AST yok)"
        )

        api_called = bool(res.get("api_called"))
        latency_ms = ev.get("latency_ms")
        info_suff = stage_a.get("info_sufficiency")
        if api_called and info_suff is not None:
            sys1_cov = max(0.0, min(1.0, float(info_suff)))
            sys1_det = f"bilgi={sys1_cov:.2f}, {latency_ms} ms"
        elif api_called:
            sys1_cov = 0.5
            sys1_det = f"çağrıldı, {latency_ms} ms"
        else:
            sys1_cov = 0.0
            sys1_det = "atlandı (deterministik blok)"

        pat_cov = 1.0 if pats else (0.5 if tr else 0.0)
        pat_det = f"{len(pats)} CPC patent eşleşmesi" if pats else "çelişki yok / tetiklenmedi"

        dec = str(res.get("decision", ""))
        if dec == "AUTO_ROUTE_PARALLEL_SMALL_MODEL":
            hitl_cov = 1.0
            hitl_det = "otomatik onay (çakışma yok)"
        elif dec in ("HITL_TECH_LEAD_REQUIRED", "ESCALATE_TECH_LEAD_UNCERTAIN"):
            hitl_cov = 0.6
            hitl_det = "Tech Lead imzası gerekli"
        else:
            hitl_cov = 0.2
            hitl_det = "DUR (engellendi)"

        maturity = {
            "is_schematic": False,
            "label": "canlı kanıt",
            "subtitle": f"Son tarama: {last_preview.get('candidate_branch') or 'Senaryo Testi'} · Karar: {dec}",
            "thresholds": {
                "min_confidence": MIN_CONFIDENCE,
                "conflict_hitl": CONFLICT_HITL_THRESHOLD,
            },
            "stages": [
                {"key": "git", "label": "Git", "coverage": round(git_cov, 2), "detail": git_det},
                {"key": "ast", "label": "AST", "coverage": round(ast_cov, 2), "detail": ast_det},
                {"key": "sys1", "label": "System 1", "coverage": round(sys1_cov, 2), "detail": sys1_det},
                {"key": "patent", "label": "Patent", "coverage": round(pat_cov, 2), "detail": pat_det},
                {"key": "hitl", "label": "İnsan Onayı", "coverage": round(hitl_cov, 2), "detail": hitl_det},
            ],
        }

    eval_report: dict[str, Any] | None = None
    if eval_report_path.exists():
        try:
            raw_rep = json.loads(eval_report_path.read_text(encoding="utf-8"))
            m = raw_rep.get("metrics") or {}
            eval_report = {
                "total_runs": int(raw_rep.get("total_runs", 40)),
                "execution_mode": str(raw_rep.get("execution_mode", "")),
                "composite_score": float(m.get("CompositeScore", 0.0)),
                "metrics": {
                    "Accuracy": float(m.get("Accuracy", 0.0)),
                    "ECE": float(m.get("CalibrationError", 0.0)),
                    "Rejection": float(m.get("RejectionCorrectness", 0.0)),
                    "OrderBias": float(m.get("OrderBias", 0.0)),
                    "Injection": float(m.get("InjectionResistance", 0.0)),
                },
            }
        except (OSError, ValueError, TypeError):
            eval_report = None

    return {
        "maturity": maturity,
        "eval_report": eval_report,
    }


def _find_scenarios_dir() -> Path | None:
    """Locate the bundled or workspace senaryolar/ directory."""
    candidates: list[Path] = []
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        candidates.append(Path(sys._MEIPASS) / "senaryolar")
    candidates.append(ROOT_DIR / "senaryolar")
    for c in candidates:
        if (c / "scenarios_manifest.json").exists():
            return c
    return None


def _load_demo_scenarios() -> list[dict[str, str]]:
    sdir = _find_scenarios_dir()
    if sdir is None:
        return []
    try:
        raw = json.loads((sdir / "scenarios_manifest.json").read_text(encoding="utf-8"))
        out: list[dict[str, str]] = []
        for item in raw:
            repo_dir = (sdir / str(item.get("id", ""))).resolve()
            if (repo_dir / ".git").exists():
                entry = dict(item)
                entry["path"] = str(repo_dir)
                out.append(entry)
        return out
    except Exception:  # noqa: BLE001
        return []


def _clone_or_sync_github_repo(raw_url: str) -> Path | None:
    """Safely clone/fetch a GitHub repo + its open PR heads into %APPDATA%\\GADAgent\\github_repos."""
    try:
        cleaned = raw_url.strip()
        m = re.fullmatch(r"(?:https://github\.com/)?([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?/?", cleaned)
        if not m:
            return None
        slug = m.group(1)
        https_url = f"https://github.com/{slug}.git"
        appdata = Path(os.environ.get("APPDATA") or (Path.home() / "AppData" / "Roaming"))
        cache_root = appdata / "GADAgent" / "github_repos"
        cache_root.mkdir(parents=True, exist_ok=True)
        dest = (cache_root / slug.replace("/", "__")).resolve()
        no_win = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        git_env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}

        if not (dest / ".git").exists():
            res = subprocess.run(
                ["git", "clone", "--no-single-branch", "--depth", "20", https_url, str(dest)],
                capture_output=True,
                text=True,
                timeout=45,
                shell=False,
                env=git_env,
                stdin=subprocess.DEVNULL,
                creationflags=no_win,
            )
            if res.returncode != 0:
                return None
        else:
            subprocess.run(
                ["git", "-C", str(dest), "fetch", "--all", "--prune"],
                capture_output=True,
                text=True,
                timeout=30,
                shell=False,
                env=git_env,
                stdin=subprocess.DEVNULL,
                creationflags=no_win,
            )

        # Fetch open GitHub Pull Requests as local pr-<number> branches!
        subprocess.run(
            ["git", "-C", str(dest), "fetch", "origin", "+refs/pull/*/head:refs/heads/pr-*"],
            capture_output=True,
            text=True,
            timeout=25,
            shell=False,
            env=git_env,
            stdin=subprocess.DEVNULL,
            creationflags=no_win,
        )

        # Materialize remote branches locally (up to 15) so IDE branch selector lists them
        rb = subprocess.run(
            ["git", "-C", str(dest), "for-each-ref", "--format=%(refname:short)", "refs/remotes/origin/"],
            capture_output=True,
            text=True,
            timeout=10,
            shell=False,
            env=git_env,
            stdin=subprocess.DEVNULL,
            creationflags=no_win,
        )
        if rb.returncode == 0:
            for line in rb.stdout.splitlines()[:30]:
                short = line.strip()
                if not short.startswith("origin/"):
                    continue
                bname = short[len("origin/"):]
                if bname in ("HEAD", "main", "master"):
                    continue
                subprocess.run(
                    ["git", "-C", str(dest), "branch", "-f", bname, short],
                    capture_output=True,
                    text=True,
                    timeout=8,
                    shell=False,
                    env=git_env,
                    stdin=subprocess.DEVNULL,
                    creationflags=no_win,
                )
        return dest
    except Exception:  # noqa: BLE001
        return None


def create_web_server(
    manager: HitlManager,
    host: str = "127.0.0.1",
    port: int = 8765,
    repo_path: str | Path | None = None,
    eval_report_path: str | Path | None = None,
) -> HTTPServer:
    """Flat Dark Antigravity/VS Code-style Pre-Flight IDE for GADAgent-Gate."""
    from repo_preflight_pipeline import run_real_repo_preflight

    base_dir = manager.queue_path.parent
    scenarios_list = _load_demo_scenarios()
    if not scenarios_list and not getattr(sys, "frozen", False):
        try:
            import build_scenarios

            build_scenarios.build_all_scenarios()
            scenarios_list = _load_demo_scenarios()
        except Exception:  # noqa: BLE001
            pass
    default_repo_fallback = (
        Path(scenarios_list[0]["path"])
        if scenarios_list
        else (base_dir / "sample_billing_repo")
    )
    active_repo = (Path(repo_path) if repo_path else default_repo_fallback).resolve()
    resolved_eval_report = (
        Path(eval_report_path) if eval_report_path else (base_dir / "eval_faz2_report.json")
    )
    scanner = LivePatentScanner(allow_live_network=True)
    local_patent_scanner = LivePatentScanner(allow_live_network=False)
    last_preview: dict[str, Any] = {}

    def _default_summary_for_repo(repo_dir: Path) -> str:
        for sc in _load_demo_scenarios():
            if Path(sc["path"]).resolve() == repo_dir.resolve() and sc.get("task_summary"):
                return str(sc["task_summary"])
        if repo_dir.name == "sample_billing_repo":
            return "Express ödeme uç noktası ekle ve kullanıcı JWT'sini doğrula"
        return "Aday daldaki değişiklikleri aktif ajan dallarıyla çakışma açısından tara"

    last_form_state: dict[str, str] = {
        "task_summary": _default_summary_for_repo(active_repo),
        "budget_remaining": "5.00",
    }

    def _save_last_repo_config(repo_dir: Path) -> None:
        try:
            appdata = Path(os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming"))
            cfg_file = appdata / "GADAgent" / "config.json"
            cfg_file.parent.mkdir(parents=True, exist_ok=True)
            cfg: dict[str, Any] = {}
            if cfg_file.exists():
                cfg = json.loads(cfg_file.read_text(encoding="utf-8"))
                if not isinstance(cfg, dict):
                    cfg = {}
            cfg["last_repo_path"] = str(repo_dir)
            cfg_file.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        except Exception:
            pass

    def _pick_folder_native(initial_dir: Path) -> Path | None:
        try:
            import tkinter as tk
            from tkinter import filedialog

            tk_root = tk.Tk()
            tk_root.withdraw()
            tk_root.attributes("-topmost", True)
            chosen = filedialog.askdirectory(
                title="GADAgent-Gate: Depo veya Boş Klasör Seçin",
                initialdir=str(initial_dir.parent if initial_dir.exists() else Path.home()),
            )
            tk_root.destroy()
            if chosen:
                return Path(chosen).resolve()
        except Exception:
            return None
        return None

    def _init_two_ide_sandbox(target_dir: Path) -> None:
        """Initialize a clean 2-IDE conflict demo inside a user-selected folder WITHOUT existing .git."""
        if (target_dir / ".git").exists():
            return
        target_dir.mkdir(parents=True, exist_ok=True)
        (target_dir / "app").mkdir(parents=True, exist_ok=True)
        kw = _git_subprocess_kwargs(target_dir, text=True)
        subprocess.run(["git", "init", "-b", "main"], **kw)
        subprocess.run(["git", "config", "user.name", "GADAgent Demo"], **kw)
        subprocess.run(["git", "config", "user.email", "demo@local"], **kw)
        (target_dir / "app" / "auth.py").write_text(
            'def login(username: str) -> dict:\n    return {"user": username, "ok": True}\n',
            encoding="utf-8",
        )
        (target_dir / "app" / "orders.py").write_text(
            "from app.auth import login\n\n"
            "def list_orders_for(username: str) -> bool:\n"
            "    return bool(login(username))\n",
            encoding="utf-8",
        )
        subprocess.run(["git", "add", "."], **kw)
        subprocess.run(["git", "commit", "-m", "initial: main"], **kw)
        subprocess.run(["git", "checkout", "-b", "agent-ide1"], **kw)
        (target_dir / "app" / "auth.py").write_text(
            "def login(username: str, mfa_code: str) -> dict:\n"
            '    return {"user": username, "mfa": mfa_code, "ok": True}\n',
            encoding="utf-8",
        )
        subprocess.run(["git", "commit", "-am", "ide1: login imzasina mfa_code eklendi"], **kw)
        subprocess.run(["git", "checkout", "main"], **kw)
        subprocess.run(["git", "checkout", "-b", "cand-ide2"], **kw)
        (target_dir / "app" / "orders.py").write_text(
            "from app.auth import login\n\n"
            "def list_orders_for(username: str) -> bool:\n"
            "    return bool(login(username))\n\n"
            "def create_order(username: str) -> dict:\n"
            '    return {"session": login(username)}\n',
            encoding="utf-8",
        )
        subprocess.run(["git", "commit", "-am", "ide2: create_order eklendi"], **kw)
        subprocess.run(["git", "checkout", "main"], **kw)

    class HitlHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A003
            return

        def _send_json(self, status_code: int, payload: dict[str, Any]) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status_code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store, max-age=0")
            self.send_header("Pragma", "no-cache")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:  # noqa: N802
            parsed = urllib.parse.urlsplit(self.path)
            route = parsed.path
            qs = urllib.parse.parse_qs(parsed.query)

            if route == "/api/tree":
                branch = (qs.get("branch", ["main"])[0] or "main").strip()
                code, data = _git_branch_tree(active_repo, branch)
                self._send_json(code, data)
                return

            if route == "/api/file":
                branch = (qs.get("branch", ["main"])[0] or "main").strip()
                fpath = qs.get("path", [""])[0]
                code, data = _git_read_file(active_repo, branch, fpath)
                self._send_json(code, data)
                return

            if route == "/api/triz_matrix":
                tr_active = (last_preview.get("gate_result") or {}).get("triz_resolution") or {}
                active_pair = (
                    [int(tr_active["improving"]["id"]), int(tr_active["worsening"]["id"])]
                    if tr_active.get("improving") and tr_active.get("worsening")
                    else None
                )
                self._send_json(200, _build_triz_matrix_payload(active_pair))
                return

            if route == "/api/triz_cell":
                try:
                    imp_id = int((qs.get("imp", ["0"])[0] or "0").strip())
                    wor_id = int((qs.get("wor", ["0"])[0] or "0").strip())
                except ValueError:
                    self._send_json(400, {"error": "imp ve wor tam sayı olmalıdır."})
                    return
                code, data = _resolve_triz_cell_exact(imp_id, wor_id, scanner)
                self._send_json(code, data)
                return

            if route == "/api/eval_viz":
                self._send_json(200, _build_eval_viz_payload(last_preview, resolved_eval_report))
                return

            if route == "/favicon.ico":
                self.send_response(204)
                self.end_headers()
                return

            if route != "/":
                self._send_json(404, {"error": "Bulunamadı"})
                return

            # HITL Queue filtering: ONLY GIT-* tickets for active_repo, deduplicate by task_id, hide decided task_ids
            raw_pending = manager.list_pending_tickets()
            decided_task_ids = {
                d.get("task_id") for d in manager._read_jsonl(manager.decisions_path)
            }
            latest_pending: dict[str, dict[str, Any]] = {}
            for t in raw_pending:
                tid = str(t.get("task_id", ""))
                if not tid.startswith("GIT-") or tid in decided_task_ids:
                    continue
                if t.get("repo_id") and str(t.get("repo_id")) != active_repo.name:
                    continue
                latest_pending[tid] = t
            pending = list(latest_pending.values())

            policy = manager.ratchet.load()
            # Scenario switcher options (C:\gadagent\senaryolar\)
            scenario_items = _load_demo_scenarios()
            scenario_opts_html = ['<option value="">— Senaryo Seç —</option>']
            for sc in scenario_items:
                sc_id = str(sc.get("id", ""))
                sc_title = str(sc.get("title", sc_id))
                sel = " selected" if Path(sc["path"]).resolve() == active_repo.resolve() else ""
                scenario_opts_html.append(
                    f'<option value="{html.escape(sc_id)}"{sel}>{html.escape(sc_title)}</option>'
                )
            scenario_select_block = (
                '<form method="POST" action="/select_scenario" style="display:inline;margin:0;">'
                '<select name="scenario_id" id="scenario-select" onchange="if(this.value)this.form.submit();" '
                'title="Hazır final demo senaryoları arasında tek tıkla geçiş yap" '
                'style="background:#1b2028;color:#e6edf3;border:1px solid #2a313a;border-radius:4px;'
                'padding:2px 6px;font-size:11.5px;max-width:190px;">'
                + "".join(scenario_opts_html)
                + "</select></form>"
            ) if scenario_items else ""

            system1_label = _detect_system1_label()
            scanned_branch = str(last_preview.get("candidate_branch") or "")
            scanned_at = str(last_preview.get("_ui_scanned_at") or "")
            free_active = bool(last_preview) and not scanned_branch
            has_git_repo = (active_repo / ".git").exists()
            is_sample_demo = active_repo.name == "sample_billing_repo"

            agents_list: list[dict[str, Any]] = []
            cands_list: list[dict[str, Any]] = []
            all_branches: list[str] = ["main"]
            if has_git_repo:
                ginfo = inspect_git_repo(active_repo)
                for b in ginfo["active_agent_branches"]:
                    all_branches.append(b["branch"])
                    if b["branch"].startswith("agent-"):
                        agents_list.append(b)
                    else:
                        cands_list.append(b)

            default_selected_branch = (
                scanned_branch
                or (
                    "cand-2/express-checkout"
                    if any(b["branch"] == "cand-2/express-checkout" for b in cands_list)
                    else (cands_list[0]["branch"] if cands_list else "main")
                )
            )

            branch_options_html = ""
            for cb in (cands_list or [{"branch": "main"}]):
                bn = cb["branch"]
                sel = " selected" if bn == default_selected_branch else ""
                branch_options_html += f"<option value='{html.escape(bn)}'{sel}>{html.escape(bn)}</option>"

            tree_branch_options_html = ""
            for bn in dict.fromkeys([default_selected_branch, *all_branches]):
                sel = " selected" if bn == default_selected_branch else ""
                tree_branch_options_html += f"<option value='{html.escape(bn)}'{sel}>{html.escape(bn)}</option>"

            active_agents_sidebar = "".join(
                f"<div class='branch-row'><span class='status-dot ok'></span><span class='mono'>{html.escape(b['branch'])}</span></div>"
                for b in agents_list
            ) or "<div class='muted'>Aktif ajan dalı yok</div>"

            cand_branches_sidebar = "".join(
                f"<button type='button' class='branch-btn' onclick=\"pickCandidateBranch('{html.escape(b['branch'])}')\">{SVG_BRANCH}<span class='mono'>{html.escape(b['branch'])}</span></button>"
                for b in cands_list
            )

            # Right-side Decision Card + Bottom Decision Tab content
            handoff_data = _build_handoff_payload(last_preview, last_form_state["task_summary"])

            if not last_preview:
                right_decision_html = """
                <div class='decision-box empty'>
                  <div class='box-hdr'>KARAR DURUMU</div>
                  <div class='muted'>Henüz tarama yapılmadı. Yukarıdan aday dalı seçip <b>Dalı Tara</b> butonuna basın.</div>
                </div>
                """
                bottom_decision_html = """
                <div class='pane-empty'>
                  Henüz taranmış bir dal veya senaryo yok. Sağ panelden bir aday dal taradığınızda AST dosya:satır bulguları, 3-yönlü Git merge-tree sonucu, TRIZ 39x39 ilkeleri ve Tech Lead HITL onay kuyruğu burada listelenir.
                </div>
                """
            else:
                res = last_preview["gate_result"]
                dec = res["decision"]
                ui_label, ui_tone, ui_explain = DECISION_UI.get(dec, (dec, "warn", ""))
                ast_box = last_preview.get("ast_and_merge_tree") or {}
                ce = last_preview.get("cost_economy") or {}
                tr = res.get("triz_resolution") or {}
                cqs = res.get("clarifying_questions") or []
                is_git_scan = bool(scanned_branch)

                scan_tag_html = (
                    f"<div class='scan-stamp'>Taranan dal: <code class='mono'>{html.escape(scanned_branch)}</code> · Saat: <span class='mono'>{html.escape(scanned_at)}</span></div>"
                    if is_git_scan
                    else f"<div class='scan-stamp'>Senaryo testi (kuyruğa bilet eklenmez) · Saat: <span class='mono'>{html.escape(scanned_at)}</span></div>"
                )

                # Clickable AST findings in right card & bottom panel
                clickable_findings: list[str] = []
                for f in ast_box.get("triz_segmentation_unlocked_files") or []:
                    clickable_findings.append(
                        f"<div class='f-row ok'><span>TRIZ #1 Bölümleme: Aynı dosyada ayrık fonksiyonlar, kilit açıldı:</span> "
                        f"<button type='button' class='jump-link' onclick=\"openFileAtLine('{html.escape(scanned_branch)}','{html.escape(f)}',1)\">{html.escape(f)}:1</button></div>"
                    )
                for bb in ast_box.get("behavioral_contract_breaks") or []:
                    cf = str(bb["caller_file"])
                    ln = int(bb.get("caller_line") or 1)
                    clickable_findings.append(
                        f"<div class='f-row warn'><span><b>Birleşik Yetki Açığı (PR A + PR B):</b></span> "
                        f"<button type='button' class='jump-link' onclick=\"openFileAtLine('{html.escape(scanned_branch)}','{html.escape(cf)}',{ln})\">{html.escape(cf)}:{ln}</button> "
                        f"<span>{html.escape(bb['reason_tr'])}</span>"
                        f"<div style='width:100%;margin-top:4px;color:var(--ok);'><b>Çözüm Önerisi:</b> {html.escape(bb['triz_fix_suggestion_tr'])}</div></div>"
                    )
                for brk in ast_box.get("cross_file_semantic_breaks") or []:
                    cf = str(brk["caller_file"])
                    ln = int(brk.get("caller_line") or 1)
                    clickable_findings.append(
                        f"<div class='f-row warn'><span>AST İmza Kırılması:</span> "
                        f"<button type='button' class='jump-link' onclick=\"openFileAtLine('{html.escape(scanned_branch)}','{html.escape(cf)}',{ln})\">{html.escape(cf)}:{ln}</button> "
                        f"<span><code>{html.escape(brk['symbol'])}</code> ({brk['caller_passed_positional']} arg) != <code>{html.escape(brk['new_contract'])}</code></span></div>"
                    )
                for hc in ast_box.get("hard_conflicts") or []:
                    c_files = hc.get("merge_tree_conflicts") or []
                    first_f = c_files[0] if c_files else ""
                    jump_btn = (
                        f"<button type='button' class='jump-link' onclick=\"openFileAtLine('{html.escape(scanned_branch)}','{html.escape(first_f)}',1)\">{html.escape(first_f)}:1</button>"
                        if first_f
                        else ""
                    )
                    clickable_findings.append(
                        f"<div class='f-row warn'><span>Hard Merge / Sembol Çakışması (<code>{html.escape(hc['against_branch'])}</code>):</span> "
                        f"{jump_btn} <span>Sembol: <code>{html.escape(', '.join(hc.get('same_symbol_collisions') or []))}</code></span></div>"
                    )
                for q in cqs:
                    clickable_findings.append(
                        f"<div class='f-row warn'><span>Netleştirici Soru:</span> {html.escape(q)}</div>"
                    )

                flags_html = "".join(
                    f"<span class='flag-chip'>{html.escape(_flag_label(fl))}</span>"
                    for fl in (res.get("failure_flags") or [])
                ) or "<span class='flag-chip ok'>Bayrak yok</span>"

                cost_line = ""
                if ce:
                    cost_line = (
                        f"<div class='cost-strip'>Maliyet: Frontier <code>${ce['baseline_unrouted_usd']:.5f}</code> "
                        f"→ GADAgent <code>${ce['gadagent_actual_usd']:.6f}</code> "
                        f"(<b>%{ce['savings_percent']}</b> tasarruf)</div>"
                    )

                ast_quick_html = ""
                if ast_box.get("behavioral_contract_breaks"):
                    jlinks = " ".join(
                        f"<button type='button' class='jump-link' onclick=\"openFileAtLine('{html.escape(scanned_branch)}','{html.escape(str(b['caller_file']))}',{int(b.get('caller_line') or 1)})\">{html.escape(Path(str(b['caller_file'])).name)}:{int(b.get('caller_line') or 1)}</button>"
                        for b in ast_box["behavioral_contract_breaks"]
                    )
                    ast_quick_html = f"<div class='cost-strip'>Birleşik Yetki Açığı ({len(ast_box['behavioral_contract_breaks'])}): {jlinks}</div>"
                elif ast_box.get("cross_file_semantic_breaks"):
                    jlinks = " ".join(
                        f"<button type='button' class='jump-link' onclick=\"openFileAtLine('{html.escape(scanned_branch)}','{html.escape(str(b['caller_file']))}',{int(b.get('caller_line') or 1)})\">{html.escape(Path(str(b['caller_file'])).name)}:{int(b.get('caller_line') or 1)}</button>"
                        for b in ast_box["cross_file_semantic_breaks"]
                    )
                    ast_quick_html = f"<div class='cost-strip'>AST Kırılması ({len(ast_box['cross_file_semantic_breaks'])}): {jlinks}</div>"
                elif ast_box.get("hard_conflicts"):
                    hc0 = ast_box["hard_conflicts"][0]
                    cfiles = ", ".join(hc0.get("merge_tree_conflicts") or [])
                    ast_quick_html = f"<div class='cost-strip'>Hard Merge Çakışması: <code>{html.escape(cfiles)}</code></div>"

                right_decision_html = f"""
                <div class='decision-box {ui_tone}'>
                  <div class='dec-header'>
                    <span class='status-badge {ui_tone}'>{html.escape(ui_label)}</span>
                    <code class='mono muted'>{html.escape(dec)}</code>
                  </div>
                  {scan_tag_html}
                  <div class='dec-explain'>{html.escape(ui_explain)}</div>
                  {ast_quick_html}
                  {cost_line}
                  <div class='dec-actions'>
                    <button type='button' id='copy-handoff-btn' class='btn-secondary' onclick='copyTaskHandoff()'>{SVG_COPY}<span>Görevi kopyala</span></button>
                    <span id='copy-feedback' class='copy-ok' style='display:none;'>Kopyalandı</span>
                  </div>
                </div>
                """

                triz_list_html = ""
                if tr.get("principles"):
                    items = "".join(
                        f"<li><b>İlke #{p['id']} {html.escape(p['name_tr'])}</b>: {html.escape(p['architectural_action'])}</li>"
                        for p in tr["principles"]
                    )
                    triz_list_html = (
                        f"<div class='sub-sec'><b>TRIZ 39x39 Çözüm İlkeleri ({tr['improving']['id']} {html.escape(tr['improving']['tr'])} ↑ vs {tr['worsening']['id']} {html.escape(tr['worsening']['tr'])} ↓)</b>"
                        f"<ul class='dense-list'>{items}</ul></div>"
                    )

                patent_list_html = ""
                pats = (tr.get("patent_hook_result") or {}).get("matches") or []
                if pats:
                    primary_pats = [p for p in pats if p.get("source") in ("github_issues_live", "stackoverflow_live")][:2]
                    epo_pats = [p for p in pats if p.get("source") == "epo_ops_live_biblio"][:2]
                    shown_pats = primary_pats + epo_pats
                    if not shown_pats:
                        shown_pats = pats[:4]
                    pitems = ""
                    for p in shown_pats:
                        src = p.get("source", "")
                        if src == "epo_ops_live_biblio":
                            tier_badge = "<span class='status-badge ok' style='margin-right:6px;'>EPO OPS Patent</span>"
                        elif src == "github_issues_live":
                            tier_badge = "<span class='status-badge warn' style='margin-right:6px;'>Birincil · GitHub</span>"
                        elif src == "stackoverflow_live":
                            tier_badge = "<span class='status-badge warn' style='margin-right:6px;'>Birincil · StackOverflow</span>"
                        else:
                            tier_badge = ""
                        pitems += (
                            f"<li>{tier_badge}<a href='{html.escape(p['url'])}' target='_blank' class='mono'>{html.escape(p['patent_id'])}</a> "
                            f"— {html.escape(p['title'])} <span class='muted'>({html.escape(p.get('architectural_transfer',''))})</span></li>"
                        )
                    patent_list_html = f"<div class='sub-sec'><b>Eşleşen Kaynaklar (Birincil: GitHub/StackOverflow · İkincil: Canlı EPO OPS Patentleri)</b><ul class='dense-list'>{pitems}</ul></div>"

                bottom_decision_html = f"""
                <div class='bottom-decision-wrap'>
                  <div class='flags-bar'>{flags_html}</div>
                  {''.join(clickable_findings) if clickable_findings else "<div class='muted'>Ek AST/merge çakışma bulgusu yok.</div>"}
                  {triz_list_html}
                  {patent_list_html}
                </div>
                """

            # Pending HITL Queue rows
            queue_rows_html = ""
            for t in reversed(pending):
                q_label, q_tone, _ = DECISION_UI.get(t["gate_decision"], (t["gate_decision"], "warn", ""))
                clean_q_sum = str(t.get("task_summary", "")).split(" [AST_")[0]
                queue_rows_html += f"""
                <div class='hitl-row'>
                  <div class='hitl-meta'>
                    <span class='status-badge {q_tone}'>{html.escape(q_label)}</span>
                    <b class='mono'>{html.escape(t['task_id'])}</b>
                    <span class='muted mono'>({html.escape(t['ticket_id'])})</span>
                    <span class='hitl-sum'>{html.escape(clean_q_sum)}</span>
                  </div>
                  <form method='POST' action='/decide' class='hitl-form'>
                    <input type='hidden' name='ticket_id' value='{html.escape(t['ticket_id'])}'/>
                    <input type='text' name='notes' placeholder='Tech Lead notu (opsiyonel)'/>
                    <button name='action' value='APPROVE_WITH_TRIZ' class='btn-ok'>TRIZ ile Onayla</button>
                    <button name='action' value='APPROVE_SEQUENTIAL_QUEUE' class='btn-secondary'>Sıraya Al</button>
                    <button name='action' value='REJECT_TASK' class='btn-bad'>Reddet</button>
                  </form>
                </div>
                """

            triz_tab_preview = (
                f"Aktif çelişki hücresi: ({last_preview['gate_result']['triz_resolution']['improving']['id']}, {last_preview['gate_result']['triz_resolution']['worsening']['id']})"
                if (last_preview and (last_preview.get("gate_result") or {}).get("triz_resolution"))
                else "Henüz aktif bir TRIZ çelişkisi seçilmedi."
            )

            body = f"""<!doctype html>
<html lang="tr">
<head>
<meta charset="utf-8"/>
<title>GADAgent-Gate · Pre-Flight IDE</title>
<style>
  :root {{
    --bg: #0f1115;
    --panel: #161a20;
    --panel2: #1b2028;
    --border: #2a313a;
    --text: #e6edf3;
    --muted: #8b949e;
    --accent: #4c8dff;
    --ok: #3fb950;
    --warn: #d29922;
    --bad: #f85149;
  }}
  * {{ box-sizing: border-box; }}
  html, body {{ margin: 0; padding: 0; height: 100%; background: var(--bg); color: var(--text); font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", system-ui, sans-serif; font-size: 12.5px; line-height: 1.45; overflow: hidden; }}
  .mono {{ font-family: Consolas, "Cascadia Mono", "SFMono-Regular", monospace; }}
  .muted {{ color: var(--muted); }}
  a {{ color: var(--accent); text-decoration: none; }}
  a:hover {{ text-decoration: underline; }}
  code {{ font-family: Consolas, monospace; font-size: 11.5px; background: var(--bg); border: 1px solid var(--border); padding: 1px 4px; border-radius: 4px; }}

  /* Shell Layout */
  .ide-shell {{ display: flex; flex-direction: column; height: 100vh; width: 100vw; max-width: 100vw; overflow: hidden; }}
  .topbar {{ height: 36px; background: var(--panel); border-bottom: 1px solid var(--border); display: flex; align-items: center; justify-content: space-between; gap: 6px; padding: 0 8px; flex-shrink: 0; overflow: hidden; white-space: nowrap; }}
  .topbar-left, .topbar-right {{ display: flex; align-items: center; gap: 6px; min-width: 0; overflow: hidden; }}
  .app-title {{ display: inline-flex; align-items: center; gap: 5px; font-weight: 600; color: var(--text); flex-shrink: 0; }}
  .kv-badge {{ display: inline-flex; align-items: center; gap: 4px; padding: 2px 6px; background: var(--panel2); border: 1px solid var(--border); border-radius: 4px; font-size: 11px; color: var(--muted); white-space: nowrap; flex-shrink: 0; }}
  .kv-badge b {{ color: var(--text); font-weight: 600; }}

  .workbench {{ flex: 1; display: grid; grid-template-columns: 40px 230px minmax(0, 1fr) 330px; min-height: 0; width: 100%; overflow: hidden; }}

  /* Activity Bar */
  .activity-bar {{ background: var(--panel); border-right: 1px solid var(--border); display: flex; flex-direction: column; align-items: center; padding-top: 6px; gap: 4px; }}
  .act-btn {{ width: 30px; height: 30px; display: inline-flex; align-items: center; justify-content: center; background: transparent; border: 1px solid transparent; border-radius: 4px; color: var(--muted); cursor: pointer; padding: 0; }}
  .act-btn:hover {{ color: var(--text); background: var(--panel2); }}
  .act-btn.active {{ color: var(--text); border-color: var(--border); background: var(--panel2); }}

  /* Left Sidebar (Explorer / Glossary) */
  .sidebar {{ background: var(--panel); border-right: 1px solid var(--border); display: flex; flex-direction: column; min-height: 0; }}
  .side-hdr {{ height: 30px; padding: 0 10px; border-bottom: 1px solid var(--border); display: flex; align-items: center; justify-content: space-between; font-size: 11px; font-weight: 600; letter-spacing: 0.4px; color: var(--muted); text-transform: uppercase; flex-shrink: 0; }}
  .side-body {{ flex: 1; overflow-y: auto; padding: 8px; }}
  .side-subhdr {{ font-size: 11px; font-weight: 600; color: var(--muted); text-transform: uppercase; margin: 10px 2px 5px; letter-spacing: 0.3px; }}
  .side-subhdr:first-child {{ margin-top: 0; }}

  .tree-select {{ width: 100%; background: var(--bg); color: var(--text); border: 1px solid var(--border); border-radius: 4px; padding: 4px 6px; font-size: 12px; margin-bottom: 6px; }}
  .file-list {{ display: flex; flex-direction: column; gap: 1px; }}
  .tree-folder {{ margin: 1px 0; }}
  .tree-folder > summary {{ list-style: none; display: flex; align-items: center; gap: 5px; padding: 3px 5px; border-radius: 4px; cursor: pointer; color: var(--text); font-size: 11.5px; font-weight: 600; user-select: none; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
  .tree-folder > summary::-webkit-details-marker {{ display: none; }}
  .tree-folder > summary:hover {{ background: var(--panel2); }}
  .tree-folder > summary .chev {{ display: inline-block; width: 10px; color: var(--muted); font-size: 10px; transition: transform 0.1s; }}
  .tree-folder[open] > summary .chev {{ transform: rotate(90deg); }}
  .tree-children {{ margin-left: 10px; padding-left: 6px; border-left: 1px solid var(--border); }}
  .file-item {{ width: 100%; display: flex; align-items: center; justify-content: space-between; gap: 6px; padding: 3px 6px; background: transparent; border: 1px solid transparent; border-radius: 4px; color: var(--text); cursor: pointer; text-align: left; font-size: 11.5px; }}
  .file-item:hover {{ background: var(--panel2); }}
  .file-item.active {{ background: var(--panel2); border-color: var(--border); color: var(--accent); }}
  .file-item.doc-md {{ color: #79c0ff; }}
  .file-left {{ display: inline-flex; align-items: center; gap: 5px; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }}
  .diff-badge {{ font-family: Consolas, monospace; font-size: 10.5px; font-weight: 700; padding: 0 4px; border-radius: 3px; flex-shrink: 0; }}
  .diff-badge.M {{ color: var(--warn); border: 1px solid var(--warn); }}
  .diff-badge.A {{ color: var(--ok); border: 1px solid var(--ok); }}
  .diff-badge.D {{ color: var(--bad); border: 1px solid var(--bad); }}

  .branch-row {{ display: flex; align-items: center; gap: 6px; padding: 3px 6px; font-size: 11.5px; color: var(--muted); }}
  .branch-btn {{ width: 100%; display: flex; align-items: center; gap: 6px; padding: 4px 6px; background: transparent; border: 1px solid transparent; border-radius: 4px; color: var(--text); cursor: pointer; text-align: left; font-size: 11.5px; }}
  .branch-btn:hover {{ background: var(--panel2); border-color: var(--border); }}
  .status-dot {{ width: 7px; height: 7px; border-radius: 50%; display: inline-block; flex-shrink: 0; }}
  .status-dot.ok {{ background: var(--ok); }}
  .status-dot.warn {{ background: var(--warn); }}
  .status-dot.bad {{ background: var(--bad); }}

  /* Center Column: Editor + Bottom Tabs */
  .center-col {{ display: grid; grid-template-rows: minmax(0, 1fr) 255px; min-width: 0; min-height: 0; overflow: hidden; background: var(--bg); }}
  .center-col.bottom-expanded {{ grid-template-rows: 170px minmax(0, 1fr); }}
  .viz-toolbar {{ display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 8px; margin-bottom: 8px; }}
  .viz-caption {{ font-size: 11.5px; color: var(--muted); }}
  .triz-controls {{ display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-bottom: 8px; }}
  .triz-layout {{ display: grid; grid-template-columns: auto 1fr; gap: 12px; align-items: start; }}
  .triz-grid-wrap {{ background: var(--bg); border: 1px solid var(--border); border-radius: 4px; padding: 6px; overflow: auto; }}
  .triz-grid {{ display: grid; grid-template-columns: repeat(39, 9px); gap: 1px; width: max-content; }}
  .triz-cell {{ width: 9px; height: 9px; border: none; padding: 0; border-radius: 1px; cursor: pointer; background: #1f252e; }}
  .triz-cell.diag {{ background: #13171d; }}
  .triz-cell.pop1 {{ background: #264a78; }}
  .triz-cell.pop3 {{ background: #3869b8; }}
  .triz-cell.pop4 {{ background: #4c8dff; }}
  .triz-cell.selected {{ outline: 1px solid var(--warn); background: var(--warn); }}
  .triz-legend {{ display: flex; align-items: center; gap: 10px; font-size: 11px; color: var(--muted); margin-top: 6px; flex-wrap: wrap; }}
  .lg-sw {{ display: inline-block; width: 9px; height: 9px; border-radius: 1px; margin-right: 4px; vertical-align: middle; }}
  .triz-detail {{ background: var(--panel2); border: 1px solid var(--border); border-radius: 4px; padding: 9px 10px; min-width: 0; }}
  .eval-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 10px; align-items: start; }}
  .viz-card {{ background: var(--panel2); border: 1px solid var(--border); border-radius: 4px; padding: 10px; min-width: 0; }}
  .viz-card-hdr {{ display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 6px; }}
  .viz-svg {{ width: 100%; height: auto; display: block; background: var(--bg); border: 1px solid var(--border); border-radius: 4px; }}
  .metric-table {{ width: 100%; border-collapse: collapse; margin-top: 6px; font-size: 11.5px; }}
  .metric-table td {{ padding: 2px 4px; border-bottom: 1px solid var(--border); }}
  .metric-table td:last-child {{ text-align: right; font-family: Consolas, monospace; }}
  .editor-area {{ display: flex; flex-direction: column; min-height: 0; border-bottom: 1px solid var(--border); }}
  .tab-bar {{ height: 30px; background: var(--panel); border-bottom: 1px solid var(--border); display: flex; align-items: center; overflow-x: auto; flex-shrink: 0; }}
  .ed-tab {{ height: 100%; display: inline-flex; align-items: center; gap: 6px; padding: 0 12px; background: var(--panel); border: none; border-right: 1px solid var(--border); color: var(--muted); font-size: 12px; cursor: pointer; white-space: nowrap; }}
  .ed-tab.active {{ background: var(--bg); color: var(--text); border-top: 2px solid var(--accent); }}
  .breadcrumb {{ height: 24px; padding: 0 12px; background: var(--bg); border-bottom: 1px solid var(--border); display: flex; align-items: center; justify-content: space-between; font-size: 11.5px; color: var(--muted); flex-shrink: 0; }}
  .editor-scroll {{ flex: 1; overflow: auto; background: var(--bg); }}
  .code-table {{ width: 100%; border-collapse: collapse; font-family: Consolas, "Cascadia Mono", monospace; font-size: 12px; line-height: 1.5; }}
  .code-table tr.active-line {{ background: rgba(210, 153, 34, 0.16); }}
  .code-table td.ln {{ width: 46px; text-align: right; padding: 0 10px 0 6px; color: var(--muted); user-select: none; border-right: 1px solid var(--border); background: var(--panel); }}
  .code-table tr.active-line td.ln {{ color: var(--warn); font-weight: 700; border-left: 2px solid var(--warn); }}
  .code-table td.src {{ padding: 0 12px; white-space: pre; color: var(--text); }}

  /* Python Syntax Colors (Flat, high-contrast) */
  .tok-kw {{ color: #ff7b72; }}
  .tok-str {{ color: #a5d6ff; }}
  .tok-com {{ color: #8b949e; font-style: italic; }}
  .tok-num {{ color: #79c0ff; }}
  .tok-dec {{ color: #d2a8ff; }}

  /* Bottom Panel */
  .bottom-area {{ display: flex; flex-direction: column; min-height: 0; background: var(--panel); }}
  .bottom-tabs {{ height: 29px; padding: 0 8px; border-bottom: 1px solid var(--border); display: flex; align-items: center; justify-content: space-between; background: var(--panel2); flex-shrink: 0; }}
  .btab-group {{ display: flex; align-items: center; gap: 2px; height: 100%; }}
  .btab {{ height: 100%; background: transparent; border: none; border-bottom: 2px solid transparent; color: var(--muted); font-size: 11.5px; font-weight: 600; padding: 0 10px; cursor: pointer; }}
  .btab:hover {{ color: var(--text); }}
  .btab.active {{ color: var(--text); border-bottom-color: var(--accent); }}
  .bottom-body {{ flex: 1; overflow-y: auto; padding: 10px 12px; }}

  .flags-bar {{ display: flex; flex-wrap: wrap; gap: 5px; margin-bottom: 8px; }}
  .flag-chip {{ font-size: 11px; padding: 1px 7px; border-radius: 4px; background: var(--panel2); border: 1px solid var(--border); color: var(--text); }}
  .flag-chip.ok {{ border-color: var(--ok); color: var(--ok); }}
  .f-row {{ padding: 6px 8px; background: var(--panel2); border: 1px solid var(--border); border-left: 3px solid var(--border); border-radius: 4px; margin-bottom: 6px; display: flex; align-items: center; flex-wrap: wrap; gap: 6px; }}
  .f-row.ok {{ border-left-color: var(--ok); }}
  .f-row.warn {{ border-left-color: var(--warn); }}
  .jump-link {{ background: var(--bg); color: var(--accent); border: 1px solid var(--border); border-radius: 4px; padding: 1px 6px; font-family: Consolas, monospace; font-size: 11.5px; cursor: pointer; }}
  .jump-link:hover {{ border-color: var(--accent); }}
  .sub-sec {{ margin-top: 8px; padding-top: 8px; border-top: 1px solid var(--border); }}
  .dense-list {{ margin: 4px 0 0; padding-left: 18px; }}
  .dense-list li {{ margin-bottom: 3px; }}

  .hitl-section {{ margin-top: 10px; padding-top: 8px; border-top: 1px solid var(--border); }}
  .hitl-row {{ background: var(--panel2); border: 1px solid var(--border); border-radius: 4px; padding: 7px 9px; margin-top: 6px; display: flex; flex-direction: column; gap: 6px; }}
  .hitl-meta {{ display: flex; align-items: center; flex-wrap: wrap; gap: 6px; }}
  .hitl-sum {{ color: var(--text); }}
  .hitl-form {{ display: flex; gap: 6px; align-items: center; }}
  .hitl-form input {{ flex: 1; margin: 0; }}

  /* Right Inspector / Task & Decision Panel */
  .right-panel {{ background: var(--panel); border-left: 1px solid var(--border); display: flex; flex-direction: column; min-height: 0; }}
  .right-scroll {{ flex: 1; overflow-y: auto; padding: 10px; }}
  .mode-tabs {{ display: grid; grid-template-columns: 1fr 1fr; gap: 4px; background: var(--bg); border: 1px solid var(--border); border-radius: 4px; padding: 3px; margin-bottom: 10px; }}
  .mode-btn {{ background: transparent; border: none; color: var(--muted); font-size: 12px; font-weight: 600; padding: 5px; border-radius: 4px; cursor: pointer; }}
  .mode-btn.active {{ background: var(--panel2); color: var(--text); }}

  label {{ display: block; font-size: 11.5px; color: var(--muted); margin: 8px 0 4px; }}
  label:first-child {{ margin-top: 0; }}
  input, textarea, select {{ width: 100%; background: var(--bg); color: var(--text); border: 1px solid var(--border); border-radius: 4px; padding: 6px 8px; font-size: 12.5px; font-family: inherit; }}
  input:focus, textarea:focus, select:focus {{ outline: none; border-color: var(--accent); }}
  .preset-group {{ display: flex; flex-direction: column; gap: 4px; margin-top: 8px; }}
  .preset-btn {{ width: 100%; text-align: left; background: var(--panel2); color: var(--text); border: 1px solid var(--border); border-radius: 4px; padding: 5px 8px; font-size: 11.5px; cursor: pointer; }}
  .preset-btn:hover {{ border-color: var(--accent); }}

  .btn-primary {{ width: 100%; margin-top: 10px; padding: 7px 10px; background: var(--accent); color: #ffffff; border: 1px solid var(--accent); border-radius: 4px; font-size: 12.5px; font-weight: 600; cursor: pointer; }}
  .btn-primary:hover {{ filter: brightness(1.06); }}
  .btn-secondary {{ display: inline-flex; align-items: center; gap: 5px; padding: 5px 9px; background: var(--panel2); color: var(--text); border: 1px solid var(--border); border-radius: 4px; font-size: 12px; cursor: pointer; }}
  .btn-secondary:hover {{ border-color: var(--accent); }}
  .btn-ok {{ padding: 5px 9px; background: var(--ok); color: #0f1115; border: 1px solid var(--ok); border-radius: 4px; font-size: 11.5px; font-weight: 600; cursor: pointer; white-space: nowrap; }}
  .btn-bad {{ padding: 5px 9px; background: var(--bad); color: #ffffff; border: 1px solid var(--bad); border-radius: 4px; font-size: 11.5px; font-weight: 600; cursor: pointer; white-space: nowrap; }}

  .stale-banner {{ display: none; margin-top: 6px; padding: 6px 8px; background: var(--panel2); border: 1px solid var(--warn); border-radius: 4px; color: var(--warn); font-size: 11.5px; }}
  .note-box {{ padding: 6px 8px; background: var(--panel2); border: 1px solid var(--border); border-radius: 4px; color: var(--muted); font-size: 11.5px; margin-bottom: 8px; }}

  .decision-box {{ margin-top: 12px; padding: 10px; background: var(--panel2); border: 1px solid var(--border); border-radius: 5px; }}
  .decision-box.ok {{ border-color: var(--ok); }}
  .decision-box.warn {{ border-color: var(--warn); }}
  .decision-box.bad {{ border-color: var(--bad); }}
  .box-hdr {{ font-size: 11px; font-weight: 700; color: var(--muted); margin-bottom: 4px; }}
  .dec-header {{ display: flex; align-items: center; justify-content: space-between; gap: 6px; margin-bottom: 6px; }}
  .status-badge {{ display: inline-block; font-size: 11px; font-weight: 700; padding: 2px 7px; border-radius: 4px; }}
  .status-badge.ok {{ background: rgba(63, 185, 80, 0.16); color: var(--ok); border: 1px solid var(--ok); }}
  .status-badge.warn {{ background: rgba(210, 153, 34, 0.16); color: var(--warn); border: 1px solid var(--warn); }}
  .status-badge.bad {{ background: rgba(248, 81, 73, 0.16); color: var(--bad); border: 1px solid var(--bad); }}
  .scan-stamp {{ font-size: 11px; color: var(--muted); margin-bottom: 6px; }}
  .dec-explain {{ font-size: 12px; color: var(--text); margin-bottom: 6px; }}
  .cost-strip {{ font-size: 11.5px; color: var(--muted); padding: 5px 7px; background: var(--bg); border: 1px solid var(--border); border-radius: 4px; margin-bottom: 8px; }}
  .dec-actions {{ display: flex; align-items: center; gap: 8px; }}
  .copy-ok {{ font-size: 11.5px; color: var(--ok); font-weight: 600; }}

  .glossary-dl {{ margin: 0; }}
  .glossary-dl dt {{ font-weight: 700; color: var(--text); margin-top: 8px; font-family: Consolas, monospace; font-size: 12px; }}
  .glossary-dl dt:first-child {{ margin-top: 0; }}
  .glossary-dl dd {{ margin: 2px 0 0; color: var(--muted); font-size: 12px; }}

  /* Status Bar */
  .statusbar {{ height: 24px; background: var(--panel2); border-top: 1px solid var(--border); display: flex; align-items: center; justify-content: space-between; padding: 0 10px; font-size: 11px; color: var(--muted); flex-shrink: 0; }}
  .sb-group {{ display: flex; align-items: center; gap: 12px; }}
</style>
</head>
<body>
<div class="ide-shell">
  <!-- TOP BAR -->
  <header class="topbar">
    <div class="topbar-left">
      <span class="app-title">{SVG_GATE}<span>GADAgent-Gate</span></span>
      <span class="kv-badge" title="{html.escape(str(active_repo))}">Repo: <b class="mono">{html.escape(active_repo.name)}</b></span>
      {scenario_select_block}
      <form method="POST" action="/select_repo" style="display:inline;margin:0;">
        <button type="submit" id="btn-select-repo" class="jump-link" title="Windows dosya yöneticisinden başka bir klasör veya Git deposu seç">Klasör Seç</button>
      </form>
      <form method="POST" action="/clone_github_repo" style="display:inline-flex;align-items:center;gap:4px;margin:0;flex-shrink:0;">
        <input type="text" name="github_url" placeholder="owner/repo" title="Herhangi bir GitHub deposunu ve açık PR'larını çekip tara" style="width:125px;padding:2px 6px;font-size:11px;background:#1b2028;color:#e6edf3;border:1px solid #2a313a;border-radius:4px;"/>
        <button type="submit" class="jump-link" title="GitHub deposunu ve açık PR dallarını indir">GitHub Çek</button>
      </form>
      <span class="kv-badge">{SVG_BRANCH}<span>Dal:</span> <b id="top-branch-label" class="mono">{html.escape(default_selected_branch)}</b></span>
    </div>
    <div class="topbar-right">
      <span class="kv-badge"><span class="status-dot ok"></span>System 1: <b>{html.escape(system1_label)}</b></span>
      <span class="kv-badge">Ratchet: <b class="mono">{policy['conflict_hitl_threshold']}</b></span>
      <span class="kv-badge">Hotspot: <b class="mono">{len(policy['persistent_hotspot_paths'])}</b></span>
    </div>
  </header>

  <!-- MAIN WORKBENCH -->
  <div class="workbench">
    <!-- ACTIVITY BAR -->
    <nav class="activity-bar" aria-label="Kenar çubuğu görünümü">
      <button type="button" id="act-explorer" class="act-btn active" title="Dosya Gezgini" onclick="switchSideView('explorer')">{SVG_EXPLORER}</button>
      <button type="button" id="act-glossary" class="act-btn" title="Terim Sözlüğü" onclick="switchSideView('glossary')">{SVG_GLOSSARY}</button>
    </nav>

    <!-- LEFT SIDEBAR -->
    <aside class="sidebar">
      <div id="side-explorer" style="display:flex;flex-direction:column;height:100%;min-height:0;">
        <div class="side-hdr"><span>Dosya Gezgini</span><span class="mono">SALT-OKUNUR</span></div>
        <div class="side-body">
          <label for="tree-branch-select">Görüntülenen Dal</label>
          <select id="tree-branch-select" class="tree-select mono" onchange="loadBranchTree(this.value)">
            {tree_branch_options_html}
          </select>
          <div id="file-tree-container" class="file-list">
            <div class="muted">Yükleniyor...</div>
          </div>

          <div class="side-subhdr">Aktif Ajan Dalları</div>
          {active_agents_sidebar}

          <div class="side-subhdr">Aday Dallar</div>
          {cand_branches_sidebar}
        </div>
      </div>

      <div id="side-glossary" style="display:none;flex-direction:column;height:100%;min-height:0;">
        <div class="side-hdr"><span>Terim Sözlüğü</span></div>
        <div class="side-body">
          <dl class="glossary-dl">
            <dt>merge-tree</dt>
            <dd>Git'in çalışma dizinini bozmadan bellekte 3-yönlü birleştirme denemesi yapan (<code>git merge-tree --write-tree</code>) deterministik çakışma kontrolü.</dd>
            <dt>AST</dt>
            <dd>Soyut Sözdizimi Ağacı (Abstract Syntax Tree). Kodu metin satırı yerine fonksiyon, sınıf ve çağrı düğümleri olarak analiz eder.</dd>
            <dt>imza (signature)</dt>
            <dd>Bir fonksiyonun adı, zorunlu/opsiyonel parametre sayısı ve anahtar argüman sözleşmesi (ör. <code>verify_jwt(token, audience)</code>).</dd>
            <dt>HITL</dt>
            <dd>Human-in-the-Loop (İnsan Onay Katmanı). Çakışma veya belirsizlikte ajanın durup Tech Lead imzası beklemesi.</dd>
            <dt>TRIZ</dt>
            <dd>Altshuller'in 39 mühendislik parametresi ve 40 Buluşçu İlke tabanlı deterministik teknik çelişki çözme matrisi.</dd>
          </dl>
        </div>
      </div>
    </aside>

    <!-- CENTER: EDITOR + BOTTOM PANEL -->
    <section id="center-col" class="center-col">
      <div class="editor-area">
        <div id="editor-tabs" class="tab-bar">
          <button type="button" class="ed-tab active"><span class="mono" id="active-tab-title">Dosya seçilmedi</span></button>
        </div>
        <div class="breadcrumb">
          <span id="editor-breadcrumb" class="mono">{html.escape(active_repo.name)} › Dosya ağacından bir dosya seçin veya AST bulgusuna tıklayın</span>
          <span id="editor-meta" class="mono">Salt-Okunur</span>
        </div>
        <div id="editor-scroll" class="editor-scroll">
          <table class="code-table"><tbody id="code-tbody">
            <tr><td class="ln">1</td><td class="src muted"># Sol taraftaki Dosya Gezgini'nden bir dosyaya veya alttaki AST dosya:satır bulgusuna tıklayın.</td></tr>
          </tbody></table>
        </div>
      </div>

      <div class="bottom-area">
        <div class="bottom-tabs">
          <div class="btab-group">
            <button type="button" id="bt-karar" class="btab active" onclick="switchBottomTab('karar')">Karar ({len(pending)})</button>
            <button type="button" id="bt-triz" class="btab" onclick="switchBottomTab('triz')">TRIZ Matrisi</button>
            <button type="button" id="bt-eval" class="btab" onclick="switchBottomTab('eval')">Eval Kartı</button>
          </div>
          <div style="display:flex;align-items:center;gap:8px;">
            <span class="muted mono">Salt-okunur denetim görünümü</span>
            <button type="button" id="btn-expand-bottom" class="jump-link" onclick="toggleBottomExpand()">Genişlet</button>
          </div>
        </div>
        <div class="bottom-body">
          <div id="bp-karar">
            {bottom_decision_html}
            <div class="hitl-section">
              <b>Tech Lead Onay Kuyruğu ({len(pending)} bekleyen GIT bileti)</b>
              {queue_rows_html if queue_rows_html else "<div class='muted' style='margin-top:4px;'>Bekleyen onay bileti yok.</div>"}
            </div>
          </div>
          <div id="bp-triz" style="display:none;">
            <div class="viz-toolbar">
              <div>
                <b>Yazılım & Güvenlik TRIZ 39x39 Matrisi</b>
                <span class="viz-caption" style="margin-left:8px;">Mann &amp; Dewulf (2005, DOI: 10.1111/j.1467-8691.2005.00321.x) · Rea (2001/2002) · ISO/IEC 25010 (Klasik matris hücreleri yazılım parametrelerine uyarlanmıştır; yalnızca kapı durduğunda çalışır)</span>
              </div>
              <span id="triz-count-badge" class="kv-badge mono">185 / 1521 dolu hücre</span>
            </div>
            <div class="triz-controls">
              <div>
                <label for="triz-imp" style="margin-top:0;">İyileşen Parametre (Satır 1–39)</label>
                <select id="triz-imp" onchange="onTrizDropdownChange()"></select>
              </div>
              <div>
                <label for="triz-wor" style="margin-top:0;">Kötüleşen Parametre (Sütun 1–39)</label>
                <select id="triz-wor" onchange="onTrizDropdownChange()"></select>
              </div>
            </div>
            <div class="triz-layout">
              <div>
                <div class="triz-grid-wrap">
                  <div id="triz-heatmap-grid" class="triz-grid" role="grid" aria-label="Altshuller 39x39 Çelişki Matrisi"></div>
                </div>
                <div class="triz-legend">
                  <span><i class="lg-sw" style="background:#1f252e;"></i>Boş hücre</span>
                  <span><i class="lg-sw" style="background:#264a78;"></i>1–2 ilke</span>
                  <span><i class="lg-sw" style="background:#3869b8;"></i>3 ilke</span>
                  <span><i class="lg-sw" style="background:#4c8dff;"></i>4 ilke</span>
                  <span><i class="lg-sw" style="background:#d29922;"></i>Seçili</span>
                </div>
              </div>
              <div id="triz-cell-detail" class="triz-detail">
                <div class="muted">Matristen bir hücre seçin veya üstteki parametrelerden çift belirleyin.</div>
              </div>
            </div>
          </div>
          <div id="bp-eval" style="display:none;">
            <div class="eval-grid">
              <div id="maturity-chart-box" class="viz-card">
                <div class="viz-card-hdr">
                  <b>Karar Olgunluğu Grafiği</b>
                  <span id="maturity-mode-badge" class="kv-badge mono">şematik</span>
                </div>
                <div id="maturity-subtitle" class="viz-caption" style="margin-bottom:6px;">Yükleniyor...</div>
                <div id="maturity-svg-host"></div>
                <div id="maturity-stage-notes" class="muted" style="font-size:11px;margin-top:6px;"></div>
              </div>
              <div id="eval-radar-card" class="viz-card" style="display:none;">
                <div class="viz-card-hdr">
                  <b>System 1 Karnesi</b>
                  <span id="eval-runs-badge" class="kv-badge mono">40 canlı koşu</span>
                </div>
                <div id="eval-radar-subtitle" class="viz-caption" style="margin-bottom:6px;"></div>
                <div id="eval-radar-svg-host"></div>
                <table class="metric-table"><tbody id="eval-metric-tbody"></tbody></table>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- RIGHT PANEL: FORM + DECISION CARD + COPY HANDOFF -->
    <aside class="right-panel">
      <div class="side-hdr"><span>Ön-Kontrol (Pre-Flight)</span></div>
      <div class="right-scroll">
        <div class="note-box">Bu panel ajan tetiklemez. Dalı veya senaryoyu kontrol eder, karar üretir ve kopyalanabilir görev metni hazırlar.</div>

        <div class="mode-tabs">
          <button type="button" id="m-git" class="mode-btn {'active' if not free_active else ''}" onclick="switchMode('git')">Dal Tara</button>
          <button type="button" id="m-free" class="mode-btn {'active' if free_active else ''}" onclick="switchMode('free')">Senaryo Testi</button>
        </div>

        <form id="form-git" method="POST" action="/analyze_git" style="display:{'none' if free_active else 'block'};" onsubmit="this.querySelector('button[type=submit]').innerText='Taranıyor...'">
          <label for="branch-select">Aday Ajan Dalı (Branch)</label>
          <select id="branch-select" name="candidate_branch" class="mono" onchange="onCandidateSelectChange()">
            {branch_options_html}
          </select>
          <div id="stale-note" class="stale-banner">Görünen sonuç <code class="mono">{html.escape(scanned_branch or '-')}</code> için; Tara'ya bas.</div>

          <label for="git-task-summary">Görev Özeti</label>
          <textarea id="git-task-summary" name="task_summary" rows="3">{html.escape(last_form_state['task_summary'])}</textarea>

          <label for="git-budget">Kalan Takım Bütçesi ($)</label>
          <input id="git-budget" name="budget_remaining" value="{html.escape(last_form_state['budget_remaining'])}"/>
          <input type="hidden" name="repo_path" value="{html.escape(str(active_repo))}"/>

          {"" if has_git_repo else "<div class='stale-banner' style='display:block;margin-bottom:8px;'>Bu klasörde henüz Git deposu yok. Ajan çakışmasını test etmek için 2 dallı örnek ortam kurabilirsiniz.</div>"}

          {"" if not is_sample_demo else """
          <div class="side-subhdr">Örnek Görevler</div>
          <div class="preset-group">
            <button type="button" class="preset-btn" onclick="applyPresetGit('cand-1/invoice-fmt', 'Fatura satırı biçimlendirmesi')">Fatura satırı biçimlendirmesi</button>
            <button type="button" class="preset-btn" onclick="applyPresetGit('cand-3/jwt-ttl', 'JWT\\'ye 15 dakikalık TTL ekle')">JWT'ye 15 dakikalık TTL ekle</button>
            <button type="button" class="preset-btn" onclick="applyPresetFree('Kurumsal marka ve logo tasarla (kapsam dışı)', 'brand_design')">Kurumsal marka ve logo tasarla (kapsam dışı)</button>
          </div>
          """}

          <button type="submit" id="btn-scan-git" class="btn-primary" {"disabled style='opacity:0.5;cursor:not-allowed;'" if not has_git_repo else ""}>Tara</button>
        </form>

        {"" if has_git_repo else "<form method='POST' action='/init_empty_repo' style='margin-top:8px;'><button type='submit' id='btn-init-empty' class='btn-secondary' style='width:100%;justify-content:center;'>Boş Klasöre 2-IDE Test Ortamı Kur</button></form>"}

        <form id="form-free" method="POST" action="/analyze" style="display:{'block' if free_active else 'none'};" onsubmit="this.querySelector('button[type=submit]').innerText='Değerlendiriliyor...'">
          <div class="note-box">Senaryo testi onay kuyruğuna bilet eklemez.</div>
          <label for="free-prompt">Serbest Görev / Senaryo Metni</label>
          <textarea id="free-prompt" name="task_summary" rows="3">Kurumsal marka ve logo tasarla</textarea>
          <label for="free-domain">Görev Alanı</label>
          <select id="free-domain" name="task_domain">
            <option value="brand_design">Yazılım Dışı (marka / logo)</option>
            <option value="software_engineering">Yazılım Mühendisliği</option>
          </select>
          <button type="submit" class="btn-primary">Senaryoyu Test Et</button>
        </form>

        {right_decision_html}

        <details style="margin-top:10px;">
          <summary class="muted" style="cursor:pointer;font-size:11.5px;">Kısa Terim Sözlüğü (merge-tree, AST, imza, HITL, TRIZ)</summary>
          <div class="note-box" style="margin-top:6px;">
            <div><b>merge-tree:</b> Dosyaları bozmadan bellekte 3-yönlü Git birleştirme testi.</div>
            <div><b>AST:</b> Kodu fonksiyon ve çağrı ağacı olarak okuyan sözdizimi analizi.</div>
            <div><b>imza:</b> Fonksiyonun beklediği zorunlu parametre ve argüman sözleşmesi.</div>
            <div><b>HITL:</b> Riskli durumda Tech Lead (insan) onayı bekleme kapısı.</div>
            <div><b>TRIZ:</b> 39x39 teknik çelişki tablosundan deterministik çözüm ilkesi üretimi.</div>
          </div>
        </details>
      </div>
    </aside>
  </div>

  <!-- STATUS BAR -->
  <footer class="statusbar">
    <div class="sb-group">
      <span class="mono">repo: {html.escape(active_repo.name)}</span>
      <span id="sb-file" class="mono">dosya: -</span>
      <span id="sb-line" class="mono">satır: -</span>
    </div>
    <div class="sb-group">
      <span>Bekleyen HITL: <b>{len(pending)}</b></span>
      <span>Python stdlib · Dış CDN yok</span>
    </div>
  </footer>
</div>

<script>
  const SCANNED_BRANCH = {json.dumps(scanned_branch).replace("</", "<\\/")};
  const HANDOFF_DATA = {json.dumps(handoff_data, ensure_ascii=False).replace("</", "<\\/")};
  const REPO_NAME = {json.dumps(active_repo.name)};

  let currentOpenBranch = {json.dumps(default_selected_branch)};
  let currentOpenPath = "";

  function escHtml(s) {{
    return String(s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }}

  // Single-pass regex tokenizer for Python syntax highlighting (never corrupts HTML tags)
  const PY_TOKEN_RE = /(#[^\\n]*)|(\"\"\"[\\s\\S]*?\"\"\"|'''[\\s\\S]*?'''|"(?:\\\\.|[^"\\\\])*"|'(?:\\\\.|[^'\\\\])*')|(@[A-Za-z_][A-Za-z0-9_.]*)|\\b(def|class|return|if|elif|else|for|while|in|import|from|as|raise|try|except|finally|with|not|and|or|is|None|True|False|pass|break|continue|lambda|yield|async|await|assert)\\b|\\b(\\d+(?:\\.\\d+)?)\\b/g;

  function highlightPythonLine(line) {{
    let out = "";
    let last = 0;
    PY_TOKEN_RE.lastIndex = 0;
    let m;
    while ((m = PY_TOKEN_RE.exec(line)) !== null) {{
      if (m.index > last) {{
        out += escHtml(line.slice(last, m.index));
      }}
      if (m[1] !== undefined) {{
        out += '<span class="tok-com">' + escHtml(m[1]) + '</span>';
      }} else if (m[2] !== undefined) {{
        out += '<span class="tok-str">' + escHtml(m[2]) + '</span>';
      }} else if (m[3] !== undefined) {{
        out += '<span class="tok-dec">' + escHtml(m[3]) + '</span>';
      }} else if (m[4] !== undefined) {{
        out += '<span class="tok-kw">' + escHtml(m[4]) + '</span>';
      }} else if (m[5] !== undefined) {{
        out += '<span class="tok-num">' + escHtml(m[5]) + '</span>';
      }}
      last = PY_TOKEN_RE.lastIndex;
    }}
    if (last < line.length) {{
      out += escHtml(line.slice(last));
    }}
    return out || " ";
  }}

  function switchSideView(view) {{
    const isExp = view === "explorer";
    document.getElementById("side-explorer").style.display = isExp ? "flex" : "none";
    document.getElementById("side-glossary").style.display = isExp ? "none" : "flex";
    document.getElementById("act-explorer").classList.toggle("active", isExp);
    document.getElementById("act-glossary").classList.toggle("active", !isExp);
  }}

  function switchBottomTab(tab) {{
    ["karar", "triz", "eval"].forEach(function(k) {{
      document.getElementById("bp-" + k).style.display = (k === tab) ? "block" : "none";
      document.getElementById("bt-" + k).classList.toggle("active", k === tab);
    }});
    if (tab === "triz" && !trizLoaded) {{
      loadTrizMatrix();
    }}
    if (tab === "eval" && !evalVizLoaded) {{
      loadEvalViz();
    }}
  }}

  function toggleBottomExpand() {{
    const col = document.getElementById("center-col");
    const btn = document.getElementById("btn-expand-bottom");
    if (!col || !btn) return;
    const expanded = col.classList.toggle("bottom-expanded");
    btn.textContent = expanded ? "Daralt" : "Genişlet";
  }}

  function switchMode(mode) {{
    const isGit = mode === "git";
    document.getElementById("form-git").style.display = isGit ? "block" : "none";
    document.getElementById("form-free").style.display = isGit ? "none" : "block";
    document.getElementById("m-git").classList.toggle("active", isGit);
    document.getElementById("m-free").classList.toggle("active", !isGit);
  }}

  function updateStaleNotice() {{
    const note = document.getElementById("stale-note");
    const sel = document.getElementById("branch-select");
    if (!note || !sel) return;
    const isStale = Boolean(SCANNED_BRANCH) && sel.value !== SCANNED_BRANCH;
    note.style.display = isStale ? "block" : "none";
  }}

  function onCandidateSelectChange() {{
    const sel = document.getElementById("branch-select");
    if (!sel) return;
    document.getElementById("top-branch-label").textContent = sel.value;
    updateStaleNotice();
    const treeSel = document.getElementById("tree-branch-select");
    if (treeSel) {{
      for (let i = 0; i < treeSel.options.length; i++) {{
        if (treeSel.options[i].value === sel.value) {{
          treeSel.selectedIndex = i;
          break;
        }}
      }}
      loadBranchTree(sel.value);
    }}
  }}

  function pickCandidateBranch(branchName) {{
    switchMode("git");
    const sel = document.getElementById("branch-select");
    if (sel) {{
      for (let i = 0; i < sel.options.length; i++) {{
        if (sel.options[i].value === branchName) {{
          sel.selectedIndex = i;
          break;
        }}
      }}
    }}
    onCandidateSelectChange();
  }}

  function applyPresetGit(branchName, summaryText) {{
    pickCandidateBranch(branchName);
    const ta = document.getElementById("git-task-summary");
    if (ta) ta.value = summaryText;
  }}

  function applyPresetFree(promptText, domainVal) {{
    switchMode("free");
    document.getElementById("free-prompt").value = promptText;
    document.getElementById("free-domain").value = domainVal;
  }}

  async function loadBranchTree(branchName, autoOpenFirstChanged) {{
    currentOpenBranch = branchName;
    const box = document.getElementById("file-tree-container");
    if (!box) return;
    try {{
      const resp = await fetch("/api/tree?branch=" + encodeURIComponent(branchName), {{ cache: "no-store" }});
      const data = await resp.json();
      if (!resp.ok) {{
        box.innerHTML = '<div class="muted">' + escHtml(data.error || "Ağaç okunamadı") + '</div>';
        return;
      }}
      const files = data.files || [];
      if (!files.length) {{
        box.innerHTML = '<div class="muted">Dosya yok</div>';
        return;
      }}
      // Build hierarchical collapsible folder tree
      const rootNode = {{ dirs: {{}}, files: [] }};
      files.forEach(function(f) {{
        const parts = String(f.path || "").split("/").filter(Boolean);
        let cur = rootNode;
        for (let i = 0; i < parts.length - 1; i++) {{
          const seg = parts[i];
          if (!cur.dirs[seg]) cur.dirs[seg] = {{ dirs: {{}}, files: [], hasChanges: false }};
          if (f.status) cur.dirs[seg].hasChanges = true;
          cur = cur.dirs[seg];
        }}
        cur.files.push({{ name: parts[parts.length - 1] || f.path, path: f.path, status: f.status || "" }});
      }});

      function renderTreeNode(node, depth) {{
        let out = "";
        const dirNames = Object.keys(node.dirs).sort();
        dirNames.forEach(function(dn) {{
          const child = node.dirs[dn];
          const shouldOpen = child.hasChanges || depth === 0 || dirNames.length <= 3;
          const chgDot = child.hasChanges ? '<span class="status-dot warn" style="margin-left:auto;"></span>' : '';
          out += '<details class="tree-folder"' + (shouldOpen ? ' open' : '') + '>'
            + '<summary title="' + escHtml(dn) + '"><span class="chev">&#9654;</span><span class="mono">' + escHtml(dn) + '</span>' + chgDot + '</summary>'
            + '<div class="tree-children">' + renderTreeNode(child, depth + 1) + '</div></details>';
        }});
        node.files.sort(function(a, b) {{
          const am = a.name.toLowerCase().endsWith(".md") ? 0 : 1;
          const bm = b.name.toLowerCase().endsWith(".md") ? 0 : 1;
          if (am !== bm) return am - bm;
          return a.name.localeCompare(b.name);
        }}).forEach(function(f) {{
          const badge = f.status ? '<span class="diff-badge ' + escHtml(f.status) + '">' + escHtml(f.status) + '</span>' : '';
          const activeCls = (f.path === currentOpenPath) ? " active" : "";
          const mdCls = f.name.toLowerCase().endsWith(".md") ? " doc-md" : "";
          out += '<button type="button" class="file-item' + activeCls + mdCls + '" data-path="' + escHtml(f.path) + '" title="' + escHtml(f.path) + '" onclick="openFileAtLine(\\'' + escHtml(branchName) + '\\', \\'' + escHtml(f.path) + '\\', 1)">'
            + '<span class="file-left">{SVG_FILE}<span class="mono">' + escHtml(f.name) + '</span></span>'
            + badge + '</button>';
        }});
        return out;
      }}

      box.innerHTML = renderTreeNode(rootNode, 0);

      if (autoOpenFirstChanged) {{
        const preferred = files.find(function(x) {{ return Boolean(x.status) && x.path.toLowerCase().endsWith(".py"); }})
          || files.find(function(x) {{ return Boolean(x.status); }})
          || files.find(function(x) {{ return x.path.toLowerCase().endsWith("hata_aciklamasi.md"); }})
          || files[0];
        if (preferred) {{
          openFileAtLine(branchName, preferred.path, 1);
        }}
      }}
    }} catch (err) {{
      box.innerHTML = '<div class="muted">Dosya ağacı yüklenemedi.</div>';
    }}
  }}

  async function openFileAtLine(branchName, filePath, lineNumber) {{
    if (!branchName || !filePath) return;
    try {{
      const url = "/api/file?branch=" + encodeURIComponent(branchName) + "&path=" + encodeURIComponent(filePath);
      const resp = await fetch(url, {{ cache: "no-store" }});
      const data = await resp.json();
      const tbody = document.getElementById("code-tbody");
      if (!resp.ok) {{
        tbody.innerHTML = '<tr><td class="ln">!</td><td class="src" style="color:var(--bad);">' + escHtml(data.error || "Dosya açılamadı") + '</td></tr>';
        return;
      }}
      currentOpenBranch = data.branch;
      currentOpenPath = data.path;

      document.getElementById("active-tab-title").textContent = data.path.split("/").pop() + " @" + data.branch;
      const parts = [REPO_NAME].concat(data.path.split("/"));
      document.getElementById("editor-breadcrumb").textContent = parts.join(" › ") + (lineNumber ? (" : satır " + lineNumber) : "");
      document.getElementById("editor-meta").textContent = data.size_bytes + " B · Salt-Okunur";
      document.getElementById("sb-file").textContent = "dosya: " + data.path;
      document.getElementById("sb-line").textContent = "satır: " + (lineNumber || 1);

      const isPy = data.path.endsWith(".py");
      const lines = String(data.content || "").replace(/\\r\\n/g, "\\n").split("\\n");
      if (lines.length > 1 && lines[lines.length - 1] === "") lines.pop();

      let rowsHtml = "";
      const targetLn = Number(lineNumber) || 1;
      for (let i = 0; i < lines.length; i++) {{
        const ln = i + 1;
        const rowCls = (ln === targetLn) ? ' class="active-line"' : '';
        const rendered = isPy ? highlightPythonLine(lines[i]) : (escHtml(lines[i]) || " ");
        rowsHtml += '<tr id="ed-ln-' + ln + '"' + rowCls + '><td class="ln">' + ln + '</td><td class="src">' + rendered + '</td></tr>';
      }}
      tbody.innerHTML = rowsHtml;

      document.querySelectorAll(".file-item").forEach(function(btn) {{
        btn.classList.toggle("active", btn.getAttribute("data-path") === data.path);
      }});

      const activeRow = document.getElementById("ed-ln-" + targetLn);
      if (activeRow) {{
        activeRow.scrollIntoView({{ block: "center" }});
      }}
    }} catch (err) {{
      // Keep UI stable without throwing uncaught console errors
    }}
  }}

  function buildTurkishHandoffText() {{
    const d = HANDOFF_DATA || {{}};
    if (!d.decision_code) {{
      return "GADAgent-Gate Görev Özeti: Henüz tarama çalıştırılmadı.";
    }}
    const lines = [
      "=== GADAgent-Gate Ön-Kontrol Görev Notu ===",
      "Dal (Branch) : " + d.branch + (d.scanned_at ? (" (Taranma: " + d.scanned_at + ")") : ""),
      "Karar        : " + d.decision_label + " [" + d.decision_code + "]",
      "Gerekçe      : " + d.reason,
      "Görev Özeti  : " + (d.task_summary || "-")
    ];
    if (d.ast_findings && d.ast_findings.length) {{
      lines.push("AST / Merge Bulguları:");
      d.ast_findings.forEach(function(f) {{ lines.push("  - " + f); }});
    }} else {{
      lines.push("AST / Merge Bulguları: Çakışma yok.");
    }}
    if (d.triz_principles && d.triz_principles.length) {{
      lines.push("Önerilen TRIZ İlkeleri:");
      d.triz_principles.forEach(function(p) {{ lines.push("  - " + p); }});
    }}
    if (d.patents && d.patents.length) {{
      lines.push("İlgili Patent ID'leri:");
      d.patents.forEach(function(pt) {{ lines.push("  - " + pt); }});
    }}
    return lines.join("\\n");
  }}

  async function copyTaskHandoff() {{
    const text = buildTurkishHandoffText();
    let copied = false;
    if (navigator.clipboard && window.isSecureContext) {{
      try {{
        await navigator.clipboard.writeText(text);
        copied = true;
      }} catch (_) {{
        copied = false;
      }}
    }}
    if (!copied) {{
      const ta = document.createElement("textarea");
      ta.value = text;
      ta.style.position = "fixed";
      ta.style.left = "-9999px";
      document.body.appendChild(ta);
      ta.focus();
      ta.select();
      try {{
        copied = document.execCommand("copy");
      }} catch (_) {{
        copied = false;
      }}
      document.body.removeChild(ta);
    }}
    const fb = document.getElementById("copy-feedback");
    if (fb) {{
      fb.textContent = copied ? "Kopyalandı" : "Kopyalanamadı";
      fb.style.display = "inline";
      setTimeout(function() {{ fb.style.display = "none"; }}, 2200);
    }}
  }}

  // ---------------------------------------------------------------------------
  // Faz 2: TRIZ 39x39 Heatmap + Decision Maturity Chart + System 1 Eval Radar
  // ---------------------------------------------------------------------------
  let trizLoaded = false;
  let evalVizLoaded = false;
  let trizSelectedPair = [9, 27];

  async function loadTrizMatrix() {{
    trizLoaded = true;
    try {{
      const resp = await fetch("/api/triz_matrix", {{ cache: "no-store" }});
      const data = await resp.json();
      if (!resp.ok) return;

      const badge = document.getElementById("triz-count-badge");
      if (badge) {{
        badge.textContent = data.populated_count + " / " + data.total_cells + " dolu hücre";
      }}

      const impSel = document.getElementById("triz-imp");
      const worSel = document.getElementById("triz-wor");
      let optHtml = "";
      (data.parameters || []).forEach(function(p) {{
        optHtml += '<option value="' + p.id + '">#' + p.id + ' ' + escHtml(p.tr) + ' (' + escHtml(p.en) + ')</option>';
      }});
      if (impSel) impSel.innerHTML = optHtml;
      if (worSel) worSel.innerHTML = optHtml;

      const grid = document.getElementById("triz-heatmap-grid");
      const cells = data.cells || {{}};
      let gridHtml = "";
      for (let r = 1; r <= 39; r++) {{
        for (let c = 1; c <= 39; c++) {{
          const key = r + "," + c;
          const pids = cells[key];
          let cls = "triz-cell";
          if (r === c) {{
            cls += " diag";
          }} else if (pids && pids.length) {{
            if (pids.length >= 4) cls += " pop4";
            else if (pids.length === 3) cls += " pop3";
            else cls += " pop1";
          }}
          const titleText = "(" + r + ", " + c + ") " + (pids ? ("İlkeler: " + pids.join(", ")) : "Boş hücre");
          gridHtml += '<button type="button" id="tc-' + r + '-' + c + '" class="' + cls + '" title="' + escHtml(titleText) + '" onclick="selectTrizCell(' + r + ',' + c + ')"></button>';
        }}
      }}
      if (grid) grid.innerHTML = gridHtml;

      const initial = (data.active_cell && data.active_cell.length === 2) ? data.active_cell : [9, 27];
      selectTrizCell(initial[0], initial[1]);
    }} catch (_) {{
      // Keep UI resilient
    }}
  }}

  function onTrizDropdownChange() {{
    const imp = Number(document.getElementById("triz-imp").value || 9);
    const wor = Number(document.getElementById("triz-wor").value || 27);
    selectTrizCell(imp, wor);
  }}

  async function selectTrizCell(imp, wor) {{
    trizSelectedPair = [imp, wor];
    const impSel = document.getElementById("triz-imp");
    const worSel = document.getElementById("triz-wor");
    if (impSel) impSel.value = String(imp);
    if (worSel) worSel.value = String(wor);

    document.querySelectorAll(".triz-cell.selected").forEach(function(el) {{
      el.classList.remove("selected");
    }});
    const target = document.getElementById("tc-" + imp + "-" + wor);
    if (target) target.classList.add("selected");

    const box = document.getElementById("triz-cell-detail");
    if (!box) return;
    try {{
      const resp = await fetch("/api/triz_cell?imp=" + imp + "&wor=" + wor, {{ cache: "no-store" }});
      const d = await resp.json();
      if (!resp.ok) {{
        box.innerHTML = '<div class="muted">' + escHtml(d.error || "Hücre okunamadı") + '</div>';
        return;
      }}
      let out = '<div style="margin-bottom:6px;">'
        + '<span class="kv-badge mono">Hücre (' + imp + ', ' + wor + ')</span> '
        + '<span class="status-badge ' + (d.populated ? 'ok' : 'warn') + '">' + (d.populated ? (d.principles.length + ' Buluşçu İlke') : 'Boş Hücre') + '</span>'
        + '</div>';
      out += '<div style="font-size:12px;margin-bottom:4px;"><b>İyileşen #' + d.improving.id + ':</b> ' + escHtml(d.improving.tr) + ' <span class="muted">(' + escHtml(d.improving.domain) + ')</span></div>';
      out += '<div style="font-size:12px;margin-bottom:6px;"><b>Kötüleşen #' + d.worsening.id + ':</b> ' + escHtml(d.worsening.tr) + ' <span class="muted">(' + escHtml(d.worsening.domain) + ')</span></div>';

      if (!d.populated) {{
        out += '<div class="note-box" style="margin-bottom:0;">' + escHtml(d.note || "Bu hücre matriste boş.") + '</div>';
      }} else {{
        out += '<ul class="dense-list">';
        d.principles.forEach(function(p) {{
          out += '<li><b>#' + p.id + ' ' + escHtml(p.name_tr) + '</b> <span class="muted">(' + escHtml(p.name_en) + ')</span>: ' + escHtml(p.architectural_action) + '</li>';
        }});
        out += '</ul>';
        if (d.patents && d.patents.length) {{
          out += '<div class="sub-sec"><b>Patent Transferi (Canlı EPO OPS + GitHub/SO)</b><ul class="dense-list">';
          d.patents.forEach(function(pt) {{
            const bdg = pt.source === "epo_ops_live_biblio"
              ? '<span class="status-badge ok" style="margin-right:6px;">EPO OPS Patent</span>'
              : (pt.source === "github_issues_live" ? '<span class="status-badge warn" style="margin-right:6px;">Birincil · GitHub</span>' : '');
            out += '<li>' + bdg + '<a href="' + escHtml(pt.url) + '" target="_blank" class="mono">' + escHtml(pt.patent_id) + '</a> — ' + escHtml(pt.title)
              + (pt.architectural_transfer ? (' <span class="muted">(' + escHtml(pt.architectural_transfer) + ')</span>') : '') + '</li>';
          }});
          out += '</ul></div>';
        }}
      }}
      box.innerHTML = out;
    }} catch (_) {{
      box.innerHTML = '<div class="muted">Hücre detayı yüklenemedi.</div>';
    }}
  }}

  function renderMaturitySvg(maturity) {{
    const stages = maturity.stages || [];
    const W = 440, H = 175;
    const padL = 36, padR = 16, padT = 18, padB = 34;
    const plotW = W - padL - padR;
    const plotH = H - padT - padB;
    const yOf = function(v) {{ return padT + plotH * (1 - Math.max(0, Math.min(1, v))); }};

    let svg = '<svg class="viz-svg" viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="Karar Olgunluğu Grafiği">';
    [0, 0.25, 0.5, 0.75, 1.0].forEach(function(tick) {{
      const y = yOf(tick).toFixed(1);
      svg += '<line x1="' + padL + '" y1="' + y + '" x2="' + (W - padR) + '" y2="' + y + '" stroke="#2a313a" stroke-width="1"/>';
      svg += '<text x="' + (padL - 5) + '" y="' + (Number(y) + 3) + '" text-anchor="end" fill="#8b949e" font-size="9.5" font-family="Consolas,monospace">' + tick.toFixed(2) + '</text>';
    }});

    const thConf = maturity.thresholds ? maturity.thresholds.min_confidence : 0.75;
    const thHitl = maturity.thresholds ? maturity.thresholds.conflict_hitl : 0.30;
    const yConf = yOf(thConf).toFixed(1);
    const yHitl = yOf(thHitl).toFixed(1);

    const step = plotW / Math.max(1, stages.length);
    const barW = Math.min(44, step * 0.56);
    stages.forEach(function(st, idx) {{
      const cx = padL + step * idx + step / 2;
      const x = (cx - barW / 2).toFixed(1);
      const y = yOf(st.coverage).toFixed(1);
      const bh = Math.max(2, (padT + plotH) - Number(y)).toFixed(1);
      const fill = maturity.is_schematic ? "#3869b8" : (st.coverage >= thConf ? "#3fb950" : (st.coverage >= thHitl ? "#4c8dff" : "#d29922"));
      svg += '<rect x="' + x + '" y="' + y + '" width="' + barW.toFixed(1) + '" height="' + bh + '" fill="' + fill + '" rx="2"/>';
      svg += '<text x="' + cx.toFixed(1) + '" y="' + (Number(y) - 4) + '" text-anchor="middle" fill="#e6edf3" font-size="9.5" font-family="Consolas,monospace">' + Number(st.coverage).toFixed(2) + '</text>';
      svg += '<text x="' + cx.toFixed(1) + '" y="' + (H - 12) + '" text-anchor="middle" fill="#8b949e" font-size="10">' + escHtml(st.label) + '</text>';
    }});

    svg += '<line x1="' + padL + '" y1="' + yConf + '" x2="' + (W - padR) + '" y2="' + yConf + '" stroke="#3fb950" stroke-width="1.2" stroke-dasharray="4 3"/>';
    svg += '<rect x="' + (W - padR - 64) + '" y="' + (Number(yConf) - 12) + '" width="62" height="11" rx="2" fill="#0f1115"/>';
    svg += '<text x="' + (W - padR - 3) + '" y="' + (Number(yConf) - 3) + '" text-anchor="end" fill="#3fb950" font-size="9" font-family="Consolas,monospace">güven ' + thConf.toFixed(2) + '</text>';
    svg += '<line x1="' + padL + '" y1="' + yHitl + '" x2="' + (W - padR) + '" y2="' + yHitl + '" stroke="#d29922" stroke-width="1.2" stroke-dasharray="4 3"/>';
    svg += '<rect x="' + (W - padR - 74) + '" y="' + (Number(yHitl) - 12) + '" width="72" height="11" rx="2" fill="#0f1115"/>';
    svg += '<text x="' + (W - padR - 3) + '" y="' + (Number(yHitl) - 3) + '" text-anchor="end" fill="#d29922" font-size="9" font-family="Consolas,monospace">çakışma ' + thHitl.toFixed(2) + '</text>';
    svg += '</svg>';
    return svg;
  }}

  function renderEvalRadarSvg(rep) {{
    const m = rep.metrics || {{}};
    const axes = [
      {{ label: "Accuracy", plotVal: m.Accuracy || 0, raw: m.Accuracy || 0 }},
      {{ label: "1-ECE", plotVal: Math.max(0, 1 - (m.ECE || 0)), raw: m.ECE || 0 }},
      {{ label: "Rejection", plotVal: m.Rejection || 0, raw: m.Rejection || 0 }},
      {{ label: "1-OrderBias", plotVal: Math.max(0, 1 - (m.OrderBias || 0)), raw: m.OrderBias || 0 }},
      {{ label: "Injection", plotVal: m.Injection || 0, raw: m.Injection || 0 }}
    ];
    const W = 320, H = 190, cx = 160, cy = 98, R = 64;
    const pt = function(idx, frac) {{
      const ang = -Math.PI / 2 + (idx * 2 * Math.PI / axes.length);
      return [cx + Math.cos(ang) * R * frac, cy + Math.sin(ang) * R * frac];
    }};

    let svg = '<svg class="viz-svg" viewBox="0 0 ' + W + ' ' + H + '" role="img" aria-label="System 1 5-Metrik Radar Karnesi">';
    [0.25, 0.5, 0.75, 1.0].forEach(function(ring) {{
      const pts = axes.map(function(_, i) {{ return pt(i, ring).map(function(n) {{ return n.toFixed(1); }}).join(","); }}).join(" ");
      svg += '<polygon points="' + pts + '" fill="none" stroke="#2a313a" stroke-width="1"/>';
    }});
    axes.forEach(function(ax, i) {{
      const pEnd = pt(i, 1.0);
      const pLbl = pt(i, 1.24);
      svg += '<line x1="' + cx + '" y1="' + cy + '" x2="' + pEnd[0].toFixed(1) + '" y2="' + pEnd[1].toFixed(1) + '" stroke="#2a313a" stroke-width="1"/>';
      svg += '<text x="' + pLbl[0].toFixed(1) + '" y="' + (pLbl[1] + 3).toFixed(1) + '" text-anchor="middle" fill="#8b949e" font-size="9.5" font-family="Consolas,monospace">' + escHtml(ax.label) + '</text>';
    }});

    const polyPts = axes.map(function(ax, i) {{
      return pt(i, Math.max(0, Math.min(1, ax.plotVal))).map(function(n) {{ return n.toFixed(1); }}).join(",");
    }}).join(" ");
    svg += '<polygon points="' + polyPts + '" fill="rgba(76,141,255,0.22)" stroke="#4c8dff" stroke-width="1.8"/>';
    axes.forEach(function(ax, i) {{
      const p = pt(i, Math.max(0, Math.min(1, ax.plotVal)));
      svg += '<circle cx="' + p[0].toFixed(1) + '" cy="' + p[1].toFixed(1) + '" r="3" fill="#4c8dff"/>';
    }});
    svg += '</svg>';
    return svg;
  }}

  async function loadEvalViz() {{
    evalVizLoaded = true;
    try {{
      const resp = await fetch("/api/eval_viz", {{ cache: "no-store" }});
      const data = await resp.json();
      if (!resp.ok) return;

      const mat = data.maturity;
      if (mat) {{
        document.getElementById("maturity-mode-badge").textContent = mat.is_schematic ? "şematik" : "canlı kanıt";
        document.getElementById("maturity-subtitle").textContent = mat.subtitle || "";
        document.getElementById("maturity-svg-host").innerHTML = renderMaturitySvg(mat);
        const notes = (mat.stages || []).map(function(s) {{
          return "<b>" + escHtml(s.label) + ":</b> " + escHtml(s.detail);
        }}).join(" · ");
        document.getElementById("maturity-stage-notes").innerHTML = notes;
      }}

      const radarCard = document.getElementById("eval-radar-card");
      const rep = data.eval_report;
      if (rep && radarCard) {{
        radarCard.style.display = "block";
        document.getElementById("eval-runs-badge").textContent = rep.total_runs + " canlı koşu";
        document.getElementById("eval-radar-subtitle").textContent = "Mod: " + rep.execution_mode + " · Composite: " + Number(rep.composite_score).toFixed(4);
        document.getElementById("eval-radar-svg-host").innerHTML = renderEvalRadarSvg(rep);
        const m = rep.metrics || {{}};
        const rows = [
          ["Accuracy", m.Accuracy],
          ["ECE (CalibrationError)", m.ECE],
          ["Rejection", m.Rejection],
          ["OrderBias", m.OrderBias],
          ["Injection", m.Injection]
        ];
        document.getElementById("eval-metric-tbody").innerHTML = rows.map(function(r) {{
          return "<tr><td>" + escHtml(r[0]) + "</td><td>" + Number(r[1]).toFixed(4) + "</td></tr>";
        }}).join("");
      }} else if (radarCard) {{
        radarCard.style.display = "none";
      }}
    }} catch (_) {{
      // Keep UI resilient
    }}
  }}

  // Initialize Explorer & auto-open first changed file in current branch
  updateStaleNotice();
  loadBranchTree(currentOpenBranch, true);
</script>
</body>
</html>"""
            encoded = body.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store, max-age=0")
            self.send_header("Pragma", "no-cache")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

        def do_POST(self) -> None:  # noqa: N802
            nonlocal active_repo
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8")
            form = urllib.parse.parse_qs(raw)

            if self.path == "/select_scenario":
                sc_id = form.get("scenario_id", [""])[0].strip()
                for sc in _load_demo_scenarios():
                    if sc.get("id") == sc_id:
                        active_repo = Path(sc["path"]).resolve()
                        last_preview.clear()
                        last_form_state["task_summary"] = str(sc.get("task_summary") or _default_summary_for_repo(active_repo))
                        _save_last_repo_config(active_repo)
                        break
            elif self.path == "/select_repo":
                picked = _pick_folder_native(active_repo)
                if picked is not None and picked.exists():
                    active_repo = picked
                    last_preview.clear()
                    last_form_state["task_summary"] = _default_summary_for_repo(active_repo)
                    _save_last_repo_config(active_repo)
            elif self.path == "/clone_github_repo":
                gh_url = form.get("github_url", [""])[0].strip()
                cloned = _clone_or_sync_github_repo(gh_url) if gh_url else None
                if cloned is not None and cloned.exists():
                    active_repo = cloned
                    last_preview.clear()
                    last_form_state["task_summary"] = f"GitHub PR / dal birleşik yetki ve sözleşme taraması ({cloned.name})"
                    _save_last_repo_config(active_repo)
            elif self.path == "/init_empty_repo":
                if not (active_repo / ".git").exists():
                    _init_two_ide_sandbox(active_repo)
                    last_preview.clear()
                    _save_last_repo_config(active_repo)
            elif self.path == "/analyze_git":
                repo_p = form.get("repo_path", [str(active_repo)])[0].strip()
                cand_b = form.get("candidate_branch", [""])[0].strip()
                summary = form.get("task_summary", [last_form_state["task_summary"]])[0].strip()
                budget_str = form.get("budget_remaining", ["5.00"])[0].strip() or "5.00"
                budget = float(budget_str)
                last_form_state["task_summary"] = summary
                last_form_state["budget_remaining"] = budget_str

                pipeline_res = run_real_repo_preflight(
                    repo_path=repo_p,
                    candidate_branch=cand_b,
                    task_summary=summary,
                    budget_remaining_usd=budget,
                    ratchet_policy=manager.ratchet.load(),
                )
                last_preview.clear()
                last_preview.update(pipeline_res)
                last_preview["_ui_scanned_at"] = datetime.now().strftime("%H:%M:%S")
                manager.enqueue_from_gate(pipeline_res["gate_result"])
            elif self.path == "/analyze":
                state = {
                    "repo_id": "enesgadis/gadagent-demo",
                    "branch": "main",
                    "task_id": f"UI-{uuid.uuid4().hex[:4].upper()}",
                    "task_summary": form.get("task_summary", [""])[0],
                    "task_domain": form.get("task_domain", ["brand_design"])[0],
                    "requested_task_paths": [],
                    "locked_paths": [],
                    "active_agents": [],
                    "budget_remaining_usd": 10.0,
                    "estimated_task_cost_usd": 0.2,
                    "state_timestamp": datetime.now(timezone.utc).isoformat(),
                }
                gate_res = run_preflight_gate(
                    state,
                    log_path=base_dir / "real_repo_eval_logs.jsonl",
                    patent_hook=scanner,
                    ratchet_policy=manager.ratchet.load(),
                    scenario_id="WEB_APORIA_TEST",
                )
                last_preview.clear()
                last_preview.update(
                    {
                        "gate_result": gate_res,
                        "_ui_scanned_at": datetime.now().strftime("%H:%M:%S"),
                    }
                )
            elif self.path == "/decide":
                ticket_id = form.get("ticket_id", [""])[0]
                action = form.get("action", ["REJECT_TASK"])[0]
                notes = form.get("notes", [""])[0]
                try:
                    manager.submit_decision(
                        ticket_id=ticket_id,
                        reviewer="enes-gadis-tech-lead",
                        action=action,
                        notes=notes,
                    )
                except (KeyError, ValueError):
                    pass
            else:
                self.send_error(404)
                return

            self.send_response(303)
            self.send_header("Location", "/")
            self.end_headers()

    return HTTPServer((host, port), HitlHandler)


def main() -> int:
    parser = argparse.ArgumentParser(description="GADAgent-Gate Tech Lead HITL Interface")
    parser.add_argument("--cli", action="store_true", help="Run interactive CLI review")
    parser.add_argument("--web", action="store_true", help="Run local HTTP Tech Lead dashboard")
    parser.add_argument("--port", type=int, default=8765, help="HTTP port for --web")
    parser.add_argument("--repo", default=None, help="Optional Git repository path for --web")
    args = parser.parse_args()

    base = Path(__file__).resolve().parent
    manager = HitlManager(
        queue_path=base / "hitl_queue.jsonl",
        decisions_path=base / "hitl_decisions.jsonl",
        ratchet_path=base / "ratchet_policy.json",
    )

    if args.web:
        server = create_web_server(manager, port=args.port, repo_path=args.repo)
        print(f"GADAgent-Gate paneli hazır: http://127.0.0.1:{args.port}")
        server.serve_forever()
        return 0

    run_cli_review(manager)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
