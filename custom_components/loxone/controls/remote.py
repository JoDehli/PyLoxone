"""Media controller (Remote), structure file 17.3 "Remote".

Details: ``modeList`` (``{"1": {"name": "Mode One", ...}}``), ``favoritePad``.
States: ``mode`` (key of the current mode; 0 = no mode, all off),
``active`` (the Miniserver is sending commands to switch modes), ``timeout``
(ms; the attribute ``timeout_ms``).

It is a Home Assistant remote:

* activities = the modes; turning on with an activity sends ``mode/{id}``,
* turning on without one sends ``on`` (power output AQp), turning off sends
  ``reset`` (all devices of the mode off, mode 0),
* ``remote.send_command`` sends the key commands of the spec (``play``,
  ``volplus``, ``dirup``, ``num1``, ``number/18``, ...). For the keys with a
  press and a release command (volume, program and D-pad), a command
  without ``off`` sends the press followed by the release, so one call is
  one key press; send ``volplus`` with ``hold_secs`` to keep it pressed.
"""

from __future__ import annotations

import asyncio
from collections.abc import Iterable
from typing import Any

from homeassistant.components.remote import (
    ATTR_ACTIVITY,
    ATTR_DELAY_SECS,
    ATTR_HOLD_SECS,
    ATTR_NUM_REPEATS,
    RemoteEntity,
    RemoteEntityFeature,
)
from homeassistant.const import Platform

from .base import ControlDef, ControlEntity, SetupContext
from .spec import flag, integer, number

# Keys that have a separate release command ``{key}off``.
PRESS_RELEASE = frozenset({"volplus", "volminus", "prgplus", "prgminus", "dirup", "dirdown", "dirleft", "dirright"})


def modes(control: dict) -> dict[int, str]:
    result = {}
    for key, mode in ((control.get("details") or {}).get("modeList") or {}).items():
        mode_id = integer(key)
        if mode_id is not None and mode_id != 0:
            name = mode.get("name") if isinstance(mode, dict) else None
            result[mode_id] = str(name or f"Mode {mode_id}")
    return result


class LoxoneRemote(ControlEntity, RemoteEntity):
    _attr_supported_features = RemoteEntityFeature.ACTIVITY
    _attr_icon = "mdi:remote-tv"

    def __init__(self, control: dict) -> None:
        super().__init__(control)
        states = control.get("states") or {}
        self._mode_uuid = states.get("mode")
        self._active_uuid = states.get("active")
        self._timeout_uuid = states.get("timeout")
        self._timeout: float | None = None
        self._modes = modes(control)
        self._mode: int | None = None
        self._active: bool | None = None
        self._attr_activity_list = list(self._modes.values())

    @property
    def is_on(self) -> bool | None:
        return None if self._mode is None else self._mode != 0

    @property
    def current_activity(self) -> str | None:
        return self._modes.get(self._mode) if self._mode else None

    async def event_handler(self, e) -> None:
        changed = False
        if self._mode_uuid in e.data:
            self._mode = integer(e.data[self._mode_uuid])
            changed = True
        if self._active_uuid in e.data:
            self._active = flag(e.data[self._active_uuid])
            changed = True
        if self._timeout_uuid and self._timeout_uuid in e.data:
            self._timeout = number(e.data[self._timeout_uuid])
            changed = True
        if changed:
            self.async_write_ha_state()

    async def async_turn_on(self, **kwargs: Any) -> None:
        activity = kwargs.get(ATTR_ACTIVITY)
        if activity:
            for mode_id, name in self._modes.items():
                if name == activity:
                    self.send(f"mode/{mode_id}")
                    return
            raise ValueError(f"Unknown activity {activity!r}")
        self.send("on")

    async def async_turn_off(self, **kwargs: Any) -> None:
        self.send("reset")

    async def async_send_command(self, command: Iterable[str], **kwargs: Any) -> None:
        repeats = int(kwargs.get(ATTR_NUM_REPEATS) or 1)
        delay = float(kwargs.get(ATTR_DELAY_SECS) or 0)
        hold = float(kwargs.get(ATTR_HOLD_SECS) or 0)
        for _ in range(repeats):
            for key in command:
                key = str(key).strip()
                self.send(key)
                if key.lower() in PRESS_RELEASE:
                    if hold:
                        await asyncio.sleep(hold)
                    self.send(f"{key}off")
                if delay:
                    await asyncio.sleep(delay)

    def _extra_attributes(self) -> dict[str, Any]:
        return {"mode": self._mode, "sending": self._active, "timeout_ms": self._timeout}


def _remote(control: dict, ctx: SetupContext) -> list:
    return [LoxoneRemote(control)]


CONTROLS = (ControlDef(types=("Remote",), platform=Platform.REMOTE, factory=_remote),)
