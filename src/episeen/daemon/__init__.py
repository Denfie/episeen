"""Episeen background daemon (FastAPI + uvicorn).

Entry points:
- ``episeen.daemon.lifecycle`` — PID-file, start/stop/status helpers.
- ``episeen.daemon.server`` — the FastAPI app factory ``create_app()``.
"""

from episeen.daemon.lifecycle import (
    DAEMON_HOST,
    DAEMON_PORT,
    DaemonAlreadyRunningError,
    DaemonStatus,
    is_running,
    start,
    status,
    stop,
)

__all__ = [
    "DAEMON_HOST",
    "DAEMON_PORT",
    "DaemonAlreadyRunningError",
    "DaemonStatus",
    "is_running",
    "start",
    "status",
    "stop",
]
