"""Device schedules expressed with Home Assistant's fields, and back."""

from __future__ import annotations

from collections.abc import Callable
from datetime import time
from typing import Any

from homeassistant.components.cover import ATTR_POSITION, ATTR_TILT_POSITION

from .const import NAME_MAX_BYTES
from .controller import ESPSomfyAPI, name_fits, ota_error

SCHEDULE_DAYS = ["sun", "mon", "tue", "wed", "thu", "fri", "sat"]
SCHEDULE_MODES = {"position": "position", "my": "my", "tilt_only": "tiltonly"}

Convert = Callable[[int], int]


def _same(value: int) -> int:
    return value


def _inverted(value: int) -> int:
    return 100 - value


def _reversed_by_device(member: dict) -> bool:
    return int(member.get("shadeType", 0)) == 3 or bool(member.get("flipPosition"))


def target_converters(target_type: str, data: dict) -> tuple[Convert, Convert] | None:
    """Position and tilt conversions between Home Assistant and the device for a target.

    Each one is its own inverse. None for a group mixing inverted and regular members, to
    which the device would send the same raw value.
    """
    if target_type == "group":
        members = data.get("linkedShades") or []
        reversed_count = sum(_reversed_by_device(m) for m in members)
        if 0 < reversed_count < len(members):
            return None
        conv = _same if members and reversed_count == len(members) else _inverted
        return conv, conv
    flip = bool(data.get("flipPosition"))
    invert = not flip
    if int(data.get("shadeType", 0)) == 3:
        invert = not invert
    return (_inverted if invert else _same), (_same if flip else _inverted)


def schedule_payload(
    fields: dict[str, Any], to_device: Convert, to_device_tilt: Convert
) -> dict[str, Any]:
    """Device schedule body from the action's or the form's fields."""
    time_ref = fields.get("time_ref", "clock")
    action = fields.get("action", "position")
    at = fields.get("time")
    if isinstance(at, str):
        at = time.fromisoformat(at)
    if time_ref == "clock" and at is None:
        raise ota_error("schedule_needs_time")
    if action == "position" and fields.get(ATTR_POSITION) is None:
        raise ota_error("schedule_needs_position")
    if action == "tilt_only" and fields.get(ATTR_TILT_POSITION) is None:
        raise ota_error("schedule_needs_tilt")
    tilt = fields.get(ATTR_TILT_POSITION)
    position = fields.get(ATTR_POSITION)
    return {
        "dayMask": sum(1 << SCHEDULE_DAYS.index(day) for day in set(fields["days"])),
        "timeRef": time_ref,
        "hour": at.hour if at else 0,
        "minute": at.minute if at else 0,
        "sunOffset": int(fields.get("offset", 0)),
        "positionMode": SCHEDULE_MODES[action],
        "targetPos": to_device(100 if position is None else int(position)),
        "targetTilt": to_device_tilt(int(tilt)) if tilt is not None else -1,
        "enabled": bool(fields.get("enabled", True)),
    }


def schedule_fields(schedule: dict, to_ha: Convert, to_ha_tilt: Convert) -> dict[str, Any]:
    """Form fields describing a schedule as the device stores it."""
    action = next(
        (k for k, v in SCHEDULE_MODES.items() if v == schedule.get("positionMode")),
        "position",
    )
    mask = int(schedule.get("dayMask", 0))
    fields: dict[str, Any] = {
        "days": [day for i, day in enumerate(SCHEDULE_DAYS) if mask & (1 << i)],
        "time_ref": schedule.get("timeRef", "clock"),
        "time": f"{int(schedule.get('hour', 0)):02d}:{int(schedule.get('minute', 0)):02d}:00",
        "offset": int(schedule.get("sunOffset", 0)),
        "action": action,
        "name": schedule.get("name", ""),
        "enabled": bool(schedule.get("enabled", True)),
    }
    if action == "position":
        fields[ATTR_POSITION] = to_ha(int(schedule.get("targetPos", 0)))
    if int(schedule.get("targetTilt", -1)) >= 0:
        fields[ATTR_TILT_POSITION] = to_ha_tilt(int(schedule["targetTilt"]))
    return fields


async def async_store_schedule(
    api: ESPSomfyAPI, schedule_id: int | None, fields: dict[str, Any]
) -> dict[str, Any]:
    """Create a schedule (schedule_id None) or replace one, from Home Assistant's fields.

    fields["target"] is "shade:<id>", "group:<id>" or "scene:<id>".
    """
    kind, _, raw_id = str(fields.get("target") or "").partition(":")
    items = {
        "shade": (api.shades, "shadeId"),
        "group": (api.groups, "groupId"),
        "scene": (api.scenes or [], "id"),
    }.get(kind)
    data = next(
        (i for i in (items[0] if items else []) if str(i.get(items[1])) == raw_id), None
    )
    if data is None:
        raise ota_error("schedule_needs_target")
    if not fields.get("days"):
        raise ota_error("schedule_needs_days")
    if kind == "scene":
        fields = {**fields, "action": "position", ATTR_POSITION: 0, ATTR_TILT_POSITION: None}
        converters: tuple[Convert, Convert] | None = (_same, _same)
    else:
        converters = target_converters(kind, data)
    if converters is None:
        raise ota_error("schedule_mixed_group")
    if not name_fits(fields.get("name") or ""):
        raise ota_error("name_too_long", max=NAME_MAX_BYTES)
    schedule = schedule_payload(fields, *converters)
    schedule.update(
        name=fields.get("name") or data.get("name", ""),
        targetType=kind,
        targetId=int(raw_id),
    )
    if schedule_id is None:
        return await api.add_schedule(schedule)
    await api.save_schedule(schedule_id, schedule)
    return api.schedule(schedule_id) or schedule
