"""Tell the Node server to push an update to connected browsers."""
import json
import logging
from urllib.request import Request, urlopen

from django.conf import settings
from django.db import transaction

log = logging.getLogger(__name__)


def _send(events):
    request = Request(
        f"{settings.REALTIME_URL}/internal/notify",
        data=json.dumps({"events": events}).encode(),
        headers={"Content-Type": "application/json", "X-Internal-Key": settings.INTERNAL_KEY},
    )
    try:
        urlopen(request, timeout=1).close()
    except OSError:  # live updates are a bonus: never fail the request because of them
        log.warning("Realtime server not reachable")


def notify(events):
    """events = [{"user_id": 1, "message": "..."}]. Sent only after the DB commit succeeds."""
    if events:
        transaction.on_commit(lambda: _send(events))
