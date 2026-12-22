"""Take over the entities of a box set up with the original espsomfy_rts integration.

Nothing here touches the original entry: the user disables it, approves a summary, and
removes it afterwards. Entities keep their entity_id, history and dashboards.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

ORIGIN_DOMAIN = "espsomfy_rts"
CONF_ADOPT_FROM = "adopt_from"
CONF_ADOPT_DROP_ORPHANS = "adopt_drop_orphans"
CONF_ADOPT_NAMES = "adopt_names"
ISSUE_FINISH = "finish_adoption"

_TARGET_RE = r"^(?:(?:sun|wind|sunswitch|binaryswitch)_)?(group_)?{uid}_(group)?(\d+)$"
_REFERENCE_RE = re.compile(rf'"{ORIGIN_DOMAIN}(?:\.|")')


@callback
def origin_entry(hass: HomeAssistant, unique_id: str) -> ConfigEntry | None:
    """The original integration's entry for this box, if there is one."""
    for entry in hass.config_entries.async_entries(ORIGIN_DOMAIN, include_ignore=False):
        if entry.unique_id == unique_id:
            return entry
    return None


@callback
def origin_is_stopped(entry: ConfigEntry) -> bool:
    """Entities can only be moved once the user has disabled the original entry."""
    return entry.disabled_by is not None and entry.state is not ConfigEntryState.LOADED


def _target(unique_id: str, uid: str) -> tuple[str, int] | None:
    m = re.match(_TARGET_RE.format(uid=re.escape(uid)), unique_id)
    if m is None:
        return None
    return ("group" if m[1] or m[2] else "shade", int(m[3]))


@callback
def orphans(
    hass: HomeAssistant, origin: ConfigEntry, shades: set[int], groups: set[int]
) -> list[er.RegistryEntry]:
    """Original entities of a shade or group the box no longer declares."""
    uid = origin.unique_id or ""
    found = []
    for ent in er.async_entries_for_config_entry(er.async_get(hass), origin.entry_id):
        target = _target(ent.unique_id, uid)
        if target is None:
            continue
        kind, number = target
        if number not in (shades if kind == "shade" else groups):
            found.append(ent)
    return found


@callback
def references(hass: HomeAssistant) -> list[str]:
    """Automations and scripts still calling the original integration."""
    found = []
    for key in ("automation", "script"):
        component = hass.data.get(key)
        for entity in getattr(component, "entities", []):
            raw = getattr(entity, "raw_config", None)
            if raw and _REFERENCE_RE.search(json.dumps(raw, default=str)):
                found.append(entity.entity_id)
    return sorted(found)


@callback
def shown_names(hass: HomeAssistant, origin: ConfigEntry) -> dict[str, str]:
    """Names the original entities display now, or would display if they were enabled."""
    dev_reg = dr.async_get(hass)
    names = {}
    for ent in er.async_entries_for_config_entry(er.async_get(hass), origin.entry_id):
        state = hass.states.get(ent.entity_id)
        if state is not None and "friendly_name" in state.attributes:
            names[ent.entity_id] = state.name
            continue
        device = dev_reg.async_get(ent.device_id) if ent.device_id else None
        parts = (device and (device.name_by_user or device.name), ent.name or ent.original_name)
        if name := " ".join(part for part in parts if part):
            names[ent.entity_id] = name
    return names


def _kept_name(shown: str | None, device_name: str) -> str | None:
    """Entity name that keeps the old display under this device, when one can.

    Home Assistant always puts the device name first: an old name that does not start
    with it cannot be kept. An empty name shows the device name alone.
    """
    if shown and shown == device_name:
        return ""
    prefix = f"{device_name} "
    if shown and shown.startswith(prefix) and len(shown) > len(prefix):
        return shown[len(prefix):]
    return None


