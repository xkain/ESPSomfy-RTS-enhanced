"""Repairs with a fix flow."""

from __future__ import annotations

import os

from homeassistant.components.http.auth import async_sign_path
from homeassistant.components.repairs import RepairsFlow
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResult

from .const import (
    DOMAIN,
    INSTALL_GUIDE_URL,
    INSTALLER_URL,
    ISSUE_V3_USB,
    MIGRATION_GUIDE_URL,
)
from .controller import ESPSomfyController
from .panel import DOWNLOAD_URL, DOWNLOAD_VALIDITY


class OriginFirmwareFlow(RepairsFlow):
    """Keep a backup before the device leaves the original firmware."""

    def __init__(self, entry_id: str, guide: str = INSTALL_GUIDE_URL) -> None:
        """Remember which device the repair is about, and which guide it points to."""
        self._entry_id = entry_id
        self._links = {"guide": guide, "installer": INSTALLER_URL}

    def _controller(self) -> ESPSomfyController | None:
        entry = self.hass.config_entries.async_get_entry(self._entry_id)
        if entry is None or entry.domain != DOMAIN:
            return None
        return getattr(entry, "runtime_data", None)

    async def async_step_init(self, user_input: dict | None = None) -> FlowResult:
        """Opening the repair only explains; the backup waits for the confirm step."""
        return await self.async_step_confirm()

    async def async_step_confirm(self, user_input: dict | None = None) -> FlowResult:
        """Explain, and take the backup when the user confirms."""
        controller = self._controller()
        if controller is None:
            return self.async_abort(reason="device_unavailable")
        errors = {}
        if user_input is not None:
            if await controller.create_backup() and (
                path := await controller.api.async_backup_path()
            ):
                name = os.path.basename(path)
                url = async_sign_path(
                    self.hass,
                    DOWNLOAD_URL.format(entry_id=self._entry_id, name=name),
                    DOWNLOAD_VALIDITY,
                )
                return self.async_abort(
                    reason="backup_done",
                    description_placeholders={
                        "link": f"[{name}]({url})",
                        "minutes": str(int(DOWNLOAD_VALIDITY.total_seconds() // 60)),
                        **self._links,
                    },
                )
            errors["base"] = "backup_failed"
        return self.async_show_form(
            step_id="confirm",
            errors=errors,
            description_placeholders={
                "name": controller.device_name,
                "version": controller.version,
                "latest": str(controller.latest_version),
                **self._links,
            },
        )


async def async_create_fix_flow(
    hass: HomeAssistant, issue_id: str, data: dict[str, str | int | float | None] | None
) -> RepairsFlow:
    """Fix flow of a repair raised by this integration."""
    entry_id = str((data or {}).get("entry_id", ""))
    if issue_id.startswith(ISSUE_V3_USB):
        return OriginFirmwareFlow(entry_id, MIGRATION_GUIDE_URL)
    return OriginFirmwareFlow(entry_id)
