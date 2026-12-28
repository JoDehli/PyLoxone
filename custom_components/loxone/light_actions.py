"""Actions of the Light Controller V2 (``LightControllerV2``).

Each action sends the command the Loxone web interface sends for the same
step (captured on a Miniserver 17.2, Dec 2026), so the caller (the Lovelace
card, an automation, a voice bridge) does not need to know Loxone's command
syntax. All commands go to ``jdev/sps/io/<uuid of the controller>/<command>``:

====================================  ==========================================
Action                                Command
====================================  ==========================================
select_mood                           ``changeTo/<id>`` (777 = all on, 778 = off)
add_mood / remove_mood                ``addMood/<id>`` / ``removeMood/<id>``
create_mood                           ``learn/<new id>/<name>``
save_mood                             ``learn/<id>/<name>`` (re-learns outputs)
rename_mood                           ``setmoodname/<id>/<name>`` (spec only)
delete_mood                           ``delete/<id>``
move_mood                             ``moveMood/<id>/<position, from 0>``;
                                      ``list`` favorite / additional:
                                      ``moveFavoriteMood/<id>/<position>`` /
                                      ``moveAdditionalMood/<id>/<position>``
                                      (spec only)
set_mood_id                           ``setmoodid/<id>/<new id>`` (spec only;
                                      swaps the ids if the new one is taken)
set_mood_short_name                   ``setmoodshortname/<id>/<name>`` (spec only)
set_next_mood                         ``addToFavoriteMood/<id>`` /
                                      ``removeFromFavoriteMood/<id>``
next_mood / previous_mood             ``plus`` / ``minus`` (spec only)
set_presence_detection                ``presence/on`` / ``presence/off``
rename_circuit                        ``setcircuitnames/{"<uuid>/AI2":"x",...}``
                                      (always ALL names, compact JSON)
set_circuit (switch)                  ``AI2/on`` / ``AI2/off``
set_circuit (dimmer)                  ``AI13/30.000000``
set_master_brightness                 ``masterValue/50.000000``
set_color                             ``AI14/hsv(313,86,100)`` /
                                      ``AI14/temp(82,4586)`` (brightness, Kelvin);
                                      the master colour is ``masterColor/...``
start_daylight                        ``AI14/daylight(82)`` (to stop it, set a colour)
set_daylight_config                   ``setdaylightconfig/{"mode":0,"from":487,"until":987}``
set_color_sequence                    ``masterColor/setSequence/30/hsv(..)/hsv(..)``
                                      (seconds first; checked on the master colour only)
set_favorite_color                    ``masterColor/setFav/14/hsv(302,56,100)``
remove_favorite_color                 ``masterColor/setFav/14``
set_favorite_sequence                 ``masterColor/setFavSequence/<slot>/30/hsv(..)/..``
                                      (spec only; at most 6 colours)
set_daylight_type                     ``AI14/daylighttype(4)`` (4 direct, 5 indirect;
                                      spec only, 15.1)
====================================  ==========================================

"spec only" commands are in the Structure File but were not tried on a
Miniserver.
"""

from __future__ import annotations

import json
import re
from typing import Any

import voluptuous as vol
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv

from .const import SENDDOMAIN

# The web interface sends id 9 for every new mood and the Miniserver hands out
# the first free id itself (it answered 3 twice). We send the first free id from
# here on; the card finds the new mood by its name.
FIRST_NEW_MOOD_ID = 9
MAX_NAME_LENGTH = 64
# Mood ids with a fixed meaning on every controller (not in the spec).
ALL_ON_MOOD_ID = 777
OFF_MOOD_ID = 778

