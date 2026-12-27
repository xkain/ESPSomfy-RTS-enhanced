"""Controller for all the devices."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import datetime, timedelta
import gzip
import hashlib
import json
import logging
import os
import re
import secrets
import time
from typing import Any
from urllib.parse import quote

import aiohttp
from yarl import URL

from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PASSWORD, CONF_PIN, CONF_USERNAME
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import (
    device_registry as dr,
    entity_registry as er,
    issue_registry as ir,
)
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_call_later, async_track_time_change
from homeassistant.helpers.translation import async_get_translations
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util

from .const import (
    NAME_MAX_BYTES,
    BACKUP_DAYS,
    BACKUP_KEEP,
    API_DISCOVERY,
    API_GROUPCOMMAND,
    API_GROUPS,
    API_NEXTGROUP,
    API_HOMECOMMAND,
    API_LOGIN,
    API_SAVESCHEDULE,
    API_ADDGROUP,
    API_ADDSCHEDULE,
    API_DELETEGROUP,
    API_DELETESCHEDULE,
    API_SAVEGROUP,
    API_SAVESHADE,
    API_SCHEDULES,
    API_SCENES,
    API_APPLYSCENE,
    API_SETMYPOSITION,
    API_SETPOSITIONS,
    API_SETSENSOR,
    API_SHADECOMMAND,
    API_SHADES,
    API_TILTCOMMAND,
    DOMAIN,
    EVT_CONNECTED,
    EVT_ETHERNET,
    EVT_FWSTATUS,
    EVT_GROUPADDED,
    EVT_GROUPREMOVED,
    EVT_GROUPSTATE,
    EVT_LISTENER,
    EVT_LOGINCONTEXT,
    EVT_MEMSTATUS,
    EVT_SCHEDULEREMOVED,
    EVT_SCHEDULESTATE,
    EVT_SCENEPROGRESS,
    EVT_SCENEREMOVED,
    EVT_SCENESTATE,
    EVT_SHADEADDED,
    EVT_SHADECOMMAND,
    EVT_SHADEREMOVED,
    EVT_SHADESTATE,
    EVT_UPDPROGRESS,
    EVT_WIFISTRENGTH,
    FW_PAGES_ROOT,
    FW_RAW_ROOT,
    FW_V2_REPO,
    ISSUE_ORIGIN_FIRMWARE,
    ISSUE_V3_USB,
    OTA_CATALOG_URL,
    SIGNAL_PANEL,
    SIGNAL_PANEL_SCENE,
)

_LOGGER = logging.getLogger(__name__)

# Default REST timeout: without it, aiohttp waits 5 minutes for a silent device.
API_TIMEOUT = aiohttp.ClientTimeout(total=15)
BACKUP_TIMEOUT = aiohttp.ClientTimeout(total=60)
RELEASES_TIMEOUT = aiohttp.ClientTimeout(total=30)
# How long a scheduled backup waits out a movement, an update or an outage.
BACKUP_RETRY = 120
BACKUP_BUSY_TRIES = 3
BACKUP_BUSY_WAIT = 2
BACKUP_DEFER_MAX = timedelta(hours=1)

# Events that change the entity list: the entry is reloaded to follow them.
RESYNC_EVENTS = (
    EVT_SHADEADDED,
    EVT_SHADEREMOVED,
    EVT_GROUPADDED,
    EVT_GROUPREMOVED,
    EVT_SCHEDULEREMOVED,
    EVT_SCENEREMOVED,
)
RESYNC_DELAY = 5
PANEL_EVENTS = (
    *RESYNC_EVENTS,
    EVT_GROUPSTATE,
    EVT_SCHEDULESTATE,
    EVT_FWSTATUS,
    EVT_CONNECTED,
)


class SocketListener:
    """Listen to the device's socket on the Home Assistant event loop.

    The device sends the raw text "Connected" once the handshake is accepted, then
    socket.io-like frames "42[<event>,<json>]". Under a PIN a stale or missing key is
    refused with a 401 at the handshake (v3), or lets the socket open and closes it
    without ever sending "Connected" (older firmware): `auth_rejects` counts both.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        session: aiohttp.ClientSession,
        url: Callable[[], str],
        onpacket: Callable[[dict], None],
        onopen: Callable[[], None],
        onclose: Callable[[], None],
        onerror: Callable[[Exception], None],
    ) -> None:
        """Initialize a new socket listener."""
        self.hass = hass
        self._session = session
        # Called on every attempt: the key (HMAC of PIN + IP) may have changed meanwhile.
        self._url = url
        self.onpacket = onpacket
        self.onopen = onopen
        self.onclose = onclose
        self.onerror = onerror
        self.connected = False
        self.filter: list[str] | None = None
        self.reconnects = 0
        self.auth_rejects = 0
        self._should_stop = False
        self._task: asyncio.Task | None = None
        self._ws: aiohttp.ClientWebSocketResponse | None = None

    def set_filter(self, arr: list[str]) -> None:
        """Only these events reach onpacket."""
        self.filter = list(arr)

    async def connect(self) -> None:
        """Start the connection loop in the background."""
        self._should_stop = False
        self._task = self.hass.async_create_background_task(
            self._run(), f"{DOMAIN} socket"
        )

    async def close(self) -> None:
        """Stop the loop and close the socket."""
        self._should_stop = True
        if self._ws is not None and not self._ws.closed:
            await self._ws.close()
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except (asyncio.CancelledError, Exception):  # noqa: BLE001
                pass
            self._task = None

    async def _run(self) -> None:
        while not self._should_stop:
            established = False
            opened = False
            rejected = False
            try:
                self._ws = await asyncio.wait_for(
                    self._session.ws_connect(self._url(), heartbeat=20, autoping=True),
                    timeout=15,
                )
                opened = True
                async for msg in self._ws:
                    if msg.type == aiohttp.WSMsgType.TEXT:
                        if self._handle(msg.data):
                            established = True
                    elif msg.type in (aiohttp.WSMsgType.CLOSED, aiohttp.WSMsgType.ERROR):
                        break
            except asyncio.CancelledError:
                raise
            except aiohttp.WSServerHandshakeError as err:
                _LOGGER.debug("ESPSomfy-RTS socket error: %s", err)
                rejected = err.status == 401
                if not rejected:
                    self.onerror(err)
            except Exception as err:  # noqa: BLE001
                # Device off, connection refused, timeout: nothing exceptional here.
                _LOGGER.debug("ESPSomfy-RTS socket error: %s", err)
                self.onerror(err)
            finally:
                if self._ws is not None and not self._ws.closed:
                    await self._ws.close()
                self._ws = None
                self.connected = False
            if self._should_stop:
                return
            if rejected or (opened and not established):
                self.auth_rejects += 1
            if opened or rejected:
                self.onclose()
            # Quick retry after a real session (device reboot); otherwise a growing delay, capped at
            # one minute.
            self.reconnects += 1
            delay = 1 if established else min(5 * self.reconnects, 60)
            await asyncio.sleep(delay)

    def _handle(self, message: str) -> bool:
        """Dispatch one text frame. Return True for the "Connected" greeting."""
        if message.lower() == "connected":
            self.reconnects = 0
            self.auth_rejects = 0
            self.connected = True
            self.onopen()
            return True
        if not message.startswith("42["):
            return False
        ndx = message.find(",")
        if ndx < 0:
            return False
        event = message[3:ndx]
        if self.filter and event not in self.filter:
            return False
        try:
            data = json.loads(message[ndx + 1 : -1])
        except ValueError:
            _LOGGER.debug("ESPSomfy-RTS: unparseable %s payload: %s", event, message)
            return False
        if not isinstance(data, dict):
            return False
        data["event"] = event
        try:
            self.onpacket(data)
        except Exception:  # noqa: BLE001
            # An unexpected packet must not close the socket.
            _LOGGER.exception("ESPSomfy-RTS: error while handling %s", event)
        return False


