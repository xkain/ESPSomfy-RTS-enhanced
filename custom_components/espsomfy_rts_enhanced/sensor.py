"""Sensors related to ESPSomfy-RTS-HA."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
import statistics
import time

from typing import Any

import aiohttp

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    UnitOfDataRate,
    UnitOfInformation,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import EntityCategory
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_track_point_in_time
from homeassistant.util import dt as dt_util

from .const import (
    EVT_CONNECTED,
    EVT_ETHERNET,
    EVT_LOGINCONTEXT,
    EVT_MEMSTATUS,
    EVT_SCHEDULEREMOVED,
    EVT_SCHEDULESTATE,
    EVT_SHADEADDED,
    EVT_SHADECOMMAND,
    EVT_SHADESTATE,
    EVT_WIFISTRENGTH,
)
from .controller import ESPSomfyController
from .entity import (
    ESPSomfyEntity,
    async_get_schedule_time_labels,
    has_slots,
    resolve_schedule_target,
    schedule_time_label,
    slots_position,
)


@dataclass
class ESPSomfyDiagSensorDescription(SensorEntityDescription):
    """A base class descriptor for a sensor entity."""

    id: str | None = None
    events: dict | None = None
    native_value: any | None = None
    min_interval: int = 0
    value_count: int = 1
    value_fn: Callable[[Any], Any] | None = None


RESET_REASONS = [
    "poweron", "ext", "sw", "panic", "int_wdt", "task_wdt", "wdt",
    "deepsleep", "brownout", "sdio", "prevent_time", "prevent_heap", "unknown",
]


def _reset_reason(code: Any) -> str:
    """Firmware reset code to a state of the enum sensor."""
    val = str(code).lower()
    return val if val in RESET_REASONS else "unknown"


def _since(seconds: Any) -> datetime:
    """Uptime counter (s) to the moment it started."""
    return dt_util.utcnow() - timedelta(seconds=int(seconds))


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up shades for the shade controller."""

    controller = config_entry.runtime_data
    new_entities = []
    data = controller.api.get_config()
    # hardwareProfile only lives on /loginContext (port 80), never on /discovery - see
    # fetch_login_context()'s docstring. Static for the device's lifetime, so a one-off fetch
    # at setup is enough; no live event to subscribe to for it.
    login_context = controller.api.login_context
    if "serverId" in data:
        if "hostname" in data:
            new_entities.append(
                ESPSomfyDiagSensor(
                    controller=controller,
                    cfg=ESPSomfyDiagSensorDescription(
                        key="host_name",
                        translation_key="host_name",
                        entity_category=EntityCategory.DIAGNOSTIC,
                        has_entity_name=True,
                        native_value=data["hostname"],
                        events={},
                        icon="mdi:tag-text",
                    ),
                    data=data,
                )
            )
        if "chipModel" in data:
            chip_model = "ESP32"
            if len(data["chipModel"]):
                chip_model += "-"
                chip_model += data["chipModel"]
            new_entities.append(
                ESPSomfyDiagSensor(
                    controller=controller,
                    cfg=ESPSomfyDiagSensorDescription(
                        key="chip_model",
                        translation_key="chip_model",
                        entity_category=EntityCategory.DIAGNOSTIC,
                        has_entity_name=True,
                        native_value=chip_model.upper(),
                        events={},
                        icon="mdi:cpu-32-bit",
                    ),
                    data=data,
                )
            )
        if "hardwareProfile" in login_context:
            new_entities.append(
                ESPSomfyDiagSensor(
                    controller=controller,
                    cfg=ESPSomfyDiagSensorDescription(
                        key="hardware_profile",
                        translation_key="hardware_profile",
                        entity_category=EntityCategory.DIAGNOSTIC,
                        has_entity_name=True,
                        native_value=login_context["hardwareProfile"],
                        events={EVT_LOGINCONTEXT: "hardwareProfile"},
                        icon="mdi:chip",
                    ),
                    data=data,
                )
            )
        if "resetReason" in login_context:
            new_entities.append(
                ESPSomfyDiagSensor(
                    controller=controller,
                    cfg=ESPSomfyDiagSensorDescription(
                        key="reset_reason",
                        translation_key="reset_reason",
                        entity_category=EntityCategory.DIAGNOSTIC,
                        has_entity_name=True,
                        device_class=SensorDeviceClass.ENUM,
                        options=RESET_REASONS,
                        native_value=_reset_reason(login_context["resetReason"]),
                        events={EVT_LOGINCONTEXT: "resetReason"},
                        value_fn=_reset_reason,
                        icon="mdi:restart-alert",
                    ),
                    data=data,
                )
            )
        # uptime/netUptime have no socket event to keep them ticking, so they are exposed as fixed
        # boot/connect timestamps that HA renders as "X ago" by itself. Stale only if the device
        # reboots while HA keeps running.
        if "uptime" in login_context:
            new_entities.append(
                ESPSomfyDiagSensor(
                    controller=controller,
                    cfg=ESPSomfyDiagSensorDescription(
                        key="boot_time",
                        translation_key="boot_time",
                        entity_category=EntityCategory.DIAGNOSTIC,
                        has_entity_name=True,
                        device_class=SensorDeviceClass.TIMESTAMP,
                        native_value=_since(login_context["uptime"]),
                        events={EVT_LOGINCONTEXT: "uptime"},
                        value_fn=_since,
                        icon="mdi:clock-start",
                    ),
                    data=data,
                )
            )
        if "netUptime" in login_context:
            new_entities.append(
                ESPSomfyDiagSensor(
                    controller=controller,
                    cfg=ESPSomfyDiagSensorDescription(
                        key="net_connected_since",
                        translation_key="net_connected_since",
                        entity_category=EntityCategory.DIAGNOSTIC,
                        has_entity_name=True,
                        device_class=SensorDeviceClass.TIMESTAMP,
                        native_value=_since(login_context["netUptime"]),
                        events={EVT_LOGINCONTEXT: "netUptime"},
                        value_fn=_since,
                        icon="mdi:lan-connect",
                    ),
                    data=data,
                )
            )
        if "connType" in data:
            new_entities.append(
                ESPSomfyDiagSensor(
                    controller=controller,
                    cfg=ESPSomfyDiagSensorDescription(
                        key="conn_type",
                        translation_key="conn_type",
                        entity_category=EntityCategory.DIAGNOSTIC,
                        has_entity_name=True,
                        events={},
                        native_value=data["connType"],
                        icon="mdi:connection",
                    ),
                    data=data,
                )
            )
            if data["connType"] == "Wifi":
                new_entities.append(ESPSomfyWifiStrengthSensor(controller=controller, data=data))
                new_entities.append(
                    ESPSomfyDiagSensor(
                        controller=controller,
                        cfg=ESPSomfyDiagSensorDescription(
                            key="wifi_ssid",
                            translation_key="wifi_ssid",
                            entity_category=EntityCategory.DIAGNOSTIC,
                            has_entity_name=True,
                            icon="mdi:wifi-cog",
                            native_value=data.get("ssid", ""),
                            events={EVT_WIFISTRENGTH: "ssid"},
                        ),
                        data=data,
                    )
                )
                new_entities.append(
                    ESPSomfyDiagSensor(
                        controller=controller,
                        cfg=ESPSomfyDiagSensorDescription(
                            key="wifi_channel",
                            translation_key="wifi_channel",
                            entity_category=EntityCategory.DIAGNOSTIC,
                            has_entity_name=True,
                            icon="mdi:radio-tower",
                            events={EVT_WIFISTRENGTH: "channel"},
                        ),
                        data=data,
                    )
                )
            elif data["connType"] == "Ethernet":
                new_entities.append(
                    ESPSomfyDiagSensor(
                        controller=controller,
                        cfg=ESPSomfyDiagSensorDescription(
                            key="eth_speed",
                            translation_key="eth_speed",
                            entity_category=EntityCategory.DIAGNOSTIC,
                            has_entity_name=True,
                            state_class=SensorStateClass.MEASUREMENT,
                            device_class=SensorDeviceClass.DATA_RATE,
                            unit_of_measurement=UnitOfDataRate.MEGABITS_PER_SECOND,
                            icon="mdi:lan-connect",
                            native_value=data.get("speed", 100),
                            events={EVT_ETHERNET: "speed"},
                        ),
                        data=data,
                    )
                )
                new_entities.append(
                    ESPSomfyDiagSensor(
                        controller=controller,
                        cfg=ESPSomfyDiagSensorDescription(
                            key="eth_full_duplex",
                            translation_key="eth_full_duplex",
                            entity_category=EntityCategory.DIAGNOSTIC,
                            has_entity_name=True,
                            icon="mdi:sync",
                            native_value=bool(data.get("fullduplex", True)),
                            events={EVT_ETHERNET: "fullduplex"},
                        ),
                        data=data,
                    )
                )
        if "memory" in data:
            mem = data["memory"]
            if "free" in mem:
                new_entities.append(
                    ESPSomfyDiagSensor(
                        controller=controller,
                        cfg=ESPSomfyDiagSensorDescription(
                            key="free_memory",
                            translation_key="free_memory",
                            entity_category=EntityCategory.DIAGNOSTIC,
                            has_entity_name=True,
                            device_class=SensorDeviceClass.DATA_SIZE,
                            icon="mdi:memory",
                            state_class=SensorStateClass.MEASUREMENT,
                            unit_of_measurement=UnitOfInformation.BYTES,
                            suggested_display_precision=0,
                            native_value=mem["free"],
                            min_interval=25,
                            value_count=15,
                            events={EVT_MEMSTATUS: "free"},
                        ),
                        data=data,
                    )
                )
            if "max" in mem:
                new_entities.append(
                    ESPSomfyDiagSensor(
                        controller=controller,
                        cfg=ESPSomfyDiagSensorDescription(
                            key="max_memory",
                            translation_key="max_memory",
                            entity_category=EntityCategory.DIAGNOSTIC,
                            has_entity_name=True,
                            icon="mdi:memory",
                            device_class=SensorDeviceClass.DATA_SIZE,
                            unit_of_measurement=UnitOfInformation.BYTES,
                            state_class=SensorStateClass.MEASUREMENT,
                            suggested_display_precision=0,
                            native_value=mem["max"],
                            min_interval=30,
                            value_count=15,
                            events={EVT_MEMSTATUS: "max"},
                        ),
                        data=data,
                    )
                )
            if "min" in mem:
                new_entities.append(
                    ESPSomfyDiagSensor(
                        controller=controller,
                        cfg=ESPSomfyDiagSensorDescription(
                            key="min_memory",
                            translation_key="min_memory",
                            entity_category=EntityCategory.DIAGNOSTIC,
                            has_entity_name=True,
                            icon="mdi:memory",
                            device_class=SensorDeviceClass.DATA_SIZE,
                            min_interval=30,
                            value_count=15,
                            unit_of_measurement=UnitOfInformation.BYTES,
                            state_class=SensorStateClass.MEASUREMENT,
                            suggested_display_precision=0,
                            native_value=mem["min"],
                            events={EVT_MEMSTATUS: "min"},
                        ),
                        data=data,
                    )
                )

        new_entities.append(
            ESPSomfyDiagSensor(
                controller=controller,
                cfg=ESPSomfyDiagSensorDescription(
                    key="ip_addresss",
                    translation_key="ip_addresss",
                    entity_category=EntityCategory.DIAGNOSTIC,
                    has_entity_name=True,
                    icon="mdi:ip",
                    events={},
                    native_value=controller.api.get_data()["host"],
                ),
                data=data,
            )
        )

    # /discovery always masks linkedRemotes: only the authenticated /shades call gives one sensor
    # per real remote (2.x does not fill lastRssi, so 3.x only). A failure here must not take the
    # whole platform down: no remote-RSSI sensors instead.
    if controller.api.supports_remote_rssi:
        try:
            shades_full = await controller.api.load_shades() or []
        except (aiohttp.ClientError, TimeoutError):
            shades_full = []
        for shade in shades_full:
            remotes = shade.get("linkedRemotes") or []
            for index, remote in enumerate(remotes):
                new_entities.append(
                    ESPSomfyRemoteRssiSensor(
                        controller=controller, shade=shade, remote=remote, index=index
                    )
                )

    try:
        schedules = await controller.api.load_schedules() or []
    except (aiohttp.ClientError, TimeoutError):
        schedules = []
    if schedules:
        sun_labels = await async_get_schedule_time_labels(hass)
        for schedule in schedules:
            target = resolve_schedule_target(
                controller, schedule.get("targetType"), schedule.get("targetId")
            )
            time_label = schedule_time_label(schedule, sun_labels)
            new_entities.append(
                ESPSomfyScheduleNextTimeSensor(
                    controller=controller,
                    schedule=schedule,
                    target=target,
                    time_label=time_label,
                )
            )
            # Firmware that knows the last trigger always sends the key, empty or not.
            if "lastRun" in schedule:
                new_entities.append(
                    ESPSomfyScheduleLastRunSensor(
                        controller=controller,
                        schedule=schedule,
                        target=target,
                        time_label=time_label,
                    )
                )

    if "serverId" in data:
        new_entities.append(ESPSomfyLastBackupSensor(controller=controller))
        new_entities.extend(
            ESPSomfyClosureSensor(controller, shade)
            for shade in controller.api.shades
            if has_slots(controller, shade)
        )

    if new_entities:
        async_add_entities(new_entities)


