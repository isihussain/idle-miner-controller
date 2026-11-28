from __future__ import annotations

import json
from urllib.error import URLError
from urllib.request import Request, urlopen


def safe_to_mine(url: str, timeout_seconds: float) -> bool:
    """Return false on any endpoint error, so uncertainty pauses mining."""
    request = Request(url, headers={"Accept": "application/json"}, method="GET")
    try:
        with urlopen(request, timeout=timeout_seconds) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, URLError, TimeoutError):
        return False
    if not isinstance(payload, dict):
        return False
    value = payload.get("safe_to_mine")
    return value is True