class ESPSomfyController(DataUpdateCoordinator):
    """Data coordinator/controller for receiving from espsomfy_RTS."""

    def __init__(self, entry: ConfigEntry, hass: HomeAssistant, api: ESPSomfyAPI) -> None:
        """Initialize data coordinator."""
        super().__init__(hass, _LOGGER, config_entry=entry, name=DOMAIN)
        self.config_entry_id = entry.entry_id
        self.api = api
        self.ws_listener: SocketListener | None = None
        # One key renewal per run of failures, re-armed when the socket reopens.
        self._reauth_tried = False
        self._reauth_requested = False
        self._resync_unsub: CALLBACK_TYPE | None = None
        # Callback set by the event platform to create heard remotes on the fly.
        self.listener_handler: Callable[[dict], None] | None = None
        self._backup_auto = False
        self._backup_days: list[str] = []
        self._backup_at = "03:00"
        self._backup_unsub: CALLBACK_TYPE | None = None
        self._backup_retry: CALLBACK_TYPE | None = None

    @property
    def device_name(self) -> str:
        """Get the device name from the host."""
        return self.api.deviceName

    @property
    def server_id(self) -> str:
        """Get the server id from the api."""
        return self.api.server_id

    @property
    def unique_id(self) -> str:
        """Get a unique id for the controller."""
        return f"espsomfy_{self.server_id}"

    @property
    def model(self) -> str:
        """Get the model for the controller."""
        return self.api.model

    @property
    def version(self) -> str:
        """Get the current version for the controller."""
        return self.api.version

    @property
    def latest_version(self) -> str:
        """Get the latest version for the controller."""
        return self.api.latest_version

    @property
    def v3_needs_usb(self) -> bool:
        """True when a v2 device is offered a v3, whose partition table only a USB install brings."""
        return self.v3_target_needs_usb(self.latest_version)

    def v3_target_needs_usb(self, target: str | None) -> bool:
        """True when installing target would cross from v2 to v3."""
        if self.relay_ota or not target:
            return False
        current = ESPSomfyAPI.version_rank(self.version)[0]
        return current != (0, 0, 0) and current[0] < 3 and ESPSomfyAPI.version_rank(target)[0][0] >= 3

    @callback
    def update_origin_firmware_issue(self) -> None:
        """Offer a backup while the device runs the original firmware, which cannot update online."""
        v3_issue_id = f"{ISSUE_V3_USB}_{self.config_entry_id}"
        if self.v3_needs_usb:
            ir.async_create_issue(
                self.hass,
                DOMAIN,
                v3_issue_id,
                is_fixable=True,
                severity=ir.IssueSeverity.WARNING,
                translation_key=ISSUE_V3_USB,
                translation_placeholders={
                    "name": self.device_name,
                    "version": self.version,
                    "latest": str(self.latest_version),
                },
                data={"entry_id": self.config_entry_id},
            )
        else:
            ir.async_delete_issue(self.hass, DOMAIN, v3_issue_id)
        issue_id = f"{ISSUE_ORIGIN_FIRMWARE}_{self.config_entry_id}"
        rank = ESPSomfyAPI.version_rank(self.version)[0]
        if rank == (0, 0, 0) or rank >= (2, 5, 0):
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)
            return
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            issue_id,
            is_fixable=True,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_ORIGIN_FIRMWARE,
            translation_placeholders={"name": self.device_name, "version": self.version},
            data={"entry_id": self.config_entry_id},
        )

    @property
    def check_for_update(self) -> bool:
        """Indicate whether the firmware should check for updates."""
        return self.api.check_for_update

    @property
    def internet_available(self) -> bool:
        """Indicates whether the ESPSomfy-RTS hardware has internet access."""
        return self.api.internet_available

    @property
    def can_update(self) -> bool:
        """Get a flag that indicates whether the firmware can be updated."""
        return self.api.can_update

    async def ws_close(self) -> None:
        """Close the tasks and sockets."""
        self._cancel_resync()
        if self.ws_listener is not None:
            await self.ws_listener.close()
            self.ws_listener = None

    async def ws_connect(self):
        """Connect to WebSocket."""
        if self.ws_listener is not None:
            await self.ws_listener.close()
        self.ws_listener = SocketListener(
            self.hass,
            self.api.session,
            self.api.get_sock_url,
            self.ws_onpacket,
            self.ws_onopen,
            self.ws_onclose,
            self.ws_onerror,
        )
        self.ws_listener.set_filter(
            [
                EVT_SHADEADDED,
                EVT_SHADEREMOVED,
                EVT_SHADESTATE,
                EVT_SHADECOMMAND,
                EVT_GROUPSTATE,
                EVT_GROUPADDED,
                EVT_GROUPREMOVED,
                EVT_FWSTATUS,
                EVT_UPDPROGRESS,
                EVT_WIFISTRENGTH,
                EVT_ETHERNET,
                EVT_MEMSTATUS,
                EVT_SCHEDULESTATE,
                EVT_SCHEDULEREMOVED,
                EVT_SCENESTATE,
                EVT_SCENEREMOVED,
                EVT_SCENEPROGRESS,
                EVT_LISTENER,
            ]
        )
        await self.ws_listener.connect()

    async def create_backup(self) -> bool:
        """Create a backup of the configuration and stores it in HA."""
        return await self.api.create_backup()

    @property
    def backup_schedule(self) -> dict[str, Any]:
        """The scheduled backup settings, and when it runs next."""
        nxt = self.next_backup()
        return {
            "auto": self._backup_auto,
            "days": self._backup_days,
            "at": self._backup_at,
            "next": nxt.isoformat() if nxt else None,
        }

    def arm_backup_schedule(self, auto: bool, days: list[str], at: str) -> None:
        """Save the configuration on the chosen days at `at`, Home Assistant's local time."""
        self.disarm_backup_schedule()
        self._backup_auto = auto
        self._backup_days = [d for d in BACKUP_DAYS if d in days]
        self._backup_at = at
        if not auto or not self._backup_days:
            return
        hour, minute = (int(x) for x in at.split(":"))

        @callback
        def _run(now: datetime) -> None:
            if BACKUP_DAYS[dt_util.as_local(now).isoweekday() % 7] in self._backup_days:
                self.config_entry.async_create_task(
                    self.hass, self._try_backup(dt_util.utcnow() + BACKUP_DEFER_MAX), "backup"
                )

        self._backup_unsub = async_track_time_change(
            self.hass, _run, hour=hour, minute=minute, second=0
        )

    @callback
    def disarm_backup_schedule(self) -> None:
        """Stop the scheduled backup, and any attempt waiting to run."""
        for unsub in (self._backup_unsub, self._backup_retry):
            if unsub is not None:
                unsub()
        self._backup_unsub = self._backup_retry = None

    def next_backup(self) -> datetime | None:
        """When the next scheduled backup runs, or None."""
        if not self._backup_auto or not self._backup_days:
            return None
        hour, minute = (int(x) for x in self._backup_at.split(":"))
        now = dt_util.now()
        t = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        if t <= now:
            t += timedelta(days=1)
        while BACKUP_DAYS[t.isoweekday() % 7] not in self._backup_days:
            t += timedelta(days=1)
        return t

    def backup_blocker(self) -> str | None:
        """Why a scheduled backup must wait, or None."""
        if not (self.ws_listener and self.ws_listener.connected):
            return "offline"
        ent_reg = er.async_get(self.hass)
        for ent in er.async_entries_for_config_entry(ent_reg, self.config_entry_id):
            state = self.hass.states.get(ent.entity_id)
            if state is None:
                continue
            if ent.domain == "cover" and state.state in ("opening", "closing"):
                return "movement"
            if ent.domain == "update" and state.attributes.get("in_progress"):
                return "update"
        return None

    async def _try_backup(self, deadline: datetime) -> None:
        self._backup_retry = None
        blocker = self.backup_blocker()
        if blocker is None and await self.create_backup():
            return
        if dt_util.utcnow() >= deadline:
            _LOGGER.warning(
                "ESPSomfy-RTS: scheduled backup of %s given up after an hour (%s)",
                self.device_name,
                blocker or "refused by the device",
            )
            return
        _LOGGER.debug("ESPSomfy-RTS: scheduled backup deferred (%s)", blocker or "refused")

        @callback
        def _again(_now: datetime) -> None:
            self._backup_retry = None
            self.config_entry.async_create_task(self.hass, self._try_backup(deadline), "backup")

        self._backup_retry = async_call_later(self.hass, BACKUP_RETRY, _again)

    async def update_firmware(
        self, version, on_progress: Callable[[int], None] | None = None
    ) -> bool:
        """Start the firmware update process."""
        return await self.api.update_firmware(version, on_progress)

    @property
    def relay_ota(self) -> bool:
        """True when the firmware expects the image to be pushed to it."""
        return self.api.relay_ota

    async def refresh_catalog(self, force: bool = False) -> None:
        """Re-read the published firmware catalog."""
        await self.api.refresh_catalog(force)

    async def fetch_release_notes(self, version: str) -> str | None:
        """Fetch the release notes."""
        return await self.api.fetch_release_notes(version)

    async def check_releases(self) -> bool:
        """Have firmware that downloads its own updates ask GitHub now."""
        return await self.api.check_releases()

    @callback
    def _schedule_resync(self, reason: str) -> None:
        """Reload the entry shortly, so entities follow what changed on the device.

        Debounced: deleting a schedule from the device's UI can emit several events in a row.
        """
        _LOGGER.debug("ESPSomfy-RTS: %s, reloading the entry", reason)
        self._cancel_resync()

        @callback
        def _reload(_now=None) -> None:
            self._resync_unsub = None
            self.hass.config_entries.async_schedule_reload(self.config_entry_id)

        self._resync_unsub = self.hass.loop.call_later(RESYNC_DELAY, _reload).cancel

    def _cancel_resync(self) -> None:
        if self._resync_unsub is not None:
            self._resync_unsub()
            self._resync_unsub = None

    @callback
    def _sync_device_name(self, identifier: str, name: str | None) -> None:
        """Follow a rename done in the device's UI, unless the user renamed it in HA."""
        if not name:
            return
        dev_registry = dr.async_get(self.hass)
        dev = dev_registry.async_get_device_by_identifier(
            (DOMAIN, identifier), self.config_entry_id
        )
        if dev is not None and dev.name != name:
            dev_registry.async_update_device(dev.id, name=name)

    @callback
    def ws_onpacket(self, data: dict) -> None:
        """Packet from the websocket."""
        evt = data.get("event")
        if evt == EVT_FWSTATUS:
            self.api.set_firmware(data)
            self.update_origin_firmware_issue()
        elif evt in RESYNC_EVENTS:
            self._schedule_resync(evt)
        elif (
            evt == EVT_SCHEDULESTATE
            and data.get("id") is not None
            and not self.api.knows_schedule(data["id"])
        ):
            self._schedule_resync("new schedule")
        elif evt == EVT_SCHEDULESTATE and self.api.schedule_renamed(data):
            self._schedule_resync("schedule edited")
        elif evt == EVT_SCENESTATE and self.api.scene_changed(data):
            self._schedule_resync("scene added or renamed")
        elif evt == EVT_GROUPSTATE and self.api.group_members_changed(data):
            self._schedule_resync("group members changed")
        elif evt == EVT_SHADESTATE and "shadeId" in data:
            self._sync_device_name(
                f"shade_{self.unique_id}_{data['shadeId']}", data.get("name")
            )
            if self.api.follow_shade_name(data):
                async_dispatcher_send(self.hass, SIGNAL_PANEL, self.config_entry_id)
        elif evt == EVT_GROUPSTATE and "groupId" in data:
            self.api.follow_group_type(data)
            self._sync_device_name(
                f"group_{self.unique_id}_{data['groupId']}", data.get("name")
            )
        elif evt == EVT_LISTENER and self.listener_handler is not None:
            self.listener_handler(data)
        if evt == EVT_SCHEDULESTATE and (known := self.api.schedule(data.get("id"))):
            known.update(data)
        if evt in PANEL_EVENTS:
            async_dispatcher_send(self.hass, SIGNAL_PANEL, self.config_entry_id)
        if evt == EVT_SCENEPROGRESS:
            async_dispatcher_send(self.hass, SIGNAL_PANEL_SCENE, self.config_entry_id, data)
        self.async_set_updated_data(data=data)

    @callback
    def ws_onopen(self) -> None:
        """Websocket is opened."""
        self._reauth_tried = False
        self._reauth_requested = False
        _LOGGER.debug("ESPSomfy-RTS Socket was opened")
        # The connection works: a pending re-authentication is no longer needed.
        if entry := self.hass.config_entries.async_get_entry(self.config_entry_id):
            for flow in entry.async_get_active_flows(self.hass, {SOURCE_REAUTH}):
                self.hass.config_entries.flow.async_abort(flow["flow_id"])
        if self.api.is_configured:
            self.async_set_updated_data(data={"event": EVT_CONNECTED, "connected": True})
        # A device reboot shows here: uptime and restart reason are read again.
        self.config_entry.async_create_background_task(
            self.hass, self._refresh_login_context(), "login context"
        )

    async def _refresh_login_context(self) -> None:
        ctx = await self.api.fetch_login_context()
        if ctx:
            self.async_set_updated_data(data={**ctx, "event": EVT_LOGINCONTEXT})

    @callback
    def ws_onerror(self, exception) -> None:
        """Error on the socket connection."""
        self.async_set_updated_data(data={"event": EVT_CONNECTED, "connected": False})

    @callback
    def ws_onclose(self) -> None:
        """Socket closed."""
        self.async_set_updated_data(data={"event": EVT_CONNECTED, "connected": False})
        # Handshake refused repeatedly: stale key or a PIN was set. Renew the key once; if it is
        # still refused, ask for credentials but keep retrying: the device may go back to a keyless
        # mode by itself.
        if self.ws_listener is None or self.ws_listener.auth_rejects < 3:
            return
        if not self._reauth_tried:
            self._reauth_tried = True
            self.config_entry.async_create_background_task(
                self.hass, self._refresh_socket_key(), "socket key"
            )
        elif not self._reauth_requested and not self.api.has_api_key():
            self._reauth_requested = True
            self.config_entry.async_create_background_task(
                self.hass, self._request_reauth(), "reauth"
            )

    async def _request_reauth(self) -> None:
        """Ask the user for the device's credentials, if the device really wants a key."""
        ctx = await self.api.fetch_login_context()
        if ctx is not None and (
            int(ctx.get("type", 0)) == 0 or int(ctx.get("permissions", 0)) & 0x01
        ):
            # No key required for the socket: a passing refusal, the retries handle it.
            self._reauth_requested = False
            return
        _LOGGER.warning(
            "ESPSomfy-RTS (%s) keeps refusing the connection: the PIN or password changed. "
            "Re-authentication requested",
            self.api.get_host(),
        )
        if entry := self.hass.config_entries.async_get_entry(self.config_entry_id):
            entry.async_start_reauth(self.hass)

    async def _refresh_socket_key(self) -> None:
        """Renew the api key; the listener picks it up at its next attempt."""
        self.api.clear_api_key()
        await self.api.ensure_authenticated()


