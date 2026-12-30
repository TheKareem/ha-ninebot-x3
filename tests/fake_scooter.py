"""A scooter simulated below Bleak, so pairing and login run through the real library."""

import asyncio
from types import SimpleNamespace

from bleak.exc import BleakError
from scootscoot.crypto import CryptoStatus, NbCrypto
from scootscoot.framing import (
    BT_ID,
    CMD_AUTH,
    CMD_PRE_COMM,
    CMD_READ,
    CMD_READ_RESP,
    CMD_SET_PWD,
    CMD_WRITE,
    CMD_WRITE_RESP,
    SYNC1,
    FrameAssembler,
)
from scootscoot.profiles.types import NINEBOT_CUSTOM, NORDIC_UART

from custom_components.ha_ninebot_x3.profiles import GT3_D


class FakeScooter:
    """Password storage survives a disconnect. Every connection has new session keys.

    on_password: confirm, pending, silent (ignored), lost_ack (stored), reject or drop.
        new_key stores the password and seals the confirmation with it. unknown_key stores
        it and unknown_key_kept ignores it, both with a reply that nobody can read.
    on_login: silent (ignore a wrong password, as observed on a GT3 D), a prepared incorrect reply to AUTH, or None for normal behavior.
    notify_size: bytes per notification. A real scooter fills the negotiated MTU.
    on_write: store the value and confirm it (None), lost_ack (stored without a reply),
        lost_once (the first request never arrives), ignore (confirmed but not stored) or
        drop (the link ends).
    whole_frames: model firmware that ignores a frame split across several writes.
    """

    def __init__(self, serial, registers, *, write_size=244, password=b"\xaa" * 16, board=0x04):
        self.serial = serial.encode()
        self.registers = registers
        self.write_size = write_size
        self.password = password
        self.board = board
        self.on_password = "confirm"
        self.on_login = None
        self.on_write = None
        self.written = []  # Board, register and bytes of every write request.
        self.stale_services = None  # None, "once" (until the cache is cleared) or "always"
        self.notify_size = 20
        self.whole_frames = False
        self.ignored_requests = 0
        self.offered = []
        self.asked = asyncio.Event()
        self.links = []
        self.auth = b""
        self.boards = []  # Every board that was asked, in order.
        self.silent = set()  # Boards that never answer, such as a sleeping one.

    async def connect(self, *args, disconnected_callback=None, **kwargs):
        link = FakeLink(self, disconnected_callback)
        self.links.append(link)
        return link