@callback
def async_adopt(
    hass: HomeAssistant,
    entry: ConfigEntry,
    hub_name: str,
    shades: dict[int, str],
    groups: dict[int, str],
) -> None:
    """Move the original entities into this entry, before its platforms load them."""
    origin = hass.config_entries.async_get_entry(entry.data[CONF_ADOPT_FROM])
    if origin is not None and origin.domain == ORIGIN_DOMAIN:
        if not origin_is_stopped(origin):
            raise ConfigEntryNotReady(
                translation_domain=DOMAIN,
                translation_key="adopt_origin_active",
                translation_placeholders={"name": origin.title},
            )
        ent_reg = er.async_get(hass)
        dev_reg = dr.async_get(hass)
        stale = {e.entity_id for e in orphans(hass, origin, set(shades), set(groups))}
        names = entry.data.get(CONF_ADOPT_NAMES) or {}
        uid = origin.unique_id or ""
        old_hub = dev_reg.async_get_device_by_identifier((ORIGIN_DOMAIN, uid), origin.entry_id)
        hub = dev_reg.async_get_device_by_identifier((DOMAIN, uid), entry.entry_id)
        if old_hub and hub:
            if old_hub.name_by_user and not hub.name_by_user:
                dev_reg.async_update_device(hub.id, name_by_user=old_hub.name_by_user)
                hub_name = old_hub.name_by_user
            if old_hub.area_id and not hub.area_id:
                dev_reg.async_update_device(hub.id, area_id=old_hub.area_id)
        # The equipment takes the old name of its cover or dry contact: displayed names stay.
        main_names: dict[tuple[str, int], str] = {}
        for ent in er.async_entries_for_config_entry(ent_reg, origin.entry_id):
            target = _target(ent.unique_id, uid)
            if ent.entity_id in stale or target is None or not (name := names.get(ent.entity_id)):
                continue
            if ent.domain == "cover" or ent.unique_id.startswith("binaryswitch_"):
                main_names[target] = name
        moved = 0
        device_areas: dict[tuple[str, int], str] = {}
        for ent in er.async_entries_for_config_entry(ent_reg, origin.entry_id):
            if ent.entity_id in stale:
                if entry.data.get(CONF_ADOPT_DROP_ORPHANS):
                    ent_reg.async_remove(ent.entity_id)
                continue
            device = dev_reg.async_get(ent.device_id) if ent.device_id else None
            updates: dict[str, Any] = {}
            target = _target(ent.unique_id, origin.unique_id or "")
            if target is None:
                device_name = hub_name
            else:
                known = shades if target[0] == "shade" else groups
                device_name = main_names.get(target) or known.get(target[1], "")
            if target is not None and ent.domain == "cover":
                # A group entity has a name of its own, which would come twice.
                updates["name"] = "" if target[0] == "group" else None
            elif (name := _kept_name(names.get(ent.entity_id), device_name)) is not None:
                updates["name"] = name
            if target is not None and ent.area_id is None and device is not None and device.area_id:
                device_areas.setdefault(target, device.area_id)
            if ent.disabled_by is er.RegistryEntryDisabler.CONFIG_ENTRY:
                updates["disabled_by"] = None
            ent_reg.async_update_entity_platform(
                ent.entity_id, DOMAIN, new_config_entry_id=entry.entry_id, new_device_id=None
            )
            if updates:
                ent_reg.async_update_entity(ent.entity_id, **updates)
            moved += 1
        for kind, number in main_names.keys() | device_areas.keys():
            dev = dev_reg.async_get_or_create(
                config_entry_id=entry.entry_id, identifiers={(DOMAIN, f"{kind}_{uid}_{number}")}
            )
            changes: dict[str, Any] = {}
            if dev.name_by_user is None and (name := main_names.get((kind, number))):
                changes["name_by_user"] = name
            if dev.area_id is None and (area_id := device_areas.get((kind, number))):
                changes["area_id"] = area_id
            if changes:
                dev_reg.async_update_device(dev.id, **changes)
        _LOGGER.info("ESPSomfy-RTS: %s entities taken over from %s", moved, origin.title)
        _write_finish_issue(hass, entry, origin.entry_id, origin.title)
    hass.config_entries.async_update_entry(
        entry,
        data={
            k: v
            for k, v in entry.data.items()
            if k not in (CONF_ADOPT_FROM, CONF_ADOPT_DROP_ORPHANS, CONF_ADOPT_NAMES)
        },
    )


def _write_finish_issue(hass: HomeAssistant, entry: ConfigEntry, origin_id: str, name: str) -> None:
    ir.async_create_issue(
        hass,
        DOMAIN,
        f"{ISSUE_FINISH}_{entry.entry_id}",
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key=ISSUE_FINISH,
        translation_placeholders={
            "name": name,
            "calls": "\n".join(f"- `{c}`" for c in references(hass)) or "—",
        },
        data={"origin": origin_id, "name": name},
    )


@callback
def async_refresh_finish_issue(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Update the "finish the takeover" repair, or drop it once nothing is left to do."""
    issue_id = f"{ISSUE_FINISH}_{entry.entry_id}"
    issue = ir.async_get(hass).async_get_issue(DOMAIN, issue_id)
    if issue is None or not hass.is_running:
        return
    data = issue.data or {}
    origin = hass.config_entries.async_get_entry(data.get("origin", ""))
    if origin is None and not references(hass):
        ir.async_delete_issue(hass, DOMAIN, issue_id)
        return
    _write_finish_issue(hass, entry, data.get("origin", ""), data.get("name", ""))
