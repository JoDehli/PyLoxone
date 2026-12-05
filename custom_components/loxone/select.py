"""
Loxone Selects

For more details about this component, please refer to the documentation at
https://github.com/JoDehli/PyLoxone
"""

import logging

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import ConfigType, DiscoveryInfoType

from homeassistant.const import Platform
from . import LoxoneEntity
from .const import SENDDOMAIN
from .controls import SetupContext, build_control_entities
from .helpers import (get_all, get_or_create_device,
                      parse_control_lock)
from .miniserver import get_miniserver_from_hass
from .wallbox2 import build_selects

_LOGGER = logging.getLogger(__name__)

# Loxone Radio output value representing the "all off" state.
ALL_OFF_VALUE = 0
# Fallback label used when a Radio block enables the "all off" entry but does
# not provide a custom name for it.
ALL_OFF_DEFAULT_LABEL = "All off"


def _dedupe_label(label: str, used: set[str]) -> str:
    """Return a label that is unique within ``used`` and register it.

    Home Assistant requires the options of a select entity to be unique. Loxone
    does not enforce unique output names, so duplicates are disambiguated with a
    numeric suffix (e.g. ``Stand 1 (2)``).
    """
    candidate = label
    index = 2
    while candidate in used:
        candidate = f"{label} ({index})"
        index += 1
    used.add(candidate)
    return candidate


def build_option_maps(
    details: dict,
) -> tuple[list[str], dict[int, str], dict[str, int], int | None]:
    """Build the option list and lookup maps for a Loxone Radio block.

    Returns a tuple of:
      * the ordered list of option labels,
      * a mapping of Loxone output number to option label,
      * a mapping of option label to Loxone output number,
      * the output number of the "all off" entry, or None if not present.

    The "all off" entry (output number ``0``) is only included when the Radio
    block exposes the ``allOff`` detail.
    """
    outputs = details.get("outputs", {}) or {}
    used: set[str] = set()
    options: list[str] = []
    num_to_opt: dict[int, str] = {}
    opt_to_num: dict[str, int] = {}
    all_off_num = None
    if "allOff" in details:
        label = details.get("allOff") or ALL_OFF_DEFAULT_LABEL
        label = _dedupe_label(label, used)
        options.append(label)
        num_to_opt[ALL_OFF_VALUE] = label
        opt_to_num[label] = ALL_OFF_VALUE
        all_off_num = ALL_OFF_VALUE

    for key in sorted(outputs.keys(), key=lambda k: int(k)):
        number = int(key)
        label = _dedupe_label(str(outputs[key]), used)
        options.append(label)
        num_to_opt[number] = label
        opt_to_num[label] = number

    return options, num_to_opt, opt_to_num, all_off_num


