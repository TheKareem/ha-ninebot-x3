"""Combine scan responses from HA scanners for one Bluetooth address only."""

from dataclasses import dataclass

from homeassistant.components import bluetooth

from .profiles import NINEBOT_CUSTOM, NORDIC_UART, PREFIXES, SERIAL, identify

COMPANY_IDS = {0x424E, 0x434E}
SERVICES = {NORDIC_UART.service, NINEBOT_CUSTOM.service}


@dataclass(frozen=True)
class Sighting:
    name: str | None
    vendor: bool
    uart: bool
    prefix: bool

    @property
    def hint(self):
        return self.vendor or self.uart or self.prefix

    @property
    def strong_hint(self):
        return self.vendor and self.uart


def inspect_advertisements(info, other=()):
    """Prefer a complete local name even if the best connection path has no name."""
    names = []
    services = set()
    companies = set()
    for adv, device in [
        (getattr(info, "advertisement", None), info.device),
        *((s.advertisement, s.ble_device) for s in other),
    ]:
        names.extend((getattr(adv, "local_name", None), device.name))
        services.update(getattr(adv, "service_uuids", ()))
        companies.update(getattr(adv, "manufacturer_data", {}))
    names.append(info.name)
    names = [name.strip(" \x00").upper() for name in names if name]
    services.update(getattr(info, "service_uuids", ()))
    companies.update(getattr(info, "manufacturer_data", {}))
    vendor = bool(COMPANY_IDS.intersection(companies))
    uart = any(s.lower() in SERVICES for s in services)
    prefix = any(n[:4] in PREFIXES for n in names)
    known = [n for n in names if identify(n)]
    if not known and (vendor or uart):
        known = [n for n in names if SERIAL.fullmatch(n)]
    return Sighting(max(known, key=len, default=None), vendor, uart, prefix)


def route_problem(hass, address):
    """Name why HA can't connect right now. Shelly devices only pass on advertisements."""
    if bluetooth.async_ble_device_from_address(hass, address, connectable=True):
        return None
    heard = bluetooth.async_last_service_info(hass, address, connectable=False)
    return "listen_only" if heard else "unavailable"


def sighting(hass, info):
    result = inspect_advertisements(info)
    if result.name and len(result.name) == 14 and identify(result.name):
        return result
    paths = bluetooth.async_scanner_devices_by_address(hass, info.address, connectable=False)
    return inspect_advertisements(info, paths) if paths else result
