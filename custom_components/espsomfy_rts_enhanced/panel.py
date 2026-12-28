"""Sidebar panel of the integration and the websocket commands it calls."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from datetime import timedelta
from functools import wraps
import hashlib
from pathlib import Path
from typing import Any

from aiohttp import web
import voluptuous as vol

from homeassistant.components import frontend, panel_custom, websocket_api
from homeassistant.components.http import HomeAssistantView, StaticPathConfig
from homeassistant.components.http.auth import async_sign_path
from homeassistant.const import EVENT_PANELS_UPDATED
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.http import KEY_HASS

from .const import (
    BACKUP_DAYS,
    CONF_BACKUP_AT,
    CONF_BACKUP_AUTO,
    CONF_BACKUP_DAYS,
    CONF_DEV_CHANNEL,
    DOMAIN,
    NAME_MAX_BYTES,
    SIGNAL_PANEL,
    SIGNAL_PANEL_SCENE,
)
from .controller import ESPSomfyController, name_fits, ota_error
from .schedules import (
    _same,
    async_store_schedule,
    reversed_by_device,
    schedule_fields,
    target_converters,
)

PANEL_PATH = "espsomfy-rts"
STATIC_URL = f"/{DOMAIN}_panel"
FRONTEND_DIR = Path(__file__).parent / "frontend"
DRY_CONTACT_TYPES = (9, 10)
WS = f"{DOMAIN}/panel"
DOWNLOAD_VALIDITY = timedelta(minutes=10)
DOWNLOAD_URL = f"/api/{DOMAIN}/backup/{{entry_id}}/{{name}}"


class ESPSomfyBackupView(HomeAssistantView):
    """Serve a backup file kept for a device, behind Home Assistant's authentication."""

    url = DOWNLOAD_URL
    name = f"api:{DOMAIN}:backup"
    requires_auth = True

    async def get(self, request: web.Request, entry_id: str, name: str) -> web.StreamResponse:
        """Send the file as an attachment."""
        entry = request.app[KEY_HASS].config_entries.async_get_entry(entry_id)
        controller = None
        if entry is not None and entry.domain == DOMAIN:
            controller = getattr(entry, "runtime_data", None)
        path = await controller.api.async_backup_path(name) if controller else None
        if path is None:
            return web.Response(status=404)
        filename = f"ESPSomfyRTS_{controller.server_id}_{name}"
        return web.FileResponse(
            path, headers={"Content-Disposition": f'attachment; filename="{filename}"'}
        )


async def async_setup_panel(hass: HomeAssistant) -> None:
    """Serve the panel's files, register its commands once, and show it in the sidebar."""
    if not hass.data.get(WS):
        hass.data[WS] = True
        await hass.http.async_register_static_paths(
            [StaticPathConfig(STATIC_URL, str(FRONTEND_DIR), False)]
        )
        hass.http.register_view(ESPSomfyBackupView())
        for command in COMMANDS:
            websocket_api.async_register_command(hass, command)
    stamp = await hass.async_add_executor_job(_stamp)
    if PANEL_PATH in hass.data.get(frontend.DATA_PANELS, {}):
        return
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_PATH,
        webcomponent_name="espsomfy-rts-panel",
        sidebar_title="ESPSomfy RTS",
        sidebar_icon="mdi:window-shutter",
        module_url=f"{STATIC_URL}/espsomfy-panel.js?v={stamp}",
        config={"base": STATIC_URL, "stamp": stamp},
        require_admin=True,
        config_panel_domain=DOMAIN,
    )
    hass.data[frontend.DATA_PANELS][PANEL_PATH].show_in_sidebar = False
    hass.bus.async_fire(EVENT_PANELS_UPDATED)


@callback
def async_remove_panel(hass: HomeAssistant, removed_entry_id: str) -> None:
    """Take the panel out of the sidebar when the last device is removed.

    Not on unload: every save reloads the entry, and the panel would close under the user.
    """
    if not any(
        e.entry_id != removed_entry_id for e in hass.config_entries.async_entries(DOMAIN)
    ):
        frontend.async_remove_panel(hass, PANEL_PATH, warn_if_unknown=False)


def _stamp() -> str:
    digest = hashlib.sha1()
    for path in sorted(FRONTEND_DIR.rglob("*")):
        if path.is_file():
            digest.update(path.read_bytes())
    return digest.hexdigest()[:10]


