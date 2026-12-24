"""Client for the drayage carrier's container-event portal.

In production this is an HTTP call to the carrier's EDI gateway. For the
challenge the portal is replayed from `fixtures/container_events.json`, with
the one outage that actually happened on 2026-12-24 kept in: the Long Beach
portal answered 503 for PCFU4829137 on the first request of the night.
"""

from __future__ import annotations

import json

from .config import FIXTURES


class PortalUnavailable(RuntimeError):
    """The carrier portal could not serve the request (HTTP 5xx or timeout)."""

    # The audit harness retries a tool once when the error says it is worth retrying.
    retryable = True


# Containers for which the first portal request of a run returns HTTP 503.
_OUTAGE_ONCE = {"PCFU4829137": 1}
_ATTEMPTS: dict[str, int] = {}


def reset_portal_state() -> None:
    """Forget attempt counters (called at the start of each audit run)."""
    _ATTEMPTS.clear()


def fetch_container_events(container_id: str) -> list[dict]:
    """Return the raw event feed for one container, or raise PortalUnavailable."""
    attempt = _ATTEMPTS.get(container_id, 0)
    _ATTEMPTS[container_id] = attempt + 1

    if attempt < _OUTAGE_ONCE.get(container_id, 0):
        raise PortalUnavailable(
            "HTTP 503 Service Unavailable — GET https://portal.pacificdrayage.example"
            f"/v2/containers/{container_id}/events (attempt {attempt + 1})"
        )

    containers = json.loads((FIXTURES / "container_events.json").read_text(encoding="utf-8"))["containers"]
    if container_id not in containers:
        raise KeyError(f"unknown container {container_id}")
    return containers[container_id]
