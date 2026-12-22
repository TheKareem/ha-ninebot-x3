"""Per-attempt pairing timings. Never pass BLE data or exception text to logging."""

import logging
from itertools import count
from time import monotonic
from typing import LiteralString

_LOGGER = logging.getLogger(__name__)
_ATTEMPTS = count(1)
# Library messages can end with packet contents. Match the fixed start, log the category.
_FAULTS = (
    ("PRE_COMM response did not decrypt", "validation_failed"),
    ("handshake response failed verification", "validation_failed"),
    ("unexpected PRE_COMM response", "unexpected_reply"),
    ("unparseable handshake response", "malformed_reply"),
    ("PRE_COMM payload too short", "incomplete_reply"),
    ("expected cmd", "unexpected_command"),
    ("the vehicle did not answer", "no_reply"),
    ("AUTH rejected", "rejected"),
    ("no candidate service had both", "service_missing"),
)


def fault(error: BaseException | None) -> LiteralString:
    """Reduce a handshake error to a fixed category. Never return its text."""
    if error is None:
        return "none"
    message = str(error)
    for start, category in _FAULTS:
        if message.startswith(start) or message == category:
            return category
    return "other"


def _counters(stages):
    return ",".join(f"{stage}:{'/'.join(map(str, n))}" for stage, n in stages.items())


class PairingTrace:
    """Keep only fixed stage names and timings, independent of the selected device."""

    def __init__(self):
        self.attempt = next(_ATTEMPTS)
        self.started = self.since = monotonic()
        self.stage = "start"
        self.timeline = []
        self.pending = 0
        self.lookups = 0
        self.incomplete_lists = 0
        self.refused = "0"
        self.refusals = 0
        self.link_loss = "none"
        self.confirmation: LiteralString = "none"
        self.login_reply: LiteralString = "none"
        self.password_flags = {"pairing": "unknown", "login": "unknown"}
        self.write_limit = 0
        self.tx = {}
        self.rx = {}

    def step(self, stage: LiteralString, *, listen=False):
        """Record one transition. Durations refer to the step just completed.

        With listen, silence during this stage is reported as an explicit zero.
        """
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
        if listen:
            self.rx.setdefault(stage, [0, 0, 0, 0])

    def sent(self, writes: int, limit: int):
        """Count one complete frame and the BLE writes that carried it."""
        self.write_limit = limit
        total = self.tx.setdefault(self.stage, [0, 0])
        total[0] += 1
        total[1] += writes

    def received(self, frames: int, *, dropped: bool, partial: bool):
        """Count one BLE notification, including those without a complete frame."""
        total = self.rx.setdefault(self.stage, [0, 0, 0, 0])
        total[0] += 1
        total[1] += frames
        total[2] += dropped
        total[3] = int(partial)

    def stored(self, link: LiteralString, flag: bool | None):
        """Record the scooter's own report of whether it holds any password."""
        if flag is not None:
            self.password_flags[link] = "yes" if flag else "no"

    def waiting(self):
        """Count pending notifications without growing the timeline or resetting the clock."""
        self.pending += 1
        _LOGGER.debug(
            "Pairing attempt=%d button_wait_ms=%d pending=%d",
            self.attempt,
            round((monotonic() - self.since) * 1000),
            self.pending,
        )

    def incomplete(self, characteristics: int):
        """Record a service list without the scooter's UART. Only its size is logged."""
        self.incomplete_lists += 1
        _LOGGER.debug(
            "Pairing attempt=%d service_missing characteristics=%d", self.attempt, characteristics
        )

    def refuse(self, label: LiteralString, mode: LiteralString):
        """Name the kind of key behind the latest unreadable reply, never the key itself."""
        self.refusals += 1
        self.refused = f"{self.refusals}:{label}/{mode}"
        _LOGGER.debug("Pairing attempt=%d refused=%s", self.attempt, self.refused)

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
            "Pairing attempt=%d result=%s stage=%s error=%s cause=%s fault=%s elapsed_ms=%d "
            "confirmation=%s pending=%d refused=%s link_loss=%s reconnect_lookups=%d "
            "service_refreshes=%d "
            "stored_password=%s/%s login_reply=%s write_limit=%d tx=[%s] rx=[%s] "
            "durations_ms=[%s]",
            self.attempt,
            result or "verified",
            self.stage,
            type(error).__name__ if error is not None else "none",
            type(cause).__name__ if cause is not None else "none",
            fault(error),
            round((now - self.started) * 1000),
            self.confirmation,
            self.pending,
            self.refused,
            self.link_loss,
            self.lookups,
            self.incomplete_lists,
            self.password_flags["pairing"],
            self.password_flags["login"],
            self.login_reply,
            self.write_limit,
            _counters(self.tx),
            _counters(self.rx),
            ",".join([*self.timeline, f"{self.stage}:{duration}"]),
        )
        return result