async def async_setup_platform(
    hass: HomeAssistant,
    config: ConfigType,
    async_add_entities: AddEntitiesCallback,
    discovery_info: DiscoveryInfoType | None = None,
) -> None:
    """Set up Loxone Select."""
    return True


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up entry."""
    miniserver = get_miniserver_from_hass(hass, config_entry)
    loxconfig = miniserver.lox_config.json
    entities = []

    entities.extend(build_selects(loxconfig))
    entities.extend(light_controller_v1_entities(loxconfig))
    entities.extend(
        build_control_entities(
            Platform.SELECT,
            SetupContext(hass, config_entry, miniserver, loxconfig, async_add_entities),
        )
    )
    async_add_entities(entities)


def radio_entities(control: dict) -> list:
    """The select entity of one Radio control, or nothing if it cannot be built.

    PS-19: a Radio without any outputs yields no options, which Home Assistant
    rejects. Such a control is skipped with a log instead of failing the whole
    platform.
    """
    try:
        options, _, _, _ = build_option_maps(control.get("details") or {})
        if not options:
            _LOGGER.warning(
                "Skipping Radio control %s: it has no outputs, a select needs at least one option",
                control.get("name", control.get("uuidAction", "?")),
            )
            return []
        return [LoxoneSelect(**control)]
    except Exception:
        _LOGGER.exception("Skipping Radio control %s", control.get("name", "?"))
        return []


class LoxoneSelect(LoxoneEntity, SelectEntity):
    """Representation of a Loxone Radio block as a select entity."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        """Initialize the Loxone select."""
        self._icon = None
        self._locked = None

        (
            self._attr_options,
            self._num_to_option,
            self._option_to_num,
            self._all_off_num
        ) = build_option_maps(self.details)
        self._attr_current_option = None

        self.type = "Radio"
        self._attr_device_info = get_or_create_device(self.unique_id, self.name, self.type, self.room)

    @property
    def should_poll(self):
        """No polling needed for a Loxone select."""
        return False

    @property
    def icon(self):
        """Return the icon to use for device if any."""
        return self._icon

    async def event_handler(self, e):
        request_update = False

        active_uuid = self.states.get("activeOutput")
        if active_uuid and active_uuid in e.data:
            value = e.data[active_uuid]
            try:
                number = int(float(value))
            except (TypeError, ValueError):
                number = None
            self._attr_current_option = self._num_to_option.get(number)
            request_update = True

        if "jLocked" in self.states and self.states["jLocked"] in e.data:
            # The lock state is a JSON text like {"locked": 0, "reason": ...}
            # where 0 means not locked: bool() of the text read every
            # non-empty value as locked.
            self._locked = bool(parse_control_lock(e.data[self.states["jLocked"]])[0])
            request_update = True

        # One write per event: activeOutput and jLocked can arrive together.
        if request_update:
            self.async_schedule_update_ha_state()

    async def async_select_option(self, option: str) -> None:
        """Change the selected option."""
        # PS-19: enforce the Loxone lock; HA renders the raised error to the
        # caller of the select service.
        if self._locked:
            raise HomeAssistantError(
                f"Loxone Radio block {self.name} is locked and ignores selections"
            )
        number = self._option_to_num.get(option)
        if number is None:
            _LOGGER.warning("Unknown option '%s' for Loxone select %s", option, self.name)
            return
        if number == self._all_off_num:
            self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="reset"))
        else:
            self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value=str(number)))
        self.async_schedule_update_ha_state()

    @property
    def extra_state_attributes(self):
        """Return device specific state attributes."""
        return {
            **self._attr_extra_state_attributes,
            "state_uuid": self.states.get("activeOutput"),
            "device_type": self.type,
            "platform": "loxone",
            "locked": self._locked,
        }


# Light controller V1 (spec V17, "LightController"): scenes 0 to 9.
# Scene 0 is "off" and scene 9 is "on" (all on). The other scenes are sent by number.
LIGHT_CONTROLLER_V1_OFF = 0
LIGHT_CONTROLLER_V1_ALL_ON = 9
_V1_DEFAULT_LABELS = {LIGHT_CONTROLLER_V1_OFF: "Off", LIGHT_CONTROLLER_V1_ALL_ON: "All on"}


def parse_scene_list(text: str) -> dict[int, str]:
    """Scene names from the ``sceneList`` state, e.g. ``1="Dinner",2="TV"``.

    Entries that do not look like ``number=name`` are skipped. Names containing
    a comma cannot be told apart from the separator and are cut there.
    """
    scenes: dict[int, str] = {}
    for part in text.split(","):
        number, sep, name = part.replace('"', "").partition("=")
        number = number.strip()
        if sep and number.isdigit() and name.strip():
            scenes[int(number)] = name.strip()
    return scenes


def light_controller_v1_labels(scenes: dict[int, str]) -> dict[int, str]:
    """Option label per scene number (0 to 9), unique within the result."""
    labels: dict[int, str] = {}
    used: set[str] = set()
    for number in range(LIGHT_CONTROLLER_V1_ALL_ON + 1):
        label = scenes.get(number) or _V1_DEFAULT_LABELS.get(number, f"Scene {number}")
        labels[number] = _dedupe_label(label, used)
    return labels


class LoxoneLightControllerV1Select(LoxoneEntity, SelectEntity):
    """Scene selection of a LightController V1 as a select entity.

    The scene names come from the ``sceneList`` state, which arrives as an
    event after setup. The options are updated then; no entity is added later.
    """

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.type = "LightController"
        self._scenes: dict[int, str] = {}
        self._set_labels({})
        self._attr_current_option = None
        self._attr_device_info = get_or_create_device(self.unique_id, self.name, self.type, self.room)

    @property
    def should_poll(self):
        """No polling needed for a Loxone select."""
        return False

    def _set_labels(self, scenes: dict[int, str]) -> None:
        self._num_to_option = light_controller_v1_labels(scenes)
        self._option_to_num = {label: number for number, label in self._num_to_option.items()}
        self._attr_options = list(self._num_to_option.values())

    async def event_handler(self, e):
        request_update = False

        scene_list_uuid = self.states.get("sceneList")
        if scene_list_uuid and scene_list_uuid in e.data:
            value = e.data[scene_list_uuid]
            if isinstance(value, dict):
                value = value.get("text", "")
            if isinstance(value, str):
                self._scenes = parse_scene_list(value)
                self._set_labels(self._scenes)
                request_update = True

        active_uuid = self.states.get("activeScene")
        if active_uuid and active_uuid in e.data:
            try:
                number = int(float(e.data[active_uuid]))
            except (TypeError, ValueError):
                number = None
            self._attr_current_option = self._num_to_option.get(number)
            request_update = True

        if request_update:
            self.async_schedule_update_ha_state()

    async def async_select_option(self, option: str) -> None:
        """Send the scene that belongs to ``option``."""
        number = self._option_to_num.get(option)
        if number is None:
            _LOGGER.warning("Unknown option '%s' for Loxone select %s", option, self.name)
            return
        if number == LIGHT_CONTROLLER_V1_OFF:
            command = "off"
        elif number == LIGHT_CONTROLLER_V1_ALL_ON:
            command = "on"
        else:
            command = str(number)
        self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value=command))
        self.async_schedule_update_ha_state()

    @property
    def extra_state_attributes(self):
        """Return device specific state attributes."""
        return {
            **self._attr_extra_state_attributes,
            "state_uuid": self.states.get("activeScene"),
            "device_type": self.type,
            "platform": "loxone",
            "scene_numbers": {label: number for number, label in self._num_to_option.items()},
        }


def light_controller_v1_entities(loxconfig: dict) -> list:
    """One select per LightController V1 control."""
    return [LoxoneLightControllerV1Select(**control) for control in get_all(loxconfig, "LightController")]
