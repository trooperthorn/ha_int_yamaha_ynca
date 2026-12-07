"""Services for Yamaha (YNCA)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.media_player import DOMAIN as MEDIA_PLAYER_DOMAIN
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import ATTR_CONFIG_ENTRY_ID
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv, service
import probatio

from .const import DOMAIN

if TYPE_CHECKING:
    from homeassistant.helpers.service import ServiceCall

ATTR_PRESET_ID = "preset_id"
ATTR_RAW_DATA = "raw_data"

SERVICE_SEND_RAW_YNCA = "send_raw_ynca"
SERVICE_STORE_PRESET = "store_preset"


async def async_handle_send_raw_ynca(hass: HomeAssistant, call: ServiceCall) -> None:
    config_entry = hass.config_entries.async_get_entry(call.data[ATTR_CONFIG_ENTRY_ID])

    if (
        config_entry is None
        or config_entry.domain != DOMAIN
        or config_entry.state is not ConfigEntryState.LOADED
    ):
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="config_entry_not_found",
            translation_placeholders={
                "config_entry_id": call.data[ATTR_CONFIG_ENTRY_ID]
            },
        )

    # Handle actual call, sending writes to the connection so keep it off the event loop
    api = config_entry.runtime_data.api
    lines = [
        stripped
        for line in call.data.get(ATTR_RAW_DATA, "").splitlines()
        if (stripped := line.strip()).startswith("@")
    ]

    def send_lines() -> None:
        for line in lines:
            api.send_raw(line)

    if lines:
        await hass.async_add_executor_job(send_lines)


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register Yamaha (YNCA) services."""

    async def async_handle_send_raw_ynca_local(call: ServiceCall) -> None:
        await async_handle_send_raw_ynca(hass, call)

    hass.services.async_register(
        DOMAIN,
        SERVICE_SEND_RAW_YNCA,
        async_handle_send_raw_ynca_local,
        schema=probatio.Schema(
            {
                probatio.Required(ATTR_CONFIG_ENTRY_ID): cv.string,
                probatio.Required(ATTR_RAW_DATA): cv.string,
            }
        ),
    )

    # Store Preset
    service.async_register_platform_entity_service(
        hass,
        DOMAIN,
        SERVICE_STORE_PRESET,
        entity_domain=MEDIA_PLAYER_DOMAIN,
        schema={probatio.Required(ATTR_PRESET_ID): cv.positive_int},
        func="store_preset",
    )
