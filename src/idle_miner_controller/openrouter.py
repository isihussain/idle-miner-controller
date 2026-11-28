from __future__ import annotations

import json
import logging
import os
import queue
import threading
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen


LOG = logging.getLogger(__name__)
_ENDPOINT = "https://openrouter.ai/api/v1/chat/completions"


class OpenRouterAdvisor:
    """Asynchronous, optional status summaries; never makes miner decisions."""

    def __init__(
        self,
        enabled: bool,
        model: str,
        fallback_model: str | None,
        api_key_env: str,
        api_key_file: Path | None,
        min_interval_seconds: float,
    ) -> None:
        self._model = model
        self._fallback_model = fallback_model
        self._min_interval = min_interval_seconds
        self._last_queued_at = 0.0
        self._queue: queue.Queue[dict[str, object]] = queue.Queue(maxsize=1)
        environment_key = os.environ.get(api_key_env, "").strip()
        self._api_key = (environment_key or self._read_api_key_file(api_key_file)) if enabled else None
        self._enabled = enabled and bool(self._api_key)

        if enabled and not self._api_key:
            LOG.warning(
                "OpenRouter is enabled but no API key was found in environment variable %s or its key file; AI summaries are disabled",
                api_key_env,
            )
        if self._enabled:
            threading.Thread(target=self._run, name="openrouter-advisor", daemon=True).start()
            if self._fallback_model:
                LOG.info(
                    "OpenRouter summaries enabled: free model %s with paid fallback %s",
                    self._model,
                    self._fallback_model,
                )
            else:
                LOG.info("OpenRouter summaries enabled for model %s", self._model)

    @staticmethod
    def _read_api_key_file(path: Path | None) -> str | None:
        if path is None:
            return None
        try:
            key_data = json.loads(path.read_text(encoding="utf-8"))
            key = key_data.get("api_key") if isinstance(key_data, dict) else None
            return key.strip() if isinstance(key, str) and key.strip() else None
        except FileNotFoundError:
            return None
        except (OSError, json.JSONDecodeError) as exc:
            LOG.warning("Could not read OpenRouter key file (%s); AI summaries are disabled", type(exc).__name__)
            return None

    def submit(self, snapshot: dict[str, object]) -> None:
        if not self._enabled:
            return

        now = time.monotonic()
        if now - self._last_queued_at < self._min_interval:
            return

        # Whitelist only coarse controller status; never send pool, wallet, paths, or host identity.
        safe_snapshot = {
            key: snapshot.get(key)
            for key in (
                "mode",
                "miner_active",
                "reason",
                "cpu_percent",
                "desktop_idle_seconds",
                "safe_to_mine_signal",
            )
        }
        try:
            self._queue.put_nowait(safe_snapshot)
        except queue.Full:
            return
        self._last_queued_at = now

    def _run(self) -> None:
        while True:
            snapshot = self._queue.get()
            try:
                self._request_summary(snapshot)
            finally:
                self._queue.task_done()

    def _request_summary(self, snapshot: dict[str, object]) -> None:
        body: dict[str, object] = {
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Summarize the supplied idle-miner controller status in at most two short sentences. "
                        "Do not issue commands or decide whether mining should start or stop. "
                        "Use only the supplied metrics; do not infer user, customer, wallet, or host identity."
                    ),
                },
                {"role": "user", "content": json.dumps(snapshot, separators=(",", ":"))},
            ],
            # Free router responses may use some completion tokens for internal
            # reasoning before returning the short user-facing summary.
            "max_tokens": 256,
            "temperature": 0.2,
            "stream": False,
        }
        if self._fallback_model:
            # OpenRouter tries models in order. A paid fallback is only written
            # by setup after the operator explicitly opts in to possible charges.
            body["models"] = [self._model, self._fallback_model]
        else:
            body["model"] = self._model
        request = Request(
            _ENDPOINT,
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )

        try:
            with urlopen(request, timeout=15) as response:
                result = json.loads(response.read().decode("utf-8"))
            message = result["choices"][0]["message"]
            content = message.get("content")
            if isinstance(content, list):
                content = "".join(
                    part.get("text", "")
                    for part in content
                    if isinstance(part, dict) and part.get("type") == "text"
                )
            if not isinstance(content, str) or not content.strip():
                LOG.warning(
                    "OpenRouter returned no text summary (model %s)",
                    result.get("model", self._model),
                )
                return
            summary = " ".join(content.split())[:500]
            LOG.info("OpenRouter status summary (model %s): %s", result.get("model", self._model), summary)
        except HTTPError as exc:
            LOG.warning("OpenRouter request failed with HTTP %s", exc.code)
        except Exception as exc:
            LOG.warning("OpenRouter request failed (%s); miner control continues without AI", type(exc).__name__)
