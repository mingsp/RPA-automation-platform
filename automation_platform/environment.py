from __future__ import annotations

import json
from dataclasses import dataclass
from urllib.request import urlopen


@dataclass(frozen=True)
class BrowserEnvironment:
    endpoint: str
    available: bool
    browser: str | None
    websocket_url: str | None
    error: str | None


def check_cdp_endpoint(endpoint: str, timeout_seconds: int = 3) -> BrowserEnvironment:
    url = endpoint.rstrip("/") + "/json/version"
    try:
        with urlopen(url, timeout=timeout_seconds) as response:
            payload = json.loads(response.read().decode("utf-8"))
        return BrowserEnvironment(
            endpoint=endpoint,
            available=True,
            browser=payload.get("Browser"),
            websocket_url=payload.get("webSocketDebuggerUrl"),
            error=None,
        )
    except Exception as exc:
        return BrowserEnvironment(
            endpoint=endpoint,
            available=False,
            browser=None,
            websocket_url=None,
            error=str(exc),
        )

