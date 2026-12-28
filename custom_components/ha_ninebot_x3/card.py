"""Serve the dashboard card and load it with the Home Assistant frontend."""

import hashlib
from pathlib import Path

from homeassistant.components import websocket_api
from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import callback

from .const import DOMAIN

FOLDER = Path(__file__).parent / "frontend"
URL = f"/{DOMAIN}"


def fingerprint():
    """Change the address with the content, so that no browser keeps an outdated card."""
    digest = hashlib.sha256()
    for path in sorted(FOLDER.iterdir()):
        digest.update(path.read_bytes())
    return digest.hexdigest()[:12]


async def register_card(hass):
    version = await hass.async_add_executor_job(fingerprint)
    await hass.http.async_register_static_paths([StaticPathConfig(URL, str(FOLDER))])
    add_extra_js_url(hass, f"{URL}/ninebot-x3-card.js?v={version}")

    @callback
    @websocket_api.websocket_command({"type": f"{DOMAIN}/card"})
    def installed(hass, connection, msg):
        """Let cards in pages that are still open notice an update."""
        connection.send_result(msg["id"], {"version": version})

    websocket_api.async_register_command(hass, installed)