class FakeLink:
    backend_id = "bluez_dbus"
    mtu_size = 23  # Bleak's fixed placeholder on Linux, independent of the real MTU.

    def __init__(self, scooter, on_disconnect):
        self.scooter = scooter
        self.on_disconnect = on_disconnect
        self.is_connected = True
        self.writes = []
        self.commands = []
        self.assembler = FrameAssembler()
        self.suite = GT3_D.transport("gen2").crypto
        self.crypto = NbCrypto(ecb_input=self.suite.ecb_input)
        self.crypto.set_key(scooter.serial, self.suite.initial_key2)
        self._services = Services(scooter)
        self.stale = scooter.stale_services is not None
        self.cleared = False

    @property
    def services(self):
        if not self.is_connected:  # Bleak forgets the services with the link.
            raise BleakError("Service Discovery has not been performed yet")
        return [] if self.stale else self._services

    async def clear_cache(self):
        self.cleared = True
        if self.scooter.stale_services == "once":
            self.scooter.stale_services = None
        return True

    async def start_notify(self, uuid, callback):
        if uuid == NINEBOT_CUSTOM.notify:
            return
        assert uuid == NORDIC_UART.notify
        self.notify = callback

    async def stop_notify(self, uuid):
        pass

    async def disconnect(self):
        if self.is_connected:
            self.is_connected = False
            if self.on_disconnect:
                self.on_disconnect(self)

    async def write_gatt_char(self, uuid, data, response):
        if not self.is_connected:
            raise BleakError("Not connected")
        if uuid == NINEBOT_CUSTOM.write:
            return  # Accepts writes but never answers, as reported for a MAX G3 and GT3 Pro.
        assert uuid == NORDIC_UART.write and not response
        assert len(data) <= self.scooter.write_size
        self.writes.append(len(data))
        if self.scooter.whole_frames and len(data) != data[2] + 13:
            return
        for raw in self.assembler.feed(bytes(data)):
            await self.handle(raw)

    def send(self, cmd, index, payload=b"", board=None):
        board = self.scooter.board if board is None else board
        frame = bytes([SYNC1, self.suite.sync2, len(payload), board, BT_ID, cmd, index]) + payload
        raw = self.crypto.encrypt(frame)
        size = self.scooter.notify_size
        for start in range(0, len(raw), size):
            self.notify(None, bytearray(raw[start : start + size]))

    async def handle(self, raw):
        scooter = self.scooter
        if raw[-2:] != b"\0\0" and self.commands[-1:] == [CMD_PRE_COMM]:
            # The first session frame is either SET_PWD or AUTH. Only its key differs.
            self.crypto.set_key(scooter.serial, scooter.auth)
            if self.crypto.decrypt(raw)[1] != CryptoStatus.OK:
                if scooter.password is None:
                    return
                self.crypto.set_key(scooter.password, scooter.auth)
                if self.crypto.decrypt(raw)[1] != CryptoStatus.OK:
                    if scooter.on_login == "silent":
                        return
                    # Assumed behavior for a wrong password: answer with the stored key.
                    self.commands.append(CMD_AUTH)
                    self.send(CMD_AUTH, 0)
                    return
        plain, status = self.crypto.decrypt(raw)
        assert status == CryptoStatus.OK
        cmd, index, data = plain[5], plain[6], plain[7:]
        self.commands.append(cmd)
        if cmd == CMD_PRE_COMM:
            scooter.auth = bytes([len(scooter.links)]) * 16
            self.send(cmd, int(scooter.password is not None), scooter.auth + scooter.serial)
            self.crypto.set_auth_param(scooter.auth)
            self.crypto.start_sn()
        elif cmd == CMD_SET_PWD:
            if data not in scooter.offered:
                scooter.offered.append(data)
            if self.commands.count(CMD_SET_PWD) > scooter.ignored_requests:
                await self.answer_password(data)
            scooter.asked.set()
        elif cmd == CMD_AUTH:
            if scooter.on_login == "rejected":
                self.send(cmd, 0)
            elif scooter.on_login == "unexpected_command":
                self.send(CMD_READ_RESP, 1)
            elif scooter.on_login == "drop":
                await self.disconnect()
            else:
                self.send(cmd, 1)
        elif cmd == CMD_WRITE:
            await self.answer_write(plain[4], index, data)
        else:
            assert cmd == CMD_READ
            scooter.boards.append(plain[4])
            if plain[4] in scooter.silent:
                return
            value = scooter.registers.get((plain[4], index)) or ""
            self.send(CMD_READ_RESP, index, bytes.fromhex(value), board=plain[4])

    async def answer_write(self, board, index, data):
        mode = self.scooter.on_write
        self.scooter.written.append((board, index, data))
        if mode == "drop":
            await self.disconnect()
            return
        if board in self.scooter.silent or mode == "lost_once" and len(self.scooter.written) == 1:
            return
        if mode != "ignore":
            self.scooter.registers[board, index] = data.hex()
        if mode != "lost_ack":
            # The battery firmware puts a status in the register field and returns the register.
            self.send(CMD_WRITE_RESP, 0, bytes([index]), board=board)

    async def answer_password(self, password):
        mode = self.scooter.on_password
        if mode == "reject":
            self.send(CMD_SET_PWD, 2)
        elif mode == "drop":
            await self.disconnect()
        elif mode == "lost_ack":
            self.scooter.password = password
        elif mode in ("new_key", "unknown_key", "unknown_key_kept"):
            self.crypto.set_key(password if mode == "new_key" else b"?" * 16, self.scooter.auth)
            self.send(CMD_SET_PWD, 1)
            if mode != "unknown_key_kept":
                self.scooter.password = password
        elif mode == "pending":
            self.send(CMD_SET_PWD, 0)
        elif mode == "confirm":
            self.send(CMD_SET_PWD, 0)
            self.send(CMD_SET_PWD, 1)
            self.scooter.password = password
            self.crypto.set_key(password, self.scooter.auth)


class Services:
    def __init__(self, scooter):
        self.characteristics = [
            SimpleNamespace(uuid=uuid, max_write_without_response_size=scooter.write_size)
            for service in (NINEBOT_CUSTOM, NORDIC_UART)
            for uuid in (service.write, service.notify)
        ]

    def __iter__(self):
        return iter([self])

    def get_characteristic(self, uuid):
        return next((c for c in self.characteristics if c.uuid == uuid), None)
