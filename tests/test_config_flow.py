"""Test the Yamaha (YNCA) config flow."""

from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import Mock, patch

from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType
import pytest

from custom_components import yamaha_ynca
from tests.conftest import setup_integration
import ynca

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant


async def test_menu_form(hass: HomeAssistant) -> None:
    """Test we get the menu form when initialized by user."""
    result = await hass.config_entries.flow.async_init(
        yamaha_ynca.DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] == FlowResultType.MENU


async def test_network_connect(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        yamaha_ynca.DOMAIN, context={"source": "network"}
    )
    assert result["type"] == FlowResultType.FORM
    assert result["errors"] is None

    with (
        patch(
            "ynca.YncaApi.connection_check",
            return_value=ynca.YncaConnectionCheckResult("ModelName", ["ZONE3"]),
        ) as mock_setup,
        patch(
            "custom_components.yamaha_ynca.async_setup_entry",
            return_value=True,
        ) as mock_setup_entry,
    ):
        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                yamaha_ynca.const.CONF_HOST: "hostname_or_ipaddress",
                yamaha_ynca.const.CONF_PORT: 12345,
            },
        )
        await hass.async_block_till_done()

    assert result2["type"] == FlowResultType.CREATE_ENTRY
    assert result2["title"] == "ModelName"
    assert result2["data"] == {
        yamaha_ynca.const.CONF_SERIAL_URL: "socket://hostname_or_ipaddress:12345",
        yamaha_ynca.const.DATA_ZONES: ["ZONE3"],
        yamaha_ynca.const.DATA_MODELNAME: "ModelName",
    }
    assert len(mock_setup.mock_calls) == 1
    assert len(mock_setup_entry.mock_calls) == 1


async def test_advanced_connect(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        yamaha_ynca.DOMAIN, context={"source": "advanced"}
    )
    assert result["type"] == FlowResultType.FORM
    assert result["errors"] is None

    with (
        patch(
            "ynca.YncaApi.connection_check",
            return_value=ynca.YncaConnectionCheckResult("ModelName", ["ZONE2"]),
        ) as mock_setup,
        patch(
            "custom_components.yamaha_ynca.async_setup_entry",
            return_value=True,
        ) as mock_setup_entry,
    ):
        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                yamaha_ynca.CONF_SERIAL_URL: "SerialUrl",
            },
        )
        await hass.async_block_till_done()

    assert result2["type"] == FlowResultType.CREATE_ENTRY
    assert result2["title"] == "ModelName"
    assert result2["data"] == {
        yamaha_ynca.const.CONF_SERIAL_URL: "SerialUrl",
        yamaha_ynca.const.DATA_ZONES: ["ZONE2"],
        yamaha_ynca.const.DATA_MODELNAME: "ModelName",
    }
    assert len(mock_setup.mock_calls) == 1
    assert len(mock_setup_entry.mock_calls) == 1


async def test_abort_on_duplicate_entry(hass: HomeAssistant, mock_ynca: Mock) -> None:
    await setup_integration(hass, mock_ynca)

    # Flow goes to menu with connection options
    result = await hass.config_entries.flow.async_init(
        yamaha_ynca.DOMAIN,
        context={"source": config_entries.SOURCE_USER},
    )
    assert result["type"] == FlowResultType.MENU

    # Select serial for this test
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={"next_step_id": "serial"},
    )

    assert result["type"] == FlowResultType.FORM
    assert result["errors"] is None

    result2 = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            yamaha_ynca.const.CONF_SERIAL_URL: "SerialUrl",  # Same as existing entry
        },
    )
    await hass.async_block_till_done()

    # Flow is aborted (as intended)
    assert result2["type"] == FlowResultType.ABORT
    assert result2["reason"] == "already_configured"


async def test_connection_error(hass: HomeAssistant) -> None:
    """Test we handle cannot connect error."""
    result = await hass.config_entries.flow.async_init(
        yamaha_ynca.DOMAIN, context={"source": "serial"}
    )

    with patch(
        "ynca.YncaApi.connection_check",
        side_effect=ynca.YncaConnectionError("Connection error"),
    ):
        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                yamaha_ynca.CONF_SERIAL_URL: "SerialUrl",
            },
        )

    assert result2["type"] == FlowResultType.FORM
    assert result2["errors"] == {"base": "connection_error"}


async def test_connection_failed(hass: HomeAssistant) -> None:
    """Test we handle cannot connect error."""
    result = await hass.config_entries.flow.async_init(
        yamaha_ynca.DOMAIN, context={"source": "serial"}
    )

    with patch(
        "ynca.YncaApi.connection_check",
        side_effect=ynca.YncaConnectionFailed("Connection failed"),
    ):
        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                yamaha_ynca.CONF_SERIAL_URL: "SerialUrl",
            },
        )

    assert result2["type"] == FlowResultType.FORM
    assert result2["errors"] == {"base": "connection_failed_serial"}


@pytest.mark.parametrize("step", ["serial", "advanced"])
async def test_pyserial_only_url_rejected(hass: HomeAssistant, step: str) -> None:
    """URL schemes only pySerial handled are refused before connecting."""
    result = await hass.config_entries.flow.async_init(
        yamaha_ynca.DOMAIN, context={"source": step}
    )

    with patch("ynca.YncaApi.connection_check") as connection_check:
        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {yamaha_ynca.CONF_SERIAL_URL: "hwgrep://0403:6001"},
        )

    connection_check.assert_not_called()
    assert result2["type"] == FlowResultType.FORM
    assert result2["step_id"] == step
    assert result2["errors"] == {"base": "unsupported_serial_url"}