class ESPSomfyDiagSensor(ESPSomfyEntity, SensorEntity):
    """A diagnostic entity for the hub."""

    def __init__(
        self, *, controller: ESPSomfyController, cfg: ESPSomfyDiagSensorDescription, data: any
    ) -> None:
        """Initialize a new diagnostic sensor."""
        super().__init__(data=data, controller=controller)
        self._controller = controller
        self._available = True
        self.events = {}

        self._attr_entity_category = cfg.entity_category
        self._attr_unique_id = f"{cfg.key}_{controller.unique_id}"
        self.entity_description = cfg
        self.events = cfg.events
        self._attr_native_value = cfg.native_value

        self._attr_has_entity_name = cfg.has_entity_name

        self._attr_native_unit_of_measurement = cfg.unit_of_measurement
        self._attr_device_class = cfg.device_class
        self._attr_state_class = cfg.state_class

        self._last_recorded = time.time()
        self._min_interval = cfg.min_interval
        self._value_count = cfg.value_count
        self._value_fn = cfg.value_fn
        self._values = []

    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        if self.registry_entry.disabled:
            return
        if (
            "event" in self._controller.data
            and self._controller.data["event"] in self.events
        ):
            evt = self.events[self._controller.data["event"]]
            if evt in self._controller.data:
                self._values.append(self._controller.data[evt])
                val = self._controller.data[evt]
                if (
                    time.time() > self._last_recorded + self._min_interval
                    or len(self._values) >= self._value_count
                    or not self._available
                ):
                    self._available = True
                    if self._value_count > 1:
                        val = int(statistics.median(self._values))
                    if self._value_fn is not None:
                        val = self._value_fn(val)
                    self._values.clear()
                    self._last_recorded = time.time()
                    if (
                        isinstance(val, datetime)
                        and isinstance(self._attr_native_value, datetime)
                        and abs((val - self._attr_native_value).total_seconds()) < 60
                    ):
                        # Same start read again on reconnection, to the second.
                        return
                    if val != self._attr_native_value:
                        self._attr_native_value = val
                        self.async_write_ha_state()
                elif self._attr_native_value is None:
                    self._attr_native_value = (
                        self._value_fn(val) if self._value_fn is not None else val
                    )
                    self.async_write_ha_state()
        elif (
            self._controller.data["event"] == EVT_CONNECTED
            and "connected" in self._controller.data
        ):
            if self._available != bool(self._controller.data["connected"]):
                self._available = bool(self._controller.data["connected"])
                self.async_write_ha_state()

    @property
    def available(self) -> bool:
        """Indicates whether the sensor is available."""
        return self._available