def name_fits(name: str) -> bool:
    """True when the device keeps the whole name: it cuts it at NAME_MAX_BYTES of UTF-8."""
    return len(name.encode()) <= NAME_MAX_BYTES


def ota_error(key: str, **placeholders: Any) -> HomeAssistantError:
    """Error translated by Home Assistant from the exceptions section."""
    return HomeAssistantError(
        translation_domain=DOMAIN,
        translation_key=key,
        translation_placeholders={k: str(v) for k, v in placeholders.items()},
    )


class ESPSomfyAPI:
    """API for sending data to ESPSomfy-RTS hardware device."""

    def __init__(self, hass: HomeAssistant, config_entry_id, data) -> None:
        """Initialize the API."""
        self.hass = hass
        self.data = data
        self.set_host(data[CONF_HOST])
        self._config: Any = {}
        self._session = async_get_clientsession(self.hass)
        self._authType = 0
        self._needsKey = False
        self._headers = {"apikey": ""}
        self._canLogin = False
        self._deviceName = data[CONF_HOST]
        self._can_update = False
        self._config_entry_id = config_entry_id
        self._configured = False
        self.connect_error: str | None = None
        # No stored credentials: kept apart from "unreachable device", which deserves retries.
        self._needs_credentials = False
        # Credentials stored but refused, typically left over from a previous mode.
        self._bad_credentials = False
        # OTA catalog (relay): last read and the entry kept for this board.
        self._catalog: Any = None
        self._catalog_at = 0.0
        self._latest_entry: dict[str, Any] | None = None
        self.dev_channel = False
        # None = never read (or route missing, v2); used to clean up orphan entities.
        self.schedules: list[dict] | None = None
        self.scenes: list[dict] | None = None
        self.login_context: dict[str, Any] = {}
        # /shades read with secrets: the only reliable source of linked remotes.
        self.shades_with_secrets: list[dict] | None = None

    @property
    def session(self) -> aiohttp.ClientSession:
        """Shared aiohttp session."""
        return self._session

    @property
    def needs_credentials(self) -> bool:
        """True when setup failed only for want of credentials on the config entry."""
        return self._needs_credentials

    @property
    def bad_credentials(self) -> bool:
        """True when the device rejected the credentials stored on the config entry."""
        return self._bad_credentials

    def _major_at_least(self, major: int) -> bool:
        """False only once an older major version has been positively determined."""
        reported = self._config.get("version")
        if not reported:
            return True
        rank = self._version_tuple(reported)
        return rank == (0, 0, 0) or rank[0] >= major

    @property
    def supports_remote_rssi(self) -> bool:
        """True when the firmware fills lastRssi on each entry of linkedRemotes (3.x)."""
        return self._major_at_least(3)

    @property
    def supports_my_learn(self) -> bool:
        """True when /setMyPosition can record without moving the shade (3.x)."""
        return self._major_at_least(3)

    @property
    def shades(self) -> Any:
        """Return the state shades."""
        return self._config.get("shades", [])

    @property
    def groups(self) -> Any:
        """Return the state groups."""
        return self._config.get("groups", [])

    @property
    def rooms(self) -> Any:
        """Return the rooms."""
        rooms = self._config.get("rooms", [])
        return rooms if isinstance(rooms, list) else []

    def room_name(self, room_id: Any) -> str | None:
        """Name of a room, for the device's suggested area."""
        for room in self.rooms:
            if room.get("roomId") == room_id and room_id:
                return room.get("name") or None
        return None

    def knows_schedule(self, schedule_id: Any) -> bool:
        """True when the schedule existed at setup (or schedules are unknown)."""
        if self.schedules is None:
            return True
        return any(s.get("id") == schedule_id for s in self.schedules)

    @property
    def supports_free_groups(self) -> bool:
        """True when the device knows groups that need no pairing.

        Announced by /discovery, or shown by the type of an existing group. Older firmware
        would ignore the type and create a group whose members never learnt its address.
        """
        return self._config.get("freeGroups") is True or any(
            "groupType" in g for g in self.groups
        )

    @property
    def supports_group_target(self) -> bool:
        """True when /groupCommand accepts a target (announced by /discovery).

        Older firmware ignores target and sends My, which moves the group to its favourite
        position: never guess from the version, it stays at v3.0.0 across builds.
        """
        return self._config.get("groupTarget") is True

    @property
    def supports_slots(self) -> bool:
        """True when 1 % means landed with the slots open (announced by /discovery).

        v3.0.0-beta.1 already sends the slat packing times, but 1 % there lifts the shutter.
        """
        return self._config.get("slotsTarget") is True

    @property
    def supports_home_command(self) -> bool:
        """True when the firmware runs whole-home commands itself (announced by /discovery)."""
        return self._config.get("homeCommand") is True

    @property
    def home_name(self) -> str:
        """Name the user gave the home on the device, empty when left to the default."""
        return str(self._config.get("homeName") or "").strip()

    async def home_command(self, command: str) -> None:
        """Send up, down or stop to every roller, blind, drapery and shutter of the device."""
        await self.put_command(API_HOMECOMMAND, {"command": command})

    async def position_group(self, group_id: int, position: int) -> None:
        """Send the whole group to a firmware position (0 = open)."""
        await self.group_command({"groupId": group_id, "target": position})

    @property
    def server_id(self) -> str | None:
        """Getter for the server id."""
        return self._config.get("serverId")

    @property
    def version(self) -> str:
        """Getter for the api version."""
        if "version" in self._config:
            return self._config["version"]
        if "fwVersion" in self._config:
            return self._config["fwVersion"]
        return "0.0.0"

    @property
    def latest_version(self) -> str | None:
        """Getter for the latest version."""
        if self.relay_ota:
            return self.entry_version(self._latest_entry) if self._latest_entry else None
        if self._config.get("latest"):
            return self._config["latest"]
        return None

    @property
    def relay_ota(self) -> bool:
        """True for firmware that no longer downloads updates itself.

        Only that firmware reports its partition layout; older builds still send
        latest/inetAvailable and download through /downloadFirmware.
        """
        return "layout" in self._config

    @property
    def board_key(self) -> str:
        """Catalog key for this board: the firmware token, xxx_BOX_eth becoming box_eth."""
        board = str(self._config.get("board", ""))
        if "_BOX_" in board:
            return "box_" + board.split("_BOX_", 1)[1]
        return board

    @property
    def model(self) -> str:
        """Getter for the model number."""
        return self._config["model"]

    @property
    def apiKey(self) -> str:
        """Getter for the api key."""
        return self._config["apiKey"]

    @property
    def deviceName(self) -> str:
        """Getter for the device name."""
        return self._deviceName

    @property
    def can_update(self) -> bool:
        """Getter for whether the firmware is updatable."""
        return self._can_update

    @property
    def backup_dir(self) -> str:
        """Gets the backup directory for the device."""
        return self.hass.config.path(f"ESPSomfyRTS_{self.server_id}")

    @property
    def check_for_update(self) -> bool:
        """Check for the current update."""
        if "checkForUpdate" in self._config:
            return self._config["checkForUpdate"]
        return self._can_update

    @property
    def internet_available(self) -> bool:
        """Check to see if the ESPSomfy-RTS hardware has internet."""
        if "inetAvailable" in self._config:
            return self._config["inetAvailable"]
        return self._can_update

    @property
    def is_configured(self) -> bool:
        """Indicates whether the integration has been configured."""
        return self._configured

    def set_host(self, host) -> None:
        """Set the host for the integration."""
        self._host = host
        self._sock_url = f"ws://{self._host}:8080"
        self._api_url = f"http://{self._host}:8081"
        self._config_url = f"http://{self._host}"

    def get_host(self):
        """Get the current host."""
        return self._host

    def has_api_key(self) -> bool:
        """True when a login succeeded and its key is still held."""
        return bool(self._headers.get("apikey"))

    def clear_api_key(self) -> None:
        """Drop the stored api key so the next authentication fetches a fresh one."""
        self._config.pop("apiKey", None)
        self._headers["apikey"] = ""

    def get_sock_url(self):
        """Get the socket interface url.

        v3 firmware with "Full" security rejects the handshake unless the apikey is present
        as a query parameter ("/?apikey=..."); v2.x firmware simply ignores it.
        """
        api_key = self._headers.get("apikey", "")
        if api_key:
            return f"{self._sock_url}/?apikey={quote(api_key, safe='')}"
        return self._sock_url

    def get_api_url(self):
        """Get that url used for api reference."""
        return self._api_url

    def get_config_url(self) -> str:
        """Get the configuration url."""
        return self._config_url

    def get_config(self):
        """Return the initial config."""
        return self._config

    def get_data(self):
        """Return the internal data."""
        return self.data

    @property
    def mac(self) -> str | None:
        """MAC address, from /loginContext (v3)."""
        return self.login_context.get("mac") or None

    def set_firmware(self, data) -> None:
        """Set the firmware data from the socket."""
        cver = self._config.get("version", "0.0.0")
        new_ver = cver
        if "fwVersion" in data:
            new_ver = data["fwVersion"]
            if isinstance(new_ver, dict):
                new_ver = new_ver.get("name", cver)
        elif "version" in data:
            new_ver = data["version"]
        if "latest" in data:
            latest_ver = data["latest"]
            if isinstance(latest_ver, dict):
                latest_ver = latest_ver.get("name", "")
            self._config["latest"] = latest_ver
        for key in ("checkForUpdate", "inetAvailable", "layout", "board", "install"):
            if key in data:
                self._config[key] = data[key]
        if cver != new_ver and self.server_id:
            dev_registry = dr.async_get(self.hass)
            if dev := dev_registry.async_get_device_by_identifier(
                (DOMAIN, f"espsomfy_{self.server_id}"), self._config_entry_id
            ):
                dev_registry.async_update_device(dev.id, sw_version=new_ver)
        self._config["version"] = new_ver
        v = self._version_tuple(str(new_ver))
        if v == (0, 0, 0):
            _LOGGER.debug("Unparseable firmware version %r", new_ver)
            return
        self._can_update = v >= (2, 2, 1)

    @staticmethod
    def _version_tuple(tag: str | None) -> tuple[int, int, int]:
        m = re.match(r"^v?(\d+)\.(\d+)\.(\d+)", tag or "")
        return (int(m[1]), int(m[2]), int(m[3])) if m else (0, 0, 0)

    @staticmethod
    def entry_version(entry: dict[str, Any]) -> str:
        """Version a catalog entry installs: the build name for the moving dev tag."""
        name = str(entry.get("name") or "")
        if entry.get("dev") and " - " in name:
            return name.split(" - ", 1)[1].strip()
        return str(entry.get("tag") or "")

    @classmethod
    def version_rank(cls, version: str | None) -> tuple[tuple[int, int, int], bool]:
        """Order of versions: a dev build comes after the release it was built from."""
        is_dev = bool(re.match(r"^v?\d+\.\d+\.\d+-[0-9a-f]{7,}$", version or ""))
        return cls._version_tuple(version), is_dev

    def catalog_tag(self, version: str) -> str:
        """Release tag publishing a version, which differs for dev builds."""
        entry = self._catalog_entry(version)
        return str(entry["tag"]) if entry else version

    def _board_asset(self, entry: dict[str, Any]) -> dict[str, Any] | None:
        """Image of a catalog entry for this board, if built for its partition layout."""
        asset = (entry.get("boards") or {}).get(self.board_key)
        if not asset or asset.get("layout") != self._config.get("layout"):
            return None
        return asset

    async def refresh_catalog(self, force: bool = False) -> None:
        """Read the catalog and keep the newest release this board can take, dev builds on opt-in."""
        if not self.relay_ota:
            return
        if not force and self._catalog is not None and time.monotonic() - self._catalog_at < 300:
            return
        try:
            async with self._session.get(
                OTA_CATALOG_URL, timeout=aiohttp.ClientTimeout(total=20)
            ) as resp:
                if resp.status != 200:
                    _LOGGER.warning("ESPSomfy-RTS OTA catalog: HTTP %s", resp.status)
                    return
                self._catalog = await resp.json(content_type=None)
                self._catalog_at = time.monotonic()
        except (aiohttp.ClientError, TimeoutError, ValueError) as e:
            _LOGGER.warning("ESPSomfy-RTS OTA catalog unreachable: %s", e)
            return
        candidates = [
            v
            for v in self._catalog.get("versions", [])
            if (self.dev_channel or not v.get("dev")) and self._board_asset(v) is not None
        ]
        self._latest_entry = max(
            candidates,
            key=lambda v: self.version_rank(self.entry_version(v)),
            default=None,
        )

    def _catalog_entry(self, version: str) -> dict[str, Any] | None:
        for v in (self._catalog or {}).get("versions", []):
            if version in (v.get("tag"), self.entry_version(v)):
                return v
        return None

    async def update_firmware(
        self, version, on_progress: Callable[[int], None] | None = None
    ) -> bool:
        "Update to the latest firmware version."
        if self.relay_ota:
            await self._relay_update(version, on_progress or (lambda pct: None))
            return True
        url = f"{self._api_url}/downloadFirmware?ver={version}"
        try:
            async with self._session.get(url, headers=self._headers, timeout=API_TIMEOUT) as resp:
                if resp.status == 200:
                    return True
                text = await resp.text()
        except (aiohttp.ClientError, TimeoutError) as err:
            raise ota_error("ota_device_unreachable", host=self._host) from err
        raise ota_error("ota_device_refused", status=resp.status, desc=self._error_text(text))

    async def _relay_update(self, version: str, on_progress: Callable[[int], None]) -> None:
        """Download the image from the catalog and push it to the board.

        Progress: 0-40 download, 40-90 upload, 90-97 waiting for the board to come back on
        the new version, 97-100 language packs. Raises HomeAssistantError on any failure.
        """
        await self.refresh_catalog(force=True)
        entry = self._catalog_entry(version)
        asset = self._board_asset(entry) if entry else None
        if asset is None:
            raise ota_error(
                "ota_no_image",
                version=version,
                board=self.board_key,
                layout=self._config.get("layout"),
            )
        image_url = str(URL(OTA_CATALOG_URL).join(URL(asset["path"])))
        size = int(asset.get("size") or 0)

        # 1. Download, checked here before anything is sent to the device.
        on_progress(0)
        image = bytearray()
        async with self._session.get(
            image_url, timeout=aiohttp.ClientTimeout(total=300)
        ) as resp:
            if resp.status != 200:
                raise ota_error("ota_download_http", status=resp.status)
            async for chunk in resp.content.iter_chunked(16384):
                image.extend(chunk)
                if size:
                    on_progress(min(40, len(image) * 40 // size))
        if size and len(image) != size:
            raise ota_error("ota_download_truncated", received=len(image), expected=size)
        digest = hashlib.sha256(image).hexdigest()
        if asset.get("sha256") and digest != asset["sha256"].lower():
            raise ota_error("ota_download_checksum")

        # 2. The firmware no longer writes itself: the device reboots into its Install mode, which
        # takes the image on the same address and accepts the same token. Firmware from before that
        # change (no /rebootInstall) takes it directly, as before.
        on_progress(40)
        via_install = await self._enter_install_mode()

        # 3. Send.
        try:
            status, text = await self._post_image(
                "/updateFirmware", image, digest, lambda done: on_progress(45 + done * 45 // len(image))
            )
        except aiohttp.ClientConnectorError as e:
            await self._leave_install_mode(via_install)
            raise ota_error("ota_device_unreachable", host=self._host) from e
        except (aiohttp.ClientError, TimeoutError) as e:
            await self._leave_install_mode(via_install)
            raise ota_error(
                "ota_upload_interrupted", host=self._host, error=type(e).__name__
            ) from e
        if status != 200:
            await self._leave_install_mode(via_install)
            try:
                err = json.loads(text)
            except ValueError:
                err = {}
            raise ota_error(
                "ota_device_refused",
                status=f"{status}, {err['code']}" if "code" in err else status,
                desc=err.get("desc", text),
            )

        # 4. Reboot: the device comes back either on the new version or in Install mode if the
        # image crashed before being confirmed.
        on_progress(90)
        running = await self._wait_for_restart(version)
        if running is None:
            raise ota_error("ota_no_answer", host=self._host)
        if running != version:
            raise ota_error("ota_rolled_back", running=running, version=version)

        # 5. Language packs, at the exact tag of the new version. A failure here undoes nothing.
        on_progress(97)
        await self._refresh_langs(version)

        # 6. Install mode: not part of the firmware image, updated separately when the catalog
        # announces a newer one. A failure leaves it as it is; it still works.
        await self._relay_install_mode(asset.get("install"), version)
        on_progress(100)

    async def _post_image(
        self, route: str, image: bytes | bytearray, digest: str, on_sent: Callable[[int], None]
    ) -> tuple[int, str]:
        """POST an image as multipart; return (status, body).

        The body is built by hand to send a Content-Length: the device's server does not read a
        chunked body, and the stream reports progress.
        """
        boundary = "ESPSomfyHA" + secrets.token_hex(8)
        head = (
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="update"; filename="firmware.bin"\r\n'
            "Content-Type: application/octet-stream\r\n\r\n"
        ).encode()
        tail = f"\r\n--{boundary}--\r\n".encode()
        total = len(image)

        async def body():
            yield head
            for i in range(0, total, 8192):
                yield bytes(image[i : i + 8192])
                on_sent(min(i + 8192, total))
            yield tail

        headers = {
            "apikey": self._headers.get("apikey", ""),
            "X-Firmware-SHA256": digest,
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "Content-Length": str(len(head) + total + len(tail)),
        }
        async with self._session.post(
            f"{self._config_url}{route}",
            data=body(),
            headers=headers,
            timeout=aiohttp.ClientTimeout(total=300),
        ) as resp:
            return resp.status, await resp.text()

    async def _relay_install_mode(self, inst: dict[str, Any] | None, version: str) -> None:
        """Replace the board's install mode when the catalog announces another one."""
        # The id known before the update is still right: the firmware does not touch the Install
        # mode partition.
        if not inst or inst.get("id") == (self._config.get("install") or {}).get("id"):
            return
        try:
            async with self._session.get(
                str(URL(OTA_CATALOG_URL).join(URL(inst["path"]))),
                timeout=aiohttp.ClientTimeout(total=300),
            ) as resp:
                if resp.status != 200:
                    raise ValueError(f"download HTTP {resp.status}")
                image = await resp.read()
            digest = hashlib.sha256(image).hexdigest()
            if inst.get("sha256") and digest != inst["sha256"].lower():
                raise ValueError("checksum mismatch")
            status, text = await self._post_image("/updateInstall", image, digest, lambda done: None)
        except (aiohttp.ClientError, TimeoutError, ValueError) as e:
            _LOGGER.warning("ESPSomfy-RTS: rescue firmware not updated: %s", e)
            return
        if status != 200:
            _LOGGER.warning("ESPSomfy-RTS: rescue firmware not updated: HTTP %s %s", status, text)
        # The device reboots as soon as it starts writing, a refusal included.
        await self._wait_for_restart(version)

    async def _enter_install_mode(self, timeout: float = 90) -> bool:
        """Reboot the board into its install mode; False when its firmware predates it."""
        try:
            async with self._session.post(
                f"{self._config_url}/rebootInstall",
                headers={"apikey": self._headers.get("apikey", "")},
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                status = resp.status
                text = await resp.text()
        except aiohttp.ClientConnectorError as e:
            raise ota_error("ota_device_unreachable", host=self._host) from e
        except (aiohttp.ClientError, TimeoutError) as e:
            raise ota_error(
                "ota_upload_interrupted", host=self._host, error=type(e).__name__
            ) from e
        # 404: firmware without Install mode, or device already in Install mode; either way
        # /updateFirmware takes the image at this address.
        if status == 404:
            return False
        if status == 409:
            raise ota_error("ota_install_mode_missing", host=self._host)
        if status != 200:
            raise ota_error("ota_device_refused", status=status, desc=text)
        await asyncio.sleep(4)
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            try:
                async with self._session.get(
                    f"{self._config_url}/install", timeout=aiohttp.ClientTimeout(total=5)
                ) as resp:
                    if resp.status == 200 and (await resp.json(content_type=None)).get("install"):
                        return True
            except (aiohttp.ClientError, TimeoutError, ValueError):
                pass
            await asyncio.sleep(2)
        raise ota_error("ota_install_mode_timeout", host=self._host)

    async def _leave_install_mode(self, via_install: bool) -> None:
        """After a failed upload, send the board back to its installed firmware if still intact."""
        if not via_install:
            return
        try:
            async with self._session.post(
                f"{self._config_url}/bootApp",
                headers={"apikey": self._headers.get("apikey", "")},
                timeout=aiohttp.ClientTimeout(total=10),
            ):
                pass
        except (aiohttp.ClientError, TimeoutError):
            pass

    async def _wait_for_restart(self, version: str, timeout: float = 180) -> str | None:
        """Poll /loginContext until the board answers again; return the version it runs."""
        await asyncio.sleep(8)
        deadline = time.monotonic() + timeout
        running = None
        while time.monotonic() < deadline:
            try:
                async with self._session.get(
                    f"{self._config_url}/loginContext",
                    headers=self._headers,
                    timeout=aiohttp.ClientTimeout(total=5),
                ) as resp:
                    if resp.status == 200:
                        running = (await resp.json(content_type=None)).get("version")
                        if running == version:
                            return running
            except (aiohttp.ClientError, TimeoutError, ValueError):
                pass
            await asyncio.sleep(5)
        return running

    async def _refresh_langs(self, version: str) -> None:
        """Re-push installed language packs from the release tag, as the web UI does."""
        try:
            async with self._session.get(
                f"{self._config_url}/getInstalledLangs",
                headers=self._headers,
                timeout=aiohttp.ClientTimeout(total=10),
            ) as resp:
                codes = await resp.json(content_type=None) if resp.status == 200 else []
        except (aiohttp.ClientError, TimeoutError, ValueError) as e:
            _LOGGER.warning("ESPSomfy-RTS: could not list language packs: %s", e)
            return
        for code in codes:
            try:
                text = None
                for url in (
                    f"{FW_RAW_ROOT}{version}/locales/{code}.json",
                    f"{FW_PAGES_ROOT}locales/{code}.json",
                ):
                    async with self._session.get(
                        url,
                        timeout=aiohttp.ClientTimeout(total=20),
                    ) as resp:
                        if resp.status == 200:
                            text = await resp.read()
                            break
                if text is None:
                    _LOGGER.warning("ESPSomfy-RTS: language pack %s not found", code)
                    continue
                form = aiohttp.FormData()
                form.add_field(
                    "file",
                    gzip.compress(text),
                    filename=f"{code}.json.gz",
                    content_type="application/gzip",
                )
                async with self._session.post(
                    f"{self._config_url}/uploadLang?code={code}",
                    data=form,
                    headers=self._headers,
                    timeout=aiohttp.ClientTimeout(total=30),
                ) as resp:
                    if resp.status != 200:
                        _LOGGER.warning(
                            "ESPSomfy-RTS: language pack %s refused: HTTP %s %s",
                            code, resp.status, await resp.text(),
                        )
            except (aiohttp.ClientError, TimeoutError) as e:
                _LOGGER.warning("ESPSomfy-RTS: language pack %s failed: %s", code, e)

    async def check_releases(self) -> bool:
        """Ask the device to query GitHub; it sends the result on the socket (fwStatus)."""
        try:
            async with self._session.get(
                f"http://{self._host}/getReleases", headers=self._headers, timeout=RELEASES_TIMEOUT
            ) as resp:
                if resp.status == 200:
                    return True
                _LOGGER.warning(
                    "ESPSomfy-RTS: %s could not check GitHub: HTTP %s", self._host, resp.status
                )
        except (aiohttp.ClientError, TimeoutError) as e:
            _LOGGER.warning("ESPSomfy-RTS: %s could not check GitHub: %s", self._host, e)
        return False

    async def create_backup(self) -> bool:
        """Download the device configuration into <config>/ESPSomfyRTS_<serverId>/."""
        try:
            url = f"{self._api_url}/backup?attach=true"
            for attempt in range(1, BACKUP_BUSY_TRIES + 1):
                async with self._session.get(
                    url, headers=self._headers, timeout=BACKUP_TIMEOUT
                ) as resp:
                    if resp.status == 200:
                        data = await resp.read()
                        break
                    if resp.status != 503 or attempt == BACKUP_BUSY_TRIES:
                        _LOGGER.error("ESPSomfy-RTS backup refused: HTTP %s", resp.status)
                        return False
                await asyncio.sleep(BACKUP_BUSY_WAIT)
            local_dt = dt_util.as_local(datetime.now(dt_util.UTC))
            fpath = os.path.join(
                self.backup_dir, f"{local_dt.strftime('%Y-%m-%dT%H_%M_%S')}.backup"
            )
            await self.hass.async_add_executor_job(self._write_backup, fpath, data)
        except Exception as e:  # noqa: BLE001
            _LOGGER.error("An error occurred while creating backup: %s", e)
            return False
        try:
            await self.async_prune_backups(BACKUP_KEEP)
        except OSError as e:
            _LOGGER.warning("ESPSomfy-RTS: old backups not removed: %s", e)
        return True

    @property
    def backup_signal(self) -> str:
        """Dispatcher signal sent when the backup files change."""
        return f"{DOMAIN}_{self._config_entry_id}_backups"

    def _write_backup(self, path: str, content: bytes) -> None:
        os.makedirs(self.backup_dir, mode=0o700, exist_ok=True)
        os.chmod(self.backup_dir, 0o700)
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "wb") as f:
            f.write(content)

    def _backup_files(self) -> list[str]:
        if not os.path.isdir(self.backup_dir):
            return []
        files = [
            os.path.join(self.backup_dir, name)
            for name in os.listdir(self.backup_dir)
            if name.endswith(".backup")
        ]
        return sorted(files, key=os.path.getmtime, reverse=True)

    def _prune(self, keep: int) -> int:
        stale = self._backup_files()[keep:]
        for path in stale:
            os.remove(path)
        return len(stale)

    def _backup_summary(self) -> tuple[datetime | None, int]:
        files = self._backup_files()
        if not files:
            return None, 0
        return datetime.fromtimestamp(os.path.getmtime(files[0]), dt_util.UTC), len(files)

    def _backups_changed(self) -> None:
        async_dispatcher_send(self.hass, self.backup_signal)
        async_dispatcher_send(self.hass, SIGNAL_PANEL, self._config_entry_id)

    async def async_prune_backups(self, keep: int) -> int:
        """Delete the backups beyond the newest `keep`; 0 deletes them all."""
        removed = await self.hass.async_add_executor_job(self._prune, keep)
        self._backups_changed()
        return removed

    async def async_delete_backup(self, name: str) -> bool:
        """Delete one kept backup file by name."""
        path = await self.async_backup_path(name)
        if path is None:
            return False
        await self.hass.async_add_executor_job(os.remove, path)
        self._backups_changed()
        return True

    def _backup_list(self) -> list[dict[str, Any]]:
        return [
            {
                "name": os.path.basename(p),
                "time": datetime.fromtimestamp(os.path.getmtime(p), dt_util.UTC).isoformat(),
                "size": os.path.getsize(p),
            }
            for p in self._backup_files()
        ]

    async def async_backup_list(self) -> list[dict[str, Any]]:
        """Kept backup files, newest first."""
        return await self.hass.async_add_executor_job(self._backup_list)

    def _backup_path(self, name: str) -> str | None:
        return next((p for p in self._backup_files() if os.path.basename(p) == name), None)

    async def async_backup_path(self, name: str | None = None) -> str | None:
        """Path of a kept backup file by name, or of the newest one."""
        if name is None:
            files = await self.hass.async_add_executor_job(self._backup_files)
            return files[0] if files else None
        return await self.hass.async_add_executor_job(self._backup_path, name)

    async def async_backup_summary(self) -> tuple[datetime | None, int]:
        """Time of the newest backup file and number of files kept."""
        return await self.hass.async_add_executor_job(self._backup_summary)

    def apply_data(self, data) -> None:
        """Apply the returned data to the configuration."""
        self._config["serverId"] = data["serverId"]
        self._config["model"] = data["model"]
        for key in ("chipModel", "connType", "checkForUpdate", "memory", "groupTarget", "freeGroups", "slotsTarget", "homeCommand", "homeName"):
            if key in data:
                self._config[key] = data[key]
        for key in ("rooms", "shades", "groups"):
            if key in data:
                self._config[key] = data[key]
            elif key not in self._config:
                self._config[key] = []
        if "hostname" in data:
            self._config["hostname"] = data["hostname"]
            self._deviceName = data["hostname"]
        if "authType" in data:
            self._config["authType"] = data["authType"]
            self._canLogin = True
        elif "authType" not in self._config:
            self._config["authType"] = 0
            self._canLogin = False
        if "permissions" in data:
            self._config["permissions"] = data["permissions"]
        elif "permissions" not in self._config:
            self._config["permissions"] = 1
        self._needsKey = self._config["authType"] > 0 and self._config["permissions"] != 1
        self.set_firmware(data)

    def _has_credentials(self) -> bool:
        """True when the config entry actually carries something to log in with.

        Logging in with an empty payload cannot succeed and each attempt counts against the
        firmware's brute-force quota (three free tries, then a lock).
        """
        return any(self._login_payload().values())

    def _login_payload(self) -> dict[str, str]:
        """Build a login payload from the credentials stored on the config entry."""
        return {
            "username": self.data.get(CONF_USERNAME, ""),
            "password": self.data.get(CONF_PASSWORD, ""),
            "pin": self.data.get(CONF_PIN, ""),
        }

    async def discover(self) -> Any | None:
        """Discover the device on the network."""
        url = f"{self._api_url}{API_DISCOVERY}"
        try:
            async with self._session.get(url, headers=self._headers, timeout=API_TIMEOUT) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    self.apply_data(data)
                    return data
                if resp.status != 401:
                    raise DiscoveryError(f"{url} - {await resp.text()}")
        except (aiohttp.ClientError, TimeoutError) as err:
            raise DiscoveryError(f"{url} - {err}") from err

        # v3 with "full" security: /discovery requires a key. Log in with the given credentials,
        # then retry once.
        if not self._has_credentials():
            raise DiscoveryError(
                f"{url} - authentication required but no credentials are stored"
            )
        await self._do_login(self._login_payload())
        async with self._session.get(url, headers=self._headers, timeout=API_TIMEOUT) as resp:
            if resp.status == 200:
                data = await resp.json()
                self.apply_data(data)
                return data
            raise DiscoveryError(f"{url} - {await resp.text()}")

    async def fetch_login_context(self) -> Any | None:
        """Fetch /loginContext (port 80, no key needed, no attempt-quota cost).

        hardwareProfile, mac, resetReason, uptime and netUptime only exist from 3.x; callers
        test each field's presence rather than a version.
        """
        url = f"{self._config_url}/loginContext"
        try:
            async with self._session.get(url, headers=self._headers, timeout=API_TIMEOUT) as resp:
                if resp.status == 200:
                    ctx = await resp.json(content_type=None)
                    if isinstance(ctx, dict):
                        self.login_context = ctx
                        return ctx
                _LOGGER.debug(await resp.text())
        except (aiohttp.ClientError, TimeoutError, ValueError) as e:
            _LOGGER.debug("Error fetching /loginContext: %s", e)
        return None

    async def load_shades(self) -> Any | None:
        """Load all the shades from the controller."""
        async with self._session.get(
            f"{self._api_url}{API_SHADES}", headers=self._headers, timeout=API_TIMEOUT
        ) as resp:
            if resp.status == 200:
                shades = await resp.json()
                self._config["shades"] = shades
                # Without secrets every address reads 0: the linked-remote list is then
                # empty and proves nothing.
                if any(int(s.get("remoteAddress") or 0) for s in shades):
                    self.shades_with_secrets = shades
                return shades
            _LOGGER.error(await resp.text())
        return None

    async def load_groups(self) -> Any | None:
        """Load all the groups from the controller."""
        async with self._session.get(
            f"{self._api_url}{API_GROUPS}", headers=self._headers, timeout=API_TIMEOUT
        ) as resp:
            if resp.status == 200:
                self._config["groups"] = await resp.json()
                return self._config["groups"]
            _LOGGER.error(await resp.text())
        return None

    async def load_schedules(self) -> Any | None:
        """Load all the schedules from the controller.

        /schedules only exists from firmware v3.0.0 onward: a 404 is the expected shape of
        "this device has no schedules" on the 2.x line, not a fault. The result is kept, so
        the second platform asking for it doesn't hit the device again.
        """
        if self.schedules is not None:
            return self.schedules
        async with self._session.get(
            f"{self._api_url}{API_SCHEDULES}", headers=self._headers, timeout=API_TIMEOUT
        ) as resp:
            if resp.status == 200:
                self.schedules = await resp.json()
                return self.schedules
            if resp.status == 404:
                _LOGGER.debug("No /schedules route on %s: firmware predates v3", self._host)
            else:
                _LOGGER.error(await resp.text())
        return None

    async def load_scenes(self) -> Any | None:
        """Load the scenes; a 404 means a firmware without scenes, not a fault."""
        if self.scenes is not None:
            return self.scenes
        async with self._session.get(
            f"{self._api_url}{API_SCENES}", headers=self._headers, timeout=API_TIMEOUT
        ) as resp:
            if resp.status == 200:
                self.scenes = await resp.json()
                return self.scenes
            if resp.status == 404:
                _LOGGER.debug("No /scenes route on %s: firmware without scenes", self._host)
            else:
                _LOGGER.error(await resp.text())
        return None

    def scene_changed(self, data: dict) -> bool:
        """True when a sceneState names a scene unknown at setup, or renames one."""
        if self.scenes is None:
            return False
        known = next((s for s in self.scenes if s.get("id") == data.get("sceneId")), None)
        return known is None or known.get("name") != data.get("name")

    async def apply_scene(self, scene_id: int) -> None:
        """Run a scene: the device sends its steps through its radio queue."""
        await self.put_command(API_APPLYSCENE, {"id": scene_id})

    def schedule_renamed(self, data: dict) -> bool:
        """True when an edit changed what the entity names show: the name, or a clock time.

        A solar schedule's nextTime moves every day by itself, so only clock ones compare it.
        """
        known = self.schedule(data.get("id"))
        if known is None:
            return False
        if "name" in data and data["name"] != known.get("name"):
            return True
        if known.get("timeRef") == "clock" and "nextTime" in data:
            hour, minute = known.get("hour"), known.get("minute")
            if hour is not None and minute is not None:
                return data["nextTime"] != f"{int(hour):02d}:{int(minute):02d}"
        return False

    @staticmethod
    def _merge(items: list[dict] | None, id_key: str, item: dict) -> None:
        for known in items or []:
            if known.get(id_key) == item.get(id_key):
                known.update(item)
                return
        if items is not None:
            items.append(item)

    async def add_schedule(self, schedule: dict[str, Any]) -> dict[str, Any]:
        """Create a schedule on the device and return it as the device stored it."""
        if self.schedules is None:
            raise ota_error("schedules_unsupported")
        text = await self.put_command(API_ADDSCHEDULE, schedule, base=self._config_url)
        created = json.loads(text)
        self._merge(self.schedules, "id", created)
        return created

    async def save_schedule(self, schedule_id: int, schedule: dict[str, Any]) -> None:
        """Replace the fields of an existing schedule on the device."""
        text = await self.put_command(API_SAVESCHEDULE, {**schedule, "id": schedule_id})
        self._merge(self.schedules, "id", json.loads(text))

    async def save_shade(self, shade_id: int, fields: dict[str, Any]) -> None:
        """Change some settings of a device equipment."""
        text = await self.put_command(
            API_SAVESHADE, {**fields, "shadeId": shade_id}, base=self._config_url
        )
        self._merge(self.shades, "shadeId", json.loads(text))

    async def save_group(self, group_id: int, fields: dict[str, Any]) -> None:
        """Change the name, room or members of a device group."""
        text = await self.put_command(
            API_SAVEGROUP, {**fields, "groupId": group_id}, base=self._config_url
        )
        self._merge(self.groups, "groupId", json.loads(text))

    async def add_free_group(self, name: str, room_id: int, members: list[int]) -> None:
        """Create a group whose members need no pairing."""
        free_slot = json.loads(await self.put_command(API_NEXTGROUP, {}, base=self._config_url))
        if free_slot.get("groupId") == 255:
            raise ota_error("group_limit")
        first = next((s for s in self.shades if s.get("shadeId") == members[0]), {})
        text = await self.put_command(
            API_ADDGROUP,
            {
                "name": name,
                "roomId": room_id,
                "remoteAddress": free_slot["remoteAddress"],
                "bitLength": first.get("bitLength") or free_slot["bitLength"],
                "proto": free_slot["proto"],
                "groupType": 1,
                "linkedShades": members,
            },
            base=self._config_url,
        )
        self._merge(self.groups, "groupId", json.loads(text))

    async def delete_free_group(self, group_id: int) -> None:
        """Delete a group no motor has learnt; the device deletes its schedules with it."""
        await self.refresh_pairing()
        group = next((g for g in self.groups if g.get("groupId") == group_id), {})
        if group.get("groupType") != 1 or group.get("pairedShades"):
            raise ota_error("group_not_free")
        await self.put_command(API_DELETEGROUP, {"groupId": group_id}, base=self._config_url)
        self.groups[:] = [g for g in self.groups if g.get("groupId") != group_id]

    async def delete_schedule(self, schedule_id: int) -> None:
        """Delete a schedule on the device."""
        await self.put_command(API_DELETESCHEDULE, {"id": schedule_id}, base=self._config_url)
        if self.schedules is not None:
            self.schedules[:] = [s for s in self.schedules if s.get("id") != schedule_id]

    def group_members_changed(self, data: dict) -> bool:
        """True when a groupState lists other members than /groups did at setup."""
        if not isinstance(data.get("shades"), list):
            return False
        known = next(
            (g for g in self.groups if g.get("groupId") == data.get("groupId")), None
        )
        if known is None:
            return False
        before = {s.get("shadeId") for s in known.get("linkedShades") or []}
        after = {s.get("shadeId") if isinstance(s, dict) else s for s in data["shades"]}
        return before != after

    def follow_group_type(self, data: dict) -> None:
        """Keep the cached type of a group: pairing its members on the device changes it."""
        known = next((g for g in self.groups if g.get("groupId") == data["groupId"]), None)
        if known is not None and "groupType" in data:
            known["groupType"] = data["groupType"]

    async def refresh_pairing(self) -> None:
        """Read which members of the free groups are already paired: groupState does not say it."""
        if not any(g.get("groupType") == 1 for g in self.groups):
            return
        try:
            async with self._session.get(
                f"{self._api_url}{API_GROUPS}", headers=self._headers, timeout=API_TIMEOUT
            ) as resp:
                fresh = await resp.json() if resp.status == 200 else []
        except (aiohttp.ClientError, TimeoutError):
            return
        by_id = {g.get("groupId"): g for g in fresh}
        for known in self.groups:
            if (group := by_id.get(known.get("groupId"))) and "groupType" in group:
                known["groupType"] = group["groupType"]
                known["pairedShades"] = group.get("pairedShades", 0)

    def follow_shade_name(self, data: dict) -> bool:
        """Keep the cached name of a shade renamed on the device; True when it changed."""
        known = next((s for s in self.shades if s.get("shadeId") == data["shadeId"]), None)
        if known is None or not data.get("name") or known.get("name") == data["name"]:
            return False
        known["name"] = data["name"]
        return True

    def schedule(self, schedule_id: int) -> dict | None:
        """One schedule as read at setup."""
        for s in self.schedules or []:
            if s.get("id") == schedule_id:
                return s
        return None

    async def set_schedule_enabled(self, schedule_id: int, enabled: bool) -> None:
        """Enable or disable a schedule (a partial body is accepted by /saveSchedule)."""
        await self.put_command(API_SAVESCHEDULE, {"id": schedule_id, "enabled": enabled})

    async def tilt_open(self, shade_id: int):
        """Send the command to open the tilt."""
        await self.tilt_command({"shadeId": shade_id, "command": "up"})

    async def tilt_close(self, shade_id: int):
        """Send the command to close the tilt."""
        await self.tilt_command({"shadeId": shade_id, "command": "down"})

    async def position_tilt(self, shade_id: int, position: int):
        """Send the command to position the shade."""
        await self.tilt_command({"shadeId": shade_id, "target": position})

    async def sun_flag_off(self, shade_id: int):
        """Send the command to turn off the sun flag."""
        await self.shade_command({"shadeId": shade_id, "command": "flag"})

    async def sun_flag_on(self, shade_id: int):
        """Send the command to turn on the sun flag."""
        await self.shade_command({"shadeId": shade_id, "command": "sunflag"})

    async def sun_flag_group_off(self, group_id: int):
        """Send the command to turn off the sun flag."""
        await self.group_command({"groupId": group_id, "command": "flag"})

    async def sun_flag_group_on(self, group_id: int):
        """Send the command to turn on the sun flag."""
        await self.group_command({"groupId": group_id, "command": "sunflag"})

    async def open_shade(self, shade_id: int):
        """Send the command to open the shade."""
        await self.shade_command({"shadeId": shade_id, "command": "up"})

    async def close_shade(self, shade_id: int):
        """Send the command to close the shade."""
        await self.shade_command({"shadeId": shade_id, "command": "down"})

    async def toggle_shade(self, shade_id: int):
        """Sent the command to toggle."""
        await self.shade_command({"shadeId": shade_id, "command": "toggle"})

    async def stop_shade(self, shade_id: int):
        """Send the command to stop the shade."""
        await self.shade_command({"shadeId": shade_id, "command": "my"})

    async def open_group(self, group_id: int):
        """Send the command to open the group."""
        await self.group_command({"groupId": group_id, "command": "up"})

    async def close_group(self, group_id: int):
        """Send the command to close the group."""
        await self.group_command({"groupId": group_id, "command": "down"})

    async def stop_group(self, group_id: int):
        """Send the command to stop the group."""
        await self.group_command({"groupId": group_id, "command": "my"})

    async def position_shade(self, shade_id: int, position: int):
        """Send the command to position the shade."""
        await self.shade_command({"shadeId": shade_id, "target": position})

    async def shade_command(self, data):
        """Send commands to ESPSomfy-RTS via PUT request."""
        await self.put_command(API_SHADECOMMAND, data)

    async def set_current_position(self, shade_id: int, position: int):
        """Set the current position without moving the motor."""
        await self.put_command(
            API_SETPOSITIONS, {"shadeId": shade_id, "position": position}
        )

    async def set_current_tilt_position(self, shade_id: int, tilt_position: int):
        """Set the current tilt position without moving the motor."""
        await self.put_command(
            API_SETPOSITIONS, {"shadeId": shade_id, "tiltPosition": tilt_position}
        )

    async def set_my_position(
        self, shade_id: int, position: int, tilt: int | None, learn: bool
    ) -> None:
        """Set the favourite (My) position, as a long press on My would.

        Without learn the shade is first brought there; with learn the motor already knows the
        position and the shade stands on it, so it is only recorded. Served on port 80 only.
        """
        if learn and not self.supports_my_learn:
            raise ota_error("my_learn_unsupported")
        data: dict[str, Any] = {"shadeId": shade_id, "pos": position, "learn": learn}
        if tilt is not None:
            data["tilt"] = tilt
        await self.put_command(API_SETMYPOSITION, data, base=self._config_url)

    async def set_sunny(self, shade_id: int, sunny: bool):
        """Set the sunny condition for the motor."""
        await self.put_command(API_SETSENSOR, {"shadeId": shade_id, "sunny": sunny})

    async def set_windy(self, shade_id: int, windy: bool):
        """Set the windy condition for the motor."""
        await self.put_command(API_SETSENSOR, {"shadeId": shade_id, "windy": windy})

    async def set_group_sunny(self, group_id: int, sunny: bool):
        """Send the sun sensor frame to a group."""
        await self.put_command(API_SETSENSOR, {"groupId": group_id, "sunny": sunny})

    async def set_group_windy(self, group_id: int, windy: bool):
        """Send the wind sensor frame to a group."""
        await self.put_command(API_SETSENSOR, {"groupId": group_id, "windy": windy})

    async def _put(self, command: str, data, base: str) -> tuple[int, str]:
        try:
            async with self._session.put(
                f"{base}{command}",
                json=data,
                headers=self._headers,
                timeout=API_TIMEOUT,
            ) as resp:
                return resp.status, await resp.text()
        except (aiohttp.ClientError, TimeoutError) as err:
            raise ota_error("device_unreachable", host=self._host) from err

    @staticmethod
    def _error_text(text: str) -> str:
        try:
            return str(json.loads(text).get("desc", text))
        except (ValueError, AttributeError):
            return text

    async def put_command(self, command, data, base: str | None = None):
        """Send a put command to the device, re-authenticating once on a 401.

        The firmware's token is HMAC(secret, "<credentials>:<client IP>"): a valid key goes
        stale when the PIN changes or Home Assistant's DHCP lease moves. A refusal raises a
        translated HomeAssistantError, so the action that asked for it fails visibly.
        """
        base = base or self._api_url
        status, text = await self._put(command, data, base)
        if status == 200:
            return text
        if status != 401:
            raise ota_error(
                "command_failed", command=command, status=status, error=self._error_text(text)
            )
        # A second failure is not retried: a wrong PIN must not use up the /login quota.
        try:
            self._headers["apikey"] = ""
            await self._do_login(self._login_payload())
        except (aiohttp.ClientError, TimeoutError, LoginError) as err:
            raise ota_error("command_unauthorized", command=command) from err
        status, text = await self._put(command, data, base)
        if status != 200:
            raise ota_error(
                "command_failed", command=command, status=status, error=self._error_text(text)
            )
        return text

    async def _do_login(self, data) -> None:
        """PUT the login request and store the returned apiKey (not gated on _canLogin)."""
        async with self._session.put(
            f"{self._api_url}{API_LOGIN}", json=data, timeout=API_TIMEOUT
        ) as resp:
            if resp.status == 200:
                result = await resp.json()
                if result.get("success"):
                    if "apiKey" in result:
                        self._config["apiKey"] = self._headers["apikey"] = result["apiKey"]
                else:
                    if result.get("type") == 1:
                        raise LoginError(CONF_PIN, "invalid_pin")
                    if result.get("type") == 2:
                        raise LoginError(CONF_USERNAME, "invalid_password")
                    raise LoginError(CONF_HOST, "invalid_login")
            elif resp.status == 429:
                # Brute-force lock: "wait N s", not "wrong password".
                result = await resp.json(content_type=None)
                _LOGGER.error("Error logging in: %s", result)
                raise LoginError(CONF_HOST, "too_many_attempts", result.get("retryAfter", 0))
            else:
                _LOGGER.error("Error logging in: %s", await resp.text())
                raise LoginError(CONF_HOST, "login_error")

    async def login(self, data):
        """Log in to the device, unless discover() already bootstrapped a key."""
        if self._headers.get("apikey"):
            return
        if self._canLogin:
            await self._do_login(data)

    async def group_command(self, data):
        """Send commands to ESPSomfy-RTS via PUT request."""
        await self.put_command(API_GROUPCOMMAND, data)

    async def tilt_command(self, data):
        """Send tilt commands to ESPSomfy-RTS via PUT request."""
        await self.put_command(API_TILTCOMMAND, data)

    async def ensure_authenticated(self) -> None:
        """Obtain an api key when the device declares security, without waiting for a 401."""
        if self._headers.get("apikey"):
            return
        if int(self._config.get("authType", 0)) <= 0:
            return
        if not self._has_credentials():
            _LOGGER.warning(
                "ESPSomfy-RTS (%s) requires authentication but no credentials are stored for "
                "this entry: state and commands keep working, configuration-level features "
                "(backup, reboot, firmware update, remote addresses) stay unavailable. "
                "Reconfigure the integration to supply the PIN or password",
                self._host,
            )
            return
        try:
            await self._do_login(self._login_payload())
        except (aiohttp.ClientError, TimeoutError, LoginError) as err:
            # In "config only" mode, state and commands work without a key: degrade.
            _LOGGER.warning(
                "ESPSomfy-RTS: could not authenticate, configuration-level features "
                "(backup, reboot, firmware update, remote addresses) stay unavailable: %s",
                err,
            )

    async def get_initial(self):
        """Get the initial config from ESPSomfy-RTS."""
        try:
            url = f"{self._api_url}{API_DISCOVERY}"
            async with self._session.get(url, headers=self._headers, timeout=API_TIMEOUT) as resp:
                if resp.status == 200:
                    data = await resp.json()
                elif resp.status == 401:
                    if not self._has_credentials():
                        # Silent: async_setup_entry raises AuthFailed, the prompt is enough.
                        self._needs_credentials = True
                        return
                    try:
                        await self._do_login(self._login_payload())
                    except LoginError as err:
                        # 429 is not a wrong credential: it is a temporary lock.
                        if len(err.args) > 1 and err.args[1] != "too_many_attempts":
                            self._bad_credentials = True
                        raise
                    async with self._session.get(
                        url, headers=self._headers, timeout=API_TIMEOUT
                    ) as retry_resp:
                        if retry_resp.status != 200:
                            _LOGGER.error(await retry_resp.text())
                            return
                        data = await retry_resp.json()
                else:
                    _LOGGER.error(await resp.text())
                    return

            self.apply_data(data)
            # In "config only" mode nothing answers 401: log in as soon as a security mode is
            # declared. Not fatal: state and commands work without a key.
            await self.ensure_authenticated()
            await self.fetch_login_context()
            self._configured = True
        except (aiohttp.ClientError, TimeoutError, LoginError) as e:
            # Shown on the integration card by ConfigEntryNotReady; an error here would repeat on every retry.
            self.connect_error = str(e) or type(e).__name__
            _LOGGER.debug("ESPSomfy-RTS could not authenticate or connect: %s", self.connect_error)

    async def fetch_release_notes(self, version: str) -> str | None:
        """Download the release notes from the GitHub API."""
        url = f"https://api.github.com/repos/{FW_V2_REPO}/releases/tags/{version}"
        headers = {
            "Accept": "application/vnd.github.v3+json",
            "User-Agent": "HomeAssistant-ESPSomfyRTS-Integration",
        }

        # "exceptions" category: the only one hassfest allows as free text.
        prefix = f"component.{DOMAIN}.exceptions.release_notes_"
        translations = await async_get_translations(
            self.hass, self.hass.config.language, "exceptions", integrations=[DOMAIN]
        )
        if not any(key.startswith(prefix) for key in translations):
            translations = await async_get_translations(
                self.hass, "en", "exceptions", integrations=[DOMAIN]
            )
        banner_text = translations.get(f"{prefix}firmware_banner.message", "")
        banner = f"{banner_text}\n\n---\n\n" if banner_text else ""
        no_description = translations.get(
            f"{prefix}no_description.message", "No description available."
        )
        fetch_error_status = translations.get(
            f"{prefix}fetch_error_status.message",
            "Unable to load release notes (GitHub code: {status})",
        )
        fetch_error_exception = translations.get(
            f"{prefix}fetch_error_exception.message", "Error while fetching release notes."
        )

        if self.relay_ota:
            entry = self._catalog_entry(version)
            if entry and entry.get("notes"):
                url = str(URL(OTA_CATALOG_URL).join(URL(entry["notes"])))
                try:
                    async with self._session.get(url, timeout=API_TIMEOUT) as response:
                        if response.status == 200:
                            return banner + (await response.text())
                        return fetch_error_status.format(status=response.status)
                except Exception as e:  # noqa: BLE001
                    _LOGGER.error("Erreur notes de version : %s", e)
                    return fetch_error_exception
            return banner + no_description

        try:
            async with self._session.get(url, headers=headers, timeout=API_TIMEOUT) as response:
                if response.status == 200:
                    data = await response.json()
                    return banner + data.get("body", no_description)
                return fetch_error_status.format(status=response.status)
        except Exception as e:  # noqa: BLE001
            _LOGGER.error("Erreur notes de version : %s", e)
            return fetch_error_exception


class InvalidHost(HomeAssistantError):
    """Error to indicate that hostname/IP address is invalid."""


class DiscoveryError(HomeAssistantError):
    """Error that occurred during discovery."""


class LoginError(HomeAssistantError):
    """Error that occurs when login fails."""
