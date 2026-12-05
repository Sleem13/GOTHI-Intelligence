"""Exercise the HTTP-compatible adapter against a disposable local test server."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from backend.gothi.agent_provider import CompatibleProvider, ProviderError


@pytest.mark.parametrize(("status", "response", "expected"), [
    (200, {"choices": [{"message": {"content": "{\"intent\":\"compare\"}"}}]}, "compare"),
    (200, {"choices": [{"message": {"content": "{\"intent\":\"draft\"}"}}]}, "provider_invalid"),
    (302, {}, "provider_unavailable"),
    (200, {"choices": [{"message": {"content": "x" * 5000}}]}, "provider_invalid"),
])
def test_local_compatible_http_adapter(status, response, expected):
    received = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            received.append((self.path, json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            if status == 302:
                self.send_header("Location", "/unexpected")
            self.end_headers()
            self.wfile.write(json.dumps(response).encode())

        def log_message(self, *_):
            pass

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        server.timeout = 1
        worker = threading.Thread(target=server.handle_request)
        worker.start()
        provider = CompatibleProvider.configured("local", f"http://127.0.0.1:{server.server_port}/v1", "synthetic-mock")
        try:
            if expected == "compare":
                assert provider.classify(("compare", "trend"), "en", 0.9) == expected
            else:
                with pytest.raises(ProviderError, match=expected):
                    provider.classify(("compare", "trend"), "en", 0.9)
        finally:
            worker.join(timeout=2)
    path, request = received[0]
    assert path == "/v1/chat/completions" and request["model"] == "synthetic-mock"
    assert json.loads(request["messages"][1]["content"]) == {
        "language": "en", "intent_signals": ["compare", "trend"],
    }
