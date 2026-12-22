"""Per-attempt pairing timings. Never pass BLE data or exception text to logging."""

import logging
from itertools import count
from time import monotonic
from typing import LiteralString

_LOGGER = logging.getLogger(__name__)
_ATTEMPTS = count(1)


class PairingTrace:
    """Keep only fixed stage names and timings, independent of the selected device."""

    def __init__(self):
        self.attempt = next(_ATTEMPTS)
        self.started = self.since = monotonic()
        self.stage = "start"
        self.timeline = []
        self.pending = 0
        self.lookups = 0
        self.link_loss = "none"

    def step(self, stage: LiteralString):
        """Record one transition. Durations refer to the step just completed."""
        now = monotonic()
        duration = round((now - self.since) * 1000)
        self.timeline.append(f"{self.stage}:{duration}")
        _LOGGER.debug(
            "Pairing attempt=%d elapsed_ms=%d stage=%s previous=%s previous_ms=%d",
            self.attempt,
            round((now - self.started) * 1000),
            stage,
            self.stage,
            duration,
        )
        self.stage = stage
        self.since = now

    def waiting(self):
        """Count pending notifications without growing the timeline or resetting the clock."""
        self.pending += 1
        _LOGGER.debug(
            "Pairing attempt=%d button_wait_ms=%d pending=%d",
            self.attempt,
            round((monotonic() - self.since) * 1000),
            self.pending,
        )

    def lookup(self):
        self.lookups += 1
        _LOGGER.debug("Pairing attempt=%d reconnect_lookup=%d", self.attempt, self.lookups)

    def disconnected(self):
        """Record a reported link loss without interrupting the running step."""
        self.link_loss = f"{self.stage}@{round((monotonic() - self.started) * 1000)}ms"
        _LOGGER.debug("Pairing attempt=%d link_loss=%s", self.attempt, self.link_loss)

    def finish(self, result: LiteralString | None, error: BaseException | None = None):
        """Report failed attempts at normal HA verbosity, without exception arguments."""
        now = monotonic()
        cause = error.__cause__ if error is not None else None
        duration = round((now - self.since) * 1000)
        _LOGGER.log(
            logging.WARNING if result and result != "cancelled" else logging.DEBUG,
            "Pairing attempt=%d result=%s stage=%s error=%s cause=%s elapsed_ms=%d "
            "pending=%d link_loss=%s reconnect_lookups=%d durations_ms=[%s]",
            self.attempt,
            result or "verified",
            self.stage,
            type(error).__name__ if error is not None else "none",
            type(cause).__name__ if cause is not None else "none",
            round((now - self.started) * 1000),
            self.pending,
            self.link_loss,
            self.lookups,
            ",".join([*self.timeline, f"{self.stage}:{duration}"]),
        )
        return result