# Brightness (0-100) and the Kelvin of a ``temp(...)`` colour.
_COLOR_RE = re.compile(r"^(hsv\(\d{1,3},\d{1,3},\d{1,3}\)|temp\(\d{1,3},\d{4,5}\))$")
# Home Assistant users change colours as fast as every second; the web interface slider starts at 30 s.
MIN_SEQUENCE_INTERVAL = 1
MAX_SEQUENCE_INTERVAL = 3600
MAX_SEQUENCE_COLORS = 20
MASTER_COLOR = "masterColor"
# setFavSequence: "Maximal 6" colours.
MAX_FAVORITE_SEQUENCE_COLORS = 6
DAYLIGHT_TYPES = {"direct": 4, "indirect": 5}

_BAD_NAME = re.compile(r"[/\x00-\x1f\x7f]")


def _name(value: Any) -> str:
    """A mood or circuit name; it is part of the command, so no ``/``."""
    if not isinstance(value, str):
        raise vol.Invalid("The name must be text")
    value = value.strip()
    if not value:
        raise vol.Invalid("The name must not be empty")
    if len(value) > MAX_NAME_LENGTH:
        raise vol.Invalid(f"The name must have at most {MAX_NAME_LENGTH} characters")
    if _BAD_NAME.search(value):
        raise vol.Invalid("The name must not contain '/' or control characters")
    return value


def _color(value: Any) -> str:
    """A colour as the Miniserver states it: ``hsv(h,s,v)`` or ``temp(b,K)``."""
    if not isinstance(value, str) or not _COLOR_RE.match(value):
        raise vol.Invalid("A colour looks like hsv(313,86,100) or temp(82,4586)")
    return value


MOOD_ID = {vol.Required("mood_id"): vol.All(vol.Coerce(int), vol.Range(min=0))}
# move_mood ``list`` -> command.
MOVE_COMMANDS = {"moods": "moveMood", "favorite": "moveFavoriteMood", "additional": "moveAdditionalMood"}
PERCENT = vol.All(vol.Coerce(float), vol.Range(min=0, max=100))

