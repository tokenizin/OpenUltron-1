"""Read-only monitor routes for CodeNomad channel collectors."""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, AsyncIterator, Dict, List

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse

from ultron.core.events import EventType
from ultron.server.session_store import SessionStore

logger = logging.getLogger(__name__)

monitor_router = APIRouter(prefix="/v1/ultron/monitor", tags=["monitor"])

_MONITOR_EVENTS = {
    EventType.CHANNEL_MESSAGE_RECEIVED,
    EventType.CHANNEL_MESSAGE_SENT,
    EventType.AGENT_TICK_ERROR,
}


def _redact(text: str, limit: int = 280) -> str:
    trimmed = (text or "").strip()
    if len(trimmed) <= limit:
        return trimmed
    return trimmed[: limit - 1] + "…"


def _session_store(request: Request) -> SessionStore:
    store = getattr(request.app.state, "session_store", None)
    if store is None:
        store = SessionStore()
        request.app.state.session_store = store
    return store


@monitor_router.get("/channels")
async def monitor_channels(request: Request) -> Dict[str, Any]:
    bridge = getattr(request.app.state, "channel_bridge", None)
    channels: List[Dict[str, Any]] = []
    if bridge is not None:
        try:
            status = bridge.status()
            for name in bridge.list_channels():
                channels.append(
                    {
                        "channel_type": name,
                        "label": name,
                        "health": getattr(status, "value", str(status)).lower(),
                    }
                )
        except Exception as exc:
            logger.debug("monitor channels bridge error: %s", exc)
            return {"channels": channels, "error": str(exc)}
    return {"channels": channels}


@monitor_router.get("/conversations")
async def monitor_conversations(request: Request, limit: int = 100) -> Dict[str, Any]:
    store = _session_store(request)
    rows = await asyncio.to_thread(store.list_recent_sessions, min(limit, 200))
    conversations = [
        {
            "channel_type": row["channel_type"],
            "sender_id": row["sender_id"],
            "updated_at": row.get("updated_at"),
            "preview": _redact(row.get("preview") or ""),
        }
        for row in rows
    ]
    return {"conversations": conversations}


@monitor_router.get("/conversations/{channel}/{sender}")
async def monitor_conversation_thread(
    request: Request,
    channel: str,
    sender: str,
) -> Dict[str, Any]:
    """Return one conversation thread, read-only.

    An unknown sender/channel returns HTTP 200 with an empty message
    list, and reading it creates no session row.
    """
    store = _session_store(request)
    session = await asyncio.to_thread(store.get_session, sender, channel)
    history = (session or {}).get("conversation_history") or []
    messages = [
        {
            "role": item.get("role", "unknown"),
            "content": _redact(str(item.get("content", ""))),
            "at": None,
        }
        for item in history
    ]
    return {"channel": channel, "sender_id": sender, "messages": messages}


@monitor_router.get("/events")
async def monitor_events(request: Request) -> StreamingResponse:
    bus = getattr(request.app.state, "bus", None)

    async def event_stream() -> AsyncIterator[str]:
        if bus is None:
            yield "data: {\"type\":\"error\",\"message\":\"event bus unavailable\"}\n\n"
            return

        queue: asyncio.Queue = asyncio.Queue(maxsize=100)
        loop = asyncio.get_running_loop()

        def _on_event(event) -> None:
            if event.event_type not in _MONITOR_EVENTS:
                return
            payload = {
                "type": event.event_type.value,
                "timestamp": event.timestamp,
                "data": event.data or {},
            }
            loop.call_soon_threadsafe(queue.put_nowait, payload)

        for event_type in _MONITOR_EVENTS:
            bus.subscribe(event_type, _on_event)

        try:
            while True:
                if await request.is_disconnected():
                    break
                try:
                    item = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield f"data: {json.dumps(item)}\n\n"
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            for event_type in _MONITOR_EVENTS:
                bus.unsubscribe(event_type, _on_event)

    return StreamingResponse(event_stream(), media_type="text/event-stream")


__all__ = ["monitor_router"]