def _command(
    name: str, schema: dict
) -> Callable[[Callable[..., Awaitable[Any]]], Callable[..., Any]]:
    """A websocket command bound to one device, whose errors carry a translation key."""

    def wrap(func: Callable[..., Awaitable[Any]]) -> Callable[..., Any]:
        @websocket_api.websocket_command(
            {vol.Required("type"): f"{WS}/{name}", vol.Required("entry_id"): str, **schema}
        )
        @websocket_api.require_admin
        @websocket_api.async_response
        @wraps(func)
        async def handler(hass: HomeAssistant, connection, msg: dict) -> None:
            entry = hass.config_entries.async_get_entry(msg["entry_id"])
            controller = None
            if entry is not None and entry.domain == DOMAIN:
                controller = getattr(entry, "runtime_data", None)
            if controller is None or not controller.api.is_configured:
                connection.send_error(msg["id"], "not_loaded", "Device not loaded")
                return
            try:
                result = await func(hass, controller, msg)
            except HomeAssistantError as err:
                connection.send_error(
                    msg["id"], getattr(err, "translation_key", None) or "failed", str(err)
                )
                return
            connection.send_result(msg["id"], result)

        return handler

    return wrap


@websocket_api.websocket_command({vol.Required("type"): f"{WS}/devices"})
@websocket_api.require_admin
@callback
def ws_devices(hass: HomeAssistant, connection, msg: dict) -> None:
    """Devices handled by the integration."""
    ent_reg = er.async_get(hass)
    devices = []
    for entry in hass.config_entries.async_entries(DOMAIN):
        controller = getattr(entry, "runtime_data", None)
        entry_id = entry.entry_id
        if not isinstance(controller, ESPSomfyController) or not controller.api.is_configured:
            continue
        devices.append(
            {
                "entry_id": entry_id,
                "name": controller.device_name,
                "host": controller.api.get_host(),
                "url": controller.api.get_config_url(),
                "version": controller.version,
                "update_entity": ent_reg.async_get_entity_id(
                    "update", DOMAIN, f"update_{controller.unique_id}"
                ),
            }
        )
    connection.send_result(msg["id"], sorted(devices, key=lambda d: d["name"].casefold()))


@websocket_api.websocket_command({vol.Required("type"): f"{WS}/subscribe"})
@websocket_api.require_admin
@callback
def ws_subscribe(hass: HomeAssistant, connection, msg: dict) -> None:
    """Tell the panel which device changed, so it reads it again."""

    @callback
    def forward(entry_id: str) -> None:
        connection.send_message(websocket_api.event_message(msg["id"], {"entry_id": entry_id}))

    @callback
    def forward_scene(entry_id: str, data: dict) -> None:
        progress = {k: data.get(k) for k in ("sceneId", "step", "steps", "done")}
        connection.send_message(
            websocket_api.event_message(msg["id"], {"entry_id": entry_id, "scene": progress})
        )

    unsubs = (
        async_dispatcher_connect(hass, SIGNAL_PANEL, forward),
        async_dispatcher_connect(hass, SIGNAL_PANEL_SCENE, forward_scene),
    )
    connection.subscriptions[msg["id"]] = lambda: [unsub() for unsub in unsubs]
    connection.send_result(msg["id"])


def _cover(ent_reg: er.EntityRegistry, unique_id: str) -> str | None:
    return ent_reg.async_get_entity_id("cover", DOMAIN, unique_id)


def _scene_step(step: dict, shades: dict[int, dict]) -> dict:
    shade = shades.get(step.get("shadeId"))
    to_ha, to_ha_tilt = (target_converters("shade", shade) if shade else None) or (_same, _same)
    tilt = int(step.get("tilt", -1))
    return {
        "shade": step.get("shadeId"),
        "mode": step.get("mode", "position"),
        "pos": to_ha(int(step.get("pos", 0))),
        "tilt": to_ha_tilt(tilt) if tilt >= 0 else None,
    }