# name -> (schema, method of LoxoneLightControllerV2)
ACTIONS: dict[str, tuple[dict, str]] = {
    "select_mood": (MOOD_ID, "select_mood"),
    "add_mood": (MOOD_ID, "add_mood"),
    "remove_mood": (MOOD_ID, "remove_mood"),
    "create_mood": ({vol.Required("name"): _name}, "create_mood"),
    "save_mood": (MOOD_ID, "save_mood"),
    "rename_mood": ({**MOOD_ID, vol.Required("name"): _name}, "rename_mood"),
    "delete_mood": (MOOD_ID, "delete_mood"),
    "move_mood": (
        {
            **MOOD_ID,
            vol.Required("position"): vol.All(vol.Coerce(int), vol.Range(min=0)),
            vol.Optional("list", default="moods"): vol.In(list(MOVE_COMMANDS)),
        },
        "move_mood",
    ),
    "set_mood_id": (
        {**MOOD_ID, vol.Required("new_id"): vol.All(vol.Coerce(int), vol.Range(min=0))},
        "set_mood_id",
    ),
    "set_mood_short_name": ({**MOOD_ID, vol.Required("name"): _name}, "set_mood_short_name"),
    "set_next_mood": (
        {**MOOD_ID, vol.Required("enabled"): cv.boolean},
        "set_next_mood",
    ),
    "set_presence_detection": (
        {vol.Required("enabled"): cv.boolean},
        "set_presence_detection",
    ),
    "next_mood": ({}, "next_mood"),
    "previous_mood": ({}, "previous_mood"),
    "rename_circuit": (
        {vol.Required("circuit"): str, vol.Required("name"): _name},
        "rename_circuit",
    ),
    "set_circuit": (
        {
            vol.Required("circuit"): str,
            vol.Optional("on"): cv.boolean,
            vol.Optional("brightness"): PERCENT,
        },
        "set_circuit",
    ),
    "set_master_brightness": (
        {vol.Required("brightness"): PERCENT},
        "set_master_brightness",
    ),
    "set_color": (
        {
            vol.Required("circuit"): str,
            vol.Inclusive("hue", "hs"): vol.All(vol.Coerce(float), vol.Range(min=0, max=360)),
            vol.Inclusive("saturation", "hs"): PERCENT,
            vol.Optional("color_temp_kelvin"): vol.All(vol.Coerce(int), vol.Range(min=1000, max=20000)),
            vol.Optional("brightness", default=100): PERCENT,
        },
        "set_color",
    ),
    "start_daylight": (
        {vol.Required("circuit"): str, vol.Optional("brightness", default=100): PERCENT},
        "start_daylight",
    ),
    "set_daylight_config": (
        {
            vol.Required("mode"): vol.In(["sun", "custom"]),
            vol.Optional("from_minutes"): vol.All(vol.Coerce(int), vol.Range(min=0, max=1439)),
            vol.Optional("until_minutes"): vol.All(vol.Coerce(int), vol.Range(min=0, max=1439)),
        },
        "set_daylight_config",
    ),
    "set_color_sequence": (
        {
            vol.Required("circuit"): str,
            vol.Required("interval"): vol.All(
                vol.Coerce(int), vol.Range(min=MIN_SEQUENCE_INTERVAL, max=MAX_SEQUENCE_INTERVAL)
            ),
            vol.Required("colors"): vol.All(
                [_color], vol.Length(min=2, max=MAX_SEQUENCE_COLORS)
            ),
        },
        "set_color_sequence",
    ),
    "set_favorite_color": (
        {
            vol.Required("circuit"): str,
            vol.Required("slot"): vol.All(vol.Coerce(int), vol.Range(min=0, max=99)),
            vol.Required("color"): _color,
        },
        "set_favorite_color",
    ),
    "remove_favorite_color": (
        {
            vol.Required("circuit"): str,
            vol.Required("slot"): vol.All(vol.Coerce(int), vol.Range(min=0, max=99)),
        },
        "remove_favorite_color",
    ),
    "set_favorite_sequence": (
        {
            vol.Required("circuit"): str,
            vol.Required("slot"): vol.All(vol.Coerce(int), vol.Range(min=0, max=99)),
            vol.Required("interval"): vol.All(
                vol.Coerce(int), vol.Range(min=MIN_SEQUENCE_INTERVAL, max=MAX_SEQUENCE_INTERVAL)
            ),
            vol.Required("colors"): vol.All([_color], vol.Length(min=2, max=MAX_FAVORITE_SEQUENCE_COLORS)),
        },
        "set_favorite_sequence",
    ),
    "set_daylight_type": (
        {vol.Required("circuit"): str, vol.Required("type"): vol.In(list(DAYLIGHT_TYPES))},
        "set_daylight_type",
    ),
}


