"""Light controllers (LightControllerV2) and their sub-controls.

One LightControllerV2 yields its controller entity plus the switch, dimmer and
colour-picker sub-controls (the latter only if the option asks for them, see
``generate_lightcontroller_subcontrols``). Its presence switch is on SWITCH.

The master sub-components (``details.masterValue``: a Dimmer,
``details.masterColor``: a ColorPickerV2, structure file 17.3) are lights
"Master brightness" and "Master color" on the controller's device, enabled
by default. Also on that device: select "Mood" (``changeTo/{id}``, the names
of ``moodList``, unavailable until it is sent; no option while several moods
or none are active), sensor
"Active moods" (their names), buttons "Next mood" (``plus``) and "Previous
mood" (``minus``), and the diagnostic sensor "Daylight" (``daylightConfig``:
sunrise to sunset, or the custom time).
The entity classes stay in lights/ and switch.py; the factories import them
lazily.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from homeassistant.components.select import SelectEntity
from homeassistant.components.sensor import SensorEntity
from homeassistant.const import EntityCategory, Platform
from homeassistant.exceptions import ServiceValidationError

from ..helpers import add_room_and_cat_to_value_values, get_or_create_device
from .base import ControlDef, ControlEntity, SetupContext
from .spec import ButtonSpec, spec_controls

_LOGGER = logging.getLogger(__name__)


def _light_controller(control: dict, ctx: SetupContext) -> list:
    from ..light import ColorPickerTypes, DimmerTypes, LoxoneLights
    from ..lights.colorpickers import LumiTech, RGBColorPicker, TunableWhiteLight
    from ..lights.dimmer import EIBDimmer, LoxoneDimmer
    from ..lights.lightcontroller import LoxoneLightControllerV2
    from ..lights.switch import LoxoneLightSwitch

    generate_subcontrols = ctx.config_entry.options.get(
        "generate_lightcontroller_subcontrols", False
    )
    light_controller = control
    light_controller.update({"async_add_devices": ctx.async_add_entities})
    entities = [LoxoneLightControllerV2(**light_controller)]

    switches = []
    dimmers = []
    color_pickers = []

    # The controller may already carry names instead of uuids.
    resolved = add_room_and_cat_to_value_values(ctx.loxconfig, light_controller)
    parent_names = {key: resolved.get(key) or light_controller.get(key) for key in ("room", "cat")}

    masters = master_uuids(light_controller)
    if "subControls" in light_controller:
        for sub_control_uuid in light_controller["subControls"]:
            if sub_control_uuid in masters.values() or "masterValue" in sub_control_uuid \
                    or "masterColor" in sub_control_uuid:
                continue
            sub_control = light_controller["subControls"][sub_control_uuid]
            # Update for all entities
            sub_control = add_room_and_cat_to_value_values(ctx.loxconfig, sub_control)
            # Circuits carry no room of their own: use the controller's.
            for key, value in parent_names.items():
                if not sub_control.get(key):
                    sub_control[key] = value
            sub_control.update(
                {
                    "lightcontroller_id": light_controller.get("uuidAction", None),
                    "lightcontroller_name": light_controller.get("name", None),
                    "device_parent": {
                        "uuidAction": light_controller.get("uuidAction", ""),
                        "name": light_controller.get("name", ""),
                        "type": light_controller.get("type", ""),
                    },
                    "async_add_devices": ctx.async_add_entities,
                    "enabled_default": generate_subcontrols,
                }
            )

            if sub_control["type"] == LoxoneLights.SWITCH:
                switches.append(sub_control)

            elif sub_control["type"] == LoxoneLights.DIMMER:
                dimmers.append(sub_control)

            elif sub_control["type"] == LoxoneLights.COLORPICKERV2:
                color_pickers.append(sub_control)

            else:
                _LOGGER.debug(f"Not supported type found {sub_control['type']}")

    for switch in switches:
        entities.append(LoxoneLightSwitch(switch))

    for dimmer in dimmers:
        if dimmer["type"] == DimmerTypes.DIMMER:
            entities.append(LoxoneDimmer(dimmer))
        elif dimmer["type"] == DimmerTypes.EIBDIMMER:
            entities.append(EIBDimmer(dimmer))
        else:
            _LOGGER.error(f"Not implemented Dimmer Type {dimmer['type']}")

    for color_picker in color_pickers:
        if color_picker.get("details", None):
            picker_type = color_picker["details"].get("pickerType", None)
            if picker_type:
                if picker_type == ColorPickerTypes.LUMITECH:
                    entities.append(LumiTech(color_picker))
                elif picker_type == ColorPickerTypes.RGB:
                    entities.append(RGBColorPicker(color_picker))
                elif picker_type == ColorPickerTypes.TUNABLEWHITE:
                    entities.append(TunableWhiteLight(color_picker))
                else:
                    _LOGGER.error(
                        f"Not implemented Colorpicker Type {picker_type} for {color_picker}"
                    )
            else:
                _LOGGER.error("Could not read picker_type of colorpicker")
    entities.extend(_master_lights(light_controller, masters, parent_names, ctx))
    return entities


def master_uuids(control: dict) -> dict[str, str]:
    """``{"masterValue": uuid, "masterColor": uuid}`` of the sub-components that exist.

    The details name them; older structure files only have the key text.
    """
    subs = control.get("subControls") or {}
    details = control.get("details") or {}
    found = {}
    for key in ("masterValue", "masterColor"):
        uuid = details.get(key)
        if isinstance(uuid, str) and uuid in subs:
            found[key] = uuid
            continue
        for sub_uuid in subs:
            if sub_uuid.rsplit("/", 1)[-1] == key:
                found[key] = sub_uuid
                break
    return found


MASTER_NAMES = {"masterValue": "Master brightness", "masterColor": "Master color"}


def _master_lights(controller: dict, masters: dict[str, str], parent_names: dict, ctx: SetupContext) -> list:
    """The master brightness and colour as lights on the controller's device."""
    from ..light import ColorPickerTypes
    from ..lights.colorpickers import LumiTech, RGBColorPicker, TunableWhiteLight
    from ..lights.dimmer import LoxoneDimmer

    entities = []
    device = get_or_create_device(controller["uuidAction"], controller.get("name", ""), "LightControllerV2",
                                  parent_names.get("room") or "")
    for key, uuid in masters.items():
        sub = dict(controller["subControls"][uuid])
        sub.setdefault("uuidAction", uuid)
        sub.update({key: value for key, value in parent_names.items() if value})
        sub.update({"name": MASTER_NAMES[key], "lightcontroller_id": controller.get("uuidAction"),
                    "async_add_devices": ctx.async_add_entities})
        if key == "masterValue" and sub.get("type") in ("Dimmer", "EIBDimmer"):
            entity = LoxoneDimmer(sub)
        elif key == "masterColor" and sub.get("type") == "ColorPickerV2":
            cls = {ColorPickerTypes.LUMITECH: LumiTech, ColorPickerTypes.RGB: RGBColorPicker,
                   ColorPickerTypes.TUNABLEWHITE: TunableWhiteLight}.get((sub.get("details") or {}).get("pickerType"))
            if cls is None:
                continue
            entity = cls(sub)
        else:
            continue
        entity._attr_name = f"{controller.get('name', '')} {MASTER_NAMES[key]}".strip()
        entity._attr_entity_registry_enabled_default = True
        entity._attr_device_info = device
        entities.append(entity)
    return entities


