"""Explicit AuthV2 owner pairing. Never invoked by discovery or telemetry."""

from __future__ import annotations

import asyncio
import hashlib
import logging
import secrets
from contextlib import asynccontextmanager
from dataclasses import dataclass, field

import scootscoot as sc
from bleak_retry_connector import BleakClientWithServiceCache, establish_connection
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store
from scootscoot.crypto import CryptoStatus, NbCrypto
from scootscoot.framing import CMD_AUTH, CMD_PRE_COMM, CMD_SET_PWD, build_frame, parse_frame
from scootscoot.profiles.types import NINEBOT_CUSTOM, NORDIC_UART
from scootscoot.transport import BleTransport, select_transport

from .const import DOMAIN
from .link import connect_with_services, tune
from .pairing_log import PairingTrace

CONFIRM_SECONDS = 60
RESEND_SECONDS = 2
SETTLE_SECONDS = 10


@dataclass(frozen=True)
class PairingResult:
    """Only a successful read on a new session can verify this candidate."""

    key: bytes = field(repr=False)
    confirmed: bool


class WrongScooter(Exception):
    """The reported identity does not match the user's selection."""


class UnreadableReply(sc.ProtocolError):
    """A complete frame that the current session key does not verify."""


class StorageFailure(Exception):
    """Could not persist a recovery credential before provisioning."""


def pending_store(hass, name):
    """Private, per-scooter recovery record for interrupted setup."""
    token = hashlib.sha256(name.encode()).hexdigest()[:24]
    return Store(hass, 1, f"{DOMAIN}.pending_{token}", private=True, atomic_writes=True)


async def pending_key(hass, name):
    try:
        record = await pending_store(hass, name).async_load()
        if record is None:
            return None
        key = bytes.fromhex(record["password"])
        if len(key) != 16:
            raise StorageFailure
        return key
    except (ValueError, KeyError, TypeError, OSError) as exc:
        raise StorageFailure from exc


async def prepare_key(hass, name):
    """Create one fresh password per owner-approved attempt, including retries."""
    key = secrets.token_bytes(16)
    await pending_store(hass, name).async_save({"password": key.hex()})
    # Store.async_save can log a failed disk write without raising.
    if await pending_key(hass, name) != key:
        raise StorageFailure
    return key


@asynccontextmanager
async def pairing_link(device, profile, *, trace: PairingTrace | None = None):
    """Use HA's resolved device and proxy routing. Always release the GATT slot."""
    trace = trace or PairingTrace()
    monitoring = False

    def on_disconnect(_client):
        # Ignore connector retries and our own normal disconnect before verification.
        if monitoring:
            trace.disconnected()

    async def connect():
        return await establish_connection(
            BleakClientWithServiceCache,
            device,
            "Ninebot X3 pairing",
            timeout=18,
            disconnected_callback=on_disconnect,
        )

    trace.step("connect")
    client = await connect_with_services(connect, profile, trace)
    monitoring = True
    try:
        # Backends can supply arbitrary labels. Only record recognized categories.
        backend = getattr(client, "backend_id", None)
        if backend == "bluez_dbus":
            trace.step("connected_bluez")
        elif backend in ("partial", "ESPHomeClient"):
            # HA names a proxy backend after the wrapper type, which is a partial for ESPHome.
            trace.step("connected_proxy")
        else:
            trace.step("connected")
        trace.step("select_service")
        service = select_transport(client, profile.transports)
        if service == NORDIC_UART:
            trace.step("nordic_uart")
        elif service == NINEBOT_CUSTOM:
            trace.step("ninebot_custom")
        channel = BleTransport(client, service)
        tune(channel, client, service, trace)
        trace.step("subscribe")
        await channel.start()
        try:
            await asyncio.sleep(0.25)
            channel.drain()
            yield channel
            trace.step("unsubscribe")
        finally:
            await channel.stop()
        trace.step("disconnect")
    finally:
        monitoring = False
        await client.disconnect()


def _reply(crypto, raw, board, command):
    plain, status = crypto.decrypt(raw)
    if status != CryptoStatus.OK:
        raise UnreadableReply("validation_failed")
    frame = parse_frame(plain)
    if frame is None or frame.board_id != board:
        raise sc.ProtocolError("malformed_reply")
    if frame.cmd != command:
        raise sc.ProtocolError("unexpected_command")
    if len(frame.data) != frame.length:
        raise sc.ProtocolError("incomplete_reply")
    return frame


def _seal(raw, crypto, suite, key):
    """Name the key that verifies a refused frame, for the log and for ending the wait.

    This never turns the frame into a confirmation. Only a new login can do that.
    """
    name, auth = crypto.key1, crypto.auth
    mode = "numbered" if any(raw[-2:]) else "plain"
    for label, pair in (
        ("new_password", (key, auth)),
        ("replay", (name, auth)),
        ("greeting", (name, suite.initial_key2)),
    ):
        candidate = NbCrypto(ecb_input=suite.ecb_input)
        candidate.set_auth_param(auth)
        candidate.set_key(*pair)
        plain, status = candidate.decrypt(raw)
        # Unnumbered frames only carry a checksum, so the header has to fit as well.
        if status == CryptoStatus.OK and parse_frame(plain) is not None:
            return label, mode
    return "unknown", mode


