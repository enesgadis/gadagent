"""Production GADAgent-Gate Web UI & CLI: Real Git + AST Call-Graph + TRIZ + CPC Patents + HITL.

Supports BOTH:
1. Real Git Repository Branch Analysis (`git merge-tree --write-tree` + Python `ast` call-graph + real $/task cost)
2. Free-text / custom metadata "Sohbetten Form Kurulumu" ("Sağda yazdım, solda değişti")
3. Tech Lead HITL Approval Queue + Monotonic Karpathy Ratchet Loop

Zero third-party dependencies (Python stdlib only).
"""

from __future__ import annotations

import argparse
import html
import json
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
from jev_harness import CONFLICT_HITL_THRESHOLD, run_preflight_gate
from patent_scanner import LivePatentScanner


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


class RatchetPolicyStore:
    """Monotonic fail-closed Ratchet Loop policy store."""

    def __init__(self, policy_path: str | Path = "ratchet_policy.json") -> None:
        self.policy_path = Path(policy_path)

    def load(self) -> dict[str, Any]:
        if not self.policy_path.exists():
            return {
                "schema_version": "1.0",
                "conflict_hitl_threshold": CONFLICT_HITL_THRESHOLD,
                "persistent_hotspot_paths": [],
                "ratchet_events": 0,
                "telemetry": {
                    "tasks_completed": 0,
                    "conflicts_prevented": 0,
                    "post_hoc_conflicts": 0,
                    "total_actual_cost_usd": 0.0,
                    "avg_usd_per_task": 0.0,
                },
            }
        return json.loads(self.policy_path.read_text(encoding="utf-8"))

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
            raise ValueError(f"Invalid HITL action '{action}'. Must be one of {VALID_HITL_ACTIONS}")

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
            "execution_authorized": action in ("APPROVE_WITH_TRIZ", "APPROVE_SEQUENTIAL_QUEUE"),
        }
        self._append_jsonl(self.decisions_path, record)
        return record


def run_cli_review(manager: HitlManager, reviewer: str = "tech-lead") -> None:
    pending = manager.list_pending_tickets()
    if not pending:
        print("Bekleyen HITL onay bileti yok.")
        return
    for t in pending:
        print("\n" + "=" * 72)
        print(f"Ticket: {t['ticket_id']} | Task: {t['task_id']} | Gate: {t['gate_decision']}")
        print(f"Summary: {t['task_summary']}")
        print("Aksiyonlar: [1] APPROVE_WITH_TRIZ  [2] APPROVE_SEQUENTIAL_QUEUE  [3] REJECT_TASK  [4] REQUEST_CLARIFICATION")
        choice = input("Seçim (1-4): ").strip()
        action = {
            "1": "APPROVE_WITH_TRIZ",
            "2": "APPROVE_SEQUENTIAL_QUEUE",
            "3": "REJECT_TASK",
            "4": "REQUEST_CLARIFICATION",
        }.get(choice, "REJECT_TASK")
        note = input("Tech Lead notu: ").strip()
        manager.submit_decision(ticket_id=t["ticket_id"], reviewer=reviewer, action=action, notes=note)