def _json(value: Any) -> Any:
    if isinstance(value, str):
        try:
            return json.loads(value)
        except ValueError:
            return None
    return value


def mood_names(value: Any) -> dict[int, str]:
    """``moodList`` -> {id: name}, in list order."""
    moods = {}
    for mood in _json(value) or []:
        if isinstance(mood, dict) and mood.get("id") is not None:
            try:
                moods[int(mood["id"])] = str(mood.get("name") or mood["id"])
            except (TypeError, ValueError):
                continue
    return moods


def mood_ids(value: Any) -> list[int]:
    ids = []
    for item in _json(value) or []:
        try:
            ids.append(int(item))
        except (TypeError, ValueError):
            continue
    return ids


class _MoodEntity(ControlEntity):
    """Reads ``moodList`` and ``activeMoods`` (and more states, see ``_uses``)."""

    _uses = ("moodList", "activeMoods")

    def __init__(self, control: dict, *, key: str, name: str, icon: str) -> None:
        super().__init__(control, key=key, suffix=name, icon=icon)
        states = control.get("states") or {}
        self._uuids = {states[state]: state for state in self._uses if states.get(state)}
        self._values: dict[str, Any] = {}

    async def event_handler(self, e) -> None:
        changed = False
        for uuid, state in self._uuids.items():
            if uuid in e.data:
                self._values[state] = e.data[uuid]
                changed = True
        if changed:
            self._refresh()
            self.async_write_ha_state()

    def _refresh(self) -> None:
        """Update the entity from ``_values``."""

    @property
    def _moods(self) -> dict[int, str]:
        return mood_names(self._values.get("moodList"))

    def _names(self, state: str) -> list[str]:
        moods = self._moods
        return [moods.get(mood, str(mood)) for mood in mood_ids(self._values.get(state))]