@_command("state", {})
async def ws_state(hass: HomeAssistant, controller: ESPSomfyController, msg: dict) -> dict:
    """Everything the panel shows for one device."""
    api = controller.api
    await api.refresh_pairing()
    ent_reg = er.async_get(hass)
    uid = controller.unique_id
    shades = [
        s for s in api.shades
        if "shadeId" in s and int(s.get("shadeType", 0)) not in DRY_CONTACT_TYPES
    ]
    groups = [g for g in api.groups if "groupId" in g]
    targets = {f"shade:{s['shadeId']}": ("shade", s) for s in shades}
    by_id = {s["shadeId"]: s for s in shades}
    targets |= {f"group:{g['groupId']}": ("group", g) for g in groups}

    schedules = None
    if api.schedules is not None:
        schedules = []
        for schedule in api.schedules:
            key = f"{schedule.get('targetType')}:{schedule.get('targetId')}"
            converters = (
                target_converters(*targets[key]) if key in targets else None
            ) or (lambda v: v, lambda v: v)
            schedules.append(
                {
                    "id": schedule["id"],
                    "target": key,
                    **schedule_fields(schedule, *converters),
                    **({"action": "scene"} if schedule.get("targetType") == "scene" else {}),
                    "next_time": schedule.get("nextTime"),
                    "last_run": schedule.get("lastRun") or None,
                }
            )

    return {
        "name_max": NAME_MAX_BYTES,
        "dev_channel": bool(api.dev_channel),
        "relay_ota": api.relay_ota,
        "free_groups": api.supports_free_groups,
        "rooms": [
            {"id": r["roomId"], "name": r.get("name") or str(r["roomId"])}
            for r in api.rooms
            if "roomId" in r
        ],
        "shades": [
            {
                "id": s["shadeId"],
                "name": s.get("name", ""),
                "room": s.get("roomId", 0),
                "up_time": s.get("upTime", 0) / 1000,
                "down_time": s.get("downTime", 0) / 1000,
                "has_tilt": int(s.get("tiltType", 0)) != 0 or bool(s.get("hasTilt")),
                "tilt_time_up": s.get("tiltTimeUp", 0) / 1000,
                "tilt_time_down": s.get("tiltTimeDown", 0) / 1000,
                "tilt_time": (
                    s["tiltTime"] / 1000 if "tiltTime" in s and "tiltTimeUp" not in s else None
                ),
                "tilt_steps": s.get("tiltSteps", 0),
                "flip_commands": bool(s.get("flipCommands")),
                "flip_position": bool(s.get("flipPosition")),
                "opposite": reversed_by_device(s),
                "entity_id": _cover(ent_reg, f"{uid}_{s['shadeId']}"),
            }
            for s in shades
        ],
        "groups": [
            {
                "id": g["groupId"],
                "name": g.get("name", ""),
                "room": g.get("roomId", 0),
                "members": [m.get("shadeId") for m in g.get("linkedShades") or []],
                "free": g["groupType"] == 1 if "groupType" in g else None,
                "paired": [
                    m["shadeId"]
                    for m in g.get("linkedShades") or []
                    if int(g.get("pairedShades") or 0) >> (m["shadeId"] - 1) & 1
                ],
                "schedulable": target_converters("group", g) is not None,
                "entity_id": _cover(ent_reg, f"{uid}_group{g['groupId']}"),
            }
            for g in groups
        ],
        "schedules": schedules,
        "scenes": None
        if api.scenes is None
        else [
            {
                "id": sc["id"],
                "name": sc.get("name", ""),
                "room": sc.get("roomId", 0),
                "confirm": bool(sc.get("confirm")),
                "steps": [_scene_step(step, by_id) for step in sc.get("steps") or []],
                "entity_id": ent_reg.async_get_entity_id("scene", DOMAIN, f"{uid}_scene_{sc['id']}"),
            }
            for sc in api.scenes
            if "id" in sc
        ],
        "backups": await api.async_backup_list(),
        "backup_schedule": controller.backup_schedule,
    }


def _changed(hass: HomeAssistant, controller: ESPSomfyController) -> None:
    hass.config_entries.async_schedule_reload(controller.config_entry_id)


def _check_name(name: str) -> str:
    name = name.strip()
    if not name or not name_fits(name):
        raise ota_error("name_too_long", max=NAME_MAX_BYTES)
    return name


