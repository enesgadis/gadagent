"""GADAgent-Gate Standalone Windows Setup Wizard (`GADAgentGate_Setup.exe`).

- Extracts bundled `GADAgentGate_Portable.zip` into `%LOCALAPPDATA%\\Programs\\GADAgentGate`
  (or a user-chosen folder) without requiring Administrator UAC elevation.
- Optionally creates a Desktop shortcut (`GADAgent-Gate.lnk`) and Start Menu shortcut.
- Allows the user/reviewer to optionally paste their own `GEMINI_API_KEY` (saved locally to
  `%APPDATA%\\GADAgent\\.env`); NEVER embeds or ships any developer API key.
- Supports `--silent --dir <target> [--no-launch]` for automated CI/clean-install verification.
"""

from __future__ import annotations

import argparse
import os
import shutil
import stat
import subprocess
import sys
import threading
import zipfile
from pathlib import Path


APP_DISPLAY = "GADAgent-Gate"
EXE_NAME = "GADAgentGate.exe"


def _bundle_root() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(getattr(sys, "_MEIPASS")).resolve()
    return Path(__file__).resolve().parent.parent / "dist"


def _payload_zip() -> Path:
    return _bundle_root() / "GADAgentGate_Portable.zip"


def _default_install_dir() -> Path:
    local_app = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(local_app) / "Programs" / "GADAgentGate"


def _rm_readonly(func, path, _exc_info):
    try:
        os.chmod(path, stat.S_IWRITE)
        func(path)
    except OSError:
        pass


def _create_windows_shortcut(shortcut_path: Path, target_exe: Path, work_dir: Path) -> None:
    if os.name != "nt":
        return
    ps_script = (
        "$ws = New-Object -ComObject WScript.Shell; "
        f"$s = $ws.CreateShortcut('{str(shortcut_path)}'); "
        f"$s.TargetPath = '{str(target_exe)}'; "
        f"$s.WorkingDirectory = '{str(work_dir)}'; "
        "$s.Description = 'GADAgent-Gate Pre-Flight IDE'; "
        f"$s.IconLocation = '{str(target_exe)},0'; "
        "$s.Save()"
    )
    subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
        capture_output=True,
        stdin=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def perform_install(
    install_dir: Path,
    *,
    api_key: str = "",
    create_desktop_shortcut: bool = True,
    launch_after: bool = True,
    progress_cb=None,
) -> Path:
    zpath = _payload_zip()
    if not zpath.exists():
        raise FileNotFoundError(f"Kurulum paketi bulunamadı: {zpath}")

    if install_dir.exists():
        shutil.rmtree(install_dir, onerror=_rm_readonly)
    install_dir.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(zpath, "r") as zf:
        members = zf.infolist()
        total = max(len(members), 1)
        for idx, member in enumerate(members, start=1):
            zf.extract(member, install_dir)
            if progress_cb and (idx % 25 == 0 or idx == total):
                progress_cb(int(idx * 100 / total))

    exe_path = install_dir / EXE_NAME
    if not exe_path.exists():
        # Handle case where zip has a single top-level GADAgentGate/ directory
        nested = install_dir / "GADAgentGate" / EXE_NAME
        if nested.exists():
            exe_path = nested

    cleaned_key = api_key.strip()
    if cleaned_key:
        appdata = Path(os.environ.get("APPDATA") or (Path.home() / "AppData" / "Roaming"))
        env_dir = appdata / "GADAgent"
        env_dir.mkdir(parents=True, exist_ok=True)
        (env_dir / ".env").write_text(f"GEMINI_API_KEY={cleaned_key}\n", encoding="utf-8")

    if create_desktop_shortcut:
        desktop = Path(os.environ.get("USERPROFILE") or str(Path.home())) / "Desktop"
        if desktop.exists():
            _create_windows_shortcut(desktop / f"{APP_DISPLAY}.lnk", exe_path, exe_path.parent)
        start_menu = (
            Path(os.environ.get("APPDATA") or (Path.home() / "AppData" / "Roaming"))
            / "Microsoft"
            / "Windows"
            / "Start Menu"
            / "Programs"
        )
        if start_menu.exists():
            _create_windows_shortcut(start_menu / f"{APP_DISPLAY}.lnk", exe_path, exe_path.parent)

    if launch_after and exe_path.exists():
        subprocess.Popen([str(exe_path)], cwd=str(exe_path.parent), shell=False)

    return exe_path