async def test_reconfigure_reloads_entry_that_failed_setup(
    hass: HomeAssistant, mock_ynca: Mock, mock_zone_main: Mock
) -> None:
    """An entry on a pySerial-only URL loads again once reconfigured."""
    mock_ynca.main = mock_zone_main
    integration = await setup_integration(
        hass, mock_ynca, serial_url="hwgrep://0403:6001"
    )
    assert integration.entry.state is config_entries.ConfigEntryState.SETUP_ERROR

    result = await hass.config_entries.flow.async_init(
        yamaha_ynca.DOMAIN,
        context={
            "source": config_entries.SOURCE_RECONFIGURE,
            "entry_id": integration.entry.entry_id,
        },
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], user_input={"next_step_id": "advanced"}
    )
    # The old URL is shown so the user can see what they had.
    assert result["data_schema"]({}) == {
        yamaha_ynca.const.CONF_SERIAL_URL: "hwgrep://0403:6001"
    }

    mock_ynca.connection_check.return_value = ynca.YncaConnectionCheckResult(
        "ModelName", ["MAIN"]
    )
    with patch("ynca.YncaApi", return_value=mock_ynca):
        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {yamaha_ynca.CONF_SERIAL_URL: "/dev/serial/by-id/usb-FTDI-if00"},
        )
        await hass.async_block_till_done()

    assert result2["type"] == FlowResultType.ABORT
    assert result2["reason"] == "reconfigure_successful"
    assert (
        integration.entry.data[yamaha_ynca.const.CONF_SERIAL_URL]
        == "/dev/serial/by-id/usb-FTDI-if00"
    )
    assert integration.entry.state is config_entries.ConfigEntryState.LOADED


async def test_unhandled_exception(hass: HomeAssistant) -> None:
    """Test we handle random exceptions."""
    result = await hass.config_entries.flow.async_init(
        yamaha_ynca.DOMAIN, context={"source": "serial"}
    )

    with patch(
        "ynca.YncaApi.connection_check",
        side_effect=Exception("Unhandled exception"),
    ):
        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                yamaha_ynca.CONF_SERIAL_URL: "SerialUrl",
            },
        )

    assert result2["type"] == FlowResultType.FORM
    assert result2["errors"] == {"base": "unknown"}


async def test_reconfigure_serial(hass: HomeAssistant, mock_ynca: Mock) -> None:
    integration = await setup_integration(hass, mock_ynca, serial_url="old_serial_port")

    # Flow goes to menu with connection options
    result = await hass.config_entries.flow.async_init(
        yamaha_ynca.DOMAIN,
        context={
            "source": config_entries.SOURCE_RECONFIGURE,
            "entry_id": integration.entry.entry_id,
        },
    )
    assert result["type"] == FlowResultType.MENU

    # Select network for this test
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={"next_step_id": "serial"},
    )

    assert result["type"] == FlowResultType.FORM
    assert result["errors"] is None

    with (
        patch(
            "ynca.YncaApi.connection_check",
            return_value=ynca.YncaConnectionCheckResult("ModelName", ["ZONE3"]),
        ) as mock_setup,
        patch(
            "custom_components.yamaha_ynca.async_setup_entry",
            return_value=True,
        ) as mock_setup_entry,
    ):
        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                yamaha_ynca.const.CONF_SERIAL_URL: "new_serial_port",
            },
        )
        await hass.async_block_till_done()

    assert len(mock_setup.mock_calls) == 1
    assert len(mock_setup_entry.mock_calls) == 1

    # Entry got updated and flow is aborted (as intended)
    assert (
        integration.entry.data[yamaha_ynca.const.CONF_SERIAL_URL] == "new_serial_port"
    )
    assert result2["type"] == FlowResultType.ABORT
    assert result2["reason"] == "reconfigure_successful"


async def test_reconfigure_network(hass: HomeAssistant, mock_ynca: Mock) -> None:
    integration = await setup_integration(
        hass, mock_ynca, serial_url="socket://old_hostname_or_ipaddress:12345"
    )

    # Flow goes to menu with connection options
    result = await hass.config_entries.flow.async_init(
        yamaha_ynca.DOMAIN,
        context={
            "source": config_entries.SOURCE_RECONFIGURE,
            "entry_id": integration.entry.entry_id,
        },
    )
    assert result["type"] == FlowResultType.MENU

    # Select network for this test
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={"next_step_id": "network"},
    )

    assert result["type"] == FlowResultType.FORM
    assert result["errors"] is None

    with (
        patch(
            "ynca.YncaApi.connection_check",
            return_value=ynca.YncaConnectionCheckResult("ModelName", ["ZONE3"]),
        ) as mock_setup,
        patch(
            "custom_components.yamaha_ynca.async_setup_entry",
            return_value=True,
        ) as mock_setup_entry,
    ):
        result2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                yamaha_ynca.const.CONF_HOST: "hostname_or_ipaddress",
                yamaha_ynca.const.CONF_PORT: 44444,
            },
        )
        await hass.async_block_till_done()

    assert len(mock_setup.mock_calls) == 1
    assert len(mock_setup_entry.mock_calls) == 1

    # Entry got updated and flow is aborted (as intended)
    assert (
        integration.entry.data[yamaha_ynca.const.CONF_SERIAL_URL]
        == "socket://hostname_or_ipaddress:44444"
    )
    assert result2["type"] == FlowResultType.ABORT
    assert result2["reason"] == "reconfigure_successful"
