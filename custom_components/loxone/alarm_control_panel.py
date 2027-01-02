# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""Loxone Alarm controls as alarm control panels."""

import logging
from typing import Any

import voluptuous as vol
from homeassistant.components.alarm_control_panel import AlarmControlPanelEntity, AlarmControlPanelState
from homeassistant.components.alarm_control_panel.const import AlarmControlPanelEntityFeature, CodeFormat
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_CODE
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv, entity_platform
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import ConfigType, DiscoveryInfoType
from homeassistant.util import dt as dt_util

from . import LoxoneEntity
from .const import SECUREDSENDDOMAIN, SENDDOMAIN
from homeassistant.const import Platform
from .controls import SetupContext, build_control_entities
from .controls.base import ControlEntity
from .helpers import get_or_create_device
from .miniserver import get_miniserver_from_hass
from .tracker import alarm_triggers, parse_alarm_start, tracker_max_entries, tracker_state_uuid

_LOGGER = logging.getLogger(__name__)

# Values of ``level`` and ``nextLevel``, structure file V17.0, p. 27.
ALARM_LEVELS = {
    0: "none",
    1: "silent",
    2: "acoustic",
    3: "optical",
    4: "internal",
    5: "external",
    6: "remote",
}


def _state_uuid(states: dict, name: str) -> str | None:
    """Un-guarded ``states[name]`` indexing crashes the alarm platform when a
    structure file omits an attribute; return ``None`` instead."""
    return states.get(name)


def alarm_arm_value(arm_state: AlarmControlPanelState) -> str:
    """Command value that arms an Loxone alarm.

    ``delayedon/0`` arms without movement detection, ``delayedon/1`` with it.
    Loxone has no separate night or vacation mode, so (#323):

    - ARMED_HOME and ARMED_NIGHT ⇒ ``delayedon/0`` (people are at home)
    - ARMED_AWAY and ARMED_VACATION ⇒ ``delayedon/1`` (the home is empty)
    """
    if arm_state in (AlarmControlPanelState.ARMED_HOME, AlarmControlPanelState.ARMED_NIGHT):
        return "delayedon/0"
    if arm_state in (AlarmControlPanelState.ARMED_AWAY, AlarmControlPanelState.ARMED_VACATION):
        return "delayedon/1"
    raise ValueError(f"{arm_state} is not an arm state")


def alarm_panel_state(
    *, armed: Any, disabled_move: Any, level: Any, next_level: Any, armed_delay: Any, armed_at: Any
) -> AlarmControlPanelState | None:
    """The state of one alarm, ``None`` until the Miniserver has sent ``armed``."""
    if level >= 1.0:
        return AlarmControlPanelState.TRIGGERED
    # Triggered, but the delay of the first alarm level still runs.
    if armed and next_level > 0:
        return AlarmControlPanelState.PENDING
    # ``armedAt`` can stay set after arming; as in the Loxone app, ``armed`` wins.
    if not armed and (armed_delay or armed_at):
        return AlarmControlPanelState.ARMING
    if armed is None:
        return None
    if armed and disabled_move:
        return AlarmControlPanelState.ARMED_HOME
    if armed:
        return AlarmControlPanelState.ARMED_AWAY
    return AlarmControlPanelState.DISARMED


