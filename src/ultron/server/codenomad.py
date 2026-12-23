"""Start a product manager session in CodeNomad by voice and hear how it ended.

CodeNomad runs the coding agents; its product_manager (NomadWorks) plans the work
and hands it out. Ultron only asks for a session, over CodeNomad's agent API:

    CODENOMAD_AGENT_KEY   sk_agent_... key, allowed to start product_manager only
    CODENOMAD_URL         default http://127.0.0.1:9940
    CODENOMAD_WORKSPACE   the project folder to work in (it must be open in CodeNomad)

Safety: that agent can edit files and run commands, so nothing starts before the
user's own yes to the task read out in full. The agent's answer is text from another
model: it is spoken to the user and never handed to Ultron's brain.
ponytail: sessions are kept in memory; after a restart look in CodeNomad itself.
"""

from __future__ import annotations

import logging
import os
import re
import threading
import time
from typing import Any

import httpx

from ultron.server.ultron_safety import redact

logger = logging.getLogger(__name__)

AGENT = "product_manager"
MAX_TASK = 600  # it is read out before the yes, so it has to stay listenable
POLL_SECONDS = 3.0
WATCH_SECONDS = 2 * 60 * 60 + 300  # CodeNomad itself follows a run for two hours
MAX_MISSES = 20  # polls in a row without an answer (a CodeNomad restart takes a while)

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "start_agent_session",
            "description": (
                "Start the product manager (the NomadWorks orchestrator agent) in "
                "CodeNomad on a development or planning task (asks the user first). "
                "Use it whenever the user wants CodeNomad, NomadWorks, the "
                "orchestrator or the product manager to do something."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "task": {
                        "type": "string",
                        "description": "The whole task, in the user's own words",
                    }
                },
                "required": ["task"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "agent_session_status",
            "description": (
                "How the product manager session Ultron last started in CodeNomad "
                "is doing, and its answer."
            ),
            "parameters": {"type": "object", "properties": {}},
        },
    },
]
NAMES = {t["function"]["name"] for t in TOOLS}

_jobs: list[dict[str, Any]] = []  # newest last: {id, task, status, summary}
_NOT_SET_UP = (
    "CodeNomad isn't connected yet: add CODENOMAD_AGENT_KEY to cloud-keys.env "
    "and restart me."
)


def _key() -> str:
    return os.environ.get("CODENOMAD_AGENT_KEY", "").strip()


def _call(method: str, path: str, **kw: Any) -> httpx.Response:
    base = os.environ.get("CODENOMAD_URL", "").strip() or "http://127.0.0.1:9940"
    return httpx.request(
        method,
        base.rstrip("/") + path,
        headers={"Authorization": f"Bearer {_key()}"},
        timeout=10,
        **kw,
    )


def _spoken(text: str | None, limit: int = 400) -> str:
    """An agent's written answer as something to say: no markdown, no secrets, short."""
    text = redact(text or "")
    text = re.sub(r"```.*?(```|$)", " ", text, flags=re.S)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"^\s*([-*+>]|#+|\d+\.)\s+", "", text, flags=re.M)
    text = re.sub(r"\s+", " ", re.sub(r"[*`|]+", "", text)).strip()
    if len(text) <= limit:
        return text
    cut = text[:limit]
    end = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    cut = cut[: end + 1] if end > limit // 3 else cut.rsplit(" ", 1)[0] + "..."
    return f"{cut} The rest is in CodeNomad."


def _describe(job: dict[str, Any]) -> str:
    said = _spoken(job["summary"])
    if job["status"] == "done":
        return f"The product manager is done. {said}"
    if job["status"] == "error":
        return f"The product manager session failed. {said}"
    if job["status"] == "waiting_for_approval":
        return f"The product manager needs you. {said}"
    if job["status"] == "lost":
        return "I lost track of the product manager session. Look in CodeNomad."
    return f"The product manager is still working on: {job['task']}"


def _watch(job: dict[str, Any]) -> None:
    """Follow one session and say when it needs the user, ends or gets lost."""
    from ultron.server import assistant_tools

    deadline, misses = time.monotonic() + WATCH_SECONDS, 0
    while time.monotonic() < deadline and misses < MAX_MISSES:
        time.sleep(POLL_SECONDS)
        try:
            r = _call("GET", f"/api/agent-sessions/{job['id']}")
            if r.status_code == 404:  # CodeNomad restarted: it keeps these in memory
                break
            now = r.raise_for_status().json()
            status = str(now["status"])
        except Exception as exc:
            misses += 1
            logger.info("CodeNomad status check failed: %s", type(exc).__name__)
            continue
        misses = 0
        changed = status != job["status"]
        job.update(status=status, summary=now.get("summary"))
        if changed and status in ("waiting_for_approval", "done", "error"):
            assistant_tools.push_event("codenomad", _describe(job))
        if status in ("done", "error"):
            return
    job["status"] = "lost"
    assistant_tools.push_event("codenomad", _describe(job))


def run(name: str, args: dict[str, Any], said: str) -> Any:
    if name == "agent_session_status":
        if not _jobs:
            return "No product manager session was started since Ultron's last restart."
        # "final": the agent's words go to the user, not into the brain.
        return {"final": _describe(_jobs[-1])}
    if not _key():
        return _NOT_SET_UP
    task = " ".join(str(args.get("task") or "").split())
    if not task:
        return "Ask the user what the product manager should do."
    if len(task) > MAX_TASK:
        return "That task is too long to read out. Ask the user for a shorter one."
    return {
        "confirm": "I'll start the product manager in CodeNomad with this task: "
        f"{task.rstrip('.')}. It can change files and run commands. "
        "Say yes to start it, or cancel.",
        "action": "start_agent_session",
        "args": {"task": task},
    }


def execute(action: str, args: dict[str, Any]) -> str:
    """Runs only after the user's yes (see ultron_brain._approved)."""
    if action != "start_agent_session":
        return "Unknown action."
    body: dict[str, Any] = {
        "agent": AGENT,
        "prompt": args["task"],
        "metadata": {"source": "ultron-voice"},
    }
    if workspace := os.environ.get("CODENOMAD_WORKSPACE", "").strip():
        body["workspace"] = workspace
    try:
        r = _call("POST", "/api/agent-sessions", json=body)
    except httpx.TimeoutException:
        return (
            "CodeNomad took too long to answer. Check there before you ask again: "
            "the session may have started."
        )
    except httpx.HTTPError as exc:
        logger.warning("CodeNomad not reachable: %s", type(exc).__name__)
        return "I couldn't reach CodeNomad. Is it running?"
    if r.status_code == 401:
        return "CodeNomad didn't accept my key. Check CODENOMAD_AGENT_KEY."
    if r.status_code == 403:
        return "My CodeNomad key isn't allowed to start the product manager."
    if r.status_code != 200:
        return f"CodeNomad refused to start the session (error {r.status_code})."
    job = {
        "id": r.json()["sessionId"],
        "task": args["task"],
        "status": "queued",
        "summary": None,
    }
    _jobs.append(job)
    del _jobs[:-20]
    threading.Thread(target=_watch, args=(job,), daemon=True, name="codenomad").start()
    return "The product manager is on it. I'll tell you when it's done or needs you."
