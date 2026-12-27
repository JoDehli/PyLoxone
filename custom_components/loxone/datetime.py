"""
Loxone date and time entities

For more details about this component, please refer to the documentation at
https://github.com/JoDehli/PyLoxone
"""

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .controls import SetupContext, build_control_entities
from .miniserver import get_miniserver_from_hass


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up entry."""
    miniserver = get_miniserver_from_hass(hass, config_entry)
    loxconfig = miniserver.lox_config.json
    async_add_entities(
        build_control_entities(
            Platform.DATETIME,
            SetupContext(hass, config_entry, miniserver, loxconfig, async_add_entities),
        )
    )
