"""Scenes stored on the device, launched by the device itself."""

from __future__ import annotations

from typing import Any

import aiohttp
import voluptuous as vol

from homeassistant.components.cover import ATTR_POSITION
from homeassistant.components.scene import Scene
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceResponse, SupportsResponse, callback
from homeassistant.helpers import entity_platform as ep
import homeassistant.helpers.config_validation as cv
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import EVT_SCENEPROGRESS, NAME_MAX_BYTES
from .controller import ESPSomfyController, name_fits, ota_error
from .entity import ESPSomfyEntity
from .schedules import SCHEDULE_DAYS, _same, schedule_payload

SVC_CREATE_SCENE_SCHEDULE = "create_scene_schedule"
CREATE_SCENE_SCHEDULE_SCHEMA = cv.make_entity_service_schema(
    {
        vol.Required("days"): vol.All(
            cv.ensure_list, [vol.In(SCHEDULE_DAYS)], vol.Length(min=1)
        ),
        vol.Optional("time_ref", default="clock"): vol.In(["clock", "sunrise", "sunset"]),
        vol.Optional("time"): cv.time,
        vol.Optional("offset", default=0): vol.All(
            vol.Coerce(int), vol.Range(min=-720, max=720)
        ),
        vol.Optional("name"): cv.string,
        vol.Optional("enabled", default=True): cv.boolean,
    }
)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up one scene entity per scene of the device."""
    controller: ESPSomfyController = config_entry.runtime_data
    try:
        scenes = await controller.api.load_scenes() or []
    except (aiohttp.ClientError, TimeoutError):
        scenes = []
    async_add_entities(
        ESPSomfyScene(controller=controller, scene=scene) for scene in scenes if "id" in scene
    )
    ep.async_get_current_platform().async_register_entity_service(
        SVC_CREATE_SCENE_SCHEDULE,
        CREATE_SCENE_SCHEDULE_SCHEMA,
        "async_create_schedule",
        supports_response=SupportsResponse.OPTIONAL,
    )


class ESPSomfyScene(ESPSomfyEntity, Scene):
    """A device scene, on the hub device: the device sends each step itself."""

    _attr_has_entity_name = True
    _attr_icon = "mdi:movie-open-outline"

    def __init__(self, *, controller: ESPSomfyController, scene: dict[str, Any]) -> None:
        """Initialize the scene."""
        super().__init__(data=None, controller=controller)
        self._scene_id = int(scene["id"])
        self._attr_name = scene.get("name") or str(self._scene_id)
        self._attr_unique_id = f"{controller.unique_id}_scene_{self._scene_id}"
        self._from_ha = False
        self._run_seen = False

    async def async_activate(self, **kwargs: Any) -> None:
        """Ask the device to run the scene."""
        self._from_ha = True
        try:
            await self.controller.api.apply_scene(self._scene_id)
        except Exception:
            self._from_ha = False
            raise

    async def async_create_schedule(self, **kwargs: Any) -> ServiceResponse:
        """Create a schedule on the device that runs this scene."""
        if not name_fits(kwargs.get("name") or ""):
            raise ota_error("name_too_long", max=NAME_MAX_BYTES)
        schedule = schedule_payload({**kwargs, "action": "position", ATTR_POSITION: 0}, _same, _same)
        schedule.update(
            name=kwargs.get("name") or self._attr_name,
            targetType="scene",
            targetId=self._scene_id,
        )
        created = await self.controller.api.add_schedule(schedule)
        return {"schedule_id": created.get("id")}

    @callback
    def _handle_coordinator_update(self) -> None:
        """Date a run started outside Home Assistant (device, schedule, MQTT)."""
        data = self.coordinator.data
        if (
            not isinstance(data, dict)
            or data.get("event") != EVT_SCENEPROGRESS
            or data.get("sceneId") != self._scene_id
        ):
            return
        started = not self._run_seen
        self._run_seen = not data.get("done")
        if started and not self._from_ha:
            self._async_record_activation()
            self.async_write_ha_state()
        if not self._run_seen:
            self._from_ha = False
