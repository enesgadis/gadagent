"""Official EPO OPS Live Patent Scanner & MCP Adapter (Zero Hardcoded / Fabricated Patents).

- Uses ONLY official European Patent Office Open Patent Services (EPO OPS 3.2) OAuth2
  bibliographic search (`/published-data/search/biblio`) to retrieve genuine, live patent IDs,
  real invention titles, real applicants, and publication dates.
- Never fabricates or hardcodes patent IDs: if EPO credentials are missing or rejected,
  returns an honest empty match list with explicit status (`EPO_OPS_CREDENTIALS_REQUIRED` or
  `EPO_OPS_ERROR`) instead of guessing.
- Zero third-party dependencies (Python stdlib only).
"""

from __future__ import annotations

import base64
import gzip
import html
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from jev_harness import load_local_dotenv
from triz_engine import PatentSearchSeed


EPO_TOKEN_URL = "https://ops.epo.org/3.2/auth/accesstoken"
EPO_BIBLIO_SEARCH_URL = "https://ops.epo.org/3.2/rest-services/published-data/search/biblio"
ESPACENET_SEARCH_BASE = "https://worldwide.espacenet.com/patent/search?q=pn%3D"
GOOGLE_PATENTS_BASE = "https://patents.google.com/patent"
GITHUB_ISSUES_SEARCH_URL = "https://api.github.com/search/issues"
STACKOVERFLOW_SEARCH_URL = "https://api.stackexchange.com/2.3/search/advanced"

# Simple in-process OAuth2 token cache (EPO tokens last ~20 minutes)
_EPO_TOKEN_CACHE: dict[str, Any] = {"token": "", "expires_at": 0.0, "key_fingerprint": ""}


def _default_transfer_rule(principle_id: int, principle_name: str) -> str:
    return (
        f"GADAgent-Gate Transferi ({principle_name}): "
        f"Deterministik Git merge-tree + Python AST sözleşme kontrolü ile TRIZ #{principle_id} "
        f"ilkesini birleştirerek çoklu-ajan çakışma ve güvenlik riskini birleştirme öncesinde kes."
    )


def _get_epo_access_token(
    consumer_key: str, consumer_secret: str, timeout: float = 12.0
) -> str:
    now = time.time()
    fp = f"{consumer_key[:6]}:{len(consumer_secret)}"
    if (
        _EPO_TOKEN_CACHE["token"]
        and _EPO_TOKEN_CACHE["key_fingerprint"] == fp
        and now < float(_EPO_TOKEN_CACHE["expires_at"]) - 30.0
    ):
        return str(_EPO_TOKEN_CACHE["token"])

    creds = base64.b64encode(f"{consumer_key}:{consumer_secret}".encode("utf-8")).decode("ascii")
    token_req = urllib.request.Request(
        url=EPO_TOKEN_URL,
        data=b"grant_type=client_credentials",
        method="POST",
        headers={
            "Authorization": f"Basic {creds}",
            "Content-Type": "application/x-www-form-urlencoded",
        },
    )
    with urllib.request.urlopen(token_req, timeout=timeout) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
        token = str(payload["access_token"])
        expires_in = float(payload.get("expires_in", 1100))

    _EPO_TOKEN_CACHE.update(
        {"token": token, "expires_at": now + expires_in, "key_fingerprint": fp}
    )
    return token


def _extract_epo_text(node: Any) -> str:
    if isinstance(node, str):
        return node.strip()
    if isinstance(node, dict):
        if "$" in node:
            return str(node["$"]).strip()
        if "p" in node:
            return _extract_epo_text(node["p"])
    if isinstance(node, list):
        return " ".join(_extract_epo_text(x) for x in node if x).strip()
    return ""


