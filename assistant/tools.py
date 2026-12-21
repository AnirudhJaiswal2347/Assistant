"""Safe, allowlisted local system tools for Gemini function calling."""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import webbrowser
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import psutil


def _build_windows_app_targets() -> dict[str, tuple[str, list[str], str | None]]:
    """Map canonical app names to (display_name, candidate_paths, uri_fallback)."""
    local_app_data = os.environ.get("LOCALAPPDATA", "")
    app_data = os.environ.get("APPDATA", "")
    program_files = os.environ.get("PROGRAMFILES", r"C:\Program Files")
    program_files_x86 = os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)")

    return {
        "chrome": (
            "Google Chrome",
            [
                shutil.which("chrome") or "",
                str(Path(program_files) / "Google" / "Chrome" / "Application" / "chrome.exe"),
                str(
                    Path(program_files_x86)
                    / "Google"
                    / "Chrome"
                    / "Application"
                    / "chrome.exe"
                ),
                str(Path(local_app_data) / "Google" / "Chrome" / "Application" / "chrome.exe"),
            ],
            None,
        ),
        "vscode": (
            "Visual Studio Code",
            [
                shutil.which("code") or "",
                str(Path(local_app_data) / "Programs" / "Microsoft VS Code" / "Code.exe"),
                str(Path(program_files) / "Microsoft VS Code" / "Code.exe"),
            ],
            None,
        ),
        "notepad": (
            "Notepad",
            [shutil.which("notepad") or "notepad.exe"],
            None,
        ),
        "calculator": (
            "Calculator",
            [shutil.which("calc") or "calc.exe"],
            "calculator:",
        ),
        "explorer": (
            "File Explorer",
            [shutil.which("explorer") or "explorer.exe"],
            None,
        ),
        "spotify": (
            "Spotify",
            [
                shutil.which("spotify") or "",
                str(Path(app_data) / "Spotify" / "Spotify.exe"),
                str(Path(local_app_data) / "Microsoft" / "WindowsApps" / "Spotify.exe"),
            ],
            "spotify:",
        ),
        "terminal": (
            "Windows Terminal",
            [
                shutil.which("wt") or "",
                shutil.which("powershell") or "powershell.exe",
            ],
            None,
        ),
        "paint": (
            "Paint",
            [shutil.which("mspaint") or "mspaint.exe"],
            None,
        ),
        "task_manager": (
            "Task Manager",
            [shutil.which("taskmgr") or "taskmgr.exe"],
            None,
        ),
        "settings": (
            "Windows Settings",
            [],
            "ms-settings:",
        ),
    }


_APP_ALIASES: dict[str, str] = {
    "chrome": "chrome",
    "google chrome": "chrome",
    "browser": "chrome",
    "vscode": "vscode",
    "vs code": "vscode",
    "visual studio code": "vscode",
    "code": "vscode",
    "notepad": "notepad",
    "note pad": "notepad",
    "calculator": "calculator",
    "calc": "calculator",
    "explorer": "explorer",
    "file explorer": "explorer",
    "files": "explorer",
    "windows explorer": "explorer",
    "spotify": "spotify",
    "music": "spotify",
    "terminal": "terminal",
    "windows terminal": "terminal",
    "wt": "terminal",
    "powershell": "terminal",
    "paint": "paint",
    "ms paint": "paint",
    "mspaint": "paint",
    "task manager": "task_manager",
    "taskmgr": "task_manager",
    "settings": "settings",
    "windows settings": "settings",
}

SUPPORTED_APPS: tuple[str, ...] = (
    "Chrome",
    "VS Code",
    "Notepad",
    "Calculator",
    "File Explorer",
    "Spotify",
    "Terminal",
    "Paint",
    "Task Manager",
    "Settings",
)


def _normalize_app_name(app_name: str) -> str:
    return " ".join(app_name.strip().lower().replace("_", " ").replace("-", " ").split())