class ESPSomfyWifiStrengthSensor(ESPSomfyDiagSensor):
    """A wifi strength sensor indicating the current connection strength."""

    def __init__(self, *, controller: ESPSomfyController, data: any) -> None:
        """Initialize a new Wifi strength Sensor."""
        super().__init__(
            controller=controller,
            cfg=ESPSomfyDiagSensorDescription(
                key="wifi_sensor",
                translation_key="wifi_sensor",
                has_entity_name=True,
                device_class=SensorDeviceClass.SIGNAL_STRENGTH,
                entity_category=EntityCategory.DIAGNOSTIC,
                unit_of_measurement="dBm",
                state_class=SensorStateClass.MEASUREMENT,
                icon="mdi:wifi",
                min_interval=30,
                value_count=15,
                events={EVT_WIFISTRENGTH: "strength"},
            ),
            data=data,
        )
        self._available = True

    @property
    def should_poll(self) -> bool:
        """Indicates that the sensor should not poll."""
        return False


class ESPSomfyRemoteRssiSensor(ESPSomfyEntity, SensorEntity):
    """RSSI of one physical remote linked to a shade.

    One entity per entry in linkedRemotes, identified by that remote's own address so a
    second (or third...) linked remote gets its own sensor instead of the two conflating
    into one value. The "Emitter N" label mirrors the firmware's own UI convention
    (data-dev/js/70-somfy.js, REMOTESLIST_LINKED: array position, 1-based) rather than a
    stable slot number, since that's what a user comparing against the device UI expects to
    match - it can drift if a remote is unlinked and HA isn't restarted before a new one is
    added, same as it would in the firmware's own UI.
    """

    # SomfyLinkedRemote::RSSI_UNKNOWN: no frame since boot. Kept as -128 it would read as a
    # real signal and spike the history at every reboot.
    _RSSI_UNKNOWN = -128

    _attr_has_entity_name = True
    _attr_translation_key = "remote_rssi"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_device_class = SensorDeviceClass.SIGNAL_STRENGTH
    _attr_native_unit_of_measurement = SIGNAL_STRENGTH_DECIBELS_MILLIWATT
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_should_poll = False

    def __init__(
        self, *, controller: ESPSomfyController, shade: any, remote: any, index: int
    ) -> None:
        """Initialize a new remote RSSI sensor."""
        super().__init__(data=shade, controller=controller)
        self._controller = controller
        self._shade_id = shade["shadeId"]
        self._remote_address = remote["remoteAddress"]
        self._attr_unique_id = (
            f"{controller.unique_id}_{self._shade_id}_remote_rssi_{self._remote_address}"
        )
        self._attr_translation_placeholders = {"index": str(index + 1)}
        self._available = True
        self._attr_native_value = self._clean(remote.get("lastRssi"))

    @classmethod
    def _clean(cls, rssi: int | None) -> int | None:
        """Map the firmware's RSSI_UNKNOWN sentinel to None ("unknown")."""
        return None if rssi is None or rssi == cls._RSSI_UNKNOWN else rssi

    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        d = self._controller.data
        evt = d.get("event", "")
        if evt == EVT_CONNECTED:
            if "connected" in d and self._available != bool(d["connected"]):
                self._available = bool(d["connected"])
                self.async_write_ha_state()
            return
        if d.get("shadeId") != self._shade_id:
            return
        rssi = None
        found = False
        if evt in (EVT_SHADESTATE, EVT_SHADEADDED) and "linkedRemotes" in d:
            for remote in d["linkedRemotes"] or []:
                if remote.get("remoteAddress") == self._remote_address:
                    rssi = remote.get("lastRssi")
                    found = True
                    break
        elif evt == EVT_SHADECOMMAND and d.get("source") == "remote":
            # shadeCommand carries the lastRssi of the frame that triggered it, for every press.
            # Trust it only for "remote": an "internal" (HA) command echoes the last real rssi,
            # 0 before any press.
            if d.get("sourceAddress") == self._remote_address and "lastRssi" in d:
                rssi = d["lastRssi"]
                found = True
        if not found:
            return
        rssi = self._clean(rssi)
        if rssi != self._attr_native_value:
            self._attr_native_value = rssi
            self.async_write_ha_state()

    @property
    def available(self) -> bool:
        """Indicates whether the sensor is available."""
        return self._available


