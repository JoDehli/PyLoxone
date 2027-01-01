# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""
Loxone Cover

For more details about this component, please refer to the documentation at
https://github.com/JoDehli/PyLoxone
"""

import logging
import random
from typing import Any

from homeassistant.components.cover import (ATTR_POSITION, ATTR_TILT_POSITION,
                                            CoverDeviceClass, CoverEntity,
                                            CoverEntityFeature)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_platform
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import ConfigType, DiscoveryInfoType

from homeassistant.const import Platform
import voluptuous as vol
from homeassistant.exceptions import ServiceValidationError
from .const import (SENDDOMAIN, SERVICE_DISABLE_SUN_AUTOMATION,
                    SERVICE_ENABLE_SUN_AUTOMATION, SERVICE_GATE_PARTIALLY_OPEN,
                    SERVICE_QUICK_SHADE, SERVICE_WINDOW_SLIGHTLY_OPEN,
                    SUPPORT_GATE_PARTIALLY_OPEN, SUPPORT_QUICK_SHADE,
                    SUPPORT_SLIGHTLY_OPEN, SUPPORT_SUN_AUTOMATION)
from .controls import SetupContext, build_control_entities
from .controls.base import ControlEntity
from .helpers import map_range
from .miniserver import get_miniserver_from_hass

_LOGGER = logging.getLogger(__name__)

NEW_COVERS = "covers"


async def _async_step_cover(entity, call) -> None:
    """Like the "up" and "down" buttons of the Loxone web interface.

    A tap sends "pulse"; holding the button sends "start" and, on release, "stop".
    """
    if not hasattr(entity, "step"):
        raise ServiceValidationError(f"{entity.entity_id} cannot be moved step by step")
    entity.step(call.data["direction"], call.data.get("action", "pulse"))


async def async_setup_platform(
    hass: HomeAssistant,
    config: ConfigType,
    async_add_entities: AddEntitiesCallback,
    discovery_info: DiscoveryInfoType | None = None,
) -> None:
    """Set up the Loxone covers."""
    return True


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set Loxone covers."""
    miniserver = get_miniserver_from_hass(hass, config_entry)
    loxconfig = miniserver.lox_config.json
    entities = []

    @callback
    def async_add_covers(_):
        async_add_entities(_)

    miniserver.listeners.append(
        async_dispatcher_connect(
            hass, miniserver.async_signal_new_device(NEW_COVERS), async_add_entities
        )
    )
    entities.extend(
        build_control_entities(
            Platform.COVER,
            SetupContext(hass, config_entry, miniserver, loxconfig, async_add_entities),
        )
    )
    async_add_entities(entities)

    platform = entity_platform.async_get_current_platform()
    platform.async_register_entity_service(
        SERVICE_ENABLE_SUN_AUTOMATION, {}, "enable_sun_automation"
    )

    platform.async_register_entity_service(
        SERVICE_DISABLE_SUN_AUTOMATION,
        {},
        "disable_sun_automation",
    )

    platform.async_register_entity_service(
        SERVICE_QUICK_SHADE,
        {},
        "quick_shade",
    )

    platform.async_register_entity_service(
        "step_cover",
        {
            vol.Required("direction"): vol.In(["open", "close"]),
            vol.Optional("action", default="pulse"): vol.In(["pulse", "start", "stop"]),
        },
        _async_step_cover,
    )

    # Only Window entities advertise SUPPORT_SLIGHTLY_OPEN, so the service
    # rejects Gates and Jalousies instead of failing on a missing method.
    platform.async_register_entity_service(
        SERVICE_WINDOW_SLIGHTLY_OPEN,
        {},
        "slightly_open",
        [SUPPORT_SLIGHTLY_OPEN],
    )

    # Only Gates on a Miniserver that knows the command advertise this one.
    platform.async_register_entity_service(
        SERVICE_GATE_PARTIALLY_OPEN,
        {},
        "partially_open",
        [SUPPORT_GATE_PARTIALLY_OPEN],
    )


def _safety_reason(safety: int | None) -> str | None:
    """What ``safetyActive`` stands for.

    The structure file does not explain the number. In the Loxone app bit 0 is
    the stop shown as wind alarm and bit 1 an open door or window.
    """
    if not safety:
        return None
    if safety & 1:
        return "wind"
    return "door_window" if safety & 2 else None


