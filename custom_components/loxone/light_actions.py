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
move_mood                             ``moveMood/<id>/<position, from 0>``
set_next_mood                         ``addToFavoriteMood/<id>`` /
                                      ``removeFromFavoriteMood/<id>``
next_mood / previous_mood             ``plus`` / ``minus`` (spec only)
rename_circuit                        ``setcircuitnames/{"<uuid>/AI2":"x",...}``
                                      (always ALL names, compact JSON)
set_circuit (switch)                  ``AI2/on`` / ``AI2/off``
set_circuit (dimmer)                  ``AI13/30.000000``
set_master_brightness                 ``masterValue/50.000000``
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


MOOD_ID = {vol.Required("mood_id"): vol.All(vol.Coerce(int), vol.Range(min=0))}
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
        {**MOOD_ID, vol.Required("position"): vol.All(vol.Coerce(int), vol.Range(min=0))},
        "move_mood",
    ),
    "set_next_mood": (
        {**MOOD_ID, vol.Required("enabled"): cv.boolean},
        "set_next_mood",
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

    def move_mood(self, mood_id: int, position: int) -> None:
        """Move a mood to ``position`` in the mood list (counted from 0)."""
        self._mood(mood_id)
        if position >= len(self._moodlist):
            raise ServiceValidationError(
                f"The position must be below {len(self._moodlist)}"
            )
        self._send_command(f"moveMood/{mood_id}/{position}")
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


async def async_handle_action(entity: Any, call, method: str, fields: list[str]) -> None:
    """Entity service handler. Registered for the whole light platform, so
    other lights get a clear error instead of a missing method."""
    if not isinstance(entity, LightControllerActionsMixin):
        raise ServiceValidationError(
            f"{entity.entity_id} is not a Loxone Light Controller V2"
        )
    getattr(entity, method)(**{name: call.data[name] for name in fields if name in call.data})
