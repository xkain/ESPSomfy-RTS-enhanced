"""Refresh each device's backup before Home Assistant makes its own, which then contains it."""

from __future__ import annotations

import asyncio
import logging

from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .controller import ESPSomfyController

_LOGGER = logging.getLogger(__name__)

PRE_BACKUP_TIMEOUT = 20


async def async_pre_backup(hass: HomeAssistant) -> None:
    """Fetch every device's configuration into the folder Home Assistant is about to save."""
    await asyncio.gather(
        *(_refresh(entry.runtime_data) for entry in hass.config_entries.async_loaded_entries(DOMAIN))
    )


async def _refresh(controller: ESPSomfyController) -> None:
    reason = controller.backup_blocker()
    if reason is None:
        try:
            async with asyncio.timeout(PRE_BACKUP_TIMEOUT):
                if await controller.create_backup():
                    return
            reason = "refused"
        except TimeoutError:
            reason = "timeout"
    _LOGGER.warning(
        "ESPSomfy-RTS: %s not backed up before Home Assistant's backup (%s); "
        "the previous copy is saved instead",
        controller.device_name,
        reason,
    )


async def async_post_backup(hass: HomeAssistant) -> None:
    """Nothing to undo once Home Assistant's backup is done."""
