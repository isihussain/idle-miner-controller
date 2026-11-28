from __future__ import annotations

import getpass
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from urllib.parse import urlparse


def _ask(prompt: str, default: str | None = None) -> str:
    suffix = f" [{default}]" if default is not None else ""
    answer = input(f"{prompt}{suffix}: ").strip()
    return answer or (default or "")


def _ask_required(prompt: str) -> str:
    while True:
        value = _ask(prompt)
        if value:
            return value
        print("This value is required.")


def _yes_no(prompt: str, default: bool = False) -> bool:
    hint = "Y/n" if default else "y/N"
    while True:
        answer = input(f"{prompt} [{hint}]: ").strip().lower()
        if not answer:
            return default
        if answer in {"y", "yes"}:
            return True
        if answer in {"n", "no"}:
            return False
        print("Please answer yes or no.")


def _choose_mode() -> str:
    if sys.platform == "darwin":
        print("macOS currently supports desktop activity mode.")
        return "desktop"
    if sys.platform.startswith("linux"):
        is_x11 = bool(os.environ.get("DISPLAY")) and os.environ.get("XDG_SESSION_TYPE") != "wayland"
        if not is_x11:
            print("No X11 session detected; selecting Linux server mode (Wayland desktop activity is not supported).")
            return "server"
        default = "desktop"
        print("Linux desktop activity mode requires X11; headless systems should use server mode.")
    else:
        default = "desktop"
    while True:
        mode = _ask("Mode (desktop/server)", default).lower()
        if mode in {"desktop", "server"}:
            return mode
        print("Choose 'desktop' or 'server'.")


def _choose_xmrig_config_path(config_path: Path) -> Path:
    path_text = _ask("Path for the generated XMRig config", "xmrig-config.json")
    path = Path(path_text).expanduser()
    if not path.is_absolute():
        path = config_path.parent / path
    path = path.resolve()
    while path.exists() and not _yes_no(f"{path} already exists. Overwrite it?", default=False):
        path_text = _ask_required("Choose another XMRig config path")
        path = Path(path_text).expanduser()
        if not path.is_absolute():
            path = config_path.parent / path
        path = path.resolve()
    return path