class LoxoneGate(ControlEntity, CoverEntity):
    """Loxone Gate"""

    _attr_translation_key = "gate"

    def __init__(self, control: dict, hass: HomeAssistant, partially_open: bool = False):
        super().__init__(control)
        self._can_open_partially = partially_open
        self.hass = hass
        self.states = control.get("states") or {}
        self._position_uuid = self.states.get("position")
        self._state_uuid = self.states.get("active")
        self._position = None
        self._is_opening = False
        self._is_closing = False
        # Attribute -> state: the Miniserver blocks opening or closing.
        self._prevent_uuids = {
            attribute: self.states[state]
            for attribute, state in (("prevent_open", "preventOpen"), ("prevent_close", "preventClose"))
            if self.states.get(state)
        }
        self._prevent = dict.fromkeys(self._prevent_uuids)

        # Unknown until the first position event arrives.
        self._closed = None

    @property
    def supported_features(self):
        """Flag supported features."""
        features = (
            CoverEntityFeature.OPEN | CoverEntityFeature.CLOSE | CoverEntityFeature.STOP
        )
        if self._can_open_partially:
            features |= SUPPORT_GATE_PARTIALLY_OPEN
        return features

    @property
    def should_poll(self):
        """No polling needed for a demo cover."""
        return False

    @property
    def device_class(self):
        """Return the class of this device, from component DEVICE_CLASSES."""
        if self.animation == 0:
            return CoverDeviceClass.GARAGE
        elif self.animation in [1, 2, 3]:
            return CoverDeviceClass.GATE
        elif self.animation in [4, 5]:
            return CoverDeviceClass.DOOR
        return CoverDeviceClass.GATE

    @property
    def animation(self):
        # Missing in some structure files.
        return self.details.get("animation")

    @property
    def current_cover_position(self):
        """Return the current position of the cover."""
        return self._position

    @property
    def is_closed(self):
        """Return if the cover is closed."""
        return self._closed

    @property
    def is_closing(self):
        """Return if the cover is closing."""
        return self._is_closing

    @property
    def is_opening(self):
        """Return if the cover is opening."""
        return self._is_opening

    def open_cover(self, **kwargs):
        """Open the cover."""
        if self._position == 100.0:
            return
        self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="open"))
        self.schedule_update_ha_state()

    def close_cover(self, **kwargs):
        """Close the cover."""
        if self._position == 0:
            return
        self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="close"))
        self.schedule_update_ha_state()

    def stop_cover(self, **kwargs):
        """Stop the cover.

        Spec (Structure File, Gate): the unversioned `stop` command stops a
        moving gate. The previous heuristic sent `open`/`close` depending on
        the movement direction, which parked the gate at the opposite end
        position instead of stopping in between.
        """
        self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="stop"))
        self.schedule_update_ha_state()

    def partially_open(self, **kwargs: Any) -> None:
        """Move the gate to its partially open position.

        The structure file writes ``PartiallyOpen``; this is the spelling the
        Loxone web interface sends.
        """
        self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="partiallyOpen"))

    async def event_handler(self, event):
        position_uuid = self.states.get("position")
        if (
            (position_uuid and position_uuid in event.data)
            or self._state_uuid in event.data
            or any(uuid in event.data for uuid in self._prevent_uuids.values())
        ):
            for attribute, uuid in self._prevent_uuids.items():
                if uuid in event.data:
                    self._prevent[attribute] = bool(event.data[uuid])

            if position_uuid and position_uuid in event.data:
                self._position = float(event.data[position_uuid]) * 100.0
                if self._position == 0:
                    self._closed = True
                else:
                    self._closed = False

            if self._state_uuid in event.data:
                self._is_closing = False
                self._is_opening = False

                if event.data[self._state_uuid] == -1:
                    self._is_closing = True
                elif event.data[self._state_uuid] == 1:
                    self._is_opening = True
            self.schedule_update_ha_state()

    @property
    def extra_state_attributes(self):
        """Return device specific state attributes.

        Implemented by platform classes.
        """
        return {
            **self._attr_extra_state_attributes,
            "device_type": self.type,
            **self._prevent,
        }


# Structure File, Window, state "type" (since Miniserver 15.3):
# window type for the visualisation.
WINDOW_TYPES = {
    0: "tilt_top",
    1: "tilt_bottom",
    2: "tilt_left",
    3: "tilt_right",
    4: "sliding_left",
    5: "sliding_right",
}


