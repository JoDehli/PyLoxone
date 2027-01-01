# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

import logging
import re
from collections import OrderedDict
from functools import cached_property

from homeassistant.components.light import (ATTR_BRIGHTNESS, ATTR_EFFECT,
                                            ColorMode, LightEntity,
                                            LightEntityFeature)
from homeassistant.const import STATE_UNKNOWN

from .. import LoxoneEntity
from ..const import SENDDOMAIN
from ..light_actions import LightControllerActionsMixin
from ..helpers import (get_or_create_device, hass_to_lox_position, lox2hass_mapped,
                       parse_lox_json)

_LOGGER = logging.getLogger(__name__)

# Mood ids that mean "off": 0 is spec-defined, 778 is the static "Aus" mood
# on the installation this was observed on. Not in the structure file.
OFF_MOOD_IDS = (0, 778)

# Command of a plain turn-on (no effect, no brightness), see #539.
PLAIN_TURN_ON_COMMAND = "changeTo/99"

# Per-circuit subcontrol states that carry the circuit state in manual
# mode ("Stimmung Manuell"): a plain Switch circuit reports "active",
# Dimmer/EIBDimmer circuits report "position" (0-100).
CIRCUIT_STATE_KINDS = ("active", "position")

def _colour_brightness(value) -> float:
    """Brightness (0-100) of ``hsv(h,s,v)`` or ``temp(brightness,kelvin)``; 0 if unknown."""
    match = re.fullmatch(r"hsv\(\d+,\d+,(\d+)\)|temp\((\d+),\d+\)", str(value or ""))
    if not match:
        return 0.0
    return float(match.group(1) or match.group(2))


# Subcontrol types that can carry the master brightness.
DIMMER_TYPES = ("Dimmer", "EIBDimmer")


# Per-subcontrol states the card shows (switch, dimmer and colour circuits and
# the master). Switch: active; dimmer: position/min/max; colour: color/sequence
# and sequenceColorIdx (the running colour of the sequence, -1 if none runs).
VALUE_STATE_KINDS = (
    "active", "position", "min", "max", "color", "sequence", "sequenceColorIdx"
)
# Subcontrols that are not circuits but the master of the controller.
MASTER_KEYS = ("masterValue", "masterColor")


def circuit_state_kinds(uuid: str, control: dict) -> dict[str, str]:
    """``{state uuid: kind}`` of the states that show whether a circuit is lit."""
    if "masterValue" in uuid:
        return {}
    states = control.get("states") or {}
    kinds = {states[kind]: kind for kind in CIRCUIT_STATE_KINDS if states.get(kind)}
    # A colour circuit is lit when its colour has a brightness. The master
    # colour keeps its colour while everything is off, so it does not count.
    if control.get("type") == "ColorPickerV2" and "masterColor" not in uuid:
        if states.get("color"):
            kinds[states["color"]] = "color"
    return kinds


def master_dimmer(sub_controls: dict) -> dict | None:
    """The subcontrol carrying the master brightness, if there is one.

    The Miniserver only adds a masterValue subcontrol when the controller has
    more than one circuit. With a single dimmer circuit that circuit takes the
    master's place (same states and command format).
    """
    master = None
    circuits = []
    for uuid, control in sub_controls.items():
        if "masterValue" in uuid and control.get("type") in DIMMER_TYPES:
            master = control
        elif "masterValue" not in uuid and "masterColor" not in uuid:
            circuits.append(control)
    if not master and len(circuits) == 1 and circuits[0].get("type") in DIMMER_TYPES:
        master = circuits[0]
    return master


def any_circuit_on(states: dict, kinds: dict) -> bool:
    """Whether any of the circuit ``states`` is lit."""
    for state_uuid, value in states.items():
        kind = kinds.get(state_uuid, "active")
        if kind == "position":
            try:
                if float(value) > 0:
                    return True
            except (TypeError, ValueError):
                continue
        elif kind == "color":
            if _colour_brightness(value) > 0:
                return True
        elif value:
            return True
    return False


def manual_mode_is_on(states: dict, kinds: dict, master_uuid, master_position) -> bool:
    """is_on for the manual mood: circuits first, then the master value."""
    if states:
        return any_circuit_on(states, kinds)
    if master_uuid:
        return (master_position or 0) > 0
    return True