def create_web_server(manager: HitlManager, host: str = "127.0.0.1", port: int = 8765) -> HTTPServer:
    """Production Web Dashboard: Real Git + AST Call-Graph + $/task Economy + TRIZ + CPC Patents + HITL."""
    from repo_preflight_pipeline import run_real_repo_preflight

    base_dir = manager.queue_path.parent
    default_repo = base_dir / "sample_billing_repo"
    scanner = LivePatentScanner(allow_live_network=True)
    last_preview: dict[str, Any] = {}

    class HitlHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A003
            return

        def do_GET(self) -> None:  # noqa: N802
            pending = manager.list_pending_tickets()
            policy = manager.ratchet.load()

            branch_options_html = ""
            active_agents_info = "Henüz örnek repo oluşturulmadı (`python faz2/demo_real_git_mvp.py` çalıştırın)."
            if (default_repo / ".git").exists():
                ginfo = inspect_git_repo(default_repo)
                agents = [b["branch"] for b in ginfo["active_agent_branches"] if b["branch"].startswith("agent-")]
                cands = [b["branch"] for b in ginfo["active_agent_branches"] if not b["branch"].startswith("agent-")]
                active_agents_info = f"Aktif Ajan Dalları: {', '.join(agents) or 'Yok'}"
                for cb in (cands or [b["branch"] for b in ginfo["active_agent_branches"]]):
                    branch_options_html += f"<option value='{html.escape(cb)}'>{html.escape(cb)}</option>"

            preview_html = "<div class='card muted'>Sağdaki <b>Gerçek Git Reposu & AST Analizi</b> kutusundan bir dal seçip tıkladığınızda; <code>git merge-tree --write-tree</code>, Python <code>ast</code> çapraz-dosya imza kontrolü, gerçek <code>$/task</code> token tasarrufu, TRIZ 39×39 ve CPC patent tasarım transferleri burada canlı açılır.</div>"
            if last_preview:
                res = last_preview["gate_result"]
                ast_box = last_preview.get("ast_and_merge_tree")
                ce = last_preview.get("cost_economy")
                tr = res.get("triz_resolution") or {}
                cqs = res.get("clarifying_questions") or []

                ast_html = ""
                if ast_box:
                    seg = ast_box["triz_segmentation_unlocked_files"]
                    sem = ast_box["cross_file_semantic_breaks"]
                    hard = ast_box["hard_conflicts"]
                    ast_rows = []
                    if seg:
                        ast_rows.append(f"<li style='color:#4ade80;'><b>TRIZ #1 AST Bölümleme Başarılı:</b> Aynı dosya (<code>{html.escape(', '.join(seg))}</code>) üzerinde farklı fonksiyonlar + temiz 3-yönlü <code>git merge-tree</code> doğrulandı → Paralel kilit açıldı!</li>")
                    for b in sem:
                        ast_rows.append(f"<li style='color:#f87171;'><b>Çapraz-Dosya Semantik İmza Kırılması Yakalandı:</b> <code>{html.escape(b['caller_file'])}:{b['caller_line']}</code> içindeki <code>{html.escape(b['symbol'])}</code> çağrısı ({b['caller_passed_positional']} argüman), diğer ajanın yeni imzasıyla (<code>{html.escape(b['new_contract'])}</code>) uyumsuz!</li>")
                    for hc in hard:
                        ast_rows.append(f"<li style='color:#f87171;'><b>3-Yönlü Git Merge-Tree & Sembol Çakışması ({html.escape(hc['against_branch'])}):</b> Dosyalar=<code>{html.escape(str(hc['merge_tree_conflicts']))}</code> | Semboller=<code>{html.escape(str(hc['same_symbol_collisions']))}</code></li>")
                    if ce:
                        ast_rows.append(f"<li><b>Gerçek Token & $/task Ekonomisi:</b> {ce['estimated_input_tokens']} in / {ce['estimated_output_tokens']} out token ({ce['ast_node_count']} AST düğümü) → Frontier Baseline: <code>${ce['baseline_unrouted_usd']:.5f}</code> vs GADAgent-Gate: <code>${ce['gadagent_actual_usd']:.6f}</code> (<b>Tasarruf: %{ce['savings_percent']}</b>)</li>")
                    ast_html = "<h4>Deterministik Git Merge-Tree + Python AST + Maliyet Analizi</h4><ul>" + "".join(ast_rows) + "</ul>"

                principles_li = "".join(
                    f"<li><b>#{p['id']} {html.escape(p['name_tr'])}</b>: {html.escape(p['architectural_action'])}</li>"
                    for p in tr.get("principles", [])
                )
                patents_li = "".join(
                    f"<li><a href='{html.escape(pat['url'])}' target='_blank'><b>{html.escape(pat['patent_id'])}</b></a> ({html.escape(pat.get('source',''))}) — {html.escape(pat['title'])}<br/><span style='color:#93c5fd;font-size:13px;'>↳ {html.escape(pat.get('architectural_transfer',''))}</span></li>"
                    for pat in (tr.get("patent_hook_result") or {}).get("matches", [])[:4]
                )
                cq_html = "".join(f"<li>{html.escape(q)}</li>" for q in cqs)
                badge_cls = "ok" if res["decision"] == "AUTO_ROUTE_PARALLEL_SMALL_MODEL" else "badge"
                preview_html = f"""
                <div class='card highlight'>
                  <h3>Canlı Kapı Kararı: <span class='{badge_cls}'>{html.escape(res['decision'])}</span></h3>
                  <p><b>System 1 Modu:</b> <code>{html.escape(res['execution_mode'])}</code> | <b>Bayraklar:</b> <code>{html.escape(', '.join(res['failure_flags']) or 'Yok (Temiz Paralel)')}</code></p>
                  {ast_html}
                  {'<h4>Anlama Katmanı — Netleştirici Sorular (Aporia)</h4><ul>' + cq_html + '</ul>' if cq_html else ''}
                  {'<h4>Deterministik Altshuller TRIZ 39×39 İlkeleri</h4><ul>' + principles_li + '</ul>' if principles_li else ''}
                  {'<h4>CPC Filtreli Patentler & Mimari Tasarım Transferi</h4><ul>' + patents_li + '</ul>' if patents_li else ''}
                </div>
                """

            cards: list[str] = []
            for t in reversed(pending):
                tr = t.get("triz_resolution") or {}
                principles_html = "".join(
                    f"<li><b>#{p['id']} {html.escape(p['name_tr'])}</b>: {html.escape(p['architectural_action'])}</li>"
                    for p in tr.get("principles", [])[:2]
                )
                cards.append(
                    f"""
                    <div class='card'>
                      <h4>{html.escape(t['ticket_id'])} · {html.escape(t['task_id'])} <span class='badge'>{html.escape(t['gate_decision'])}</span></h4>
                      <p><b>Görev:</b> {html.escape(t['task_summary'])}</p>
                      {'<ul>' + principles_html + '</ul>' if principles_html else ''}
                      <form method='POST' action='/decide'>
                        <input type='hidden' name='ticket_id' value='{html.escape(t['ticket_id'])}'/>
                        <input type='text' name='notes' placeholder='Tech Lead imzası / notu...' style='width:50%;padding:6px;'/>
                        <button name='action' value='APPROVE_WITH_TRIZ'>TRIZ Worktree ile Onayla</button>
                        <button name='action' value='APPROVE_SEQUENTIAL_QUEUE'>Sıraya Al</button>
                        <button name='action' value='REJECT_TASK' class='danger'>Reddet</button>
                      </form>
                    </div>
                    """
                )

            body = f"""<!doctype html>
<html lang="tr"><head><meta charset="utf-8"><title>GADAgent-Gate · Git + AST + System 1 + TRIZ + HITL</title>
<style>
  body {{ font-family: system-ui, sans-serif; max-width: 1240px; margin: 18px auto; padding: 0 16px; background: #0f172a; color: #e2e8f0; }}
  .grid {{ display: grid; grid-template-columns: 1.4fr 1fr; gap: 20px; align-items: start; }}
  .card {{ background: #1e293b; border: 1px solid #334155; border-radius: 10px; padding: 16px; margin-bottom: 16px; }}
  .highlight {{ border-color: #3b82f6; }}
  .muted {{ color: #94a3b8; }}
  .badge {{ background: #b91c1c; color: #fff; font-size: 12px; padding: 3px 8px; border-radius: 6px; }}
  .ok {{ background: #15803d; color: #fff; font-size: 12px; padding: 3px 8px; border-radius: 6px; }}
  input, textarea, select {{ width: 100%; box-sizing: border-box; margin: 5px 0 11px; padding: 8px; border-radius: 6px; border: 1px solid #475569; background: #0f172a; color: #f8fafc; }}
  button {{ background: #2563eb; color: #fff; border: none; padding: 8px 12px; border-radius: 6px; cursor: pointer; margin-right: 6px; }}
  button.green {{ background: #059669; }}
  button.danger {{ background: #dc2626; }}
  a {{ color: #60a5fa; }}
  code {{ background: #0f172a; padding: 2px 6px; border-radius: 4px; word-break: break-word; }}
  li {{ margin-bottom: 6px; }}
</style></head><body>
<h2>GADAgent-Gate · Gerçek Git + Python AST + System 1 + TRIZ 39×39 + CPC Patent Kapısı</h2>
<p>Ratchet Eşiği: <code>{policy['conflict_hitl_threshold']}</code> | Kalıcı Hotspot: <code>{len(policy['persistent_hotspot_paths'])}</code> | {html.escape(active_agents_info)}</p>
<div class="grid">
  <div>
    <h3>Sol Panel — Canlı Git/AST, TRIZ, CPC Patent Transferi & Onay Kuyruğu</h3>
    {preview_html}
    <h3>Bekleyen Tech Lead HITL Onay Kuyruğu ({len(pending)})</h3>
    {''.join(cards) if cards else '<div class="card muted">Bekleyen HITL bileti yok.</div>'}
  </div>
  <div>
    <div class="card" style="border-color:#059669;">
      <h3>1. Gerçek Git Reposu & AST Semantik Çakışma Analizi</h3>
      <form method="POST" action="/analyze_git">
        <label>Yerel Git Repo Yolu:</label>
        <input name="repo_path" value="{html.escape(str(default_repo))}"/>
        <label>Test Edilecek Aday Ajan Dalı (Branch):</label>
        <select name="candidate_branch">{branch_options_html or '<option value="cand-2/express-checkout">cand-2/express-checkout</option>'}</select>
        <label>Ajan Görev Özeti:</label>
        <input name="task_summary" value="Analyze candidate branch against active concurrent agent branches"/>
        <label>Kalan Takım Bütçesi ($):</label>
        <input name="budget_remaining" value="5.00"/>
        <button type="submit" class="green" style="width:100%;padding:10px;font-weight:bold;">Gerçek Git + Merge-Tree + AST + Jev ile Canlı Tara →</button>
      </form>
    </div>
    <div class="card">
      <h3>2. Serbest Metin / Kapsam Dışı (Aporia) Testi</h3>
      <form method="POST" action="/analyze">
        <label>Serbest Metin Talep:</label>
        <textarea name="task_summary" rows="2">Yeni ürün lansmanı için kurumsal marka ve minimal logo tasarla</textarea>
        <label>Alan:</label>
        <select name="task_domain">
          <option value="brand_design">brand_design (kapsam dışı other_none testi)</option>
          <option value="software_engineering">software_engineering</option>
        </select>
        <button type="submit" style="width:100%;padding:9px;">Serbest Metin Kapısını Test Et →</button>
      </form>
    </div>
  </div>
</div>
</body></html>"""
            encoded = body.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

        def do_POST(self) -> None:  # noqa: N802
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8")
            form = urllib.parse.parse_qs(raw)

            if self.path == "/analyze_git":
                repo_p = form.get("repo_path", [str(default_repo)])[0].strip()
                cand_b = form.get("candidate_branch", [""])[0].strip()
                summary = form.get("task_summary", ["Analyze git branch"])[0].strip()
                budget = float(form.get("budget_remaining", ["5.0"])[0] or 5.0)
                pipeline_res = run_real_repo_preflight(
                    repo_path=repo_p,
                    candidate_branch=cand_b,
                    task_summary=summary,
                    budget_remaining_usd=budget,
                    ratchet_policy=manager.ratchet.load(),
                )
                last_preview.clear()
                last_preview.update(pipeline_res)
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
                last_preview.update({"gate_result": gate_res})
                manager.enqueue_from_gate(gate_res)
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
    args = parser.parse_args()

    base = Path(__file__).resolve().parent
    manager = HitlManager(
        queue_path=base / "hitl_queue.jsonl",
        decisions_path=base / "hitl_decisions.jsonl",
        ratchet_path=base / "ratchet_policy.json",
    )

    if args.web:
        server = create_web_server(manager, port=args.port)
        print(f"GADAgent-Gate paneli hazır: http://127.0.0.1:{args.port}")
        server.serve_forever()
        return 0

    run_cli_review(manager)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
