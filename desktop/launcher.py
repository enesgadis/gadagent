"""GADAgent-Gate Desktop Launcher (Faz 3 — Windows Edge WebView2 + App-Mode Fallback).

- Starts the existing stdlib HTTP server (`faz2/hitl_interface.py`) on a free localhost port.
- Opens a native Edge WebView2 window via `pywebview` (if available); otherwise falls back
  to opening the default browser in app mode (`--app=...`).
- Stops the HTTP server cleanly when the desktop window closes.
- Persists the last opened Git repository path in `%APPDATA%\\GADAgent\\config.json`.
- Never bundles or embeds `.env` or API keys.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import threading
import webbrowser
from pathlib import Path
from typing import Any


APP_NAME = "GADAgent"
WINDOW_TITLE = "GADAgent-Gate · Pre-Flight IDE"


def _runtime_root() -> Path:
    """Resolve source root (dev mode) or PyInstaller bundle root (`sys._MEIPASS`)."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(getattr(sys, "_MEIPASS")).resolve()
    return Path(__file__).resolve().parent.parent


def _appdata_dir() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
    target = Path(base) / APP_NAME
    target.mkdir(parents=True, exist_ok=True)
    return target


def _config_path() -> Path:
    return _appdata_dir() / "config.json"


def _runtime_info_path() -> Path:
    return _appdata_dir() / "runtime.json"


def load_config() -> dict[str, Any]:
    cfg_file = _config_path()
    if not cfg_file.exists():
        return {}
    try:
        data = json.loads(cfg_file.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_config(cfg: dict[str, Any]) -> None:
    cfg_file = _config_path()
    cfg_file.parent.mkdir(parents=True, exist_ok=True)
    cfg_file.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _pick_repo_folder_dialog(initial_dir: str | None = None) -> Path | None:
    """Optional native Windows folder picker if no valid Git repo is found."""
    try:
        import tkinter as tk
        from tkinter import filedialog

        root = tk.Tk()
        root.withdraw()
        selected = filedialog.askdirectory(
            title="GADAgent-Gate: Git Deposu Klasörünü Seçin",
            initialdir=initial_dir or str(Path.home()),
        )
        root.destroy()
        if selected:
            p = Path(selected).resolve()
            if (p / ".git").exists():
                return p
    except Exception:
        return None
    return None


def resolve_repo_path(cli_repo: str | None = None) -> Path:
    """Resolve Git repository path: CLI arg -> %APPDATA% config -> bundled sample repo -> picker."""
    root = _runtime_root()
    candidates: list[Path] = []
    if cli_repo:
        candidates.append(Path(cli_repo).expanduser().resolve())

    cfg = load_config()
    if cfg.get("last_repo_path"):
        candidates.append(Path(str(cfg["last_repo_path"])).expanduser().resolve())

    # Bundled scenario 01 (Ayşe/Mehmet) & sample_billing_repo (frozen or dev)
    candidates.append((root / "senaryolar" / "01_ayse_mehmet_yetki_acigi").resolve())
    candidates.append((root / "sample_billing_repo").resolve())
    candidates.append((root / "faz2" / "sample_billing_repo").resolve())

    for cand in candidates:
        if cand.exists() and (cand / ".git").exists():
            cfg["last_repo_path"] = str(cand)
            save_config(cfg)
            return cand

    picked = _pick_repo_folder_dialog()
    if picked is not None:
        cfg["last_repo_path"] = str(picked)
        save_config(cfg)
        return picked

    # Fallback even if .git is absent so UI still starts and reports gracefully
    return candidates[-1]


def _bootstrap_imports() -> None:
    root = _runtime_root()
    for p in (root, root / "faz2"):
        sp = str(p)
        if p.exists() and sp not in sys.path:
            sys.path.insert(0, sp)


def _open_browser_app_mode(url: str) -> subprocess.Popen[Any] | None:
    """Fallback when pywebview is unavailable: open Edge/Chrome in --app mode."""
    browser_candidates = [
        shutil.which("msedge"),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        shutil.which("chrome"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    ]
    for exe in browser_candidates:
        if exe and Path(exe).exists():
            return subprocess.Popen([exe, f"--app={url}"], shell=False)
    webbrowser.open(url)
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="GADAgent-Gate Desktop Launcher")
    parser.add_argument("--repo", default=None, help="Git repository path to open")
    parser.add_argument("--no-webview", action="store_true", help="Force browser app-mode fallback")
    args = parser.parse_args(argv)

    _bootstrap_imports()
    from hitl_interface import HitlManager, create_web_server

    root = _runtime_root()
    repo_path = resolve_repo_path(args.repo)

    # Store mutable HITL/ratchet state in %APPDATA%\GADAgent\state when frozen
    if getattr(sys, "frozen", False):
        state_dir = _appdata_dir() / "state"
        state_dir.mkdir(parents=True, exist_ok=True)
        eval_candidates = [
            root / "eval_faz2_report.json",
            root / "faz2" / "eval_faz2_report.json",
        ]
        eval_report_path = next((p for p in eval_candidates if p.exists()), state_dir / "eval_faz2_report.json")
    else:
        state_dir = root / "faz2"
        eval_report_path = state_dir / "eval_faz2_report.json"

    manager = HitlManager(
        queue_path=state_dir / "hitl_queue.jsonl",
        decisions_path=state_dir / "hitl_decisions.jsonl",
        ratchet_path=state_dir / "ratchet_policy.json",
    )

    server = create_web_server(
        manager,
        host="127.0.0.1",
        port=0,  # OS assigns a guaranteed free localhost port
        repo_path=repo_path,
        eval_report_path=eval_report_path,
    )
    bound_port = int(server.server_address[1])
    url = f"http://127.0.0.1:{bound_port}"

    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()

    # Write ephemeral runtime metadata (no secrets) for local diagnostics
    rt_file = _runtime_info_path()
    try:
        rt_file.write_text(
            json.dumps(
                {
                    "url": url,
                    "port": bound_port,
                    "pid": os.getpid(),
                    "repo_path": str(repo_path),
                    "frozen": bool(getattr(sys, "frozen", False)),
                },
                indent=2,
                ensure_ascii=False,
            )
            + "\n",
            encoding="utf-8",
        )
    except OSError:
        pass

    try:
        launched_webview = False
        if not args.no_webview:
            try:
                import webview  # type: ignore[import-not-found]

                webview.create_window(
                    WINDOW_TITLE,
                    url=url,
                    width=1480,
                    height=900,
                    min_size=(1100, 700),
                    background_color="#0f1115",
                )
                launched_webview = True
                webview.start(gui="edgechromium")
            except Exception:
                launched_webview = False

        if not launched_webview:
            proc = _open_browser_app_mode(url)
            if proc is not None:
                proc.wait()
            else:
                # Keep alive until interrupted if OS opened an existing browser tab
                server_thread.join()
    finally:
        server.shutdown()
        server.server_close()
        try:
            if rt_file.exists():
                rt_file.unlink()
        except OSError:
            pass

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