def _write_json(path: Path, data: dict[str, object], private: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    temporary_path = Path(temporary_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as output:
            json.dump(data, output, indent=2)
            output.write("\n")
        if private and os.name != "nt":
            temporary_path.chmod(0o600)
        os.replace(temporary_path, path)
        if private and os.name != "nt":
            path.chmod(0o600)
    except BaseException:
        temporary_path.unlink(missing_ok=True)
        raise


def configure(config_path: Path) -> bool:
    """Interactively create controller and XMRig config files."""
    if not sys.stdin.isatty():
        raise RuntimeError("First-run setup needs an interactive terminal. Run the controller with --setup in a terminal.")

    config_path = config_path.expanduser().resolve()
    print("\nIdle Miner Controller setup")
    print("Mining is opt-in and remains paused until the configured idle conditions are met.")
    if config_path.exists() and not _yes_no(f"Replace {config_path}?", default=False):
        print("Setup cancelled; the existing config was kept.")
        return False

    mode = _choose_mode()
    executable_default = shutil.which("xmrig") or shutil.which("xmrig.exe")
    if executable_default is None:
        executable_default = "xmrig.exe" if os.name == "nt" else "./xmrig"
        print("Install XMRig separately, then enter its executable path below.")
    executable = _ask("Path to XMRig executable", str(executable_default))
    executable_path = Path(executable).expanduser()
    if not executable_path.is_absolute():
        executable_path = config_path.parent / executable_path
    if not executable_path.is_file():
        print(f"Warning: XMRig was not found at {executable_path}; install it before starting the controller.")

    wallet = _ask_required("Your XMR wallet address")
    pool = _ask_required("Mining pool address (host:port, as provided by your pool)")
    tls = _yes_no("Use TLS for the pool connection?", default=True)
    busy_url: str | None = None
    if mode == "server":
        print("CPU load alone cannot detect queued customer jobs; this optional endpoint adds that safety signal.")
        print('It must return JSON like {"safe_to_mine": true}; keep it on loopback or a trusted network.')
        while True:
            candidate = _ask("Optional safe-to-mine endpoint URL (leave blank for CPU-only control)")
            if not candidate:
                break
            if urlparse(candidate).scheme in {"http", "https"}:
                busy_url = candidate
                break
            print("Enter an http(s) URL or leave it blank.")

    threads = 15
    if _yes_no("Change the default CPU thread limit of 15%?", default=False):
        while True:
            value = _ask("CPU thread limit percentage (1-100)", "15")
            try:
                threads = int(value)
            except ValueError:
                threads = 0
            if 1 <= threads <= 100:
                break
            print("Enter a whole number from 1 to 100.")

    idle_after = 120
    if mode == "desktop" and _yes_no("Change the default 2-minute desktop idle delay?", default=False):
        while True:
            value = _ask("Idle delay in seconds", "120")
            try:
                idle_after = int(value)
            except ValueError:
                idle_after = 0
            if idle_after >= 1:
                break
            print("Enter a positive whole number of seconds.")

    openrouter_enabled = False
    paid_fallback: str | None = None
    secret_path: Path | None = None
    print("\nOpenRouter summaries are optional and never control mining.")
    print("When enabled, the free openrouter/free route is always tried first.")
    print("Create an API key at https://openrouter.ai/settings/keys; press Enter to skip.")
    print("If entered, the key is hidden while typing and stored separately from config.json.")
    api_key = getpass.getpass("OpenRouter API key (press Enter to skip): ").strip()
    environment_key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    if api_key:
        openrouter_enabled = True
        if environment_key:
            print("OPENROUTER_API_KEY is already set and will take precedence over the key you enter.")
        secret_path = config_path.with_name(f"{config_path.stem}.secrets.json")
        if secret_path.exists() and not _yes_no(
            f"Replace the saved OpenRouter key in {secret_path}?", default=False
        ):
            print("The existing secret file and key will be kept; the newly entered key will not be saved.")
            api_key = ""
    elif environment_key:
        openrouter_enabled = _yes_no(
            "Use the existing OPENROUTER_API_KEY environment variable for summaries?",
            default=True,
        )

    if openrouter_enabled and _yes_no(
        "Use a paid fallback if free fails? It may incur charges; consider a key spending limit.",
        default=False,
    ):
        paid_fallback = _ask_required(
            "Paid fallback model ID (find one at https://openrouter.ai/models)"
        )

    xmrig_config_path = _choose_xmrig_config_path(config_path)
    xmrig_config_data: dict[str, object] = {
        "autosave": False,
        "cpu": {"enabled": True, "yield": True, "max-threads-hint": threads},
        "pools": [
            {
                "url": pool,
                "user": wallet,
                "pass": "x",
                "keepalive": True,
                "tls": tls,
            }
        ],
        "print-time": 60,
        "donate-level": 1,
    }

    controller_data: dict[str, object] = {
        "mode": mode,
        "xmrig": {
            "executable": executable,
            "config": os.path.relpath(xmrig_config_path, config_path.parent),
            "log": "./idle-miner-controller.log",
        },
        "poll_interval_seconds": 0.5,
        "idle_after_seconds": idle_after,
        "cpu_threads_hint_percent": threads,
        "server": {
            "pause_above_cpu_percent": 70,
            "resume_below_cpu_percent": 35,
            "resume_after_seconds": 180,
            "busy_url": busy_url,
            "busy_url_timeout_seconds": 1.0,
        },
        "openrouter": {
            "enabled": openrouter_enabled,
            "model": "openrouter/free",
            "fallback_model": paid_fallback,
            "api_key_env": "OPENROUTER_API_KEY",
            "api_key_file": os.path.relpath(secret_path, config_path.parent) if openrouter_enabled and secret_path else None,
            "min_interval_seconds": 600,
        },
    }

    _write_json(xmrig_config_path, xmrig_config_data, private=True)
    if openrouter_enabled and secret_path is not None and api_key:
        _write_json(secret_path, {"api_key": api_key}, private=True)
    _write_json(config_path, controller_data, private=True)

    print(f"\nCreated controller config: {config_path}")
    print(f"Created XMRig config: {xmrig_config_path}")
    if openrouter_enabled:
        print("OpenRouter will try openrouter/free first.")
        if environment_key:
            print("OpenRouter will use OPENROUTER_API_KEY, which takes precedence over the local key file.")
        elif api_key and secret_path:
            print("The API key is stored separately; the files are restricted to your user on macOS/Linux.")
        elif secret_path:
            print("OpenRouter will use the existing local key file.")
        if paid_fallback:
            print(f"A paid fallback is enabled by your choice: {paid_fallback}")
    else:
        print("OpenRouter summaries are disabled; mining control works without an API key.")
    print("Setup is complete. Review both files, then run the controller command again to start monitoring.")
    return True