class LightControllerActionsMixin:
    """The actions; the host class provides ``hass``, ``uuidAction``,
    ``entity_id`` and the controller data (``_moodlist``, ``_circuits``,
    ``_master_value_uuid``, ``circuit_names``)."""

    def _send_command(self, value: str) -> None:
        self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value=value))

    def _send_to(self, uuid: str, value: str) -> None:
        self.hass.bus.fire(SENDDOMAIN, dict(uuid=uuid, value=value))

    # --- moods -----------------------------------------------------------

    def _mood(self, mood_id: int) -> dict:
        for mood in self._moodlist:
            if mood.get("id") == mood_id:
                return mood
        raise ServiceValidationError(f"{self.entity_id} has no mood with the id {mood_id}")

    def _editable_mood(self, mood_id: int) -> dict:
        mood = self._mood(mood_id)
        if mood.get("static"):
            raise ServiceValidationError(
                f"The mood {mood.get('name')!r} is static and cannot be changed or deleted"
            )
        return mood

    def select_mood(self, mood_id: int) -> None:
        """Activate one mood and deactivate the others."""
        self._mood(mood_id)
        self._send_command(f"changeTo/{mood_id}")
        self.schedule_update_ha_state()

    def add_mood(self, mood_id: int) -> None:
        """Mix a mood into the active ones."""
        self._mood(mood_id)
        self._send_command(f"addMood/{mood_id}")
        self.schedule_update_ha_state()

    def remove_mood(self, mood_id: int) -> None:
        """Take a mood out of the active ones, the others stay."""
        self._mood(mood_id)
        self._send_command(f"removeMood/{mood_id}")
        self.schedule_update_ha_state()

    def create_mood(self, name: str) -> None:
        """Learn the current outputs as a new mood.

        The Miniserver may use another id than the one sent (the web
        interface sends 9 and got 3); find the mood by its name afterwards.
        """
        if any(mood.get("name") == name for mood in self._moodlist):
            raise ServiceValidationError(f"There already is a mood named {name!r}")
        used = {mood.get("id") for mood in self._moodlist}
        new_id = FIRST_NEW_MOOD_ID
        while new_id in used or new_id in (ALL_ON_MOOD_ID, OFF_MOOD_ID):
            new_id += 1
        self._send_command(f"learn/{new_id}/{name}")
        self.schedule_update_ha_state()

    def save_mood(self, mood_id: int) -> None:
        """Overwrite a mood with the current outputs of the circuits."""
        mood = self._editable_mood(mood_id)
        self._send_command(f"learn/{mood_id}/{mood['name']}")
        self.schedule_update_ha_state()

    def rename_mood(self, mood_id: int, name: str) -> None:
        """Rename a mood without touching what it stores.

        NOT checked on a Miniserver: the web interface renames with
        ``learn``, which also saves the current outputs; ``setmoodname``
        is the pure rename of the Structure File.
        """
        self._editable_mood(mood_id)
        if any(m.get("name") == name and m.get("id") != mood_id for m in self._moodlist):
            raise ServiceValidationError(f"There already is a mood named {name!r}")
        self._send_command(f"setmoodname/{mood_id}/{name}")
        self.schedule_update_ha_state()

    def delete_mood(self, mood_id: int) -> None:
        self._editable_mood(mood_id)
        self._send_command(f"delete/{mood_id}")
        self.schedule_update_ha_state()

    def move_mood(self, mood_id: int, position: int, list: str = "moods") -> None:  # noqa: A002
        """Move a mood to ``position`` (counted from 0) in the mood list, or
        within the favourite or additional moods (those two NOT checked on a
        Miniserver)."""
        self._mood(mood_id)
        if position >= len(self._moodlist):
            raise ServiceValidationError(
                f"The position must be below {len(self._moodlist)}"
            )
        self._send_command(f"{MOVE_COMMANDS[list]}/{mood_id}/{position}")
        self.schedule_update_ha_state()

    def set_mood_id(self, mood_id: int, new_id: int) -> None:
        """Give a mood another id; the Miniserver swaps the ids if ``new_id`` is taken.

        NOT checked on a Miniserver (Structure File: ``setmoodid``). Ids below
        8 are linked to the T5 inputs.
        """
        self._editable_mood(mood_id)
        if new_id in (ALL_ON_MOOD_ID, OFF_MOOD_ID):
            raise ServiceValidationError(f"The id {new_id} is reserved")
        self._send_command(f"setmoodid/{mood_id}/{new_id}")
        self.schedule_update_ha_state()

    def set_mood_short_name(self, mood_id: int, name: str) -> None:
        """NOT checked on a Miniserver (Structure File: ``setmoodshortname``, 12.4.2.24)."""
        self._editable_mood(mood_id)
        self._send_command(f"setmoodshortname/{mood_id}/{name}")
        self.schedule_update_ha_state()

    def set_next_mood(self, mood_id: int, enabled: bool) -> None:
        """Whether "next mood" (``plus``/``minus``) steps through this mood."""
        self._mood(mood_id)
        command = "addToFavoriteMood" if enabled else "removeFromFavoriteMood"
        self._send_command(f"{command}/{mood_id}")
        self.schedule_update_ha_state()

    def next_mood(self) -> None:
        """NOT checked on a Miniserver (Structure File: ``plus``)."""
        self._send_command("plus")
        self.schedule_update_ha_state()

    def previous_mood(self) -> None:
        """NOT checked on a Miniserver (Structure File: ``minus``)."""
        self._send_command("minus")
        self.schedule_update_ha_state()

    # --- presence --------------------------------------------------------

    def set_presence_detection(self, enabled: bool) -> None:
        """Whether the controller reacts to its presence and motion detectors.

        The current setting is bit 2 (value 2) of the ``presence`` attribute.
        """
        if "presence" not in self.states:
            raise ServiceValidationError(f"{self.entity_id} has no presence detection")
        self._send_command(f"presence/{'on' if enabled else 'off'}")
        self.schedule_update_ha_state()

    # --- circuits --------------------------------------------------------

    def _circuit(self, key: str) -> dict:
        for circuit in self._circuits:
            if circuit["key"] == key:
                return circuit
        raise ServiceValidationError(f"{self.entity_id} has no light circuit {key!r}")

    def rename_circuit(self, circuit: str, name: str) -> None:
        """Rename one light circuit.

        The Miniserver wants all names in one command: the other circuits
        keep the names they have now (from the ``circuitNames`` state, which
        is newer than the structure file after a rename).
        """
        self._circuit(circuit)
        names = {c["uuid"]: self.circuit_name(c) for c in self._circuits}
        names[self._circuit(circuit)["uuid"]] = name
        self._send_command(
            "setcircuitnames/" + json.dumps(names, ensure_ascii=False, separators=(",", ":"))
        )
        self.schedule_update_ha_state()

    def set_circuit(
        self, circuit: str, on: bool | None = None, brightness: float | None = None
    ) -> None:
        """Switch a circuit, or set a dimmer to ``brightness`` percent.

        Colour circuits are set with ``set_circuit_color`` (a dimmer has no
        "on": the web interface shows it only, so ``on`` without a
        brightness is refused for a dimmer, ``on: false`` sets it to 0).
        """
        info = self._circuit(circuit)
        kind = info["type"]
        if kind == "Switch":
            if brightness is not None:
                raise ServiceValidationError(f"{info['name']} is a switch and has no brightness")
            if on is None:
                raise ServiceValidationError("Say whether to switch on or off")
            self._send_to(info["uuid"], "on" if on else "off")
        elif kind in ("Dimmer", "EIBDimmer"):
            if brightness is None:
                if on is not False:
                    raise ServiceValidationError(f"Give a brightness for the dimmer {info['name']}")
                brightness = 0.0
            self._send_to(info["uuid"], f"{brightness:.6f}")
        else:
            raise ServiceValidationError(f"{info['name']} is a colour circuit of type {kind}")
        self.schedule_update_ha_state()

    def set_master_brightness(self, brightness: float) -> None:
        if not self._master_value_uuid:
            raise ServiceValidationError(f"{self.entity_id} has no master brightness")
        self._send_to(self._master_value_uuid, f"{brightness:.6f}")
        self.schedule_update_ha_state()

    # --- colours ---------------------------------------------------------

    def _picker(self, key: str) -> dict:
        """A colour circuit, or ``masterColor``, with its uuid and Kelvin range."""
        picker = (self._pickers or {}).get(key)
        if picker is None:
            raise ServiceValidationError(f"{self.entity_id} has no colour circuit {key!r}")
        return picker

    def set_color(
        self,
        circuit: str,
        hue: float | None = None,
        saturation: float | None = None,
        color_temp_kelvin: int | None = None,
        brightness: float = 100,
    ) -> None:
        """A colour (hue and saturation) or a white tone (Kelvin) at a brightness.

        ``circuit`` is a colour circuit such as ``AI14``, or ``masterColor``.
        """
        picker = self._picker(circuit)
        if color_temp_kelvin is not None:
            if hue is not None:
                raise ServiceValidationError("Give a colour or a white tone, not both")
            if not picker["tw_min"] <= color_temp_kelvin <= picker["tw_max"]:
                raise ServiceValidationError(
                    f"{picker['name']} supports {picker['tw_min']}-{picker['tw_max']} K"
                )
            command = f"temp({round(brightness)},{color_temp_kelvin})"
        elif hue is not None:
            if picker["picker"] == "TunableWhite":
                raise ServiceValidationError(f"{picker['name']} only supports white tones")
            command = f"hsv({round(hue) % 360},{round(saturation)},{round(brightness)})"
        else:
            raise ServiceValidationError("Give a colour (hue and saturation) or a white tone")
        self._send_to(picker["uuid"], command)
        self.schedule_update_ha_state()

    def start_daylight(self, circuit: str, brightness: float = 100) -> None:
        """Follow the daylight (white tone along the sun) at ``brightness``.

        There is no command to stop it: set a colour or white tone instead.
        """
        picker = self._picker(circuit)
        self._send_to(picker["uuid"], f"daylight({round(brightness)})")
        self.schedule_update_ha_state()

    def set_daylight_config(
        self, mode: str, from_minutes: int | None = None, until_minutes: int | None = None
    ) -> None:
        """Daylight times: ``sun`` follows sunrise and sunset, ``custom`` uses
        the given minutes since midnight. Times left out keep their value."""
        config = self._daylight_config if isinstance(self._daylight_config, dict) else {}
        start = from_minutes if from_minutes is not None else config.get("from")
        end = until_minutes if until_minutes is not None else config.get("until")
        if start is None or end is None:
            raise ServiceValidationError("The times are not known yet, give both")
        value = {"mode": 0 if mode == "sun" else 1, "from": int(start), "until": int(end)}
        self._send_command(
            "setdaylightconfig/" + json.dumps(value, separators=(",", ":"))
        )
        self.schedule_update_ha_state()

    def set_color_sequence(self, circuit: str, interval: int, colors: list[str]) -> None:
        """Colour changer: cycle through ``colors``, ``interval`` seconds each.

        Checked on the master colour only; a circuit gets the same command.
        """
        picker = self._picker(circuit)
        self._send_to(picker["uuid"], f"setSequence/{interval}/" + "/".join(colors))
        self.schedule_update_ha_state()

    def set_favorite_color(self, circuit: str, slot: int, color: str) -> None:
        """Store a favourite colour in ``slot``. The slots cannot be read from
        the Miniserver, so the caller has to know a free one."""
        picker = self._picker(circuit)
        self._send_to(picker["uuid"], f"setFav/{slot}/{color}")
        self.schedule_update_ha_state()

    def remove_favorite_color(self, circuit: str, slot: int) -> None:
        picker = self._picker(circuit)
        self._send_to(picker["uuid"], f"setFav/{slot}")
        self.schedule_update_ha_state()

    def set_favorite_sequence(self, circuit: str, slot: int, interval: int, colors: list[str]) -> None:
        """Store a favourite colour sequence in ``slot`` (NOT checked on a Miniserver)."""
        picker = self._picker(circuit)
        self._send_to(picker["uuid"], f"setFavSequence/{slot}/{interval}/" + "/".join(colors))
        self.schedule_update_ha_state()

    def set_daylight_type(self, circuit: str, type: str) -> None:  # noqa: A002
        """Direct or indirect daylight for this circuit (NOT checked on a Miniserver)."""
        picker = self._picker(circuit)
        self._send_to(picker["uuid"], f"daylighttype({DAYLIGHT_TYPES[type]})")
        self.schedule_update_ha_state()


async def async_handle_action(entity: Any, call, method: str, fields: list[str]) -> None:
    """Entity service handler. Registered for the whole light platform, so
    other lights get a clear error instead of a missing method."""
    if not isinstance(entity, LightControllerActionsMixin):
        raise ServiceValidationError(
            f"{entity.entity_id} is not a Loxone Light Controller V2"
        )
    getattr(entity, method)(**{name: call.data[name] for name in fields if name in call.data})
