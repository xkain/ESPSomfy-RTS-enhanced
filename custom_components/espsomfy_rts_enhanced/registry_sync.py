"""Send to the device the room given to its equipment in Home Assistant."""

from __future__ import annotations

from typing import Any

from homeassistant.components import persistent_notification
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import area_registry as ar, device_registry as dr

from .const import DOMAIN
from .controller import ESPSomfyController
from .entity import async_translate


@callback
def async_follow_registry(
    hass: HomeAssistant, entry: ConfigEntry, controller: ESPSomfyController
) -> CALLBACK_TYPE:
    """Push an area change made in the device registry to the device."""
    dev_reg = dr.async_get(hass)
    prefixes = {
        "shade": f"shade_{controller.unique_id}_",
        "group": f"group_{controller.unique_id}_",
    }

    def _target(device: dr.DeviceEntry) -> tuple[str, int] | None:
        for domain, identifier in device.identifiers:
            if domain != DOMAIN:
                continue
            for kind, prefix in prefixes.items():
                rest = identifier[len(prefix) :]
                if identifier.startswith(prefix) and rest.isdigit():
                    return kind, int(rest)
        return None

    async def _notify(device: dr.DeviceEntry, key: str, **placeholders: Any) -> None:
        persistent_notification.async_create(
            hass,
            await async_translate(hass, key, **placeholders),
            title=await async_translate(hass, "registry_sync_title"),
            notification_id=f"{DOMAIN}_registry_{device.id}",
        )

    async def _push(device: dr.DeviceEntry, kind: str, item_id: int) -> None:
        api = controller.api
        area = ar.async_get(hass).async_get_area(device.area_id)
        room = next(
            (
                r
                for r in api.rooms
                if area and str(r.get("name", "")).casefold() == area.name.casefold()
            ),
            None,
        )
        if room is None:
            return
        fields = {"roomId": room["roomId"]}
        try:
            if kind == "shade":
                await api.save_shade(item_id, fields)
            else:
                await api.save_group(item_id, fields)
        except HomeAssistantError:
            await _notify(device, "registry_not_sent", name=device.name_by_user or device.name or "")
            return
        hass.config_entries.async_schedule_reload(entry.entry_id)

    @callback
    def _changed(event: Event[dr.EventDeviceRegistryUpdatedData]) -> None:
        if event.data["action"] != "update":
            return
        if "area_id" not in event.data["changes"]:
            return
        device = dev_reg.async_get(event.data["device_id"])
        if device is not None and device.area_id and (target := _target(device)) is not None:
            entry.async_create_task(hass, _push(device, *target))

    return hass.bus.async_listen(dr.EVENT_DEVICE_REGISTRY_UPDATED, _changed)
