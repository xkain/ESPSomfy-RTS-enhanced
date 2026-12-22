"""Support for ESPSomfy RTS device actions."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
import os

import voluptuous as vol

from homeassistant.components import persistent_notification
from homeassistant.components.button import (
    ButtonDeviceClass,
    ButtonEntity,
    ButtonEntityDescription,
)
from homeassistant.components.http.auth import async_sign_path
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_platform
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import ESPSomfyRTSEntityFeature
from .const import API_REBOOT, DOMAIN, EVT_CONNECTED
from .controller import ESPSomfyAPI, ESPSomfyController, ota_error
from .entity import ESPSomfyEntity, async_translate
from .panel import DOWNLOAD_URL, DOWNLOAD_VALIDITY

SVC_REBOOT = "reboot"
SVC_BACKUP = "backup"
SVC_DELETE_BACKUPS = "delete_backups"


@dataclass
class ESPSomfyButtonDescriptionMixin:
    """Mixin for entity description."""


@dataclass
class ESPSomfyButtonDescription(
    ButtonEntityDescription, ESPSomfyButtonDescriptionMixin
):
    """A base class descriptor for a button entity."""

    id: str | None = None
    events: dict | None = None
    action: dict | None = None
    features: Iterable[int] | None = None


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up ESPSomfy-RTS update based on a config entry."""
    new_entities = []
    controller: ESPSomfyController = config_entry.runtime_data
    # X.Y.Z only: a dev build (v3.0.0-4d83c77) is not a valid PEP 440 version.
    v = ESPSomfyAPI.version_rank(controller.version)[0]
    if v >= (2, 3, 0):
        new_entities.append(
            ESPSomfyButton(
                controller=controller,
                cfg=ESPSomfyButtonDescription(
                    key="reboot",
                    translation_key="reboot",
                    has_entity_name=True,
                    entity_category=EntityCategory.CONFIG,
                    device_class=ButtonDeviceClass.RESTART,
                    events={},
                    action={"service": API_REBOOT},
                    features=1,
                    icon="mdi:restart",
                ),
            )
        )
    if v[0] >= 1:
        new_entities.append(
            ESPSomfyButton(
                controller=controller,
                cfg=ESPSomfyButtonDescription(
                    key="backup",
                    translation_key="backup",
                    has_entity_name=True,
                    entity_category=EntityCategory.CONFIG,
                    device_class=None,
                    events={},
                    action={"apimethod": "create_backup"},
                    features=2,
                    icon="mdi:download",
                ),
            )
        )
        new_entities.append(
            ESPSomfyButton(
                controller=controller,
                cfg=ESPSomfyButtonDescription(
                    key="download_backup",
                    translation_key="download_backup",
                    has_entity_name=True,
                    entity_category=EntityCategory.CONFIG,
                    device_class=None,
                    events={},
                    action={"apimethod": "create_backup"},
                    features=2,
                    icon="mdi:file-download-outline",
                ),
            )
        )
    async_add_entities(new_entities)
    platform = entity_platform.async_get_current_platform()
    platform.async_register_entity_service(
        name=SVC_REBOOT,
        schema={},
        func="async_press",
        required_features=[ESPSomfyRTSEntityFeature.REBOOT],
    )
    platform.async_register_entity_service(
        name=SVC_BACKUP,
        schema={},
        func="async_press",
        required_features=[ESPSomfyRTSEntityFeature.BACKUP],
    )
    platform.async_register_entity_service(
        name=SVC_DELETE_BACKUPS,
        schema={vol.Optional("keep", default=0): vol.All(vol.Coerce(int), vol.Range(min=0))},
        func="async_delete_backups",
        required_features=[ESPSomfyRTSEntityFeature.BACKUP],
    )


class ESPSomfyButton(ESPSomfyEntity, ButtonEntity):
    """Defines a reboot entity."""

    _attr_device_class = ButtonDeviceClass.RESTART

    def __init__(
        self, *, controller: ESPSomfyController, cfg: ESPSomfyButtonDescription
    ) -> None:
        """Initialize the reboot entity."""
        super().__init__(data=None, controller=controller)
        self._controller = controller
        self._attr_device_class = cfg.device_class

        self.entity_description = cfg

        self._attr_unique_id = f"{cfg.key}_{controller.unique_id}"
        self._attr_entity_category = cfg.entity_category
        self._attr_icon = cfg.icon
        self._available = True
        self._action = cfg.action
        self._attr_assumed_state = True
        self._attr_supported_features = cfg.features

        self._attr_has_entity_name = cfg.has_entity_name
        self._attr_translation_key = cfg.translation_key

        self._attr_object_id = f"{controller.api.deviceName.lower()}_{cfg.key}"

    async def async_press(self) -> None:
        """Process the button press."""
        data = None
        if "data" in self._action:
            data = self._action["data"]

        if "service" in self._action:
            await self._controller.api.put_command(self._action["service"], data or {})
        elif "apimethod" in self._action:
            method = getattr(self._controller.api, self._action["apimethod"])
            if await method() is False:
                raise ota_error("backup_failed", host=self._controller.api.get_host())
        if self.entity_description.key == "download_backup":
            await self._async_offer_download()

    async def _async_offer_download(self) -> None:
        path = await self._controller.api.async_backup_path()
        if path is None:
            raise ota_error("backup_failed", host=self._controller.api.get_host())
        name = os.path.basename(path)
        url = async_sign_path(
            self.hass,
            DOWNLOAD_URL.format(entry_id=self._controller.config_entry_id, name=name),
            DOWNLOAD_VALIDITY,
        )
        persistent_notification.async_create(
            self.hass,
            await async_translate(
                self.hass,
                "backup_download_message",
                link=f'<a href="{url}" target="_blank" download="{name}">{name}</a>',
                minutes=int(DOWNLOAD_VALIDITY.total_seconds() // 60),
            ),
            title=await async_translate(
                self.hass, "backup_download_title", device=self._controller.device_name
            ),
            notification_id=f"{DOMAIN}_backup_{self._controller.config_entry_id}",
        )

    async def async_delete_backups(self, keep: int = 0) -> None:
        """Delete the backup files kept for this device, all but the newest `keep`."""
        try:
            await self._controller.api.async_prune_backups(keep)
        except OSError as e:
            raise ota_error("backup_delete_failed", error=e) from e

    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        if self._controller.data.get("event", "") == EVT_CONNECTED:
            if "connected" in self._controller.data and self._available != bool(
                self._controller.data["connected"]
            ):
                self._available = bool(self._controller.data["connected"])
                self.async_write_ha_state()

    @property
    def available(self) -> bool:
        """Indicates whether the shade is available."""
        return self._available
