"""A slow engine probe in ``/health`` must not stall other requests."""

from __future__ import annotations

import asyncio
import threading

import pytest

pytest.importorskip("fastapi")
httpx = pytest.importorskip("httpx")

from fastapi import FastAPI  # noqa: E402

from ultron.server.routes import router  # noqa: E402


class _SlowEngine:
    """Engine whose probe blocks until the test releases it."""

    def __init__(self, healthy: bool) -> None:
        self.healthy = healthy
        self.started = threading.Event()
        self.release = threading.Event()
        self.released_in_time = False

    def health(self) -> bool:
        self.started.set()
        self.released_in_time = self.release.wait(timeout=5)
        return self.healthy


@pytest.mark.parametrize(("healthy", "status"), [(True, 200), (False, 503)])
def test_slow_engine_probe_does_not_block_other_requests(healthy, status):
    engine = _SlowEngine(healthy)
    app = FastAPI()
    app.include_router(router)
    app.state.engine = engine

    @app.get("/ping")
    async def ping():
        return "pong"

    async def scenario():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://t") as http:
            probe = asyncio.create_task(http.get("/health"))
            while not engine.started.is_set():
                await asyncio.sleep(0.01)
            # The probe is still waiting, yet an unrelated request gets through.
            pong = await http.get("/ping")
            still_waiting = not probe.done()
            engine.release.set()
            return pong, still_waiting, await probe

    pong, still_waiting, probe = asyncio.run(scenario())

    assert pong.status_code == 200
    assert still_waiting
    assert engine.released_in_time
    assert probe.status_code == status