def next_occurrence(
    hour: int, minute: int, day_mask: int, now: datetime | None = None
) -> datetime | None:
    """Next local datetime at hour:minute on a day of the mask (bit 0 = Sunday)."""
    now = now or dt_util.now()
    for offset in range(8):
        day = now + timedelta(days=offset)
        if not day_mask & (1 << ((day.weekday() + 1) % 7)):
            continue
        at = day.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if at > now:
            return at
    return None


class ESPSomfyScheduleNextTimeSensor(ESPSomfyEntity, SensorEntity):
    """Next trigger of one schedule, attached to its target shade/group.

    A clock schedule has its time in /schedules. A sunrise/sunset one only gets it from
    the scheduleState event (the firmware resolves it daily), so it stays unknown until
    the first one arrives; that day's solar time is reused for the following days.
    """

    _attr_has_entity_name = True
    _attr_translation_key = "schedule_next_time"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:clock-outline"
    _attr_should_poll = False

    def __init__(
        self,
        *,
        controller: ESPSomfyController,
        schedule: Any,
        target: Any,
        time_label: str = "",
    ) -> None:
        """Initialize a new schedule next-run sensor."""
        super().__init__(data=target, controller=controller)
        self._controller = controller
        self._schedule_id = schedule["id"]
        self._attr_unique_id = (
            f"{controller.unique_id}_schedule_{self._schedule_id}_next_time"
        )
        self._attr_translation_placeholders = {
            "name": schedule.get("name") or str(self._schedule_id),
            "time": time_label,
        }
        self._available = True
        self._enabled = bool(schedule.get("enabled", True))
        self._day_mask = int(schedule.get("dayMask", 127))
        self._hhmm: tuple[int, int] | None = None
        if schedule.get("timeRef") == "clock":
            hour, minute = schedule.get("hour"), schedule.get("minute")
            if hour is not None and minute is not None:
                self._hhmm = (int(hour), int(minute))
        else:
            # Missing from /schedules on older firmware: only the event gives it then.
            self._hhmm = self._parse_hhmm(schedule.get("nextTime"))
        self._unsub_timer = None
        self._recompute()

    @staticmethod
    def _parse_hhmm(value: Any) -> tuple[int, int] | None:
        """Parse the firmware's "HH:MM", or None."""
        if not isinstance(value, str) or ":" not in value:
            return None
        try:
            hour, minute = (int(x) for x in value.split(":", 1))
        except ValueError:
            return None
        return (hour, minute)

    def _recompute(self) -> None:
        if self._unsub_timer is not None:
            self._unsub_timer()
            self._unsub_timer = None
        value = None
        if self._enabled and self._hhmm is not None:
            value = next_occurrence(*self._hhmm, self._day_mask)
        self._attr_native_value = value
        if value is not None and self.hass is not None:
            self._unsub_timer = async_track_point_in_time(
                self.hass, self._on_passed, value + timedelta(seconds=1)
            )

    @callback
    def _on_passed(self, _now) -> None:
        self._unsub_timer = None
        self._recompute()
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        """Arm the timer once hass is known."""
        await super().async_added_to_hass()
        self._recompute()
        self.async_on_remove(self._cancel_timer)

    def _cancel_timer(self) -> None:
        if self._unsub_timer is not None:
            self._unsub_timer()
            self._unsub_timer = None

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        d = self._controller.data
        evt = d.get("event", "")
        if evt == EVT_CONNECTED:
            if "connected" in d and self._available != bool(d["connected"]):
                self._available = bool(d["connected"])
                self.async_write_ha_state()
            return
        if evt not in (EVT_SCHEDULESTATE, EVT_SCHEDULEREMOVED) or d.get("id") != self._schedule_id:
            return
        if evt == EVT_SCHEDULEREMOVED:
            self._available = False
            self.async_write_ha_state()
            return
        if "enabled" in d:
            self._enabled = bool(d["enabled"])
        if (hhmm := self._parse_hhmm(d.get("nextTime"))) is not None:
            self._hhmm = hhmm
        self._recompute()
        self.async_write_ha_state()

    @property
    def available(self) -> bool:
        """Indicates whether the sensor is available."""
        return self._available