def _window_type(raw: object) -> str | None:
    """Map a raw Loxone window type (state or details.type) to its name."""
    try:
        return WINDOW_TYPES.get(int(float(raw)))
    except (TypeError, ValueError):
        return None


class LoxoneWindow(ControlEntity, CoverEntity):
    _attr_translation_key = "window"
    # pylint: disable=no-self-use
    def __init__(self, control: dict, hass: HomeAssistant):
        super().__init__(control)
        self.hass = hass
        self.states = control.get("states") or {}
        self._position = None
        self._target_position = None
        # Unknown until the first position event arrives.
        self._closed = None
        self._direction = 0
        self._locked_reason = None
        # Real structures often carry the type only in details.type, without
        # the "type" state; the state (when present) overrides it.
        self._window_type = _window_type((getattr(self, "details", None) or {}).get("type"))

    async def event_handler(self, e):
        position_uuid = self.states.get("position")
        direction_uuid = self.states.get("direction")
        # Optional since Miniserver 11.3 - pre-11.3 structures omit it:
        target_uuid = self.states.get("targetPosition")
        # Text state: name of the input connected to "WP" while blocked.
        locked_uuid = self.states.get("lockedReason")
        # Optional since Miniserver 15.3:
        type_uuid = self.states.get("type")
        if any(
            uuid and uuid in e.data
            for uuid in (
                position_uuid,
                direction_uuid,
                target_uuid,
                locked_uuid,
                type_uuid,
            )
        ):
            if position_uuid and position_uuid in e.data:
                self._position = float(e.data[position_uuid]) * 100.0
                self._closed = self._position == 0

            if direction_uuid and direction_uuid in e.data:
                self._direction = e.data[direction_uuid]

            if target_uuid and target_uuid in e.data:
                target_position_loxone = float(e.data[target_uuid]) * 100.0
                self._target_position = target_position_loxone

            if locked_uuid and locked_uuid in e.data:
                reason = e.data[locked_uuid]
                self._locked_reason = str(reason) if reason else None

            if type_uuid and type_uuid in e.data:
                self._window_type = _window_type(e.data[type_uuid])

            self.schedule_update_ha_state()

    @property
    def supported_features(self):
        """Flag supported features.

        Spec (Structure File, Window): fullopen, fullclose, moveToPosition
        and slightlyOpen are unversioned; stop exists since 11.3 and has a
        fallback for older structures (see stop_cover).
        """
        return (
            CoverEntityFeature.OPEN
            | CoverEntityFeature.CLOSE
            | CoverEntityFeature.STOP
            | CoverEntityFeature.SET_POSITION
            | SUPPORT_SLIGHTLY_OPEN
        )

    @property
    def current_cover_position(self):
        """Return current position of cover.

        None is unknown, 0 is closed, 100 is fully open.
        """
        return self._position

    @property
    def target_position(self):
        return self._target_position

    @property
    def locked_reason(self):
        """Why the window is blocked (input on "WP"), None if not blocked."""
        return self._locked_reason

    @property
    def window_type(self):
        """Window type for the visualisation (MS >= 15.3), None if unknown."""
        return self._window_type

    @property
    def extra_state_attributes(self):
        """
        Return device specific state attributes.
        Implemented by platform classes.
        """
        device_att = {
            **self._attr_extra_state_attributes,
            "device_type": self.type,
            "target_position": self.target_position,
            # Blocked by the input "WP" or locked as a control.
            "locked": self._locked_reason is not None or bool(self._control_locked),
            "locked_reason": self._locked_reason or self._control_lock_reason,
            "window_type": self._window_type,
        }
        return device_att

    @property
    def device_class(self):
        """Return the class of this device, from component DEVICE_CLASSES."""
        return CoverDeviceClass.WINDOW

    @property
    def is_closing(self):
        """Return if the cover is closing."""
        if self._direction == -1:
            return True
        return False

    @property
    def is_opening(self):
        """Return if the cover is opening."""
        if self._direction == 1:
            return True
        return False

    @property
    def is_closed(self):
        return self._closed

    def open_cover(self, **kwargs: Any) -> None:
        self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="fullopen"))

    def close_cover(self, **kwargs: Any) -> None:
        self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="fullclose"))

    def stop_cover(self, **kwargs):
        """Stop the cover movement.

        Spec (Structure File, Window): an explicit `stop` command exists
        since Miniserver 11.3. Every structure carrying a `targetPosition`
        state is treated as >= 11.3 and gets the real stop; older
        structures keep the previous fullopen/fullclose heuristic, which
        was the only behaviour before.
        """
        if self.states.get("targetPosition") is not None or getattr(
            self, "_target_position", None
        ) is not None:
            # targetPosition exists -> MS >= 11.3 -> 'stop' is available
            self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="stop"))
            self.schedule_update_ha_state()
            return
        # Fallback (MS < 11.3, no targetPosition state): old heuristic
        if self.is_closing:
            self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="fullopen"))
        elif self.is_opening:
            self.hass.bus.fire(
                SENDDOMAIN, dict(uuid=self.uuidAction, value="fullclose")
            )

    def set_cover_position(self, **kwargs):
        """Return the current tilt position of the cover."""
        position = kwargs.get(ATTR_POSITION)
        self.hass.bus.fire(
            SENDDOMAIN,
            dict(uuid=self.uuidAction, value="moveToPosition/{}".format(position)),
        )

    def step(self, direction: str, action: str = "pulse") -> None:
        """A tap starts and stops at once."""
        states = {"pulse": ("on", "off"), "start": ("on",), "stop": ("off",)}[action]
        for state in states:
            self.hass.bus.fire(
                SENDDOMAIN, dict(uuid=self.uuidAction, value=f"{direction}/{state}")
            )

    def slightly_open(self, **kwargs: Any) -> None:
        """Move the window to its partially open position (spec: slightlyOpen/)."""
        self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="slightlyOpen/"))