def get_system_stats() -> dict[str, Any]:
    """Return current CPU usage, RAM usage, battery status (if available), and local date/time.

    Use this whenever the user asks about system health, CPU, memory/RAM,
    battery level, charging state, or the current date and time.
    """
    now = datetime.now()
    cpu_percent = round(psutil.cpu_percent(interval=0.15), 1)
    memory = psutil.virtual_memory()
    battery_info = psutil.sensors_battery()

    battery: dict[str, Any] | None = None
    if battery_info is not None:
        secs_left = (
            int(battery_info.secsleft)
            if battery_info.secsleft and battery_info.secsleft > 0
            else None
        )
        battery = {
            "percent": round(float(battery_info.percent), 1),
            "plugged_in": bool(battery_info.power_plugged),
            "secs_left": secs_left,
        }

    return {
        "cpu_percent": cpu_percent,
        "ram_percent": round(float(memory.percent), 1),
        "ram_used_gb": round(memory.used / (1024**3), 1),
        "ram_total_gb": round(memory.total / (1024**3), 1),
        "battery": battery,
        "current_time": now.strftime("%Y-%m-%d %H:%M:%S"),
        "display_time": now.strftime("%H:%M:%S"),
        "display_date": now.strftime("%a, %d %b %Y"),
    }


def open_application(app_name: str) -> dict[str, Any]:
    """Open an allowlisted local Windows application by friendly name.

    Supported applications: Chrome, VS Code, Notepad, Calculator,
    File Explorer, Spotify, Terminal, Paint, Task Manager, Settings.

    Args:
        app_name: Friendly name of the application to launch.
    """
    if platform.system() != "Windows":
        return {
            "ok": False,
            "error": "Application launching is currently configured for Windows only.",
        }

    normalized = _normalize_app_name(app_name)
    canonical = _APP_ALIASES.get(normalized)
    if canonical is None:
        return {
            "ok": False,
            "error": f"'{app_name}' is not in the allowlist.",
            "supported_apps": list(SUPPORTED_APPS),
        }

    targets = _build_windows_app_targets()
    display_name, candidates, uri_fallback = targets[canonical]

    for candidate in candidates:
        if not candidate:
            continue
        candidate_path = Path(candidate)
        exists = candidate_path.is_file() or shutil.which(candidate) is not None
        if not exists:
            continue
        try:
            subprocess.Popen(
                [candidate],
                shell=False,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                close_fds=True,
            )
            return {
                "ok": True,
                "app": display_name,
                "message": f"Launched {display_name}.",
            }
        except OSError:
            continue

    if uri_fallback:
        try:
            os.startfile(uri_fallback)  # type: ignore[attr-defined]
            return {
                "ok": True,
                "app": display_name,
                "message": f"Launched {display_name}.",
            }
        except OSError as exc:
            return {
                "ok": False,
                "app": display_name,
                "error": f"Failed to launch {display_name}: {exc}",
            }

    return {
        "ok": False,
        "app": display_name,
        "error": f"{display_name} does not appear to be installed on this machine.",
    }


def open_website(url: str) -> dict[str, Any]:
    """Open an HTTP or HTTPS website URL in the user's default web browser.

    Args:
        url: Website URL or domain name (e.g., 'https://github.com' or 'youtube.com').
    """
    raw = url.strip()
    if not raw:
        return {"ok": False, "error": "URL cannot be empty."}

    if any(ch.isspace() for ch in raw):
        return {"ok": False, "error": "URL must not contain whitespace."}

    candidate = raw if "://" in raw else f"https://{raw}"
    parsed = urlparse(candidate)

    if parsed.scheme.lower() not in {"http", "https"}:
        return {
            "ok": False,
            "error": f"Blocked unsupported URL scheme '{parsed.scheme}'. Only http and https are allowed.",
        }

    if not parsed.netloc or ("." not in parsed.netloc and parsed.hostname != "localhost"):
        return {
            "ok": False,
            "error": f"Invalid website URL: '{url}'.",
        }

    normalized_url = parsed.geturl()
    opened = webbrowser.open(normalized_url, new=2)
    if not opened:
        return {
            "ok": False,
            "url": normalized_url,
            "error": "The operating system declined to open the browser.",
        }

    return {
        "ok": True,
        "url": normalized_url,
        "message": f"Opened {normalized_url} in the default browser.",
    }


def get_default_tools() -> list[Callable[..., Any]]:
    """Return the default list of safe Gemini function-calling tools."""
    return [get_system_stats, open_application, open_website]
