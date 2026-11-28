from __future__ import annotations

import json
import logging
import os
import queue
import threading
import time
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
        api_key_env: str,
        min_interval_seconds: float,
    ) -> None:
        self._model = model
        self._min_interval = min_interval_seconds
        self._last_queued_at = 0.0
        self._queue: queue.Queue[dict[str, object]] = queue.Queue(maxsize=1)
        self._api_key = os.environ.get(api_key_env) if enabled else None
        self._enabled = enabled and bool(self._api_key)

        if enabled and not self._api_key:
            LOG.warning(
                "OpenRouter is enabled but environment variable %s is not set; AI summaries are disabled",
                api_key_env,
            )
        if self._enabled:
            threading.Thread(target=self._run, name="openrouter-advisor", daemon=True).start()
            LOG.info("OpenRouter summaries enabled for model %s", self._model)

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
        body = {
            "model": self._model,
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
            "max_tokens": 96,
            "temperature": 0.2,
            "stream": False,
        }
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
            content = result["choices"][0]["message"]["content"]
            if not isinstance(content, str) or not content.strip():
                raise ValueError("OpenRouter returned an empty summary")
            summary = " ".join(content.split())[:500]
            LOG.info("OpenRouter status summary: %s", summary)
        except HTTPError as exc:
            LOG.warning("OpenRouter request failed with HTTP %s", exc.code)
        except Exception as exc:
            LOG.warning("OpenRouter request failed (%s); miner control continues without AI", type(exc).__name__)