class ESPSomfyScheduleLastRunSensor(ESPSomfyEntity, SensorEntity):
    """Last time one schedule fired, as kept by the device (lost when it reboots)."""

    _attr_has_entity_name = True
    _attr_translation_key = "schedule_last_run"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:clock-check-outline"
    _attr_should_poll = False

    def __init__(
        self,
        *,
        controller: ESPSomfyController,
        schedule: Any,
        target: Any,
        time_label: str = "",
    ) -> None:
        """Initialize a new schedule last-run sensor."""
        super().__init__(data=target, controller=controller)
        self._controller = controller
        self._schedule_id = schedule["id"]
        self._attr_unique_id = (
            f"{controller.unique_id}_schedule_{self._schedule_id}_last_run"
        )
        self._attr_translation_placeholders = {
            "name": schedule.get("name") or str(self._schedule_id),
            "time": time_label,
        }
        self._available = True
        self._attr_native_value = self._parse(schedule.get("lastRun"))

    @staticmethod
    def _parse(value: Any) -> datetime | None:
        if not isinstance(value, str) or not value:
            return None
        return dt_util.parse_datetime(value)

    @callback
    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        d = self._controller.data
        evt = d.get("event", "")
        if evt == EVT_CONNECTED:
            if "connected" in d and self._available != bool(d["connected"]):
                self._available = bool(d["connected"])
                self.async_write_ha_state()
            return
        if evt not in (EVT_SCHEDULESTATE, EVT_SCHEDULEREMOVED) or d.get("id") != self._schedule_id:
            return
        if evt == EVT_SCHEDULEREMOVED:
            self._available = False
            self.async_write_ha_state()
            return
        if (value := self._parse(d.get("lastRun"))) is not None and value != self._attr_native_value:
            self._attr_native_value = value
            self.async_write_ha_state()

    @property
    def available(self) -> bool:
        """Indicates whether the sensor is available."""
        return self._available