@_command(
    "save_shade",
    {
        vol.Required("shade_id"): int,
        vol.Required("name"): str,
        vol.Required("room"): int,
        vol.Required("up_time"): vol.Coerce(float),
        vol.Required("down_time"): vol.Coerce(float),
        vol.Optional("tilt_time_up"): vol.Coerce(float),
        vol.Optional("tilt_time_down"): vol.Coerce(float),
        vol.Optional("tilt_time"): vol.Coerce(float),
        vol.Required("flip_commands"): bool,
        vol.Required("flip_position"): bool,
    },
)
async def ws_save_shade(hass: HomeAssistant, controller: ESPSomfyController, msg: dict) -> None:
    """Name, room, travel times and inversions of one equipment."""
    fields = {
        "name": _check_name(msg["name"]),
        "roomId": msg["room"],
        "upTime": round(msg["up_time"] * 1000),
        "downTime": round(msg["down_time"] * 1000),
        "flipCommands": msg["flip_commands"],
        "flipPosition": msg["flip_position"],
    }
    if "tilt_time_up" in msg:
        fields["tiltTimeUp"] = round(msg["tilt_time_up"] * 1000)
        fields["tiltTimeDown"] = round(msg.get("tilt_time_down", 0) * 1000)
    if "tilt_time" in msg:
        fields["tiltTime"] = round(msg["tilt_time"] * 1000)
    await controller.api.save_shade(msg["shade_id"], fields)
    _changed(hass, controller)


def _selectable(api) -> set[int]:
    return {
        s["shadeId"] for s in api.shades
        if "shadeId" in s and int(s.get("shadeType", 0)) not in DRY_CONTACT_TYPES
    }


def _free_members(api, group_id: int, chosen: list[int]) -> dict:
    """Fields giving a free group the chosen members, those the panel does not show being kept."""
    group = next((g for g in api.groups if g.get("groupId") == group_id), {})
    if group.get("groupType") != 1:
        raise ota_error("group_not_free")
    shown = _selectable(api)
    before = [m["shadeId"] for m in group.get("linkedShades") or []]
    members = [i for i in before if i in chosen or i not in shown]
    members += [i for i in dict.fromkeys(chosen) if i in shown and i not in before]
    if not members:
        raise ota_error("group_needs_member")
    # With the type, the device refuses the list if the group was paired in the meantime.
    return {"groupType": 1, "linkedShades": members}


@_command(
    "save_group",
    {
        vol.Required("group_id"): int,
        vol.Required("name"): str,
        vol.Required("room"): int,
        vol.Optional("members"): [int],
    },
)
async def ws_save_group(hass: HomeAssistant, controller: ESPSomfyController, msg: dict) -> None:
    """Name and room of one group, and members of a free one.

    The members of a paired group are linked on the device, which pairs them.
    """
    fields = {"name": _check_name(msg["name"]), "roomId": msg["room"]}
    if "members" in msg:
        fields |= _free_members(controller.api, msg["group_id"], msg["members"])
    await controller.api.save_group(msg["group_id"], fields)
    _changed(hass, controller)


@_command(
    "add_group",
    {
        vol.Required("name"): str,
        vol.Required("room"): int,
        vol.Required("members"): [int],
    },
)
async def ws_add_group(hass: HomeAssistant, controller: ESPSomfyController, msg: dict) -> None:
    """Create a free group."""
    api = controller.api
    if not api.supports_free_groups:
        raise ota_error("group_not_free")
    members = [i for i in dict.fromkeys(msg["members"]) if i in _selectable(api)]
    if not members:
        raise ota_error("group_needs_member")
    await api.add_free_group(_check_name(msg["name"]), msg["room"], members)
    _changed(hass, controller)


@_command("delete_group", {vol.Required("group_id"): int})
async def ws_delete_group(hass: HomeAssistant, controller: ESPSomfyController, msg: dict) -> None:
    """Delete a free group. A paired one goes in the device interface: its motors must forget it."""
    await controller.api.delete_free_group(msg["group_id"])
    _changed(hass, controller)


@_command(
    "save_schedule",
    {
        vol.Optional("schedule_id"): int,
        vol.Required("target"): str,
        vol.Required("days"): [str],
        vol.Required("time_ref"): vol.In(["clock", "sunrise", "sunset"]),
        vol.Optional("time"): str,
        vol.Optional("offset", default=0): int,
        vol.Required("action"): vol.In(["position", "my", "tilt_only", "scene"]),
        vol.Optional("position"): vol.All(int, vol.Range(0, 100)),
        vol.Optional("tilt_position"): vol.All(int, vol.Range(0, 100)),
        vol.Optional("name", default=""): str,
        vol.Required("enabled"): bool,
    },
)
async def ws_save_schedule(
    hass: HomeAssistant, controller: ESPSomfyController, msg: dict
) -> None:
    """Create a schedule, or replace one."""
    await async_store_schedule(controller.api, msg.get("schedule_id"), msg)
    _changed(hass, controller)


