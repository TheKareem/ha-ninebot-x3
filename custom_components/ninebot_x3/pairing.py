"""Explicit AuthV2 owner pairing. Never invoked by discovery or telemetry."""

from __future__ import annotations

import asyncio
import hashlib
import logging
import secrets
from contextlib import asynccontextmanager

import scootscoot as sc
from bleak_retry_connector import BleakClientWithServiceCache, establish_connection
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store
from scootscoot.crypto import CryptoStatus, NbCrypto
from scootscoot.framing import CMD_AUTH, CMD_PRE_COMM, CMD_SET_PWD, build_frame, parse_frame
from scootscoot.transport import BleTransport, select_transport

from .const import DOMAIN

CONFIRM_SECONDS = 60
POLL_SECONDS = 2.0


class WrongScooter(Exception):
    """The reported identity does not match the user's selection."""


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
    """Keep the same candidate until a reconnect proves it works."""
    if (existing := await pending_key(hass, name)) is not None:
        return existing
    key = secrets.token_bytes(16)
    await pending_store(hass, name).async_save({"password": key.hex()})
    # Store.async_save can log a failed disk write without raising.
    if await pending_key(hass, name) != key:
        raise StorageFailure
    return key


@asynccontextmanager
async def pairing_link(device, profile):
    """Use HA's resolved device and proxy routing. Always release the GATT slot."""
    client = await establish_connection(
        BleakClientWithServiceCache, device, "Ninebot X3 pairing", timeout=18
    )
    try:
        channel = BleTransport(client, select_transport(client, profile.transports))
        await channel.start()
        try:
            await asyncio.sleep(0.25)
            channel.drain()
            yield channel
        finally:
            await channel.stop()
    finally:
        await client.disconnect()


def _reply(crypto, raw, board, command):
    plain, status = crypto.decrypt(raw)
    frame = parse_frame(plain) if status == CryptoStatus.OK else None
    if (
        frame is None
        or frame.cmd != command
        or frame.board_id != board
        or len(frame.data) != frame.length
    ):
        raise sc.ProtocolError("Invalid pairing response")
    return frame


async def _confirm(channel, crypto, board, sync, key):
    """One password per attempt. Poll only while awaiting physical approval."""
    request = build_frame(board, CMD_SET_PWD, 0, key, sync2=sync)
    try:
        async with asyncio.timeout(CONFIRM_SECONDS):
            while True:
                await channel.send(crypto.encrypt(request))
                try:
                    raw = await channel.recv(POLL_SECONDS)
                except TimeoutError:
                    continue
                reply = _reply(crypto, raw, board, CMD_SET_PWD)
                if reply.index == 1:
                    return
                if reply.index != 0:
                    raise sc.AuthenticationFailed("Pairing declined")
                await asyncio.sleep(POLL_SECONDS)
    except TimeoutError as exc:
        raise sc.PairingTimeout("No confirmation from the scooter") from exc


async def negotiate(channel, name, model, generation, save_key):
    """Check identity before requesting a password change on the selected scooter."""
    suite = model.transport(generation).crypto
    board = model.ble
    crypto = NbCrypto(ecb_input=suite.ecb_input, strict_replay=True)
    crypto.set_key(name.encode(), suite.initial_key2)
    hello = crypto.encrypt(build_frame(board, CMD_PRE_COMM, 0, sync2=suite.sync2))
    await channel.send(hello)
    raw = await channel.recv(8)
    if raw == hello:
        raise sc.VehicleBusy("Pairing request echoed")
    hello_reply = _reply(crypto, raw, board, CMD_PRE_COMM)
    auth, serial = hello_reply.data[:16], hello_reply.data[16:30]
    if len(serial) != 14 or serial.rstrip(b"\0 ") != name.encode():
        raise WrongScooter
    sync = raw[1]
    crypto.set_auth_param(auth)
    crypto.start_sn()
    crypto.set_key(name.encode(), auth)
    key = await save_key()
    await _confirm(channel, crypto, board, sync, key)
    crypto.set_key(key, auth)
    await channel.send(crypto.encrypt(build_frame(board, CMD_AUTH, 0, serial, sync2=sync)))
    if _reply(crypto, await channel.recv(5), board, CMD_AUTH).index != 1:
        raise sc.AuthenticationFailed("Pairing login failed")
    return key


async def provision(hass, device, name, model, generation):
    async with asyncio.timeout(110):
        async with pairing_link(device, model.transport(generation)) as channel:
            return await negotiate(
                channel, name, model, generation, lambda: prepare_key(hass, name)
            )


async def clear_if_verified(hass, name, password):
    """Do not delete a newer interrupted pairing on reload of an old entry."""
    try:
        if (key := await pending_key(hass, name)) and key.hex() == password:
            await pending_store(hass, name).async_remove()
    except StorageFailure, HomeAssistantError, OSError:
        logging.getLogger(__name__).warning("Could not clear the local pairing recovery record")
