"""Tests for /v1/ultron/monitor/* read routes."""

from __future__ import annotations

import tempfile

import pytest
from fastapi import FastAPI

try:
    from fastapi.testclient import TestClient

    from ultron.server.monitor_routes import monitor_router
    from ultron.server.session_store import SessionStore
except ImportError:
    TestClient = None  # type: ignore
    monitor_router = None  # type: ignore
    SessionStore = None  # type: ignore

pytestmark = pytest.mark.skipif(
    TestClient is None,
    reason="fastapi not installed (requires server extra)",
)


def test_list_recent_sessions_preview():
    with tempfile.TemporaryDirectory() as tmp:
        store = SessionStore(db_path=f"{tmp}/sessions.db")
        store.get_or_create("bob", "slack")
        store.append_message("bob", "slack", "user", "ping")
        rows = store.list_recent_sessions(limit=10)
        assert len(rows) == 1
        assert rows[0]["sender_id"] == "bob"
        assert rows[0]["channel_type"] == "slack"
        assert rows[0]["preview"] == "ping"


def test_monitor_conversations_endpoint():
    app = FastAPI()
    with tempfile.TemporaryDirectory() as tmp:
        store = SessionStore(db_path=f"{tmp}/sessions.db")
        store.get_or_create("carol", "discord")
        store.append_message("carol", "discord", "user", "thread me")
        app.state.session_store = store
        app.include_router(monitor_router)
        client = TestClient(app)
        res = client.get("/v1/ultron/monitor/conversations?limit=5")
        assert res.status_code == 200
        body = res.json()
        assert len(body["conversations"]) == 1
        assert body["conversations"][0]["sender_id"] == "carol"
        assert (
            "thread" in body["conversations"][0]["preview"]
            or body["conversations"][0]["preview"] == "thread me"
        )


def test_monitor_thread_endpoint():
    app = FastAPI()
    with tempfile.TemporaryDirectory() as tmp:
        store = SessionStore(db_path=f"{tmp}/sessions.db")
        store.get_or_create("dan", "email")
        store.append_message("dan", "email", "user", "one")
        store.append_message("dan", "email", "assistant", "two")
        app.state.session_store = store
        app.include_router(monitor_router)
        client = TestClient(app)
        res = client.get("/v1/ultron/monitor/conversations/email/dan")
        assert res.status_code == 200
        messages = res.json()["messages"]
        assert len(messages) == 2
        assert messages[0]["role"] == "user"
        assert messages[1]["content"] == "two"


def test_monitor_thread_unknown_sender_is_empty_and_creates_no_session():
    app = FastAPI()
    with tempfile.TemporaryDirectory() as tmp:
        store = SessionStore(db_path=f"{tmp}/sessions.db")
        app.state.session_store = store
        app.include_router(monitor_router)
        client = TestClient(app)
        res = client.get("/v1/ultron/monitor/conversations/email/nobody")
        assert res.status_code == 200
        body = res.json()
        assert body["channel"] == "email"
        assert body["sender_id"] == "nobody"
        assert body["messages"] == []
        # Reading an unknown sender must not create a session row.
        assert store.get_session("nobody", "email") is None
        assert store.list_recent_sessions(limit=10) == []
