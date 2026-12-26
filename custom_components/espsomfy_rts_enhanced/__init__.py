"""The ESPSomfy RTS integration."""

from __future__ import annotations

from collections.abc import Mapping
from enum import IntFlag
import logging
import re
from typing import Any

from homeassistant.config_entries import SIGNAL_CONFIG_ENTRY_CHANGED, ConfigEntry
from homeassistant.const import (
    EVENT_CALL_SERVICE,
    EVENT_HOMEASSISTANT_STARTED,
    EVENT_HOMEASSISTANT_STOP,
    SERVICE_RELOAD,
)
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.device_registry import DeviceEntry
from homeassistant.helpers.dispatcher import async_dispatcher_connect, async_dispatcher_send
from homeassistant.helpers.event import async_call_later

from .const import (
    CONF_BACKUP_AT,
    CONF_BACKUP_AUTO,
    CONF_BACKUP_DAYS,
    CONF_DEV_CHANNEL,
    DOMAIN,
    PLATFORMS,
    SIGNAL_PANEL,
)
from .adoption import CONF_ADOPT_FROM, async_adopt, async_refresh_finish_issue
from .controller import ESPSomfyAPI, ESPSomfyController
from .entity import has_slots, hub_device_info
from .panel import async_remove_panel, async_setup_panel
from .registry_sync import async_follow_registry

_LOGGER = logging.getLogger(__name__)


