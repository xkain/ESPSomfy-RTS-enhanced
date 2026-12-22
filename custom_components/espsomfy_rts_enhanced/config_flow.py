"""Config flow for ESPSomfy RTS."""

from __future__ import annotations

import logging
from typing import Any

import aiohttp
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.helpers.service_info import zeroconf
from homeassistant.const import (
    CONF_HOST,
    CONF_NAME,
    CONF_PASSWORD,
    CONF_PIN,
    CONF_USERNAME,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.selector import BooleanSelector
from homeassistant.util.network import is_host_valid

from .adoption import (
    CONF_ADOPT_DROP_ORPHANS,
    CONF_ADOPT_FROM,
    CONF_ADOPT_NAMES,
    orphans,
    origin_entry,
    origin_is_stopped,
    references,
    shown_names,
)
from .const import CONF_DEV_CHANNEL, DOMAIN
from .controller import (
    DiscoveryError,
    ESPSomfyAPI,
    ESPSomfyController,
    InvalidHost,
    LoginError,
)

_LOGGER = logging.getLogger(__name__)


class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Configuration flow for ESPSomfyController."""

    VERSION = 1

    def __init__(self) -> None:
        """Initialize."""
        self.controller: ESPSomfyController
        self.zero_conf: zeroconf.ZeroconfServiceInfo
        self.server_id = None
        self.host = None
        self._reauth_entry: config_entries.ConfigEntry | None = None
        self._origin: config_entries.ConfigEntry | None = None
        self._data: dict[str, Any] = {}
        self._title = ""
        self._stale: list[er.RegistryEntry] = []
        self._names: dict[str, str] = {}

    @callback
    def _show_setup_form(
        self,
        user_input: dict[str, Any] | None = None,
        errors: dict[str, Any] | None = None,
        description_placeholders: dict[str, str] | None = None,
    ) -> FlowResult:
        """Show the setup form to the user."""
        host = user_input.get(CONF_HOST, self.host) if user_input else ""
        return self.async_show_form(
            step_id="user",
            data_schema=_get_data_schema(self.hass, data=user_input, host=host),
            errors=errors,
            description_placeholders=description_placeholders,
        )

    async def _async_validate(
        self, data: dict[str, Any]
    ) -> tuple[ESPSomfyAPI | None, dict[str, str], dict[str, str]]:
        """Reach the device with these settings; return the API or the form errors."""
        errors: dict[str, str] = {}
        placeholders: dict[str, str] = {}
        try:
            if not is_host_valid(data.get(CONF_HOST, "")):
                raise InvalidHost
            api = ESPSomfyAPI(self.hass, 0, data)
            await api.discover()
            await api.login(
                {
                    "username": data.get(CONF_USERNAME, ""),
                    "password": data.get(CONF_PASSWORD, ""),
                    "pin": data.get(CONF_PIN, ""),
                }
            )
        except InvalidHost:
            errors[CONF_HOST] = "invalid_host"
        except DiscoveryError:
            errors[CONF_HOST] = "discovery_error"
        except LoginError as ex:
            errors[ex.args[0]] = ex.args[1]
            if len(ex.args) > 2:
                placeholders["retry_after"] = str(ex.args[2])
        except (aiohttp.ClientError, OSError):
            errors["base"] = "cannot_connect"
        except Exception:  # noqa: BLE001
            _LOGGER.exception("Unexpected error while configuring ESPSomfy-RTS")
            errors["base"] = "unknown"
        else:
            return api, errors, placeholders
        return None, errors, placeholders

    async def _async_security_type(self, host: str) -> int | None:
        ctx = await ESPSomfyAPI(self.hass, 0, {CONF_HOST: host}).fetch_login_context()
        return None if ctx is None else ctx.get("type", 0)

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle the flow initialized by the user."""
        errors: dict[str, str] = {}
        description_placeholders: dict[str, str] = {}
        if user_input is not None:
            self.host = user_input.get(CONF_HOST, "")
            api, errors, description_placeholders = await self._async_validate(user_input)
            if api is not None:
                # A pending discovery of the same device must not refuse a manual entry.
                await self.async_set_unique_id(
                    f"espsomfy_{api.server_id}", raise_on_progress=False
                )
                self._abort_if_unique_id_configured(updates={CONF_HOST: self.host})
                if (origin := origin_entry(self.hass, self.unique_id)) is not None:
                    self._origin, self._data, self._title = origin, user_input, api.deviceName
                    return await self.async_step_adopt_menu()
                return self.async_create_entry(
                    title=api.deviceName,
                    description=f"ESPSomfy-RTS {api.server_id}",
                    data=user_input,
                )
        return self._show_setup_form(
            user_input=user_input,
            errors=errors,
            description_placeholders=description_placeholders,
        )

    async def async_step_zeroconf(
        self, discovery_info: zeroconf.ZeroconfServiceInfo
    ) -> FlowResult:
        """Handle zeroconf discovery."""
        self.zero_conf = discovery_info

        self.server_id = discovery_info.properties.get("serverId", "")
        self.host = discovery_info.host
        await self.async_set_unique_id(f"espsomfy_{self.server_id}")

        self._abort_if_unique_id_configured(
            updates={CONF_HOST: discovery_info.host}, reload_on_update=True
        )
        self.context.update(
            {
                "title_placeholders": {
                    CONF_NAME: f"{discovery_info.hostname.rstrip('.')} ({discovery_info.host})",
                    CONF_HOST: discovery_info.host,
                    "model": discovery_info.properties.get("model", ""),
                    "configuration_url": f"http://{discovery_info.host}",
                },
            }
        )
        if self._discovered_origin():
            return await self.async_step_adopt_menu()
        return await self.async_step_zeroconf_confirm()

    @callback
    def _discovered_origin(self) -> bool:
        """Prepare the takeover when the original integration has the discovered device."""
        if (origin := origin_entry(self.hass, self.unique_id)) is None:
            return False
        self._origin, self._title = origin, self.zero_conf.hostname
        self._data = {
            k: v
            for k, v in origin.data.items()
            if k in (CONF_USERNAME, CONF_PASSWORD, CONF_PIN) and v
        }
        self._data[CONF_HOST] = self.zero_conf.host
        return True

    async def async_step_adopt_menu(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """The box is already set up by the original integration: take it over, or not."""
        assert self._origin is not None
        self._names = shown_names(self.hass, self._origin)
        count = len(
            er.async_entries_for_config_entry(er.async_get(self.hass), self._origin.entry_id)
        )
        return self.async_show_menu(
            step_id="adopt_menu",
            menu_options=["adopt_precondition", "add_apart"],
            description_placeholders={
                "name": self._origin.title,
                "host": self._data[CONF_HOST],
                "count": str(count),
            },
        )

    async def async_step_add_apart(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Add the box with new entities, leaving the original entry alone."""
        return self.async_create_entry(title=self._title, data=self._data)

    @callback
    def _adopt_wait(self, step_id: str) -> FlowResult:
        """Nothing is moved yet: check again, or go back to the first choice."""
        assert self._origin is not None
        return self.async_show_menu(
            step_id=step_id,
            menu_options=["adopt_check", "adopt_menu"],
            description_placeholders={
                "name": self._origin.title,
                "host": self._data[CONF_HOST],
            },
        )

    async def async_step_adopt_precondition(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Ask the user to disable the original entry themselves."""
        return self._adopt_wait("adopt_precondition")

    async def async_step_adopt_still_active(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """The original entry is not disabled."""
        return self._adopt_wait("adopt_still_active")

    async def async_step_adopt_unreachable(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """The device did not answer."""
        return self._adopt_wait("adopt_unreachable")

    async def async_step_adopt_refused(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """The device refused the credentials of the original entry."""
        return self._adopt_wait("adopt_refused")

    async def async_step_adopt_check(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Go on once the original entry is disabled and the device answers."""
        assert self._origin is not None
        origin = self.hass.config_entries.async_get_entry(self._origin.entry_id)
        if origin is None:
            return self.async_abort(reason="adopt_origin_gone")
        if not origin_is_stopped(origin):
            return self._adopt_wait("adopt_still_active")
        api, errors, _ = await self._async_validate(self._data)
        if api is None:
            lost = CONF_HOST in errors or errors.get("base") in ("cannot_connect", "unknown")
            return self._adopt_wait("adopt_unreachable" if lost else "adopt_refused")
        self._stale = orphans(
            self.hass,
            origin,
            {s["shadeId"] for s in api.shades if "shadeId" in s},
            {g["groupId"] for g in api.groups if "groupId" in g},
        )
        return await self.async_step_adopt_summary()

    async def async_step_adopt_summary(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Show what will change; nothing is written until the user approves."""
        assert self._origin is not None
        entities = er.async_entries_for_config_entry(
            er.async_get(self.hass), self._origin.entry_id
        )
        stale = {e.entity_id for e in self._stale}
        kept = [e for e in entities if e.entity_id not in stale]
        domains: dict[str, int] = {}
        for ent in kept:
            domains[ent.domain] = domains.get(ent.domain, 0) + 1
        approve = ["adopt_approve", "adopt_approve_drop"] if stale else ["adopt_approve"]
        return self.async_show_menu(
            step_id="adopt_summary",
            menu_options=[*approve, "adopt_menu"],
            description_placeholders={
                "count": str(len(kept)),
                "domains": ", ".join(f"{n} {d}" for d, n in sorted(domains.items())) or "—",
                "orphans": "\n".join(f"- `{e}`" for e in sorted(stale)) or "—",
                "calls": "\n".join(f"- `{c}`" for c in references(self.hass)) or "—",
            },
        )

    async def async_step_adopt_approve(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """The user approved the summary: this is the first step that writes anything."""
        return self._adopt_approved(drop_orphans=False)

    async def async_step_adopt_approve_drop(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Same approval, also removing the entities with no equivalent."""
        return self._adopt_approved(drop_orphans=True)

    @callback
    def _adopt_approved(self, *, drop_orphans: bool) -> FlowResult:
        assert self._origin is not None
        if self.hass.config_entries.async_get_entry(self._origin.entry_id) is None:
            return self.async_abort(reason="adopt_origin_gone")
        if not origin_is_stopped(self._origin):
            return self._adopt_wait("adopt_still_active")
        return self.async_create_entry(
            title=self._title,
            data={
                **self._data,
                CONF_ADOPT_FROM: self._origin.entry_id,
                CONF_ADOPT_DROP_ORPHANS: drop_orphans,
                CONF_ADOPT_NAMES: self._names,
            },
        )

    async def async_step_reauth(self, entry_data: dict[str, Any]) -> FlowResult:
        """Handle a re-authentication request raised by async_setup_entry.

        Reached when the device demands a key and the entry has none -- typically an entry
        created by zeroconf discovery, which only ever stores the host, on a box whose
        security was enabled afterwards.
        """
        self._reauth_entry = self.hass.config_entries.async_get_entry(
            self.context["entry_id"]
        )
        self.host = entry_data.get(CONF_HOST, "")
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Ask for the credentials, verify them, then reload the entry."""
        return await self._async_credentials_step(
            "reauth_confirm", self._reauth_entry, user_input, "reauth_successful"
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Change the address or the credentials of an existing entry."""
        entry = self._get_reconfigure_entry()
        if user_input is None:
            self.host = entry.data.get(CONF_HOST, "")
        else:
            self.host = user_input.get(CONF_HOST, self.host)
        return await self._async_credentials_step(
            "reconfigure", entry, user_input, "reconfigure_successful"
        )

    async def _async_credentials_step(
        self,
        step_id: str,
        entry: config_entries.ConfigEntry,
        user_input: dict[str, Any] | None,
        reason: str,
    ) -> FlowResult:
        errors: dict[str, str] = {}
        description_placeholders: dict[str, str] = {}
        security_type = await self._async_security_type(self.host)
        if user_input is not None:
            if security_type is None:
                data = {**entry.data, **user_input}
            else:
                data = dict(user_input)
            data.setdefault(CONF_HOST, self.host)
            api, errors, description_placeholders = await self._async_validate(data)
            if api is not None:
                if f"espsomfy_{api.server_id}" != entry.unique_id:
                    return self.async_abort(reason="wrong_device")
                return self.async_update_reload_and_abort(entry, data=data, reason=reason)
        return self.async_show_form(
            step_id=step_id,
            data_schema=_get_data_schema(
                self.hass,
                {**entry.data, **(user_input or {})},
                host=self.host,
                security_type=security_type,
            ),
            errors=errors,
            description_placeholders=description_placeholders,
        )

    async def async_step_zeroconf_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle a flow initiated by zeroconf."""
        if user_input is not None:
            # The card may be older than the original integration's entry.
            if self._discovered_origin():
                return await self.async_step_adopt_menu()
            return self.async_create_entry(
                title=self.zero_conf.hostname,
                data={
                    CONF_HOST: self.zero_conf.host,
                },
            )

        return self.async_show_form(
            step_id="zeroconf_confirm",
            description_placeholders={
                CONF_NAME: self.zero_conf.hostname,
                "model": self.zero_conf.properties.get("model", ""),
                "server_id": self.server_id,
            },
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        """Get the options flow for espsomfy_rts_enhanced."""
        return ESPSomfyOptionsFlowHandler(config_entry)


class ESPSomfyOptionsFlowHandler(config_entries.OptionsFlow):
    """Settings of an ESPSomfy-RTS entry; the device itself is edited in the sidebar panel."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        """Initialize the OptionsFlow."""
        self._config_entry = config_entry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Offer the development builds, or stop offering them."""
        if user_input is not None:
            self.hass.config_entries.async_schedule_reload(self._config_entry.entry_id)
            return self.async_create_entry(
                data={**self._config_entry.options, CONF_DEV_CHANNEL: user_input[CONF_DEV_CHANNEL]}
            )
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_DEV_CHANNEL,
                        default=bool(self._config_entry.options.get(CONF_DEV_CHANNEL, False)),
                    ): BooleanSelector()
                }
            ),
        )


def _credential_fields(
    security_type: int | None, data: dict[str, Any]
) -> dict[Any, type]:
    """Build only the credential field(s) the firmware is actually checking.

    security_type comes from the device's own /loginContext (0=None, 1=PinEntry,
    2=Password). None means it couldn't be determined (device unreachable, or this is
    the very first setup before a host is even known) - fall back to showing all three
    as optional, the original behavior.
    """
    if security_type == 1:
        return {
            vol.Required(
                CONF_PIN, description={"suggested_value": data.get(CONF_PIN, "")}
            ): str
        }
    if security_type == 2:
        return {
            vol.Required(
                CONF_USERNAME,
                description={"suggested_value": data.get(CONF_USERNAME, "")},
            ): str,
            vol.Required(
                CONF_PASSWORD,
                description={"suggested_value": data.get(CONF_PASSWORD, "")},
            ): str,
        }
    if security_type == 0:
        return {}
    return {
        vol.Optional(
            CONF_USERNAME, description={"suggested_value": data.get(CONF_USERNAME, "")}
        ): str,
        vol.Optional(
            CONF_PASSWORD, description={"suggested_value": data.get(CONF_PASSWORD, "")}
        ): str,
        vol.Optional(
            CONF_PIN, description={"suggested_value": data.get(CONF_PIN, "")}
        ): str,
    }


def _get_data_schema(
    hass: HomeAssistant,
    data: dict[str, Any] | None = None,
    host: str = "",
    security_type: int | None = None,
) -> vol.Schema:
    """Get a schema with default values."""
    if data is None or data.get(CONF_HOST, host) == "":
        return vol.Schema(
            {
                vol.Required(CONF_HOST, default=host): str,
                **_credential_fields(security_type, {}),
            }
        )
    return vol.Schema(
        {
            vol.Required(CONF_HOST, default=data.get(CONF_HOST)): str,
            **_credential_fields(security_type, data),
        }
    )