@_command("delete_schedule", {vol.Required("schedule_id"): int})
async def ws_delete_schedule(
    hass: HomeAssistant, controller: ESPSomfyController, msg: dict
) -> None:
    """Delete a schedule."""
    await controller.api.delete_schedule(msg["schedule_id"])
    _changed(hass, controller)


@_command("enable_schedule", {vol.Required("schedule_id"): int, vol.Required("enabled"): bool})
async def ws_enable_schedule(
    hass: HomeAssistant, controller: ESPSomfyController, msg: dict
) -> None:
    """Turn a schedule on or off, without reloading anything."""
    await controller.api.set_schedule_enabled(msg["schedule_id"], msg["enabled"])
    if schedule := controller.api.schedule(msg["schedule_id"]):
        schedule["enabled"] = msg["enabled"]


@_command("backup", {})
async def ws_backup(hass: HomeAssistant, controller: ESPSomfyController, msg: dict) -> None:
    """Save the device configuration now."""
    if not await controller.create_backup():
        raise ota_error("backup_failed", host=controller.api.get_host())


@_command("delete_backup", {vol.Optional("name"): str})
async def ws_delete_backup(
    hass: HomeAssistant, controller: ESPSomfyController, msg: dict
) -> None:
    """Delete one kept backup, or all of them without a name."""
    try:
        if "name" in msg:
            await controller.api.async_delete_backup(msg["name"])
        else:
            await controller.api.async_prune_backups(0)
    except OSError as err:
        raise ota_error("backup_delete_failed", error=err) from err


@_command("download_backup", {vol.Required("name"): str})
async def ws_download_backup(
    hass: HomeAssistant, controller: ESPSomfyController, msg: dict
) -> dict:
    """A short-lived link to one kept backup."""
    if await controller.api.async_backup_path(msg["name"]) is None:
        raise ota_error("backup_failed", host=controller.api.get_host())
    return {
        "url": async_sign_path(
            hass,
            DOWNLOAD_URL.format(entry_id=controller.config_entry_id, name=msg["name"]),
            DOWNLOAD_VALIDITY,
        )
    }


@_command(
    "backup_schedule",
    {
        vol.Required("auto"): bool,
        vol.Required("days"): [vol.In(BACKUP_DAYS)],
        vol.Required("at"): vol.Match(r"^([01]\d|2[0-3]):[0-5]\d$"),
    },
)
async def ws_backup_schedule(
    hass: HomeAssistant, controller: ESPSomfyController, msg: dict
) -> None:
    """Days and time of the scheduled backup; nothing is reloaded."""
    entry = hass.config_entries.async_get_entry(controller.config_entry_id)
    hass.config_entries.async_update_entry(
        entry,
        options={
            **entry.options,
            CONF_BACKUP_AUTO: msg["auto"],
            CONF_BACKUP_DAYS: msg["days"],
            CONF_BACKUP_AT: msg["at"],
        },
    )
    controller.arm_backup_schedule(msg["auto"], msg["days"], msg["at"])


@_command("dev_channel", {vol.Required("enabled"): bool})
async def ws_dev_channel(hass: HomeAssistant, controller: ESPSomfyController, msg: dict) -> None:
    """Offer the development builds, or stop offering them."""
    entry = hass.config_entries.async_get_entry(controller.config_entry_id)
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_DEV_CHANNEL: msg["enabled"]}
    )
    controller.api.dev_channel = msg["enabled"]
    _changed(hass, controller)


COMMANDS = (
    ws_devices,
    ws_subscribe,
    ws_state,
    ws_save_shade,
    ws_save_group,
    ws_add_group,
    ws_delete_group,
    ws_save_schedule,
    ws_delete_schedule,
    ws_enable_schedule,
    ws_backup,
    ws_delete_backup,
    ws_download_backup,
    ws_backup_schedule,
    ws_dev_channel,
)
