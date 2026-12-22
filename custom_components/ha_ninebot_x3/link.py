"""Adjust and observe scootscoot's BLE link. Never record frame contents."""

import asyncio

import scootscoot as sc
from bleak.exc import BleakError
from scootscoot.framing import CMD_PRE_COMM, FrameAssembler, parse_frame
from scootscoot.handshake import PRE_COMM_ATTEMPTS
from scootscoot.transport import available_characteristics, select_transport

from .pairing_log import PairingTrace

DEFAULT_WRITE = 20
REDISCOVERY_SECONDS = 3


async def connect_with_services(connect, profile, trace: PairingTrace | None = None):
    """Connect, and look up the services once more if the scooter's UART is missing.

    Bleak and BlueZ keep service lists between connections, and a kept list can be
    incomplete. Nothing has been sent to the scooter at this point.
    """
    client = await connect()
    try:
        select_transport(client, profile.transports)
        return client
    except sc.ServiceNotFound:
        if trace:
            trace.incomplete(len(available_characteristics(client)))
            trace.step("refresh_services")
        try:
            await client.clear_cache()
        finally:
            await client.disconnect()
    except BaseException:
        await client.disconnect()
        raise
    # On Linux, clearing the list also removes the device until it advertises again.
    await asyncio.sleep(REDISCOVERY_SECONDS)
    if trace:
        trace.step("connect_again")
    return await connect()


def write_limit(client, gatt, received=0):
    """Bytes that fit in one write on this connection.

    On Linux, Bleak reports an MTU of 23 regardless of the negotiated value. Without
    this lookup, the 29-byte password frame and the 27-byte login frame are always split
    in two, unlike the 13-byte greeting. The characteristic holds the negotiated size,
    but BlueZ can keep reporting 20 bytes there. The MTU applies in both directions, so
    a write may be as long as the longest notification received on this connection.
    """
    try:
        limit = client.mtu_size - 3
        if limit <= DEFAULT_WRITE:
            characteristic = client.services.get_characteristic(gatt.write)
            if characteristic is not None:
                limit = characteristic.max_write_without_response_size
    except BleakError as exc:
        # Bleak drops the service list with the link. The library expects its own error.
        raise sc.ConnectionFailed("link lost before writing") from exc
    return max(DEFAULT_WRITE, limit, received)


class MeteredAssembler(FrameAssembler):
    """Count notifications separately from the complete frames they produce."""

    def __init__(self, trace=None):
        super().__init__()
        self._trace = trace
        self.longest = 0

    def feed(self, chunk):
        self.longest = max(self.longest, len(chunk))
        if self._trace is None:
            return super().feed(chunk)
        before = len(self._buf) + len(chunk)
        frames = super().feed(chunk)
        kept = sum(map(len, frames)) + len(self._buf)
        self._trace.received(len(frames), dropped=kept < before, partial=bool(self._buf))
        return frames


def tune(transport, client, gatt, trace: PairingTrace | None = None):
    """Apply the negotiated write size and optionally count traffic on this link."""
    assembler = transport._assembler = MeteredAssembler(trace)
    transport._mtu = lambda: write_limit(client, gatt, assembler.longest) + 3
    if trace is None:
        return
    send = transport.send

    async def metered(data):
        limit = write_limit(client, gatt, assembler.longest)
        await send(data)
        trace.sent(-(-len(data) // limit), limit)

    transport.send = metered


def stored_password(name, suite, raw):
    """Whether the greeting says that the scooter already holds a password."""
    crypto = sc.crypto.NbCrypto(ecb_input=suite.ecb_input)
    crypto.set_key(name.encode(), suite.initial_key2)
    plain, status = crypto.decrypt(raw)
    frame = parse_frame(plain) if status == sc.crypto.CryptoStatus.OK else None
    if frame is None or frame.cmd != CMD_PRE_COMM:
        return None
    return frame.index != 0


class Scooter(sc.Scooter):
    """scootscoot 0.1.2 with negotiated write sizes and visible handshake phases.

    Validation and retries stay in the pinned library.
    """

    def __init__(self, *args, trace: PairingTrace | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        self._trace = trace

    async def _establish(self):
        if self._trace:
            self._trace.step("login_connect")
        client = await connect_with_services(super()._establish, self._profile, self._trace)
        if self._trace:
            self._trace.step("login_subscribe")
        return client

    async def _handshake(self, client, transport, *, allow_pairing):
        tune(transport, client, transport._gatt, self._trace)
        try:
            return await super()._handshake(client, transport, allow_pairing=allow_pairing)
        except Exception:
            if self._trace and not client.is_connected:
                self._trace.disconnected()
            raise

    async def _exchange(self, transport, step):
        trace = self._trace
        if trace is None:
            return await super()._exchange(transport, step)
        # Only the greeting has this many attempts. A session never sends SET_PWD.
        greeting = step.attempts == PRE_COMM_ATTEMPTS
        trace.step("login_greeting" if greeting else "login_auth", listen=True)
        raw = await super()._exchange(transport, step)
        if greeting:
            trace.step("login_greeting_check")
            trace.stored("login", stored_password(self._device_name, self._profile.crypto, raw))
        else:
            trace.step("login_auth_check")
            # Session frames carry a counter. A late greeting reply does not.
            trace.login_reply = "session" if any(raw[-2:]) else "greeting"
        return raw