class LoxoneLightControllerV2(LightControllerActionsMixin, LoxoneEntity, LightEntity):
    """Representation of a Light Controller V2."""

    _attr_translation_key = "light_controller_v2"
    # Large and fast changing: no use for the recorder.
    _unrecorded_attributes = frozenset(
        {"moods", "active_moods", "favorite_moods", "additional_moods", "circuits",
         "master_color", "master_brightness", "daylight_config", "subcontrols"}
    )
    # Defaults, so that an entity built without ``__init__`` (tests) still works.
    _favorite_moods = None
    _circuit_names_state = None
    _daylight_config = None
    _presence = None
    _circuits = ()
    _pickers = None
    _value_state_uuids = None
    _values = None

    _attr_supported_features = LightEntityFeature.EFFECT
    _attr_color_mode = ColorMode.ONOFF
    _attr_supported_color_modes = {ColorMode.ONOFF}
    _attr_is_on: bool | None = None
    _attr_state: None = None
    _attr_available = False

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._attr_state = STATE_UNKNOWN
        self._attr_is_on = STATE_UNKNOWN
        self._active_moods = []
        self._moodlist = []
        self._additional_moodlist = []
        self._attr_brightness = None
        self._master_value = None
        self._master_value_uuid = None
        self._master_position_uuid = None
        self._master_min_uuid = None
        self._master_max_uuid = None
        self._master_min = STATE_UNKNOWN
        self._master_max = STATE_UNKNOWN
        self._master_position_loxone = None
        # state uuid -> "active"/"position" for every per-circuit
        # subcontrol (the master value is handled separately), plus the
        # last value seen for each. These decide is_on in manual mode
        # for controllers without a master (#536).
        self._circuit_state_uuids = {}
        self._circuit_states = {}

        self._async_add_devices = kwargs["async_add_devices"]

        self.kwargs = kwargs
        self._uuid_dict = {}

        self._sub_controls = OrderedDict({})
        self._circuits = []
        # key ("AI14" or "masterColor") -> colour picker of the controller
        self._pickers = {}
        # state uuid -> (key, kind); key is "AI2", "masterValue", ...
        self._value_state_uuids = {}
        self._values = {}
        for uuid, control in kwargs.get("subControls", {}).items():
            self._sub_controls[uuid] = {
                "name": control["name"],
                "type": control["type"],
            }
            key = uuid.rsplit("/", 1)[-1]
            self._values[key] = {}
            for kind in VALUE_STATE_KINDS:
                state_uuid = (control.get("states") or {}).get(kind)
                if state_uuid:
                    self._value_state_uuids[state_uuid] = (key, kind)
            details = control.get("details") or {}
            if control["type"] == "ColorPickerV2":
                self._pickers[key] = {
                    "uuid": uuid,
                    "name": control["name"],
                    "picker": details.get("pickerType"),
                    "tw_min": int(details.get("TWMin") or 2700),
                    "tw_max": int(details.get("TWMax") or 6500),
                }
            if key not in MASTER_KEYS:
                self._circuits.append(
                    {
                        "key": key,
                        "uuid": uuid,
                        "name": control["name"],
                        "type": control["type"],
                        **(
                            {
                                "picker": details.get("pickerType"),
                                "tw_min": self._pickers[key]["tw_min"],
                                "tw_max": self._pickers[key]["tw_max"],
                            }
                            if key in self._pickers
                            else {"picker": None}
                        ),
                    }
                )
            self._circuit_state_uuids.update(circuit_state_kinds(uuid, control))

        self._master_value = master_dimmer(kwargs.get("subControls", {}))

        if self._master_value:
            self._master_value_uuid = self._master_value.get("uuidAction")
            self._master_position_uuid = self._master_value.get("states", {}).get(
                "position"
            )
            self._master_min_uuid = self._master_value.get("states", {}).get("min")
            self._master_max_uuid = self._master_value.get("states", {}).get("max")
            self._attr_color_mode = ColorMode.BRIGHTNESS
            self._attr_supported_color_modes = {ColorMode.BRIGHTNESS}

        self.type = "LightControllerV2"
        self._attr_device_info = get_or_create_device(
            self.unique_id, self.name, self.type, self.room
        )

    @property
    def mood_list_uuid(self):
        return self.states.get("moodList")

    def iter_moods(self):
        """Yield each scene's own id and name, even when names repeat."""
        for mood in self._moodlist:
            if "id" in mood and "name" in mood:
                yield mood["id"], mood["name"]

    def get_moodname_by_id(self, _id):
        for mood in self._moodlist:
            if "id" in mood and "name" in mood:
                if mood["id"] == _id:
                    return mood["name"]
        return _id

    def get_id_by_moodname(self, _name):
        for mood in self._moodlist:
            if "id" in mood and "name" in mood:
                if mood["name"] == _name:
                    return mood["id"]
        return _name

    @property
    def effect_list(self):
        """Return the moods of light controller."""
        moods = []
        for mood in self._moodlist:
            if "name" in mood:
                moods.append(mood["name"])
        return moods

    @property
    def effect(self):
        """Return the current effect."""
        if len(self._active_moods) == 1:
            return self.get_moodname_by_id(self._active_moods[0])
        return None

    async def got_effect(self, **kwargs):
        effect = kwargs[ATTR_EFFECT]
        mood_id = self.get_id_by_moodname(effect)
        if mood_id != effect:
            # A single mood name can itself contain a comma.
            effect_ids = [mood_id]
        elif "," not in effect:
            # Preserve the existing fallback for an unknown single effect.
            self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="plus"))
            return
        else:
            effect_ids = []
            for part in effect.split(","):
                name = part.strip()
                mood_id = self.get_id_by_moodname(name)
                if mood_id == name:
                    _LOGGER.warning("Unknown mood %r in effect list", name)
                    return
                effect_ids.append(mood_id)

        for index, mood_id in enumerate(effect_ids):
            command = "changeTo" if index == 0 else "addMood"
            self.hass.bus.async_fire(
                SENDDOMAIN, dict(uuid=self.uuidAction, value=f"{command}/{mood_id}")
            )

    async def async_turn_on(self, **kwargs) -> None:
        if ATTR_EFFECT in kwargs:
            await self.got_effect(**kwargs)
        elif ATTR_BRIGHTNESS in kwargs and self._master_value_uuid:
            self.hass.bus.async_fire(
                SENDDOMAIN,
                dict(
                    uuid=self._master_value_uuid,
                    value=hass_to_lox_position(
                        kwargs[ATTR_BRIGHTNESS], self._master_min, self._master_max
                    ),
                ),
            )
        elif kwargs == {}:
            if self._attr_is_on is not True:
                # Plain turn-on sends changeTo/99, as every release from
                # 2023 up to 0.10.1 did. The id is not in the structure
                # file, but it is what switches the controller on in the
                # field; 0.10.2 replaced it with "first mood of moodList",
                # which left controllers dark (JoDehli/PyLoxone#539).
                self.hass.bus.async_fire(
                    SENDDOMAIN,
                    dict(uuid=self.uuidAction, value=PLAIN_TURN_ON_COMMAND),
                )
            else:
                # Already on: no command - a plain turn-on must not steal
                # the running mood or brightness.
                _LOGGER.debug(
                    "Light %s is already on; ignoring plain turn_on", self.name
                )
        self.async_schedule_update_ha_state()

    async def async_turn_off(self, **kwargs) -> None:
        self.hass.bus.async_fire(
            SENDDOMAIN, dict(uuid=self.uuidAction, value="changeTo/0")
        )
        self.async_schedule_update_ha_state()

    def _parse_json_state(self, state: str, data: dict):
        """Parse a JSON mood state; log and return None if it is invalid."""
        try:
            return parse_lox_json(data[self.states[state]])
        except (TypeError, ValueError):
            _LOGGER.warning(
                "Ignoring invalid %s of %s: %r", state, self.name, data[self.states[state]]
            )
            return None

    def _update_is_on(self) -> None:
        """Derive is_on from the mood state, the circuits and the master value.

        Spec: mood id 0 is always off. Observed on this installation: 778
        is the static "Aus" mood. An empty activeMoods list is NOT off -
        it is the manual mood ("Stimmung Manuell"), also entered when a
        push button wired to the controller's input switches a circuit
        (JoDehli/PyLoxone#536).
        """
        if any(mood_id not in OFF_MOOD_IDS for mood_id in self._active_moods):
            self._attr_is_on = True
        elif self._active_moods:
            self._attr_is_on = False
        else:
            self._attr_is_on = self._manual_mode_is_on()

    def _manual_mode_is_on(self) -> bool:
        """Return is_on for the manual mood (empty activeMoods).

        The circuits keep their state in manual mode - only the mood list
        is cleared. As soon as a per-circuit subcontrol state has been
        seen (Switch "active", Dimmer "position" - #536), those decide.
        A controller moved directly over the master reports the master
        value instead. Without a master dimmer and without any circuit
        state, <= 0.9.24 reported on, which is the historically correct
        fallback (manual mood means the circuits were touched).
        """
        return manual_mode_is_on(
            self._circuit_states,
            self._circuit_state_uuids,
            self._master_position_uuid,
            self._master_position_loxone,
        )

    async def event_handler(self, event):
        request_update = False

        if self.uuidAction in event.data:
            self._attr_state = event.data[self.uuidAction]
            request_update = True

        if self._master_min_uuid and self._master_min_uuid in event.data:
            self._master_min = event.data[self._master_min_uuid]
            request_update = True

        if self._master_max_uuid and self._master_max_uuid in event.data:
            self._master_max = event.data[self._master_max_uuid]
            request_update = True

        if self._master_position_uuid and self._master_position_uuid in event.data:
            self._master_position_loxone = event.data[self._master_position_uuid]
            request_update = True

        if (
            self._master_position_loxone is not None
            and {
                self._master_position_uuid,
                self._master_min_uuid,
                self._master_max_uuid,
            }
            & event.data.keys()
        ):
            self._attr_brightness = lox2hass_mapped(
                self._master_position_loxone, self._master_min, self._master_max
            )

        # Per-circuit subcontrol states (Switch "active", Dimmer
        # "position") - they decide is_on in manual mode (#536). The
        # Miniserver updates are enabled globally
        # (jdev/sps/enablebinstatusupdate), so these state uuids arrive
        # on the bus like the master position does.
        for state_uuid in self._circuit_state_uuids:
            if state_uuid in event.data:
                self._circuit_states[state_uuid] = event.data[state_uuid]
                request_update = True

        # The mood states are JSON (spec: Structure File, LightControllerV2).
        # They used to be ``eval``'d, which ran Miniserver data as Python
        # code, and the "true"->"True" rewrite also renamed moods whose
        # name contains "true" / "false".
        active_moods_uuid = self.states.get("activeMoods")
        if active_moods_uuid and active_moods_uuid in event.data:
            active_moods = self._parse_json_state("activeMoods", event.data)
            if active_moods is not None:
                self._active_moods = active_moods
                request_update = True

        moodlist_uuid = self.states.get("moodList")
        if moodlist_uuid and moodlist_uuid in event.data:
            moodlist = self._parse_json_state("moodList", event.data)
            if moodlist is not None:
                self._moodlist = moodlist
                request_update = True

        additional_uuid = self.states.get("additionalMoods")
        if additional_uuid and additional_uuid in event.data:
            additional = self._parse_json_state("additionalMoods", event.data)
            if additional is not None:
                self._additional_moodlist = additional
                request_update = True

        # More states for the card: the lists behind "next mood", the circuit
        # names (newer than the structure file after a rename), the daylight
        # settings and the presence bits.
        for state, attr in (
            ("favoriteMoods", "_favorite_moods"),
            ("circuitNames", "_circuit_names_state"),
            ("daylightConfig", "_daylight_config"),
        ):
            state_uuid = self.states.get(state)
            if state_uuid and state_uuid in event.data:
                parsed = self._parse_json_state(state, event.data)
                if parsed is not None:
                    setattr(self, attr, parsed)
                    request_update = True
        presence_uuid = self.states.get("presence")
        if presence_uuid and presence_uuid in event.data:
            self._presence = event.data[presence_uuid]
            request_update = True

        # Values of every circuit and of the master (switch, dimmer, colour).
        for state_uuid, (key, kind) in (self._value_state_uuids or {}).items():
            if state_uuid in event.data:
                value = event.data[state_uuid]
                if kind == "sequence":
                    try:
                        value = parse_lox_json(value) if value else None
                    except (TypeError, ValueError):
                        continue
                elif kind == "sequenceColorIdx":
                    # The Miniserver sends every number as a float.
                    try:
                        value = int(value)
                    except (TypeError, ValueError, OverflowError):
                        continue
                self._values.setdefault(key, {})[kind] = value
                request_update = True

        if self.uuidAction in event.data:
            # The spec lists no simple value state for this block - the
            # light state lives in the JSON mood states. Unexpected event
            # for the own uuid; keep it observable but do not write it
            # into _attr_state (verify empirically).
            _LOGGER.debug(
                "LightControllerV2 %s: unexpected own-uuid event %r",
                self.name,
                event.data[self.uuidAction],
            )

        if request_update:
            self._update_is_on()
            if not self._attr_available:
                attr_is_on_is_not_unknown = self._attr_is_on == True or self._attr_is_on == False
                both_master_values_are_not_unknown = self._master_min != STATE_UNKNOWN and self._master_max != STATE_UNKNOWN
                if attr_is_on_is_not_unknown or both_master_values_are_not_unknown:
                    self._attr_available = True
            self.async_schedule_update_ha_state()


    def circuit_name(self, circuit: dict) -> str:
        """Current name of a circuit: the ``circuitNames`` state wins over the
        name in the structure file. The state's keys are the subcontrol ids,
        with or without the uuid of the controller."""
        names = self._circuit_names_state
        if isinstance(names, dict):
            for key in (circuit["uuid"], circuit["key"]):
                if isinstance(names.get(key), str):
                    return names[key]
        return circuit["name"]

    def _circuit_values(self, key: str) -> dict:
        """The values of one subcontrol, ready for the attributes."""
        values = (self._values or {}).get(key, {})
        out = {}
        if "active" in values:
            out["on"] = str(values["active"]) in ("1", "1.0", "True", "true")
        for kind in ("position", "min", "max", "color", "sequence"):
            if kind in values:
                out[kind] = values[kind]
        if "sequenceColorIdx" in values:
            out["sequence_index"] = values["sequenceColorIdx"]
        return out

    @property
    def extra_state_attributes(self):
        """Return device specific state attributes.

        Implemented by platform classes.
        """
        return {
            **self._attr_extra_state_attributes,
            "selected_scene": self.effect,
            "selected_scenes": [
                self.get_moodname_by_id(id) for id in self._active_moods
            ],
            "device_type": self.type,
            "subcontrols": self._sub_controls,
            # For the Lovelace card.
            "moods": [
                {
                    "id": mood.get("id"),
                    "name": mood.get("name"),
                    "static": bool(mood.get("static")),
                }
                for mood in self._moodlist
                if "id" in mood and "name" in mood
            ],
            "active_moods": list(self._active_moods),
            "favorite_moods": self._favorite_moods,
            "additional_moods": self._additional_moodlist,
            "circuits": [
                {
                    "key": circuit["key"],
                    "name": self.circuit_name(circuit),
                    "type": circuit["type"],
                    "picker": circuit["picker"],
                    "tw_min": circuit.get("tw_min"),
                    "tw_max": circuit.get("tw_max"),
                    **self._circuit_values(circuit["key"]),
                }
                for circuit in self._circuits
            ],
            "master_color": (
                {
                    "picker": self._pickers["masterColor"]["picker"],
                    "tw_min": self._pickers["masterColor"]["tw_min"],
                    "tw_max": self._pickers["masterColor"]["tw_max"],
                    **self._circuit_values("masterColor"),
                }
                if "masterColor" in (self._pickers or {})
                else None
            ),
            "master_brightness": (
                self._circuit_values(self._master_value_uuid.rsplit("/", 1)[-1])
                if self._master_position_uuid and self._master_value_uuid
                else None
            ),
            "daylight_config": self._daylight_config,
            "presence": self._presence,
        }

    @cached_property
    def icon(self):
        """Return the sensor icon."""
        return "mdi:hubspot"