class LoxoneJalousie(ControlEntity, CoverEntity):
    """Loxone Jalousie"""

    _attr_translation_key = "jalousie"
    # pylint: disable=no-self-use
    def __init__(self, control: dict, hass: HomeAssistant):
        super().__init__(control)
        self.hass = hass
        self.states = control.get("states") or {}

        # Automatic (sun automation) states per the structure file spec:
        # "autoActive" and "infoText". The previously read "autoState" /
        # "autoInfoText" are not in the spec and only kept as fallback, so
        # the sun automation no longer shows "off" for every blind.
        self._auto_state_uuid = self.states.get("autoActive") or self.states.get(
            "autoState"
        )
        self._auto_text_uuid = self.states.get("infoText") or self.states.get(
            "autoInfoText"
        )
        # Unknown until the first position event arrives.
        self._position = None
        self._position_loxone = -1
        self._tilt_position_loxone = 1
        self._target_position = None
        self._set_position = None
        self._set_tilt_position = None
        self._tilt_position = None
        self._requested_closing = True
        self._unsub_listener_cover = None
        self._unsub_listener_cover_tilt = None
        self._is_opening = False
        self._is_closing = False
        self._animation = 0
        self._is_automatic = False
        self._auto_text = ""
        self._auto_state = 0
        # Only automatic blinds have these states. None until a value arrives.
        self._lock_states: dict[str, int | None] = {
            name: None
            for name in ("locked", "safetyActive", "autoAllowed", "deviceState")
            if self.states.get(name)
        }

        if "isAutomatic" in self.details:
            self._is_automatic = self.details["isAutomatic"]
        if "animation" in self.details:
            self._animation = self.details["animation"]

        self._closed = None

    @property
    def supported_features(self):
        """Flag supported features."""
        # SET_POSITION does not depend on a received position: HomeKit picks
        # the accessory type from the features it sees at startup.
        supported_features = (
            CoverEntityFeature.OPEN
            | CoverEntityFeature.CLOSE
            | CoverEntityFeature.STOP
            | CoverEntityFeature.SET_POSITION
        )

        if (
            self.states.get("shadePosition")
            and self.device_class == CoverDeviceClass.BLIND
        ):
            supported_features |= (
                CoverEntityFeature.OPEN_TILT
                | CoverEntityFeature.CLOSE_TILT
                | CoverEntityFeature.SET_TILT_POSITION
                | SUPPORT_QUICK_SHADE
            )

        if self._is_automatic:
            supported_features |= SUPPORT_SUN_AUTOMATION

        return supported_features

    async def event_handler(self, e):
        position_uuid = self.states.get("position")
        shade_uuid = self.states.get("shadePosition")
        up_uuid = self.states.get("up")
        down_uuid = self.states.get("down")
        # targetPosition only exists for automatic-capable Jalousies:
        target_uuid = self.states.get("targetPosition")
        lock_states = [name for name in self._lock_states if self.states[name] in e.data]
        if (
            lock_states
            or (position_uuid and position_uuid in e.data)
            or (shade_uuid and shade_uuid in e.data)
            or (up_uuid and up_uuid in e.data)
            or (down_uuid and down_uuid in e.data)
            or self._auto_text_uuid in e.data
            or self._auto_state_uuid in e.data
            or (self._is_automatic and target_uuid and target_uuid in e.data)
        ):
            if position_uuid and position_uuid in e.data:
                self._position_loxone = float(e.data[position_uuid]) * 100.0
                self._position = map_range(self._position_loxone, 0, 100, 100, 0)

                if self._position == 0:
                    self._closed = True
                else:
                    self._closed = False

            if shade_uuid and shade_uuid in e.data:
                self._tilt_position_loxone = (
                    float(e.data[shade_uuid]) * 100.0
                )
                self._tilt_position = map_range(
                    self._tilt_position_loxone, 0, 100, 100, 0
                )
            if self._is_automatic and target_uuid and target_uuid in e.data:
                target_position_loxone = (
                    float(e.data[target_uuid]) * 100.0
                )
                self._target_position = map_range(
                    target_position_loxone, 0, 100, 100, 0
                )

            if up_uuid and up_uuid in e.data:
                self._is_opening = e.data[up_uuid]

            if down_uuid and down_uuid in e.data:
                self._is_closing = e.data[down_uuid]

            if self._auto_text_uuid in e.data:
                self._auto_text = e.data[self._auto_text_uuid]

            if self._auto_state_uuid in e.data:
                self._auto_state = e.data[self._auto_state_uuid]

            for name in lock_states:
                self._lock_states[name] = int(float(e.data[self.states[name]]))

            self.schedule_update_ha_state()

    @property
    def should_poll(self):
        """No polling needed for a demo cover."""
        return False

    @property
    def current_cover_position(self):
        """Return the current position of the cover."""
        return self._position

    @property
    def current_cover_tilt_position(self):
        """Return the current tilt position of the cover."""
        if self.device_class == CoverDeviceClass.BLIND:
            return self._tilt_position
        return None

    @property
    def is_closed(self):
        """Return if the cover is closed."""
        return self._closed

    @property
    def is_closing(self):
        """Return if the cover is closing."""
        return self._is_closing

    @property
    def is_opening(self):
        """Return if the cover is opening."""
        return self._is_opening

    @property
    def target_position(self):
        return self._target_position

    @property
    def device_class(self) -> CoverDeviceClass | None:
        """Return the class of this device, from component DEVICE_CLASSES."""
        if self.animation == 0:
            return CoverDeviceClass.BLIND
        if self.animation == 1:
            return CoverDeviceClass.SHUTTER
        elif self.animation in [2, 4, 5]:
            return CoverDeviceClass.CURTAIN
        elif self.animation == 3:
            return (
                CoverDeviceClass.SHUTTER
            )  # not supported in newer versions (Schlotterer Retrolux)
        elif self.animation == 6:
            return CoverDeviceClass.AWNING
        return None

    @property
    def animation(self):
        # Missing in some structure files.
        return self.details.get("animation")

    @property
    def is_automatic(self):
        return self._is_automatic

    @property
    def auto(self):
        if self._is_automatic and self._auto_state:
            return STATE_ON
        else:
            return STATE_OFF

    @property
    def is_sun_automation_enabled(self) -> bool | None:
        """Return if sun automation is enabled"""
        return self.auto

    @property
    def shade_postion_as_text(self):
        """Returns shade postionn as text"""
        if (
            self.current_cover_tilt_position == 100
            and self.current_cover_position is not None
            and self.current_cover_position < 10
        ):
            return "shading_on"
        else:
            return "shading_off"

    def _lock_attributes(self) -> dict[str, Any]:
        """Lock and safety shutdown, only what the blind has."""
        attributes: dict[str, Any] = {}
        own_lock = self._lock_states.get("locked")
        safety = self._lock_states.get("safetyActive")
        if "locked" in self._lock_states or "safetyActive" in self._lock_states:
            # infoText tells what caused the own lock or the safety shutdown.
            info = self._auto_text if own_lock or safety else None
            if "locked" in self._lock_states:
                attributes["locked"] = (
                    True
                    if own_lock or self._control_locked
                    else None if own_lock is None else False
                )
            attributes["locked_reason"] = self._control_lock_reason or info or None
        if "safetyActive" in self._lock_states:
            attributes["safety_active"] = None if safety is None else bool(safety)
            attributes["safety_reason"] = _safety_reason(safety)
        if "autoAllowed" in self._lock_states:
            allowed = self._lock_states["autoAllowed"]
            attributes["automatic_allowed"] = None if allowed is None else bool(allowed)
        # 0 = no device, 1 = offline, 2 = online
        if (device := self._lock_states.get("deviceState")) in (1, 2):
            attributes["device_online"] = device == 2
        return attributes

    @property
    def extra_state_attributes(self):
        """
        Return device specific state attributes.
        Implemented by platform classes.
        """
        device_att = {
            **self._attr_extra_state_attributes,
            "device_type": self.type,
            "current_position": self.current_cover_position,
            "current_shade_mode": self.shade_postion_as_text,
            "current_position_loxone_style": round(self._position_loxone, 0),
            **self._lock_attributes(),
        }

        if self._is_automatic:
            device_att.update(
                {
                    "automatic_text": self._auto_text,
                    "auto_state": self.auto,
                    "is_sun_automation_enabled": self.is_sun_automation_enabled,
                    "target_position": self.target_position,
                }
            )

        return device_att

    def close_cover(self, **kwargs):
        """Close the cover."""
        if self._position == 0:
            return

        self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="FullDown"))
        self.schedule_update_ha_state()

    def open_cover(self, **kwargs):
        """Open the cover."""
        if self._position == 100.0:
            return
        self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="FullUp"))
        self.schedule_update_ha_state()

    def stop_cover(self, **kwargs):
        """Stop the cover."""
        self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="stop"))

    def set_cover_position(self, **kwargs):
        """Return the current tilt position of the cover."""
        position = kwargs.get(ATTR_POSITION)
        mapped_pos = map_range(position, 0, 100, 100, 0)
        self.hass.bus.fire(
            SENDDOMAIN, dict(uuid=self.uuidAction, value=f"manualPosition/{mapped_pos}")
        )

    def open_cover_tilt(self, **kwargs):
        """Close the cover tilt."""
        position = 0.0 + random.uniform(0.000000001, 0.00900000)
        self.hass.bus.fire(
            SENDDOMAIN, dict(uuid=self.uuidAction, value=f"manualLamelle/{position}")
        )

    def stop_cover_tilt(self, **kwargs):
        """Stop the cover."""
        self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="stop"))

    def close_cover_tilt(self, **kwargs):
        """Close the cover tilt."""
        position = 100.0 + random.uniform(0.000000001, 0.00900000)
        self.hass.bus.fire(
            SENDDOMAIN, dict(uuid=self.uuidAction, value=f"manualLamelle/{position}")
        )

    def set_cover_tilt_position(self, **kwargs):
        """Move the cover tilt to a specific position."""
        tilt_position = kwargs.get(ATTR_TILT_POSITION)
        mapped_pos = map_range(tilt_position, 0, 100, 100, 0)
        position = mapped_pos + random.uniform(0.000000001, 0.00900000)
        self.hass.bus.fire(
            SENDDOMAIN, dict(uuid=self.uuidAction, value=f"manualLamelle/{position}")
        )

    def enable_sun_automation(self, **kwargs):
        """Set sun automation."""
        self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="auto"))

    def disable_sun_automation(self, **kwargs):
        """Set sun automation."""
        self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="NoAuto"))

    def step(self, direction: str, action: str = "pulse") -> None:
        """The "up" (open) or "down" (close) input: pulse, on or off."""
        way = "up" if direction == "open" else "down"
        off = "UpOff" if way == "up" else "DownOff"
        command = {"pulse": f"{way}/pulse", "start": way, "stop": off}[action]
        self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value=command))

    def quick_shade(self, **kwargs: Any) -> None:
        """Set sun automation."""
        self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="shade"))
