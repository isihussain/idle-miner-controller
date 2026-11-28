from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse


@dataclass(frozen=True)
class Config:
    mode: str
    xmrig_executable: Path
    xmrig_config: Path
    log_path: Path
    poll_interval_seconds: float
    idle_after_seconds: float
    cpu_threads_hint_percent: int
    pause_above_cpu_percent: float
    resume_below_cpu_percent: float
    resume_after_seconds: float
    busy_url: str | None
    busy_url_timeout_seconds: float
    openrouter_enabled: bool
    openrouter_model: str
    openrouter_fallback_model: str | None
    openrouter_api_key_env: str
    openrouter_api_key_file: Path | None
    openrouter_min_interval_seconds: float


def _path(value: str, base: Path) -> Path:
    candidate = Path(value).expanduser()
    if not candidate.is_absolute():
        candidate = base / candidate
    return candidate.resolve()


def load_config(path: Path) -> Config:
    config_path = path.expanduser().resolve()
    try:
        raw: dict[str, Any] = json.loads(config_path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ValueError(f"Cannot read config file {config_path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in {config_path}: {exc}") from exc

    xmrig = raw.get("xmrig", {})
    server = raw.get("server", {})
    openrouter = raw.get("openrouter", {})
    if not all(isinstance(section, dict) for section in (xmrig, server, openrouter)):
        raise ValueError("'xmrig', 'server', and 'openrouter' settings must be JSON objects")

    mode = str(raw.get("mode", "desktop")).lower()
    if mode not in {"desktop", "server"}:
        raise ValueError("'mode' must be 'desktop' or 'server'")

    executable_value = xmrig.get("executable")
    config_value = xmrig.get("config")
    if not isinstance(executable_value, str) or not executable_value:
        raise ValueError("Set 'xmrig.executable' to the XMRig executable path")
    if not isinstance(config_value, str) or not config_value:
        raise ValueError("Set 'xmrig.config' to the XMRig config file path")

    log_value = xmrig.get("log", "./idle-miner-controller.log")
    if not isinstance(log_value, str) or not log_value:
        raise ValueError("'xmrig.log' must be a path string")

    hint = int(raw.get("cpu_threads_hint_percent", 15))
    if not 1 <= hint <= 100:
        raise ValueError("'cpu_threads_hint_percent' must be between 1 and 100")

    poll = float(raw.get("poll_interval_seconds", 0.5))
    idle_after = float(raw.get("idle_after_seconds", 120))
    if poll < 0.2:
        raise ValueError("'poll_interval_seconds' must be at least 0.2")
    if idle_after < poll:
        raise ValueError("'idle_after_seconds' must be at least the poll interval")

    pause_above = float(server.get("pause_above_cpu_percent", 70))
    resume_below = float(server.get("resume_below_cpu_percent", 35))
    resume_after = float(server.get("resume_after_seconds", 180))
    if not 0 <= resume_below < pause_above <= 100:
        raise ValueError("Server CPU thresholds must satisfy 0 <= resume_below < pause_above <= 100")
    if resume_after < poll:
        raise ValueError("'server.resume_after_seconds' must be at least the poll interval")

    busy_url = server.get("busy_url")
    if busy_url is not None:
        if not isinstance(busy_url, str) or urlparse(busy_url).scheme not in {"http", "https"}:
            raise ValueError("'server.busy_url' must be an http(s) URL or null")
    timeout = float(server.get("busy_url_timeout_seconds", 1.0))
    if timeout <= 0:
        raise ValueError("'server.busy_url_timeout_seconds' must be positive")

    openrouter_enabled = openrouter.get("enabled", False)
    if not isinstance(openrouter_enabled, bool):
        raise ValueError("'openrouter.enabled' must be true or false")
    openrouter_model = openrouter.get("model", "openrouter/free")
    if not isinstance(openrouter_model, str) or (openrouter_enabled and not openrouter_model.strip()):
        raise ValueError("Set 'openrouter.model' when OpenRouter is enabled")
    fallback_model = openrouter.get("fallback_model")
    if fallback_model is not None and (not isinstance(fallback_model, str) or not fallback_model.strip()):
        raise ValueError("'openrouter.fallback_model' must be a non-empty model ID or null")
    api_key_env = openrouter.get("api_key_env", "OPENROUTER_API_KEY")
    if not isinstance(api_key_env, str) or not api_key_env.strip():
        raise ValueError("'openrouter.api_key_env' must be a non-empty environment variable name")
    api_key_file_value = openrouter.get("api_key_file")
    if api_key_file_value is not None and (not isinstance(api_key_file_value, str) or not api_key_file_value.strip()):
        raise ValueError("'openrouter.api_key_file' must be a non-empty path or null")
    min_interval = float(openrouter.get("min_interval_seconds", 600))
    if min_interval < 60:
        raise ValueError("'openrouter.min_interval_seconds' must be at least 60")

    base = config_path.parent
    return Config(
        mode=mode,
        xmrig_executable=_path(executable_value, base),
        xmrig_config=_path(config_value, base),
        log_path=_path(log_value, base),
        poll_interval_seconds=poll,
        idle_after_seconds=idle_after,
        cpu_threads_hint_percent=hint,
        pause_above_cpu_percent=pause_above,
        resume_below_cpu_percent=resume_below,
        resume_after_seconds=resume_after,
        busy_url=busy_url,
        busy_url_timeout_seconds=timeout,
        openrouter_enabled=openrouter_enabled,
        openrouter_model=openrouter_model,
        openrouter_fallback_model=fallback_model,
        openrouter_api_key_env=api_key_env,
        openrouter_api_key_file=_path(api_key_file_value, base) if api_key_file_value else None,
        openrouter_min_interval_seconds=min_interval,
    )
