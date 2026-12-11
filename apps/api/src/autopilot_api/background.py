"""The in-process scheduler (ADR-0007)."""

import logging
import threading
import time
from collections.abc import Callable

from sqlalchemy.orm import Session

from autopilot_api import services
from autopilot_api.db import Database
from autopilot_api.security import Vault
from autopilot_api.settings import Settings

log = logging.getLogger("autopilot.api")

TICK_SECONDS = 3
PULL_REQUEST_SECONDS = 60


class Scheduler:
    def __init__(self, db: Database, vault: Vault, settings: Settings) -> None:
        self._db = db
        self._vault = vault
        self._settings = settings
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._thread.join(timeout=10)

    def _run(self, work: Callable[[Session], None]) -> None:
        try:
            with self._db.sessions() as session:
                work(session)
        except Exception:  # one failure must not stop the others
            log.exception("background task failed")

    def _loop(self) -> None:
        next_poll = 0.0
        while not self._stop.wait(TICK_SECONDS):
            self._run(services.reap)
            self._run(lambda s: services.send_outbox(s, self._vault))
            if time.monotonic() >= next_poll:
                next_poll = time.monotonic() + PULL_REQUEST_SECONDS
                self._run(self._poll)

    def _poll(self, session: Session) -> None:
        services.poll_pull_requests(session, self._vault, self._settings)