class ESPSomfyRTSEntityFeature(IntFlag):
    """Supported features of ESPSomfy-RTS Entities."""

    REBOOT = 1
    BACKUP = 2


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up ESPSomfy-RTS from a config entry."""
    options = {CONF_DEV_CHANNEL, CONF_BACKUP_AUTO, CONF_BACKUP_DAYS, CONF_BACKUP_AT}
    if set(entry.options) - options:
        hass.config_entries.async_update_entry(
            entry, options={k: v for k, v in entry.options.items() if k in options}
        )
    api = ESPSomfyAPI(hass, entry.entry_id, entry.data)
    api.dev_channel = bool(entry.options.get(CONF_DEV_CHANNEL, False))
    controller = ESPSomfyController(entry, hass, api)
    entry.runtime_data = controller

    await api.get_initial()
    if not api.is_configured:
        if api.bad_credentials:
            # Rejected: no retry would succeed, and each one uses up the brute-force quota.
            raise ConfigEntryAuthFailed(
                f"ESPSomfy-RTS at {api.get_api_url()} rejected the stored credentials"
            )
        if api.needs_credentials:
            raise ConfigEntryAuthFailed(
                f"Authentication required for {api.get_api_url()} but no credentials are stored"
            )
        raise ConfigEntryNotReady(
            f"Could not find ESPSomfy-RTS device with address {api.get_api_url()}"
            + (f": {api.connect_error}" if api.connect_error else "")
        )

    hass.config_entries.async_update_entry(entry, title=api.deviceName)
    dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id, **hub_device_info(controller)
    )
    if CONF_ADOPT_FROM in entry.data:
        async_adopt(
            hass,
            entry,
            controller.device_name,
            {s["shadeId"]: s.get("name", "") for s in api.shades if "shadeId" in s},
            {g["groupId"]: g.get("name", "") for g in api.groups if "groupId" in g},
        )
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    _async_follow_finish_issue(hass, entry)
    controller.update_origin_firmware_issue()

    async def _async_ws_close(_: Event) -> None:
        await controller.ws_close()

    entry.async_on_unload(
        hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, _async_ws_close)
    )

    _async_remove_orphans(hass, entry, controller)
    entry.async_on_unload(async_follow_registry(hass, entry, controller))

    # No add_update_listener: this line is not reached when setup fails, so the flows
    # reload the entry themselves.
    await controller.ws_connect()
    controller.arm_backup_schedule(
        bool(entry.options.get(CONF_BACKUP_AUTO, False)),
        list(entry.options.get(CONF_BACKUP_DAYS, [])),
        entry.options.get(CONF_BACKUP_AT, "03:00"),
    )
    entry.async_on_unload(controller.disarm_backup_schedule)
    await async_setup_panel(hass)
    async_dispatcher_send(hass, SIGNAL_PANEL, entry.entry_id)
    return True


def _present_device_ids(controller: ESPSomfyController) -> set[str]:
    """Identifiers of the hub and of every shade and group the device declares."""
    api = controller.api
    uid = controller.unique_id
    ids = {uid}
    ids |= {f"shade_{uid}_{s['shadeId']}" for s in api.shades if "shadeId" in s}
    ids |= {f"group_{uid}_{g['groupId']}" for g in api.groups if "groupId" in g}
    return ids


@callback
def _async_follow_finish_issue(hass: HomeAssistant, entry: ConfigEntry) -> None:
    @callback
    def _refresh(*_: object) -> None:
        async_refresh_finish_issue(hass, entry)

    # Home Assistant fires nothing once scripts are reloaded, nor when a script or an
    # automation is deleted: look again shortly after.
    cancel_later: CALLBACK_TYPE | None = None

    @callback
    def _cancel_later() -> None:
        nonlocal cancel_later
        if cancel_later is not None:
            cancel_later()
            cancel_later = None

    @callback
    def _refresh_later(_: Event) -> None:
        nonlocal cancel_later
        _cancel_later()
        cancel_later = async_call_later(hass, 5, _refresh)

    @callback
    def _script_reload(data: Mapping[str, Any]) -> bool:
        return data["domain"] == "script" and data["service"] == SERVICE_RELOAD

    @callback
    def _removed(data: Mapping[str, Any]) -> bool:
        return data["action"] == "remove" and data["entity_id"].startswith(
            ("automation.", "script.")
        )

    _refresh()
    for event in (EVENT_HOMEASSISTANT_STARTED, "automation_reloaded"):
        entry.async_on_unload(hass.bus.async_listen(event, _refresh))
    entry.async_on_unload(
        hass.bus.async_listen(EVENT_CALL_SERVICE, _refresh_later, event_filter=_script_reload)
    )
    entry.async_on_unload(
        hass.bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, _refresh_later, event_filter=_removed)
    )
    entry.async_on_unload(_cancel_later)
    entry.async_on_unload(
        async_dispatcher_connect(hass, SIGNAL_CONFIG_ENTRY_CHANGED, _refresh)
    )


@callback
def _async_remove_orphans(
    hass: HomeAssistant, entry: ConfigEntry, controller: ESPSomfyController
) -> None:
    """Drop devices and entities of what no longer exists on the device.

    Only what the device positively reported as gone is removed: a list that could not be
    read (schedules on 2.x, remotes without the key) leaves its entities alone. Listened
    remotes are never read at setup, so their devices are left to the user.
    """
    api = controller.api
    uid = controller.unique_id
    expected = _present_device_ids(controller)

    dev_reg = dr.async_get(hass)
    for device in dr.async_entries_for_config_entry(dev_reg, entry.entry_id):
        ids = {i[1] for i in device.identifiers if i[0] == DOMAIN}
        if not ids or ids & expected or any(i.startswith("listener_") for i in ids):
            continue
        _LOGGER.debug("ESPSomfy-RTS: removing orphan device %s", device.name)
        dev_reg.async_remove_device(device.id)

    ent_reg = er.async_get(hass)
    schedule_ids = (
        {s.get("id") for s in api.schedules} if api.schedules is not None else None
    )
    scene_ids = {s.get("id") for s in api.scenes} if api.scenes is not None else None
    remotes = None
    if api.shades_with_secrets is not None:
        remotes = {
            (s["shadeId"], r.get("remoteAddress"))
            for s in api.shades_with_secrets
            for r in s.get("linkedRemotes") or []
        }
    sched_re = re.compile(rf"^{re.escape(uid)}_schedule_(\d+)_")
    scene_re = re.compile(rf"^{re.escape(uid)}_scene_(\d+)$")
    slots_ids = {s["shadeId"] for s in api.shades if "shadeId" in s and has_slots(controller, s)}
    slots_re = re.compile(rf"^{re.escape(uid)}_(\d+)_(?:closure|slots)$")
    rssi_re = re.compile(rf"^{re.escape(uid)}_(\d+)_remote_rssi_(\d+)$")
    for ent in er.async_entries_for_config_entry(ent_reg, entry.entry_id):
        if schedule_ids is not None and (m := sched_re.match(ent.unique_id)):
            if int(m[1]) not in schedule_ids:
                ent_reg.async_remove(ent.entity_id)
        elif scene_ids is not None and (m := scene_re.match(ent.unique_id)):
            if int(m[1]) not in scene_ids:
                ent_reg.async_remove(ent.entity_id)
        elif remotes is not None and (m := rssi_re.match(ent.unique_id)):
            if (int(m[1]), int(m[2])) not in remotes:
                ent_reg.async_remove(ent.entity_id)
        elif (m := slots_re.match(ent.unique_id)) and int(m[1]) not in slots_ids:
            ent_reg.async_remove(ent.entity_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    await entry.runtime_data.ws_close()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_config_entry_device(
    hass: HomeAssistant, config_entry: ConfigEntry, device_entry: DeviceEntry
) -> bool:
    """Only let go of what the device no longer declares."""
    controller = getattr(config_entry, "runtime_data", None)
    if controller is None:
        return True
    present = _present_device_ids(controller)
    return not any(i[0] == DOMAIN and i[1] in present for i in device_entry.identifiers)


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Drop the sidebar panel with the last device."""
    async_remove_panel(hass, entry.entry_id)
