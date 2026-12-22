"""Listened remotes: one event entity per remote, fired at each button press."""

from __future__ import annotations

import re
from typing import Any

from homeassistant.components.event import EventDeviceClass, EventEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, EVT_CONNECTED, EVT_LISTENER, MANUFACTURER
from .controller import ESPSomfyController
from .entity import ESPSomfyEntity

# Same names as the firmware's MQTT discovery (listeners/<address>/event).
EVENT_TYPES = [
    "up",
    "down",
    "my",
    "my_up",
    "my_down",
    "up_down",
    "my_up_down",
    "prog",
    "sun_flag",
    "flag",
    "step_up",
    "step_down",
    "toggle",
    "favorite",
    "stop",
]


def event_type(command: str) -> str | None:
    """Firmware command name ("My+Up", "Sun Flag") to an event type ("my_up", "sun_flag")."""
    slug = re.sub(r"[+ ]", "_", str(command).strip().lower())
    return slug if slug in EVENT_TYPES else None


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the listened remotes.

    The list of listened remotes is only served by /controller, a heavy route: instead the
    entities are created at the first press of each remote, and recreated at each start from
    the entity registry.
    """
    controller: ESPSomfyController = config_entry.runtime_data
    prefix = f"{controller.unique_id}_listener_"
    known: dict[int, ESPSomfyListenerEvent] = {}

    ent_reg = er.async_get(hass)
    dev_reg = dr.async_get(hass)
    restored = []
    for ent in er.async_entries_for_config_entry(ent_reg, config_entry.entry_id):
        if ent.domain != "event" or not ent.unique_id.startswith(prefix):
            continue
        try:
            address = int(ent.unique_id[len(prefix) :])
        except ValueError:
            continue
        device = dev_reg.async_get(ent.device_id) if ent.device_id else None
        name = device.name if device else str(address)
        known[address] = ESPSomfyListenerEvent(controller, address, name)
        restored.append(known[address])
    if restored:
        async_add_entities(restored)

    @callback
    def _on_listener(data: dict[str, Any]) -> None:
        address = data.get("address")
        if not isinstance(address, int) or address in known:
            return
        known[address] = ESPSomfyListenerEvent(
            controller, address, data.get("name") or str(address)
        )
        async_add_entities([known[address]])
        # The first press is the one that revealed the remote: it must not be lost.
        known[address].fire_from(data)

    controller.listener_handler = _on_listener

    @callback
    def _unset() -> None:
        controller.listener_handler = None

    config_entry.async_on_unload(_unset)


class ESPSomfyListenerEvent(ESPSomfyEntity, EventEntity):
    """A physical remote listened to by the device."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_device_class = EventDeviceClass.BUTTON
    _attr_event_types = EVENT_TYPES
    _attr_translation_key = "listener"

    def __init__(self, controller: ESPSomfyController, address: int, name: str) -> None:
        """Initialize the entity."""
        super().__init__(data=None, controller=controller)
        self._address = address
        self._name = name
        self._available = True
        self._pending: dict[str, Any] | None = None
        self._attr_unique_id = f"{controller.unique_id}_listener_{address}"

    @property
    def device_info(self) -> DeviceInfo:
        """One device per remote, behind the hub."""
        return DeviceInfo(
            identifiers={(DOMAIN, f"listener_{self.controller.unique_id}_{self._address}")},
            name=self._name,
            manufacturer=MANUFACTURER,
            model="ESPSomfy-RTS Listened Remote",
            via_device_id=self._via_device_id,
        )

    @property
    def available(self) -> bool:
        """Follow the socket."""
        return self._available

    def fire_from(self, data: dict[str, Any]) -> None:
        """Fire the event carried by a listenerEvent packet."""
        etype = event_type(data.get("command", ""))
        if etype is None:
            return
        attrs = {"rssi": data.get("rssi"), "address": self._address}
        if self.hass is None:
            # Not added yet: replayed in async_added_to_hass.
            self._pending = {"type": etype, "attrs": attrs}
            return
        self._trigger_event(etype, attrs)
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        """Replay the press that created the entity."""
        await super().async_added_to_hass()
        if self._pending is not None:
            self._trigger_event(self._pending["type"], self._pending["attrs"])
            self._pending = None
            self.async_write_ha_state()

    @callback
    def _handle_coordinator_update(self) -> None:
        d = self.controller.data
        evt = d.get("event")
        if evt == EVT_CONNECTED and "connected" in d:
            if self._available != bool(d["connected"]):
                self._available = bool(d["connected"])
                self.async_write_ha_state()
        elif evt == EVT_LISTENER and d.get("address") == self._address:
            if d.get("name") and d["name"] != self._name:
                self._name = d["name"]
            self.fire_from(d)