async def _confirm(channel, crypto, suite, board, sync, key, trace):
    """Repeat one password until the scooter reacts, then wait for the button.

    The official app repeats the request every two seconds. The reference CLI waits
    silently once a pending reply arrives. Every repeat carries this attempt's password.

    A reply that fails validation confirms nothing, but shows that the scooter reacted.
    Stop repeating then, leave a readable reply some time and let the new login decide.
    """
    request = build_frame(board, CMD_SET_PWD, 0, key, sync2=sync)
    trace.step("set_pwd_send")
    await channel.send(crypto.encrypt(request))
    trace.step("button_wait", listen=True)
    try:
        async with asyncio.timeout(CONFIRM_SECONDS):
            wait = RESEND_SECONDS
            unreadable = False
            while True:
                try:
                    raw = await channel.recv(wait)
                except TimeoutError:
                    if unreadable:
                        trace.step("button_unreadable")
                        break
                    await channel.send(crypto.encrypt(request))
                    continue
                try:
                    reply = _reply(crypto, raw, board, CMD_SET_PWD)
                except UnreadableReply:
                    label, mode = _seal(raw, crypto, suite, key)
                    trace.refuse(label, mode)
                    if label == "new_password":
                        # The scooter already uses this attempt's password.
                        trace.step("button_unreadable")
                        break
                    unreadable, wait = True, SETTLE_SECONDS
                    continue
                if reply.index == 1:
                    trace.step("button_confirmed")
                    trace.confirmation = "received"
                    return True
                if reply.index != 0:
                    trace.step("button_rejected")
                    trace.confirmation = "rejected"
                    raise sc.AuthenticationFailed("Pairing declined")
                # Pending notifications never extend the original deadline.
                unreadable, wait = False, CONFIRM_SECONDS
                trace.waiting()
    except TimeoutError:
        trace.step("button_timeout")
    except sc.ConnectionFailed:
        # The scooter may have stored the password before the link dropped.
        trace.step("button_link_lost")
    trace.confirmation = "missing"
    return False


async def negotiate(
    channel, name, model, generation, save_key, *, trace: PairingTrace | None = None
):
    """Check identity before requesting a password change on the selected scooter."""
    trace = trace or PairingTrace()
    suite = model.transport(generation).crypto
    board = model.ble
    crypto = NbCrypto(ecb_input=suite.ecb_input, strict_replay=True)
    crypto.set_key(name.encode(), suite.initial_key2)
    hello = crypto.encrypt(build_frame(board, CMD_PRE_COMM, 0, sync2=suite.sync2))
    trace.step("pre_comm_send")
    await channel.send(hello)
    trace.step("pre_comm_wait", listen=True)
    raw = await channel.recv(8)
    trace.step("pre_comm_check")
    if raw == hello:
        raise sc.VehicleBusy("Pairing request echoed")
    hello_reply = _reply(crypto, raw, board, CMD_PRE_COMM)
    trace.step("identity_check")
    # Pairing continues either way. A previously paired GT3 D can still ask for its button.
    trace.stored("pairing", hello_reply.index != 0)
    auth, serial = hello_reply.data[:16], hello_reply.data[16:30]
    if len(serial) != 14 or serial.rstrip(b"\0 ") != name.encode():
        raise WrongScooter
    sync = raw[1]
    crypto.set_auth_param(auth)
    crypto.start_sn()
    crypto.set_key(name.encode(), auth)
    trace.step("save_pending")
    key = await save_key()
    if not await _confirm(channel, crypto, suite, board, sync, key, trace):
        # A missing notification tells us nothing about whether the key was stored.
        # Close this link before attempting a normal read-only session.
        return PairingResult(key, confirmed=False)
    crypto.set_key(key, auth)
    trace.step("auth_send")
    await channel.send(crypto.encrypt(build_frame(board, CMD_AUTH, 0, serial, sync2=sync)))
    trace.step("auth_wait", listen=True)
    try:
        raw = await channel.recv(5)
    except TimeoutError:
        # SET_PWD was acknowledged. The independent login still has to succeed.
        trace.step("auth_timeout")
        return PairingResult(key, confirmed=True)
    trace.step("auth_check")
    if _reply(crypto, raw, board, CMD_AUTH).index != 1:
        raise sc.AuthenticationFailed("Pairing login failed")
    trace.step("auth_accepted")
    return PairingResult(key, confirmed=True)


async def provision(hass, device, name, model, generation, *, trace: PairingTrace | None = None):
    trace = trace or PairingTrace()
    async with asyncio.timeout(110):
        async with pairing_link(device, model.transport(generation), trace=trace) as channel:
            return await negotiate(
                channel, name, model, generation, lambda: prepare_key(hass, name), trace=trace
            )


async def clear_if_verified(hass, name, password):
    """Do not delete a newer interrupted pairing on reload of an old entry."""
    try:
        if (key := await pending_key(hass, name)) and key.hex() == password:
            await pending_store(hass, name).async_remove()
    except StorageFailure, HomeAssistantError, OSError:
        logging.getLogger(__name__).warning("Could not clear the local pairing recovery record")