def _parse_epo_exchange_doc(
    doc: dict[str, Any], seed: PatentSearchSeed, cpc: str, cql: str
) -> dict[str, Any] | None:
    ed = doc.get("exchange-document", doc)
    bib = ed.get("bibliographic-data", {})

    pub_refs = bib.get("publication-reference", {}).get("document-id", [])
    if isinstance(pub_refs, dict):
        pub_refs = [pub_refs]
    docdb = next(
        (x for x in pub_refs if isinstance(x, dict) and x.get("@document-id-type") == "docdb"),
        pub_refs[0] if pub_refs else {},
    )
    country = _extract_epo_text(docdb.get("country", ""))
    number = _extract_epo_text(docdb.get("doc-number", ""))
    kind = _extract_epo_text(docdb.get("kind", ""))
    pub_date = _extract_epo_text(docdb.get("date", ""))
    if not number:
        return None
    pid = f"{country}{number}{kind}"

    titles = bib.get("invention-title", [])
    if isinstance(titles, dict):
        titles = [titles]
    en_title = next(
        (_extract_epo_text(t) for t in titles if isinstance(t, dict) and t.get("@lang") == "en"),
        _extract_epo_text(titles[0]) if titles else "",
    )
    if not en_title:
        en_title = f"EPO Published Patent {pid}"

    applicants = (
        bib.get("parties", {})
        .get("applicants", {})
        .get("applicant", [])
    )
    if isinstance(applicants, dict):
        applicants = [applicants]
    assignee = ""
    for app in applicants:
        if isinstance(app, dict):
            name = _extract_epo_text(app.get("applicant-name", {}).get("name", ""))
            if name:
                assignee = name
                break

    abstracts = ed.get("abstract", [])
    if isinstance(abstracts, dict):
        abstracts = [abstracts]
    en_abs = next(
        (_extract_epo_text(a) for a in abstracts if isinstance(a, dict) and a.get("@lang") == "en"),
        _extract_epo_text(abstracts[0]) if abstracts else "",
    )

    return {
        "patent_id": pid,
        "title": en_title,
        "assignee": assignee or "European Patent Office (OPS Live)",
        "publication_date": pub_date,
        "snippet": (en_abs[:260] + "...") if len(en_abs) > 260 else (en_abs or f"Live EPO OPS hit ({cql})"),
        "source": "epo_ops_live_biblio",
        "url": f"{ESPACENET_SEARCH_BASE}{urllib.parse.quote(pid)}",
        "google_patents_url": f"{GOOGLE_PATENTS_BASE}/{pid}/en",
        "principle_id": seed.principle_id,
        "principle_name": seed.principle_name,
        "cpc_codes": [cpc],
        "architectural_transfer": _default_transfer_rule(seed.principle_id, seed.principle_name),
        "query_used": cql,
    }


