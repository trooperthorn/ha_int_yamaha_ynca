from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import Mock

from homeassistant.helpers.entity import EntityCategory
import pytest

from custom_components.yamaha_ynca.sensor import (
    ENTITY_DESCRIPTIONS,
    YncaSensorEntityDescription,
    async_setup_entry,
)
from tests.conftest import setup_integration
import ynca

if TYPE_CHECKING:  # pragma: no cover
    from homeassistant.core import HomeAssistant

    from ynca import ZoneBase


TEST_ENTITY_DESCRIPTION = YncaSensorEntityDescription(
    key="hdmiout",
    entity_category=EntityCategory.CONFIG,
    icon="mdi:hdmi-port",
    name="HDMI Out",
)


def get_entity_description_by_key(key: str) -> YncaSensorEntityDescription:
    return next(e for e in ENTITY_DESCRIPTIONS if e.key == key)


async def test_async_setup_entry(
    hass: HomeAssistant,
    mock_ynca: ynca.YncaApi,
    mock_zone_main: ZoneBase,
    mock_zone_zone2: ZoneBase,
) -> None:
    mock_ynca.main = mock_zone_main
    mock_ynca.main.inp = ynca.Input.HDMI1

    mock_ynca.zone2 = mock_zone_zone2
    mock_ynca.zone2.inp = ynca.Input.AUDIO1

    integration = await setup_integration(hass, mock_ynca)
    add_entities_mock = Mock()

    await async_setup_entry(hass, integration.entry, add_entities_mock)

    add_entities_mock.assert_called_once()
    entities = add_entities_mock.call_args.args[0]
    assert len(entities) == 1  # Only once because Zone 2 does not support it


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_source_sensor(
    hass: HomeAssistant,
    mock_ynca: Mock,
    mock_zone_main: Mock,
) -> None:
    mock_ynca.main = mock_zone_main
    mock_ynca.main.inp = ynca.Input.HDMI1

    options = {
        "MAIN": {
            "selected_inputs": [
                "HDMI1",
                "AUDIO1",
            ]
        }
    }
    await setup_integration(hass, mock_ynca, options=options)

    # Check if supported
    entity_state = hass.states.get("sensor.modelname_main_source")
    assert entity_state is not None
    assert entity_state.state == "HDMI1"

    # Options match inputs selected in config entry
    assert set(entity_state.attributes["options"]) == {"HDMI1", "AUDIO1"}

    # Change input to known value
    mock_ynca.main.inp = ynca.Input.AUDIO1
    for callback in mock_zone_main.register_update_callback.call_args_list:
        callback.args[0]("INP", "AUDIO1")
    await hass.async_block_till_done()

    entity_state = hass.states.get("sensor.modelname_main_source")
    assert entity_state.state == "AUDIO1"

    # Change input to one not in options list, should be unknown
    mock_ynca.main.inp = ynca.Input.AUDIO2
    for callback in mock_zone_main.register_update_callback.call_args_list:
        callback.args[0]("INP", "AUDIO2")
    await hass.async_block_till_done()

    entity_state = hass.states.get("sensor.modelname_main_source")
    assert entity_state.state == "unknown"


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
async def test_source_sensor_input_rename(
    hass: HomeAssistant,
    mock_ynca: Mock,
    mock_zone_main: Mock,
) -> None:
    mock_ynca.main = mock_zone_main
    mock_ynca.main.inp = ynca.Input.HDMI1
    mock_ynca.sys.inpnamehdmi1 = "Old name"

    options = {"MAIN": {"selected_inputs": ["HDMI1", "AUDIO1"]}}
    integration = await setup_integration(hass, mock_ynca, options=options)

    entity_state = hass.states.get("sensor.modelname_main_source")
    assert entity_state.state == "Old name"
    assert "Old name" in entity_state.attributes["options"]

    # Rename the active input on the receiver
    mock_ynca.sys.inpnamehdmi1 = "New name"
    sys_callbacks = [
        call.args[0]
        for call in mock_ynca.sys.register_update_callback.call_args_list
        if getattr(call.args[0], "__self__", None) is not None
        and call.args[0].__self__.entity_id == "sensor.modelname_main_source"
    ]
    assert len(sys_callbacks) == 1
    sys_callbacks[0]("INPNAMEHDMI1", "New name")
    await hass.async_block_till_done()

    entity_state = hass.states.get("sensor.modelname_main_source")
    assert entity_state.state == "New name"
    assert "New name" in entity_state.attributes["options"]
    assert "Old name" not in entity_state.attributes["options"]

    # Unrelated SYS updates do not matter
    sys_callbacks[0]("VERSION", "1.2.3")

    # Callback is unregistered on unload
    await hass.config_entries.async_unload(integration.entry.entry_id)
    await hass.async_block_till_done()
    mock_ynca.sys.unregister_update_callback.assert_any_call(sys_callbacks[0])
