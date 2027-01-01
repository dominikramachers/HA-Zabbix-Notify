"""Config, reauth, reconfigure and options flow for Zabbix Notify."""

from __future__ import annotations

from collections.abc import Mapping
import secrets
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import CONF_API_TOKEN, CONF_NAME, CONF_URL
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .api import ZabbixApi, ZabbixApiError
from .const import (
    CONF_TAG,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
    OPT_HOST_GROUPS,
    OPT_ICON,
    OPT_LANGUAGE,
    OPT_LINK,
    OPT_MIN_SEVERITY,
    OPT_NOTIFY_PROBLEM,
    OPT_NOTIFY_RESOLVED,
    OPT_NOTIFY_UPDATE,
    OPT_PANEL_ADMIN_ONLY,
    OPT_PERSISTENT,
    OPT_SCAN_INTERVAL,
    OPT_SHOW_PANEL,
    OPT_USE_CENTER,
    OPT_ZABBIX_URL,
)
from .icons import is_valid_icon
from .problems import is_auth_error
from .texts import normalize_base_url

_IGNORED_NOTIFY_SERVICES = {"notify", "persistent_notification", "send_message"}
_EXAMPLE_URL = "https://zabbix.example.com"
_PASSWORD = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))


async def _connection_error(hass: HomeAssistant, url: str, token: str) -> str | None:
    """Try to read problems; return the error key if that does not work."""
    if not url:
        return "invalid_url"
    try:
        await ZabbixApi(hass, url, token).call("problem.get", {"countOutput": True})
    except ZabbixApiError as err:
        return "invalid_auth" if is_auth_error(err) else "cannot_connect"
    return None


def _notify_services(hass: HomeAssistant, current: list[str]) -> list[str]:
    available = {
        name
        for name in hass.services.async_services_for_domain("notify")
        if name not in _IGNORED_NOTIFY_SERVICES
    }
    return sorted(available | set(current))


class ZabbixNotifyConfigFlow(ConfigFlow, domain=DOMAIN):
    """Connect a Zabbix server through its API."""

    VERSION = 2

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        values = user_input or {}
        if user_input is not None:
            url = normalize_base_url(user_input[CONF_URL])
            token = user_input[CONF_API_TOKEN].strip()
            if url:
                self._async_abort_entries_match({CONF_URL: url})
            if error := await _connection_error(self.hass, url, token):
                errors["base"] = error
            else:
                return self.async_create_entry(
                    title=user_input[CONF_NAME],
                    data={
                        CONF_URL: url,
                        CONF_API_TOKEN: token,
                        CONF_TAG: secrets.token_hex(4),
                    },
                )
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_NAME, default=values.get(CONF_NAME, "Zabbix")): str,
                    vol.Required(CONF_URL, default=values.get(CONF_URL, vol.UNDEFINED)): str,
                    vol.Required(CONF_API_TOKEN): _PASSWORD,
                }
            ),
            errors=errors,
            description_placeholders={"example": _EXAMPLE_URL},
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self._async_connection_step(
            "reauth_confirm", self._get_reauth_entry(), user_input, "reauth_successful"
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self._async_connection_step(
            "reconfigure",
            self._get_reconfigure_entry(),
            user_input,
            "reconfigure_successful",
        )

    async def _async_connection_step(
        self,
        step_id: str,
        entry: ConfigEntry,
        user_input: dict[str, Any] | None,
        done: str,
    ) -> ConfigFlowResult:
        """Change address or token; an empty token field keeps the stored one."""
        errors: dict[str, str] = {}
        current_url = entry.data.get(CONF_URL, "")
        if user_input is not None:
            current_url = user_input[CONF_URL]
            url = normalize_base_url(current_url)
            token = str(user_input.get(CONF_API_TOKEN) or "").strip() or entry.data.get(
                CONF_API_TOKEN, ""
            )
            if error := await _connection_error(self.hass, url, token):
                errors["base"] = error
            else:
                self.hass.config_entries.async_update_entry(
                    entry, data={**entry.data, CONF_URL: url, CONF_API_TOKEN: token}
                )
                self.hass.config_entries.async_schedule_reload(entry.entry_id)
                return self.async_abort(reason=done)
        return self.async_show_form(
            step_id=step_id,
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_URL, default=current_url): str,
                    vol.Optional(CONF_API_TOKEN): _PASSWORD,
                }
            ),
            errors=errors,
            description_placeholders={"example": _EXAMPLE_URL},
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return ZabbixNotifyOptionsFlow()