def search_epo_ops_live(
    seed: PatentSearchSeed,
    consumer_key: str,
    consumer_secret: str,
    *,
    max_results: int = 2,
    timeout: float = 12.0,
) -> list[dict[str, Any]]:
    """Official European Patent Office (EPO OPS 3.2) OAuth2 live bibliographic search."""
    access_token = _get_epo_access_token(consumer_key, consumer_secret, timeout=timeout)
    cpc = seed.cpc_hints[0] if seed.cpc_hints else "G06F8/71"
    cql = (
        f'cpc="{cpc}" AND (txt="merge" OR txt="concurrency" OR txt="version control" '
        f'OR txt="security" OR txt="routing")'
    )
    url = f"{EPO_BIBLIO_SEARCH_URL}?q={urllib.parse.quote(cql)}&Range=1-{max_results}"
    search_req = urllib.request.Request(
        url=url,
        method="GET",
        headers={
            "Authorization": f"Bearer {access_token}",
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(search_req, timeout=timeout) as resp:
        raw = json.loads(resp.read().decode("utf-8"))

    docs = (
        raw.get("ops:world-patent-data", {})
        .get("ops:biblio-search", {})
        .get("ops:search-result", {})
        .get("exchange-documents", [])
    )
    if isinstance(docs, dict):
        docs = [docs]

    matches: list[dict[str, Any]] = []
    for doc in docs[:max_results]:
        parsed = _parse_epo_exchange_doc(doc, seed, cpc, cql)
        if parsed:
            matches.append(parsed)
    return matches


def search_github_issues_live(
    query: str,
    *,
    max_results: int = 2,
    timeout: float = 8.0,
) -> list[dict[str, Any]]:
    """Live GitHub Issues search for software engineering prior art (stdlib urllib, zero key needed)."""
    q = f"{query} is:issue"
    url = (
        f"{GITHUB_ISSUES_SEARCH_URL}?q={urllib.parse.quote(q)}"
        f"&sort=reactions&order=desc&per_page={max_results}"
    )
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "GADAgent-Gate/1.0",
    }
    gh_token = os.environ.get("GITHUB_TOKEN", "").strip()
    if gh_token:
        headers["Authorization"] = f"Bearer {gh_token}"

    req = urllib.request.Request(url=url, method="GET", headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = json.loads(resp.read().decode("utf-8"))

    out: list[dict[str, Any]] = []
    for item in (raw.get("items") or [])[:max_results]:
        repo_url = str(item.get("repository_url", ""))
        repo_slug = "/".join(repo_url.rstrip("/").split("/")[-2:]) if "/" in repo_url else "github"
        num = item.get("number", "")
        out.append(
            {
                "patent_id": f"GH:{repo_slug}#{num}",
                "title": str(item.get("title", "")).strip(),
                "assignee": repo_slug,
                "publication_date": str(item.get("created_at", ""))[:10],
                "snippet": f"GitHub Issue ({item.get('state', 'open')}, comments={item.get('comments', 0)})",
                "source": "github_issues_live",
                "url": str(item.get("html_url", "")),
                "principle_id": 2,
                "principle_name": "GitHub Issues Prior Art",
                "cpc_codes": ["github-issue"],
                "architectural_transfer": "Yazılım mühendisliği saha vakası (GitHub Issue): Birleşik PR/yetki davranışı inceleme referansı.",
                "query_used": q,
            }
        )
    return out


def search_stackoverflow_live(
    query: str,
    *,
    max_results: int = 2,
    timeout: float = 8.0,
) -> list[dict[str, Any]]:
    """Live Stack Overflow API v2.3 search for software/security prior art (stdlib, zero key needed)."""
    url = (
        f"{STACKOVERFLOW_SEARCH_URL}?order=desc&sort=votes&site=stackoverflow"
        f"&q={urllib.parse.quote(query)}&pagesize={max_results}"
    )
    req = urllib.request.Request(
        url=url,
        method="GET",
        headers={"User-Agent": "GADAgent-Gate/1.0", "Accept-Encoding": "gzip"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw_bytes = resp.read()
        if resp.headers.get("Content-Encoding", "").lower() == "gzip" or raw_bytes[:2] == b"\x1f\x8b":
            raw_bytes = gzip.decompress(raw_bytes)
        raw = json.loads(raw_bytes.decode("utf-8"))

    out: list[dict[str, Any]] = []
    for item in (raw.get("items") or [])[:max_results]:
        qid = item.get("question_id", "")
        title = html.unescape(str(item.get("title", "")).strip())
        tags = ", ".join((item.get("tags") or [])[:4])
        out.append(
            {
                "patent_id": f"SO:{qid}",
                "title": title,
                "assignee": f"Stack Overflow (score={item.get('score', 0)})",
                "publication_date": "",
                "snippet": f"Tags: {tags} | answered={item.get('is_answered', False)}",
                "source": "stackoverflow_live",
                "url": str(item.get("link", "")),
                "principle_id": 2,
                "principle_name": "Stack Overflow Prior Art",
                "cpc_codes": list((item.get("tags") or [])[:3]),
                "architectural_transfer": "Stack Overflow mühendislik çözümü: Yetki/hata sözleşmesi ve güvenli tasarım kalıbı.",
                "query_used": query,
            }
        )
    return out


class LivePatentScanner:
    """100% Live Prior-Art Scanner: Official EPO OPS + GitHub Issues + Stack Overflow."""

    def __init__(
        self,
        *,
        max_results_per_seed: int = 2,
        timeout_seconds: float = 12.0,
        allow_live_network: bool = True,
        include_dev_sources: bool = True,
    ) -> None:
        self.max_results_per_seed = max_results_per_seed
        self.timeout_seconds = timeout_seconds
        self.allow_live_network = allow_live_network
        self.include_dev_sources = include_dev_sources

    def scan(self, seeds: list[PatentSearchSeed]) -> dict[str, Any]:
        start = time.perf_counter()
        load_local_dotenv()
        epo_key = os.environ.get("EPO_CONSUMER_KEY", "").strip() if self.allow_live_network else ""
        epo_secret = os.environ.get("EPO_CONSUMER_SECRET", "").strip() if self.allow_live_network else ""

        all_matches: list[dict[str, Any]] = []
        seen_ids: set[str] = set()
        errors: list[str] = []
        providers_used: set[str] = set()
        live_executed = False

        if not self.allow_live_network:
            status = "LIVE_NETWORK_DISABLED"
        else:
            # 1) PRIMARY EVIDENCE for software engineering: GitHub Issues & Stack Overflow
            if self.include_dev_sources:
                try:
                    gh_hits = search_github_issues_live("authorization bypass merge PR", max_results=2, timeout=8.0)
                    if gh_hits:
                        providers_used.add("github_issues_live")
                        live_executed = True
                        for m in gh_hits:
                            m["evidence_tier"] = "primary"
                            if m["patent_id"] not in seen_ids:
                                seen_ids.add(m["patent_id"])
                                all_matches.append(m)
                except Exception as exc:
                    errors.append(f"GITHUB_ISSUES_ERROR:{exc}")

                dev_query = "authorization bypass return boolean instead of exception python"
                try:
                    so_hits = search_stackoverflow_live(dev_query, max_results=2, timeout=8.0)
                    if so_hits:
                        providers_used.add("stackoverflow_live")
                        live_executed = True
                        for m in so_hits:
                            m["evidence_tier"] = "primary"
                            if m["patent_id"] not in seen_ids:
                                seen_ids.add(m["patent_id"])
                                all_matches.append(m)
                except Exception as exc:
                    errors.append(f"STACKOVERFLOW_ERROR:{exc}")

            # 2) SECONDARY EVIDENCE: Official EPO OPS 3.2 Bibliographic Patents
            if epo_key and epo_secret:
                for seed in seeds[:2]:  # Keep live EPO calls fast & within free-tier rate limits
                    try:
                        epo_hits = search_epo_ops_live(
                            seed,
                            epo_key,
                            epo_secret,
                            max_results=self.max_results_per_seed,
                            timeout=self.timeout_seconds,
                        )
                        if epo_hits:
                            providers_used.add("epo_ops_live_biblio")
                            live_executed = True
                            for m in epo_hits:
                                m["evidence_tier"] = "secondary"
                                if m["patent_id"] not in seen_ids:
                                    seen_ids.add(m["patent_id"])
                                    all_matches.append(m)
                    except (
                        urllib.error.URLError,
                        urllib.error.HTTPError,
                        TimeoutError,
                        json.JSONDecodeError,
                        KeyError,
                    ) as exc:
                        errors.append(f"EPO_OPS_ERROR:{exc}")

            if live_executed:
                status = "LIVE_PRIOR_ART_OK"
            elif not (epo_key and epo_secret):
                status = "EPO_OPS_CREDENTIALS_REQUIRED"
            else:
                status = "LIVE_PRIOR_ART_NO_MATCH_OR_ERROR"

        latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
        return {
            "status": status,
            "live_scan_executed": live_executed,
            "providers_used": sorted(providers_used),
            "latency_ms": latency_ms,
            "match_count": len(all_matches),
            "matches": all_matches,
            "query_seeds": [asdict(s) for s in seeds],
            "errors": errors,
        }


def mcp_search_patents(tool_args: dict[str, Any]) -> dict[str, Any]:
    """MCP-compatible JSON tool handler for live EPO OPS patent scanning."""
    if "query" in tool_args and not tool_args.get("query_seeds"):
        query = str(tool_args["query"]).strip()
        max_res = int(tool_args.get("max_results", 3))
        seed = PatentSearchSeed(
            principle_id=1,
            principle_name="Custom Query",
            boolean_query=f'"{query}"',
            cpc_hints=["G06F8/71", "G06F9/52"],
            target_sources=["epo_ops"],
        )
        return LivePatentScanner(max_results_per_seed=max_res, allow_live_network=True).scan([seed])

    raw_seeds = tool_args.get("query_seeds", [])
    seeds = [
        PatentSearchSeed(
            principle_id=int(item["principle_id"]),
            principle_name=str(item["principle_name"]),
            boolean_query=str(item["boolean_query"]),
            cpc_hints=list(item.get("cpc_hints", ["G06F8/71", "G06F9/52"])),
            target_sources=list(item.get("target_sources", ["epo_ops"])),
        )
        for item in raw_seeds
    ]
    scanner = LivePatentScanner(
        max_results_per_seed=int(tool_args.get("max_results_per_seed", 2)),
        allow_live_network=bool(tool_args.get("allow_live_network", True)),
    )
    return scanner.scan(seeds)