class ESPSomfyLastBackupSensor(ESPSomfyEntity, SensorEntity):
    """Newest backup file kept in Home Assistant for this device."""

    _attr_has_entity_name = True
    _attr_translation_key = "last_backup"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_device_class = SensorDeviceClass.TIMESTAMP
    _attr_icon = "mdi:content-save-outline"
    _attr_should_poll = False

    def __init__(self, *, controller: ESPSomfyController) -> None:
        """Initialize the last backup sensor."""
        super().__init__(data=None, controller=controller)
        self._controller = controller
        self._attr_unique_id = f"{controller.unique_id}_last_backup"
        self._attr_extra_state_attributes = {"count": 0}

    async def async_added_to_hass(self) -> None:
        """Read the backup folder now and after each change."""
        await super().async_added_to_hass()
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass, self._controller.api.backup_signal, self._schedule_refresh
            )
        )
        await self._async_refresh()

    @callback
    def _schedule_refresh(self) -> None:
        self.coordinator.config_entry.async_create_task(self.hass, self._async_refresh())

    async def _async_refresh(self) -> None:
        newest, count = await self._controller.api.async_backup_summary()
        self._attr_native_value = newest
        self._attr_extra_state_attributes = {"count": count}
        self.async_write_ha_state()

    @callback
    def _handle_coordinator_update(self) -> None:
        """The folder lives in Home Assistant: device events do not change it."""


