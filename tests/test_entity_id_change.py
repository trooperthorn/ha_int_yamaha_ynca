"""Test that an entity_id change is applied in place."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.helpers import entity_registry as er
import pytest

from custom_components import yamaha_ynca
from tests.conftest import setup_integration
import ynca

if TYPE_CHECKING:
    from unittest.mock import Mock

    from homeassistant.core import HomeAssistant


@pytest.mark.usefixtures("entity_registry_enabled_by_default")
@pytest.mark.parametrize(
    ("domain", "unique_id"),
    [
        ("button", "entry_id_MAIN_scene_1"),  # YamahaYncaSceneButton
        ("media_player", "entry_id_MAIN"),  # YamahaYncaZone
        ("remote", "entry_id_MAIN_remote"),  # YamahaYncaZoneRemote
        ("sensor", "entry_id_MAIN_inp"),  # YamahaYncaSensor
        ("switch", "entry_id_MAIN_enhancer"),  # YamahaYncaSettingEntity
    ],
)
async def test_entity_id_change_in_place(
    hass: HomeAssistant,
    mock_ynca: Mock,
    mock_zone_main: Mock,
    domain: str,
    unique_id: str,
) -> None:
    mock_ynca.main = mock_zone_main
    mock_ynca.main.pwr = ynca.Pwr.ON
    mock_ynca.main.scene1name = "Scene 1"
    mock_ynca.main.inp = ynca.Input.HDMI1
    mock_ynca.main.enhancer = ynca.Enhancer.ON

    await setup_integration(hass, mock_ynca)

    entity_registry = er.async_get(hass)
    entity_id = entity_registry.async_get_entity_id(
        domain, yamaha_ynca.DOMAIN, unique_id
    )
    assert entity_id is not None
    assert hass.states.get(entity_id) is not None

    new_entity_id = f"{domain}.renamed"
    entity_registry.async_update_entity(entity_id, new_entity_id=new_entity_id)
    await hass.async_block_till_done()

    assert hass.states.get(entity_id) is None
    assert hass.states.get(new_entity_id) is not None

    # Removing and adding the entity again would unregister its update callbacks
    mock_zone_main.unregister_update_callback.assert_not_called()
    mock_ynca.sys.unregister_update_callback.assert_not_called()