async def async_setup_platform(
    hass: HomeAssistant,
    config: ConfigType,
    async_add_entities: AddEntitiesCallback,
    discovery_info: DiscoveryInfoType | None = None,
) -> None:
    """Set up Loxone Alarms from YAML is not supported (config entries only)."""


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Loxone Alarms."""
    miniserver = get_miniserver_from_hass(hass, config_entry)
    loxconfig = miniserver.lox_config.json
    entities = []
    entities.extend(
        build_control_entities(
            Platform.ALARM_CONTROL_PANEL,
            SetupContext(hass, config_entry, miniserver, loxconfig, async_add_entities),
        )
    )

    async_add_entities(entities, True)

    platform = entity_platform.async_get_current_platform()
    code = {vol.Optional(ATTR_CODE): cv.string}
    platform.async_register_entity_service("alarm_acknowledge", code, "async_acknowledge")
    platform.async_register_entity_service(
        "alarm_arm_now",
        {vol.Optional("motion_detection", default=True): cv.boolean, **code},
        "async_arm_now",
    )
    platform.async_register_entity_service(
        "alarm_set_motion_detection",
        {vol.Required("enabled"): cv.boolean, **code},
        "async_set_motion_detection",
    )


class AlarmCommands:
    """Sends the commands of an alarm, ``isSecured`` with the visualisation password."""

    def _send(self, value: str, code: str | None = None) -> None:
        """Send a command, with the visualisation password if the alarm needs it."""
        if self.isSecured:
            code = self.code_or_default_code(code)
            if not code:
                raise ServiceValidationError(
                    f"{self.entity_id} is protected by a visualization password, give it as the code"
                )
            self.hass.bus.async_fire(
                SECUREDSENDDOMAIN, dict(uuid=self.uuidAction, value=value, code=code)
            )
        else:
            self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value=value))
        self.async_schedule_update_ha_state()


class LoxoneAlarm(AlarmCommands, LoxoneEntity, AlarmControlPanelEntity):
    _attr_translation_key = "alarm"

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # ``None`` until the Miniserver sends ``armed``: an armed alarm must not
        # be shown as disarmed after a start.
        self._state: float | None = None
        self._disabled_move = 0.0
        self._level = 0.0
        self._armed_delay = 0.0
        self._armed_delay_total_delay = 0.0
        self._armed_at = 0
        self._next_level_at = 0
        self._next_level = 0.0
        # Raw values of ``startTime`` and of the log, ``None`` until they arrive.
        self._start_time: Any = None
        self._entries: Any = None
        self._entries_uuid = tracker_state_uuid(kwargs)
        # Its log is a sub-control, so it has no ``hasHistory`` of its own.
        self._set_history_max_entries({"hasHistory": tracker_max_entries(kwargs)})
        # Only what the control has, ``None`` until the first value arrives.
        attributes = self._attr_extra_state_attributes
        for state, name in (
            ("level", "alarm_level"),
            ("nextLevel", "next_alarm_level"),
            ("startTime", "alarm_started"),
            ("disabledMove", "motion_detection"),
        ):
            if _state_uuid(self.states, state):
                attributes[name] = None
        if "alarm_started" in attributes and self._entries_uuid:
            attributes["triggered_by"] = None
        details = kwargs.get("details") or {}
        if "presenceConnected" in details:
            attributes["motion_detection_available"] = bool(details["presenceConnected"])
        # Setup-time facts from the structure file: a secured alarm needs the
        # user's visualisation password to arm/disarm, an unsecured one needs
        # none. They must not depend on ``code_arm_required`` being read first.
        # TEXT, not NUMBER: the visualisation password may contain letters
        # (it is hashed as a string for jdev/sps/ios), and a numeric keypad
        # locks those users out of the HA alarm card (as in 0.9.x).
        is_secured = bool(kwargs.get("isSecured"))
        self._attr_code_arm_required = is_secured
        self._attr_code_format = CodeFormat.TEXT if is_secured else None
        self._attr_device_info = get_or_create_device(
            self.unique_id, self.name, "Alarm", self.room
        )

    @property
    def supported_features(self):
        return (
            AlarmControlPanelEntityFeature.ARM_HOME
            | AlarmControlPanelEntityFeature.ARM_AWAY
            | AlarmControlPanelEntityFeature.ARM_NIGHT
            | AlarmControlPanelEntityFeature.ARM_VACATION
        )

    async def event_handler(self, e):
        request_update = False

        if (u := _state_uuid(self.states, "armed")) and u in e.data:
            self._state = e.data[u]
            request_update = True

        if (u := _state_uuid(self.states, "disabledMove")) and u in e.data:
            self._disabled_move = e.data[u]
            self._attr_extra_state_attributes["motion_detection"] = not self._disabled_move
            request_update = True

        if (u := _state_uuid(self.states, "armedAt")) and u in e.data:
            self._armed_at = e.data[u]
            request_update = True

        if (u := _state_uuid(self.states, "nextLevelAt")) and u in e.data:
            self._next_level_at = e.data[u]
            request_update = True

        if (u := _state_uuid(self.states, "armedDelay")) and u in e.data:
            self._armed_delay = e.data[u]
            request_update = True

        if (u := _state_uuid(self.states, "armedDelayTotal")) and u in e.data:
            self._armed_delay_total_delay = e.data[u]
            request_update = True

        if (u := _state_uuid(self.states, "level")) and u in e.data:
            self._level = e.data[u]
            self._attr_extra_state_attributes["alarm_level"] = ALARM_LEVELS.get(self._level)
            request_update = True

        if (u := _state_uuid(self.states, "nextLevel")) and u in e.data:
            self._next_level = e.data[u]
            self._attr_extra_state_attributes["next_alarm_level"] = ALARM_LEVELS.get(self._next_level)
            request_update = True

        if (u := _state_uuid(self.states, "startTime")) and u in e.data:
            self._start_time = e.data[u]
            self._update_alarm_start()
            request_update = True

        if (u := self._entries_uuid) and u in e.data:
            self._entries = e.data[u]
            self._update_alarm_start()
            request_update = True

        if request_update:
            self.async_schedule_update_ha_state()

    def _update_alarm_start(self) -> None:
        """Start and triggers of the alarm; its two states arrive in any order."""
        attributes = self._attr_extra_state_attributes
        started = parse_alarm_start(self._start_time)
        if "alarm_started" in attributes:
            attributes["alarm_started"] = (
                started.replace(tzinfo=dt_util.get_default_time_zone()).isoformat() if started else None
            )
        if "triggered_by" in attributes and None not in (self._start_time, self._entries):
            attributes["triggered_by"] = alarm_triggers(self._entries, started)

    @property
    def armed_at(self):
        return self._armed_at

    @property
    def next_level_at(self):
        return self._next_level_at

    @property
    def armed_delay(self):
        return self._armed_delay

    @property
    def armed_delay_total_delay(self):
        return self._armed_delay_total_delay

    @property
    def disabled_move(self):
        return self._disabled_move

    @property
    def level(self):
        return self._level

    async def async_acknowledge(self, code: str | None = None) -> None:
        """Acknowledge the alarm."""
        self._send("quit", code)

    async def async_arm_now(self, motion_detection: bool, code: str | None = None) -> None:
        """Arm without the delay set in Loxone."""
        self._send(f"on/{int(motion_detection)}", code)

    async def async_set_motion_detection(self, enabled: bool, code: str | None = None) -> None:
        """Switch motion detection on or off, without arming or disarming."""
        # 1 disables it, as in the Loxone app and on a real Miniserver. The
        # structure file describes it the other way round.
        self._send(f"dismv/{int(not enabled)}", code)

    async def async_alarm_disarm(self, code=None):
        """Send disarm command."""
        self._send("off", code)

    def _arm(self, arm_state: AlarmControlPanelState, code: str | None = None) -> None:
        """Send the arm command for ``arm_state``."""
        self._send(alarm_arm_value(arm_state), code)

    async def async_alarm_arm_home(self, code=None):
        """Send arm home command."""
        self._arm(AlarmControlPanelState.ARMED_HOME, code)

    async def async_alarm_arm_away(self, code=None):
        """Send arm away command."""
        self._arm(AlarmControlPanelState.ARMED_AWAY, code)

    async def async_alarm_arm_night(self, code: str | None = None) -> None:
        """Send arm night command (same as arm home, see #323)."""
        self._arm(AlarmControlPanelState.ARMED_NIGHT, code)

    async def async_alarm_arm_vacation(self, code: str | None = None) -> None:
        """Send arm vacation command (same as arm away, see #323)."""
        self._arm(AlarmControlPanelState.ARMED_VACATION, code)

    @property
    def alarm_state(self) -> AlarmControlPanelState | None:
        """Return the state of the device."""
        return alarm_panel_state(
            armed=self._state,
            disabled_move=self._disabled_move,
            level=self._level,
            next_level=self._next_level,
            armed_delay=self._armed_delay,
            armed_at=self._armed_at,
        )

    @property
    def extra_state_attributes(self):
        """Return the state attributes."""
        return {
            **self._attr_extra_state_attributes,
            "device_type": self.type,
            "level": self._level,
            "armed_at": self._armed_at,
            "next_level_at": self._next_level_at,
            "armed_delay": self._armed_delay,
            "armed_delay_total_delay": self._armed_delay_total_delay,
        }


class AlarmMember:
    """One alarm of a central object and what has been heard of it."""

    _STATES = {
        "armed": "armed",
        "disabledMove": "disabled_move",
        "level": "level",
        "nextLevel": "next_level",
        "armedDelay": "armed_delay",
        "armedAt": "armed_at",
    }

    def __init__(self, loxconfig: dict, uuid: str | None) -> None:
        control = (loxconfig.get("controls", {}).get(uuid) if isinstance(uuid, str) else None) or {}
        states = control.get("states") or {}
        self.uuid = uuid
        self.name = control.get("name", uuid)
        self.is_secured = bool(control.get("isSecured"))
        # Without it, for example if the user may not see the alarm, nothing is known.
        self.is_tracked = bool(states.get("armed"))
        self._names = {states[state]: name for state, name in self._STATES.items() if states.get(state)}
        self._values: dict[str, Any] = {name: 0 for name in self._STATES.values()} | {"armed": None}

    def receive(self, data: dict) -> None:
        for uuid, name in self._names.items():
            if uuid in data:
                self._values[name] = data[uuid]

    @property
    def state(self) -> AlarmControlPanelState | None:
        return alarm_panel_state(**self._values)


class LoxoneCentralAlarm(AlarmCommands, ControlEntity, AlarmControlPanelEntity):
    """All burglar alarms of a central object.

    The central object only knows arming with motion detection, so there is no
    "arm home".
    """

    _attr_translation_key = "central_alarm"
    _attr_supported_features = AlarmControlPanelEntityFeature.ARM_AWAY

    def __init__(self, control: dict, members: list[AlarmMember], ids: list[str]) -> None:
        super().__init__(control)
        self.members = members
        self._selected = ",".join(ids)
        # The password of a secured member has to be sent to the central object.
        self.isSecured = bool(control.get("isSecured")) or any(member.is_secured for member in members)
        self._attr_code_arm_required = self.isSecured
        self._attr_code_format = CodeFormat.TEXT if self.isSecured else None

    def _send(self, value: str, code: str | None = None) -> None:
        super()._send(f"selectedcontrols/{self._selected}/{value}", code)

    @property
    def alarm_state(self) -> AlarmControlPanelState | None:
        """The most urgent state of the members.

        If only some are armed it is ``armed_custom_bypass``: neither
        "disarmed" nor "armed" would be true.
        """
        states = {member.state for member in self.members if member.is_tracked}
        for state in (
            AlarmControlPanelState.TRIGGERED,
            AlarmControlPanelState.PENDING,
            AlarmControlPanelState.ARMING,
        ):
            if state in states:
                return state
        if not states or None in states:
            return None
        if len(states) == 1:
            return states.pop()
        if AlarmControlPanelState.DISARMED in states:
            return AlarmControlPanelState.ARMED_CUSTOM_BYPASS
        # All are armed, some of them without motion detection.
        return AlarmControlPanelState.ARMED_HOME

    async def event_handler(self, event) -> None:
        before = [member.state for member in self.members]
        for member in self.members:
            member.receive(event.data)
        if before != [member.state for member in self.members]:
            self.async_schedule_update_ha_state()

    async def async_alarm_arm_away(self, code: str | None = None) -> None:
        self._send("delayedon", code)

    async def async_alarm_disarm(self, code: str | None = None) -> None:
        self._send("off", code)

    async def async_acknowledge(self, code: str | None = None) -> None:
        """Acknowledge the alarms."""
        self._send("quit", code)

    async def async_arm_now(self, motion_detection: bool, code: str | None = None) -> None:
        """Arm without the delay set in Loxone."""
        if not motion_detection:
            self._refuse_motion_detection()
        self._send("on", code)

    async def async_set_motion_detection(self, enabled: bool, code: str | None = None) -> None:
        self._refuse_motion_detection()

    def _refuse_motion_detection(self) -> None:
        raise ServiceValidationError(
            f"{self.entity_id} is a central object and cannot change the motion detection, use the single alarms"
        )

    def _extra_attributes(self) -> dict[str, Any]:
        return {"members": [{"uuid": m.uuid, "name": m.name, "state": m.state} for m in self.members]}