class ESPSomfyClosureSensor(ESPSomfyEntity, SensorEntity):
    """Tell a closed roller shutter from one resting on its sill with the slots open."""

    _attr_has_entity_name = True
    _attr_translation_key = "closure"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["open", "slots", "closed"]

    def __init__(self, controller: ESPSomfyController, shade: dict) -> None:
        """Initialize the closure sensor of a shutter."""
        super().__init__(controller=controller, data=shade)
        self._shade_id = shade["shadeId"]
        self._flip = False
        self._available = True
        self._attr_native_value = None
        self._attr_unique_id = f"{controller.unique_id}_{self._shade_id}_closure"
        self._read(shade)

    def _read(self, data: dict) -> bool:
        """Follow the position, at rest only: a closing shutter passes through the slots."""
        self._flip = bool(data.get("flipPosition", self._flip))
        if "position" not in data or int(data.get("direction", 0)) != 0:
            return False
        position = int(data["position"])
        if position == slots_position(self._flip):
            value = "slots"
        else:
            value = "closed" if position == (0 if self._flip else 100) else "open"
        if value == self._attr_native_value:
            return False
        self._attr_native_value = value
        return True

    def _handle_coordinator_update(self) -> None:
        """Handle updated data from the coordinator."""
        d = self.controller.data
        evt = d.get("event", "")
        if evt == EVT_CONNECTED:
            if "connected" in d and self._available != bool(d["connected"]):
                self._available = bool(d["connected"])
                self.async_write_ha_state()
        elif evt == EVT_SHADESTATE and d.get("shadeId") == self._shade_id and self._read(d):
            self.async_write_ha_state()

    @property
    def icon(self) -> str:
        """Icon of the shutter."""
        if self._attr_native_value == "open":
            return "mdi:window-shutter-open"
        return "mdi:window-shutter"

    @property
    def available(self) -> bool:
        """Indicates whether the device is connected."""
        return self._available
