"""ESPSomfy parent entity class."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.entity import DeviceInfo, Entity
from homeassistant.helpers.translation import async_get_translations
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER
from .controller import ESPSomfyController


def hub_device_info(controller: ESPSomfyController) -> dict[str, Any]:
    """Registry fields of the hub device."""
    api = controller.api
    info: dict[str, Any] = {
        "identifiers": {(DOMAIN, controller.unique_id)},
        "configuration_url": api.get_config_url(),
        "name": controller.device_name,
        "manufacturer": MANUFACTURER,
        "model": api.model,
        "sw_version": controller.version,
        "serial_number": controller.server_id,
    }
    if hw := api.login_context.get("hardwareProfile"):
        info["hw_version"] = hw
    if api.mac:
        # Ties the hub to the device record the router already has for the board.
        info["connections"] = {(dr.CONNECTION_NETWORK_MAC, dr.format_mac(api.mac))}
    return info


def has_slots(controller: ESPSomfyController, shade: dict[str, Any]) -> bool:
    """True for a roller shutter whose slat packing is timed both ways.

    Its last percent is then the slots: 1 % in Home Assistant is landed with the slots open.
    """
    return (
        controller.api.supports_slots
        and shade.get("shadeType") == 4
        and not shade.get("tiltType")
        and (shade.get("slackUp") or 0) > 0
        and (shade.get("slackDown") or 0) > 0
    )


def slots_position(flip: bool) -> int:
    """Position of the open slots, in the firmware's sense."""
    return 1 if flip else 99


def resolve_schedule_target(
    controller: ESPSomfyController, target_type: str, target_id: int
) -> dict:
    """Find the shade/group a schedule targets, so its entities attach to that device.

    A scene schedule stays on the hub, like the scene itself. Falls back to a minimal
    placeholder if the target can't be found.
    """
    if target_type == "scene":
        return {}
    if target_type == "group":
        for group in controller.api.groups:
            if group.get("groupId") == target_id:
                return group
        return {"groupId": target_id, "name": f"Group {target_id}"}
    for shade in controller.api.shades:
        if shade.get("shadeId") == target_id:
            return shade
    return {"shadeId": target_id, "name": f"Shade {target_id}"}


async def async_get_schedule_time_labels(hass: HomeAssistant) -> dict[str, str]:
    """Fetch the "Sunrise"/"Sunset" words used by schedule_time_label(), once per platform.

    Pulled from the "exceptions" translation category, the only free-text one.
    """
    prefix = f"component.{DOMAIN}.exceptions.schedule_time_"
    translations = await async_get_translations(
        hass, hass.config.language, "exceptions", integrations=[DOMAIN]
    )
    if f"{prefix}sunrise.message" not in translations:
        translations = await async_get_translations(
            hass, "en", "exceptions", integrations=[DOMAIN]
        )
    return {
        "sunrise": translations.get(f"{prefix}sunrise.message", "Sunrise"),
        "sunset": translations.get(f"{prefix}sunset.message", "Sunset"),
    }


async def async_translate(hass: HomeAssistant, key: str, **placeholders: Any) -> str:
    """Free text of this integration in Home Assistant's language, English as fallback."""
    path = f"component.{DOMAIN}.exceptions.{key}.message"
    for language in (hass.config.language, "en"):
        texts = await async_get_translations(
            hass, language, "exceptions", integrations=[DOMAIN]
        )
        if path in texts:
            return texts[path].format(**placeholders)
    return key


def schedule_time_label(schedule: dict, sun_labels: dict[str, str]) -> str:
    """Disambiguating time anchor for a schedule's entity display name.

    Schedules sharing the same target and days can share the same name (the firmware UI's
    multi-time grouping): "09:00" for a clock entry, "Sunrise"/"Sunset" for the others.
    """
    time_ref = schedule.get("timeRef")
    if time_ref == "clock":
        hour, minute = schedule.get("hour"), schedule.get("minute")
        if hour is not None and minute is not None:
            return f"{hour:02d}:{minute:02d}"
        return ""
    return sun_labels.get(time_ref, "")


class ESPSomfyEntity(CoordinatorEntity[ESPSomfyController], Entity):
    """Base entity for the ESPSomfy controller."""

    def __init__(self, *, data: Any, controller: ESPSomfyController) -> None:
        """Initialize the entity."""
        super().__init__(coordinator=controller)
        self.controller = controller
        self._data = data  # shadeId or groupId when relevant

    @property
    def should_poll(self) -> bool:
        """Indicates that the entity should not poll."""
        return False

    @property
    def _via_device_id(self) -> str | None:
        """Registry id of the hub, created here if this entity comes first."""
        if self.hass is None:
            return None
        hub = dr.async_get(self.hass).async_get_or_create(
            config_entry_id=self.controller.config_entry_id,
            **hub_device_info(self.controller),
        )
        return hub.id

    @property
    def device_info(self) -> DeviceInfo | None:
        """Device info."""
        if self._data and "groupId" in self._data:
            group_id = self._data["groupId"]
            return DeviceInfo(
                identifiers={(DOMAIN, f"group_{self.controller.unique_id}_{group_id}")},
                name=self._data.get("name", f"Group {group_id}"),
                manufacturer=MANUFACTURER,
                model="ESPSomfy-RTS Group",
                suggested_area=self.controller.api.room_name(self._data.get("roomId")),
                via_device_id=self._via_device_id,
            )

        if self._data and "shadeId" in self._data:
            shade_id = self._data["shadeId"]
            return DeviceInfo(
                identifiers={(DOMAIN, f"shade_{self.controller.unique_id}_{shade_id}")},
                name=self._data.get("name", f"Shade {shade_id}"),
                manufacturer=MANUFACTURER,
                model="ESPSomfy-RTS Device",
                suggested_area=self.controller.api.room_name(self._data.get("roomId")),
                via_device_id=self._via_device_id,
            )

        return DeviceInfo(**hub_device_info(self.controller))
