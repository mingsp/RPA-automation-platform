from automation_platform.environment import BrowserEnvironment, check_cdp_endpoint


class FakeResponse:
    def __init__(self, payload: bytes) -> None:
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self) -> bytes:
        return self.payload


def test_check_cdp_endpoint_reports_available_browser(monkeypatch):
    def fake_urlopen(_url, timeout):
        assert timeout == 3
        return FakeResponse(
            b'{"Browser":"Chrome/148.0.7778.179","webSocketDebuggerUrl":"ws://127.0.0.1:9224/devtools/browser/id"}'
        )

    monkeypatch.setattr("automation_platform.environment.urlopen", fake_urlopen)

    result = check_cdp_endpoint("http://127.0.0.1:9224")

    assert result == BrowserEnvironment(
        endpoint="http://127.0.0.1:9224",
        available=True,
        browser="Chrome/148.0.7778.179",
        websocket_url="ws://127.0.0.1:9224/devtools/browser/id",
        error=None,
    )


def test_check_cdp_endpoint_reports_connection_error(monkeypatch):
    def fake_urlopen(_url, timeout):
        raise OSError("connection refused")

    monkeypatch.setattr("automation_platform.environment.urlopen", fake_urlopen)

    result = check_cdp_endpoint("http://127.0.0.1:9224")

    assert result.available is False
    assert result.browser is None
    assert "connection refused" in result.error
