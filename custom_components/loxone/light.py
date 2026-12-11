import logging
from enum import StrEnum

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import ConfigType, DiscoveryInfoType

from homeassistant.const import Platform
from .controls import SetupContext, build_control_entities
from .miniserver import get_miniserver_from_hass

_LOGGER = logging.getLogger(__name__)
DEFAULT_NAME = "Loxone Light Controller V2"
DEFAULT_FORCE_UPDATE = False


class LoxoneLights(StrEnum):
    """Possible loxone light types."""

    UNKNOWN = "unknown"
    SWITCH = "Switch"
    DIMMER = "Dimmer"
    COLORPICKERV2 = "ColorPickerV2"


class ColorPickerTypes(StrEnum):
    RGB = "Rgb"
    LUMITECH = "Lumitech"
    TUNABLEWHITE = "TunableWhite"


class DimmerTypes(StrEnum):
    DIMMER = "Dimmer"
    EIBDIMMER = "EIBDimmer"


async def async_setup_platform(
    hass: HomeAssistant,
    config: ConfigType,
    async_add_entities: AddEntitiesCallback,
    discovery_info: DiscoveryInfoType | None = None,
) -> None:
    """Set up Loxone Light Controller."""
    return True


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Loxone Light Controller."""
    miniserver = get_miniserver_from_hass(hass, config_entry)
    loxconfig = miniserver.lox_config.json
    entities = []

    entities.extend(
        build_control_entities(
            Platform.LIGHT,
            SetupContext(hass, config_entry, miniserver, loxconfig, async_add_entities),
        )
    )
    async_add_entities(entities)