class ZabbixNotifyOptionsFlow(OptionsFlow):
    """What is reported, how it is delivered, and the dashboard."""

    async def _async_host_groups(self, current: list[str]) -> list[SelectOptionDict]:
        data = self.config_entry.data
        try:
            rows = await ZabbixApi(
                self.hass, data.get(CONF_URL, ""), data.get(CONF_API_TOKEN, "")
            ).call("hostgroup.get", {"output": ["groupid", "name"], "sortfield": "name"})
        except ZabbixApiError:
            rows = []
        options = [
            SelectOptionDict(value=str(row["groupid"]), label=row["name"]) for row in rows or []
        ]
        known = {option["value"] for option in options}
        # Keep the stored choice selectable even while Zabbix cannot be reached
        options += [
            SelectOptionDict(value=group, label=group) for group in current if group not in known
        ]
        return options

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        options = self.config_entry.options
        if user_input is not None:
            icon = str(user_input.get(OPT_ICON, "")).strip()
            url_text = str(user_input.get(OPT_ZABBIX_URL, "")).strip()
            url = normalize_base_url(url_text)
            if not is_valid_icon(icon):
                errors[OPT_ICON] = "invalid_icon"
            if url_text and not url:
                errors[OPT_ZABBIX_URL] = "invalid_url"
            if not errors:
                user_input[OPT_ICON] = icon
                user_input[OPT_ZABBIX_URL] = url
                if OPT_SCAN_INTERVAL in user_input:
                    user_input[OPT_SCAN_INTERVAL] = int(user_input[OPT_SCAN_INTERVAL])
                return self.async_create_entry(data=user_input)
            # Show the form again with what the user entered
            options = {**options, **user_input}

        def notify_selector(key: str) -> SelectSelector:
            current = list(options.get(key, []))
            return SelectSelector(
                SelectSelectorConfig(
                    options=_notify_services(self.hass, current),
                    multiple=True,
                    custom_value=True,
                    mode=SelectSelectorMode.DROPDOWN,
                )
            )

        groups = list(options.get(OPT_HOST_GROUPS, []))
        schema = vol.Schema(
            {
                vol.Optional(
                    OPT_SCAN_INTERVAL,
                    default=options.get(OPT_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
                ): NumberSelector(
                    NumberSelectorConfig(
                        min=MIN_SCAN_INTERVAL,
                        max=MAX_SCAN_INTERVAL,
                        step=1,
                        unit_of_measurement="s",
                        mode=NumberSelectorMode.BOX,
                    )
                ),
                vol.Optional(
                    OPT_MIN_SEVERITY, default=str(options.get(OPT_MIN_SEVERITY, "0"))
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=["0", "1", "2", "3", "4", "5"],
                        translation_key="severity",
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
                vol.Optional(OPT_HOST_GROUPS, default=groups): SelectSelector(
                    SelectSelectorConfig(
                        options=await self._async_host_groups(groups),
                        multiple=True,
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
                vol.Optional(
                    OPT_LANGUAGE, default=options.get(OPT_LANGUAGE, "auto")
                ): SelectSelector(
                    SelectSelectorConfig(
                        options=["auto", "de", "en"],
                        translation_key="language",
                        mode=SelectSelectorMode.DROPDOWN,
                    )
                ),
                vol.Optional(
                    OPT_USE_CENTER, default=options.get(OPT_USE_CENTER, True)
                ): bool,
                vol.Optional(
                    OPT_PERSISTENT, default=options.get(OPT_PERSISTENT, True)
                ): bool,
                vol.Optional(OPT_LINK, default=options.get(OPT_LINK, True)): bool,
                vol.Optional(OPT_ZABBIX_URL, default=options.get(OPT_ZABBIX_URL, "")): str,
                vol.Optional(OPT_ICON, default=options.get(OPT_ICON, "")): str,
                vol.Optional(
                    OPT_SHOW_PANEL, default=options.get(OPT_SHOW_PANEL, True)
                ): bool,
                vol.Optional(
                    OPT_PANEL_ADMIN_ONLY, default=options.get(OPT_PANEL_ADMIN_ONLY, True)
                ): bool,
                vol.Optional(
                    OPT_NOTIFY_PROBLEM, default=list(options.get(OPT_NOTIFY_PROBLEM, []))
                ): notify_selector(OPT_NOTIFY_PROBLEM),
                vol.Optional(
                    OPT_NOTIFY_UPDATE, default=list(options.get(OPT_NOTIFY_UPDATE, []))
                ): notify_selector(OPT_NOTIFY_UPDATE),
                vol.Optional(
                    OPT_NOTIFY_RESOLVED, default=list(options.get(OPT_NOTIFY_RESOLVED, []))
                ): notify_selector(OPT_NOTIFY_RESOLVED),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)