def run_gui() -> int:
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    root = tk.Tk()
    root.title("GADAgent-Gate · Kurulum Sihirbazı (v1.0)")
    root.geometry("580x420")
    root.resizable(False, False)
    root.configure(bg="#0f1115")

    tk.Label(
        root,
        text="GADAgent-Gate — Pre-Flight IDE Kurulumu",
        bg="#0f1115",
        fg="#e6edf3",
        font=("Segoe UI", 15, "bold"),
    ).pack(anchor="w", padx=24, pady=(20, 4))
    tk.Label(
        root,
        text="Çoklu ajan PR çakışma, birleşik yetki ve TRIZ ön-kontrol kapısı.\nPython kurulumu gerektirmez; tek tıkla kurulur ve çalışır.",
        bg="#0f1115",
        fg="#8b949e",
        justify="left",
        font=("Segoe UI", 9),
    ).pack(anchor="w", padx=24, pady=(0, 14))

    # Install dir
    tk.Label(root, text="Kurulum Klasörü:", bg="#0f1115", fg="#e6edf3", font=("Segoe UI", 9, "bold")).pack(
        anchor="w", padx=24
    )
    dir_frame = tk.Frame(root, bg="#0f1115")
    dir_frame.pack(fill="x", padx=24, pady=(4, 12))
    dir_var = tk.StringVar(value=str(_default_install_dir()))
    dir_entry = tk.Entry(
        dir_frame,
        textvariable=dir_var,
        bg="#161a20",
        fg="#e6edf3",
        insertbackground="#e6edf3",
        relief="flat",
        font=("Consolas", 9),
    )
    dir_entry.pack(side="left", fill="x", expand=True, ipady=6, padx=(0, 8))

    def _browse():
        chosen = filedialog.askdirectory(initialdir=str(Path(dir_var.get()).parent))
        if chosen:
            dir_var.set(str(Path(chosen) / "GADAgentGate"))

    tk.Button(
        dir_frame,
        text="Gözat...",
        command=_browse,
        bg="#1b2028",
        fg="#e6edf3",
        relief="flat",
        padx=12,
        pady=4,
    ).pack(side="right")

    # Optional Gemini key
    tk.Label(
        root,
        text="GEMINI_API_KEY (İsteğe bağlı — boş bırakırsanız yerel deterministik modda açılır):",
        bg="#0f1115",
        fg="#e6edf3",
        font=("Segoe UI", 9, "bold"),
    ).pack(anchor="w", padx=24)
    key_var = tk.StringVar(value="")
    tk.Entry(
        root,
        textvariable=key_var,
        show="*",
        bg="#161a20",
        fg="#e6edf3",
        insertbackground="#e6edf3",
        relief="flat",
        font=("Consolas", 9),
    ).pack(fill="x", padx=24, pady=(4, 12), ipady=6)

    shortcut_var = tk.BooleanVar(value=True)
    launch_var = tk.BooleanVar(value=True)
    tk.Checkbutton(
        root,
        text="Masaüstü ve Başlat Menüsü kısayolu oluştur",
        variable=shortcut_var,
        bg="#0f1115",
        fg="#e6edf3",
        selectcolor="#161a20",
        activebackground="#0f1115",
        activeforeground="#e6edf3",
    ).pack(anchor="w", padx=22)
    tk.Checkbutton(
        root,
        text="Kurulum tamamlanınca GADAgent-Gate uygulamasını başlat",
        variable=launch_var,
        bg="#0f1115",
        fg="#e6edf3",
        selectcolor="#161a20",
        activebackground="#0f1115",
        activeforeground="#e6edf3",
    ).pack(anchor="w", padx=22, pady=(2, 12))

    prog = ttk.Progressbar(root, orient="horizontal", mode="determinate", maximum=100)
    prog.pack(fill="x", padx=24, pady=(4, 6))
    status_var = tk.StringVar(value="Kuruluma hazır.")
    tk.Label(root, textvariable=status_var, bg="#0f1115", fg="#8b949e", font=("Segoe UI", 9)).pack(
        anchor="w", padx=24
    )

    btn_frame = tk.Frame(root, bg="#0f1115")
    btn_frame.pack(fill="x", padx=24, pady=(12, 16))

    install_btn = tk.Button(
        btn_frame,
        text="Kur ve Başlat",
        bg="#4c8dff",
        fg="#ffffff",
        activebackground="#3a75db",
        activeforeground="#ffffff",
        relief="flat",
        font=("Segoe UI", 10, "bold"),
        padx=20,
        pady=7,
    )
    install_btn.pack(side="right")

    tk.Button(
        btn_frame,
        text="İptal",
        command=root.destroy,
        bg="#1b2028",
        fg="#e6edf3",
        relief="flat",
        padx=14,
        pady=7,
    ).pack(side="right", padx=(0, 8))

    def _start_install():
        target = Path(dir_var.get().strip())
        install_btn.config(state="disabled")
        status_var.set("Dosyalar çıkartılıyor, lütfen bekleyin...")

        def _worker():
            try:
                perform_install(
                    target,
                    api_key=key_var.get(),
                    create_desktop_shortcut=bool(shortcut_var.get()),
                    launch_after=bool(launch_var.get()),
                    progress_cb=lambda pct: root.after(0, lambda p=pct: prog.configure(value=p)),
                )
                root.after(
                    0,
                    lambda: (
                        status_var.set("Kurulum tamamlandı!"),
                        messagebox.showinfo(
                            "GADAgent-Gate Kuruldu",
                            f"Kurulum başarıyla tamamlandı:\n{target}",
                        ),
                        root.destroy(),
                    ),
                )
            except Exception as exc:  # noqa: BLE001
                root.after(
                    0,
                    lambda: (
                        install_btn.config(state="normal"),
                        status_var.set("Kurulum hatası."),
                        messagebox.showerror("Kurulum Hatası", str(exc)),
                    ),
                )

        threading.Thread(target=_worker, daemon=True).start()

    install_btn.config(command=_start_install)
    root.mainloop()
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="GADAgent-Gate Windows Installer")
    parser.add_argument("--silent", action="store_true", help="Run headless silent install")
    parser.add_argument("--dir", default="", help="Target install directory")
    parser.add_argument("--no-shortcut", action="store_true", help="Skip shortcut creation")
    parser.add_argument("--no-launch", action="store_true", help="Do not launch app after install")
    args = parser.parse_args()

    if args.silent:
        target = Path(args.dir).resolve() if args.dir else _default_install_dir()
        exe = perform_install(
            target,
            create_desktop_shortcut=not args.no_shortcut,
            launch_after=not args.no_launch,
        )
        print(f"SILENT_INSTALL_OK: {exe}")
        return 0

    return run_gui()


if __name__ == "__main__":
    raise SystemExit(main())
