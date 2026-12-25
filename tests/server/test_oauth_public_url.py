"""OAuth redirect URIs honour ULTRON_PUBLIC_URL.

Behind ultron-gate the request host is ultron:8000.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

pytest.importorskip("fastapi", reason="openjarvis[server] not installed")

from ultron.server.connectors_router import _public_base_url  # noqa: E402

REQ = SimpleNamespace(base_url="http://ultron:8000/")


def test_falls_back_to_request_host(monkeypatch):
    monkeypatch.delenv("ULTRON_PUBLIC_URL", raising=False)
    assert _public_base_url(REQ) == "http://ultron:8000"


def test_public_url_wins(monkeypatch):
    monkeypatch.setenv("ULTRON_PUBLIC_URL", "https://ultron.tokenizin.com/")
    assert _public_base_url(REQ) == "https://ultron.tokenizin.com"


@pytest.mark.parametrize(
    "bad", ["http://ultron.tokenizin.com", "ftp://x", "ultron", ""]
)
def test_insecure_or_malformed_value_is_ignored(monkeypatch, bad):
    monkeypatch.setenv("ULTRON_PUBLIC_URL", bad)
    assert _public_base_url(REQ) == "http://ultron:8000"


def test_loopback_http_allowed(monkeypatch):
    monkeypatch.setenv("ULTRON_PUBLIC_URL", "http://localhost:9978")
    assert _public_base_url(REQ) == "http://localhost:9978"