class LightMoodSelect(_MoodEntity, SelectEntity):
    """The mood of the controller: ``changeTo/{id}``."""

    _uses = ("moodList", "activeMoods", "favoriteMoods", "additionalMoods")

    def __init__(self, control: dict) -> None:
        super().__init__(control, key="mood", name="Mood", icon="mdi:lightbulb-group")
        self._attr_options = []
        self._attr_current_option = None

    @property
    def available(self) -> bool:
        # No options before the Miniserver sends moodList.
        return bool(self._attr_options) and super().available

    def _refresh(self) -> None:
        self._attr_options = list(dict.fromkeys(self._moods.values()))
        active = mood_ids(self._values.get("activeMoods"))
        self._attr_current_option = self._moods.get(active[0]) if len(active) == 1 else None

    def _extra_attributes(self) -> dict[str, Any]:
        return {"active_moods": self._names("activeMoods"), "favorite_moods": self._names("favoriteMoods"),
                "additional_moods": self._names("additionalMoods")}

    async def async_select_option(self, option: str) -> None:
        for mood, name in self._moods.items():
            if name == option:
                self.send(f"changeTo/{mood}")
                return
        raise ServiceValidationError(f"Unknown mood {option!r}")


class LightActiveMoodsSensor(_MoodEntity, SensorEntity):
    """The names of the active moods ("Manual" when none is active)."""

    def __init__(self, control: dict) -> None:
        super().__init__(control, key="active-moods", name="Active moods", icon="mdi:lightbulb-multiple")
        self._attr_native_value = None

    def _refresh(self) -> None:
        if "activeMoods" not in self._values:
            return
        names = self._names("activeMoods")
        self._attr_native_value = ", ".join(names)[:255] if names else "Manual"

    def _extra_attributes(self) -> dict[str, Any]:
        return {"mood_ids": mood_ids(self._values.get("activeMoods"))}


def _clock(minutes: Any) -> str | None:
    try:
        value = int(minutes)
    except (TypeError, ValueError):
        return None
    return f"{value // 60:02d}:{value % 60:02d}"


class LightDaylightSensor(_MoodEntity, SensorEntity):
    """``daylightConfig``: sunrise to sunset, or the custom time ``HH:MM-HH:MM``."""

    _uses = ("daylightConfig",)
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, control: dict) -> None:
        super().__init__(control, key="daylight", name="Daylight", icon="mdi:weather-sunset")
        self._attr_native_value = None
        self._config: dict = {}

    def _refresh(self) -> None:
        config = _json(self._values.get("daylightConfig"))
        self._config = config if isinstance(config, dict) else {}
        if not self._config:
            self._attr_native_value = None
        elif str(self._config.get("mode")) == "0":
            self._attr_native_value = "Sunrise to sunset"
        else:
            self._attr_native_value = f"{_clock(self._config.get('from'))}-{_clock(self._config.get('until'))}"

    def _extra_attributes(self) -> dict[str, Any]:
        types = self._config.get("type") if isinstance(self._config.get("type"), dict) else {}
        return {"from": _clock(self._config.get("from")), "until": _clock(self._config.get("until")),
                "circuits": {key: {4: "direct", 5: "indirect"}.get(value, value) for key, value in types.items()}}


def _mood_select(control: dict, ctx: SetupContext) -> list:
    return [LightMoodSelect(control)] if (control.get("states") or {}).get("moodList") else []


def _state_sensors(control: dict, ctx: SetupContext) -> list:
    states = control.get("states") or {}
    entities = []
    if states.get("activeMoods"):
        entities.append(LightActiveMoodsSensor(control))
    if states.get("daylightConfig"):
        entities.append(LightDaylightSensor(control))
    return entities


def _light_presence(control: dict, ctx: SetupContext) -> list:
    from ..switch import LoxoneLightPresenceSwitch

    if not control.get("presence", None):
        return []
    return [LoxoneLightPresenceSwitch({**control, "type": "PresenceDetectionSwitch"})]


CONTROLS = (
    ControlDef(types=("LightControllerV2",), platform=Platform.LIGHT, factory=_light_controller),
    ControlDef(types=("LightControllerV2",), platform=Platform.SWITCH, factory=_light_presence),
) + spec_controls(
    ("LightControllerV2",),
    extra={Platform.SELECT: _mood_select, Platform.SENSOR: _state_sensors},
    buttons=(
        ButtonSpec(key="next-mood", command="plus", name="Next mood", icon="mdi:skip-next"),
        ButtonSpec(key="previous-mood", command="minus", name="Previous mood", icon="mdi:skip-previous"),
    ),
)
