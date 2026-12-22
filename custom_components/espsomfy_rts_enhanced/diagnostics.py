"""Diagnostics for ESPSomfy-RTS."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, CONF_PIN, CONF_USERNAME
from homeassistant.core import HomeAssistant

from .controller import ESPSomfyController

# Radio address + rolling code are enough to forge an RTS frame: never in a file meant to
# be attached to a ticket.
TO_REDACT = {
    CONF_PASSWORD,
    CONF_PIN,
    CONF_USERNAME,
    "apiKey",
    "remoteAddress",
    "lastRollingCode",
    "address",
    "mac",
    "ssid",
}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    controller: ESPSomfyController | None = getattr(entry, "runtime_data", None)
    data: dict[str, Any] = {"entry": async_redact_data(dict(entry.data), TO_REDACT)}
    if controller is None:
        return data
    api = controller.api
    listener = controller.ws_listener
    data.update(
        {
            "device": async_redact_data(api.get_config(), TO_REDACT),
            "login_context": async_redact_data(api.login_context, TO_REDACT),
            "schedules": api.schedules,
            "scenes": api.scenes,
            "socket": {
                "connected": bool(listener and listener.connected),
                "reconnects": listener.reconnects if listener else None,
                "auth_rejects": listener.auth_rejects if listener else None,
            },
            "relay_ota": api.relay_ota,
            "latest_version": api.latest_version,
        }
    )
    return data
