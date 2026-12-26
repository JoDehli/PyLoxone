"""Intercom Gen 2 (``IntercomV2``) sensors and controls (#466).

Ringing, bell mute, dismissal, the configured outputs and voice replies,
and diagnostics. Everything goes through the Miniserver connection; no
camera, no separate Intercom token.

Ported from PR #542 by jpulik (https://github.com/JoDehli/PyLoxone/pull/542).
"""

from __future__ import annotations

import asyncio
import json
import logging

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.components.button import ButtonEntity
from homeassistant.components.number import NumberMode, RestoreNumber
from homeassistant.components.select import SelectEntity
from homeassistant.components.text import TextEntity
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.components.switch import SwitchEntity
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import Entity, EntityCategory

from .. import connection_state_signal, intercom_state_signal
from ..const import DOMAIN
from ..helpers import parse_control_lock
from .device import intercom_devices

_LOGGER = logging.getLogger(__name__)
COMMAND_TIMEOUT = 10
MAX_REPLIES = 32
# Spec (Structure File, IntercomV2): state ``deviceState``.
DEVICE_STATES = {0: "unknown", 1: "online", 2: "rebooting", 3: "initializing"}
# Spec: ``details.deviceType`` 0 = Custom/Unknown, 1 = Intercom.
DEVICE_TYPES = {0: "custom", 1: "intercom"}
# Structure file, "Locking controls": ``jLocked`` ``locked`` 1 = by the visualisation, 2 = by logic.
LOCKED_BY = {1: "visualisation", 2: "logic"}


def binary_value(value):
    """Return True/False for a 0/1 state, None for anything else."""
    if value in (0, "0", "0.0", False):
        return False
    if value in (1, "1", "1.0", True):
        return True
    return None


def device_state(value):
    """Return the ``deviceState`` number, None if it is not a known one."""
    if isinstance(value, bool):
        return None
    for number in DEVICE_STATES:
        if value in (number, str(number), f"{number}.0"):
            return number
    return None


def voice_replies(value):
    """Parse the ``answers`` state into a list of texts, keeping the slots.

    An empty or ``null`` slot stays as ``""`` so the index of the other
    replies (the argument of ``playTts``) does not move. Anything that is
    not a list of texts yields ``[]``.
    """
    if isinstance(value, str):
        if len(value) > 65536:
            return []
        try:
            value = json.loads(value)
        except (ValueError, RecursionError):
            return []
    if not isinstance(value, list):
        return []
    if any(text is not None and not isinstance(text, str) for text in value[:MAX_REPLIES]):
        return []
    return [text if isinstance(text, str) else "" for text in value[:MAX_REPLIES]]


class IntercomEntity(Entity):
    """Base: follows the states of one Intercom of the owning config entry."""

    _attr_should_poll = False
    _attr_has_entity_name = True

    def __init__(self, device, key, name, state_key=None):
        super().__init__()
        self.device = device
        self._state_key = state_key
        self._values = {}
        self._attr_unique_id = f"{device.key}-{key}"
        self._attr_name = name
        self._attr_extra_state_attributes = {
            "uuid": device.action_uuid,
            "platform": DOMAIN,
            "device_type": "IntercomV2",
            "room": device.room,
            "category": device.category,
        }

    @property
    def value(self):
        return self._values.get(self.device.states.get(self._state_key))

    @property
    def available(self):
        return self.device.coordinator.connection_available

    @property
    def device_info(self):
        firmware = self._values.get(self.device.states.get("version"))
        return self.device.device_info(self.hass, firmware if isinstance(firmware, str) else None)

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        entry_id = self.device.entry.entry_id
        self.async_on_remove(
            async_dispatcher_connect(self.hass, intercom_state_signal(entry_id), self._handle_states)
        )
        self.async_on_remove(
            async_dispatcher_connect(self.hass, connection_state_signal(entry_id), self._connection_changed)
        )
        # Values that arrived before this entity was added (e.g. one that
        # is enabled later, or a reply button discovered from a state).
        self._handle_states(self.device.coordinator.intercom_state_values)

    @callback
    def _connection_changed(self):
        if not self.device.coordinator.connection_available:
            self._values.clear()
            self._updated()
        self.async_write_ha_state()

    @callback
    def _handle_states(self, states):
        updates = {uuid: states[uuid] for uuid in self.device.states.values() if uuid in states}
        if not updates:
            return
        self._values.update(updates)
        self._updated()
        firmware = updates.get(self.device.states.get("version"))
        if isinstance(firmware, str) and firmware:
            registry = dr.async_get(self.hass)
            device = registry.async_get_device_by_identifier(
                (DOMAIN, self.device.key), self.device.entry.entry_id
            )
            if device is not None and device.sw_version != firmware:
                registry.async_update_device(device.id, sw_version=firmware)
        self.async_write_ha_state()

    @callback
    def _updated(self):
        """Update derived attributes after a state push."""


class IntercomRinging(IntercomEntity, BinarySensorEntity):
    """The bell's ringing state (spec: ``bell``, 1 = ringing)."""

    _attr_icon = "mdi:bell-ring"

    def __init__(self, device):
        super().__init__(device, "ringing", "Ringing", "bell")

    @property
    def is_on(self):
        return binary_value(self.value)

    @property
    def available(self):
        return super().available and self.is_on is not None


class IntercomOnline(IntercomEntity, BinarySensorEntity):
    """On while the Intercom reports ``deviceState`` 1 (ok)."""

    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, device):
        super().__init__(device, "online", "Online", "deviceState")

    @property
    def is_on(self):
        state = device_state(self.value)
        return state == 1 if state is not None else None

    @property
    def available(self):
        return super().available and self.is_on is not None


class IntercomDeviceStatus(IntercomEntity, SensorEntity):
    """The ``deviceState`` as unknown / online / rebooting / initializing."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = list(DEVICE_STATES.values())
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, device):
        super().__init__(device, "device_state", "Device status", "deviceState")

    @property
    def native_value(self):
        return DEVICE_STATES.get(device_state(self.value))


class IntercomFirmware(IntercomEntity, SensorEntity):
    """The Intercom's firmware version; disabled by default."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_entity_registry_enabled_default = False
    _attr_icon = "mdi:chip"

    def __init__(self, device):
        super().__init__(device, "firmware", "Firmware", "version")

    @property
    def native_value(self):
        return self.value if isinstance(self.value, str) and self.value else None


class IntercomDetail(IntercomEntity, SensorEntity):
    """A value of the control's ``details`` (diagnostic; fixed until the
    structure changes)."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, device, key, name, value, *, icon=None, enabled=True):
        super().__init__(device, key, name)
        self._attr_native_value = value
        self._attr_icon = icon
        self._attr_entity_registry_enabled_default = enabled


class IntercomDeviceType(IntercomDetail):
    """``details.deviceType``: custom (0) or intercom (1)."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = list(DEVICE_TYPES.values())

    def __init__(self, device):
        raw = device.details.get("deviceType")
        number = device_state(raw) if raw is not None else None
        super().__init__(device, "device_type", "Device type", DEVICE_TYPES.get(number), icon="mdi:doorbell-video")


class IntercomAddress(IntercomEntity, SensorEntity):
    """``address``: the resolved IP address of the Intercom."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:ip-network"

    def __init__(self, device):
        super().__init__(device, "address", "IP address", "address")

    @property
    def native_value(self):
        return self.value if isinstance(self.value, str) and self.value else None


class IntercomLocked(IntercomEntity, BinarySensorEntity):
    """``jLocked``: on while the control is locked (by the visualisation or
    by logic); then the Intercom's controls are unavailable."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:lock"

    def __init__(self, device):
        super().__init__(device, "locked", "Locked", "jLocked")

    @property
    def is_on(self):
        if self.device.states.get("jLocked") not in self._values:
            return None
        return parse_control_lock(self.value)[0] != 0

    @property
    def extra_state_attributes(self):
        locked, reason = parse_control_lock(self.value)
        return {**self._attr_extra_state_attributes, "locked_by": LOCKED_BY.get(locked), "reason": reason or None}


class IntercomVideoSettings(IntercomEntity, SensorEntity):
    """``videoSettingsIntern`` / ``Extern`` as text, e.g. "15 fps, 720p";
    disabled by default (the selects set them)."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_entity_registry_enabled_default = False
    _attr_icon = "mdi:video-box"

    def __init__(self, device, internal):
        where = "internal" if internal else "external"
        super().__init__(device, f"{where}-video", f"{where.capitalize()} video settings",
                         "videoSettingsIntern" if internal else "videoSettingsExtern")

    def _part(self, part):
        number = video_setting(self.value, part)
        return None if number is None else video_options(self.device, part).get(number, str(number))

    @property
    def native_value(self):
        framerate, resolution = self._part("framerate"), self._part("resolution")
        return None if framerate is None else f"{framerate}, {resolution}"

    @property
    def extra_state_attributes(self):
        return {**self._attr_extra_state_attributes, "framerate": video_setting(self.value, "framerate"),
                "resolution": video_setting(self.value, "resolution")}


class IntercomActor(IntercomEntity):
    """Base of the entities that send a command; unavailable while locked."""

    @property
    def available(self):
        if not super().available:
            return False
        if uuid := self.device.states.get("jLocked"):
            # Structure file, "Locking controls": "" or {"locked": 0} is
            # not locked. Anything unreadable counts as locked here, so a
            # parse problem never sends a command to a locked control.
            value = self._values.get(uuid)
            if value == "":
                return True
            if isinstance(value, str):
                if len(value) > 4096:
                    return False
                try:
                    value = json.loads(value)
                except (ValueError, RecursionError):
                    return False
            return isinstance(value, dict) and value.get("locked") == 0 and not value.get("reason")
        return True

    async def _command(self, command, uuid=None):
        if not self.available:
            raise HomeAssistantError("Intercom control is unavailable or locked")
        try:
            async with asyncio.timeout(COMMAND_TIMEOUT):
                await self.device.coordinator.api.send_websocket_command(uuid or self.device.action_uuid, command)
        except Exception as error:
            # The error text may carry connection details; log the type only.
            _LOGGER.warning("Intercom command failed (%s)", type(error).__name__)
            raise HomeAssistantError("Could not send the Intercom command") from None


class IntercomMute(IntercomActor, SwitchEntity):
    """Mute the bell (``mute/1`` / ``mute/0``); the state follows ``muted``."""

    _attr_icon = "mdi:bell-off"

    def __init__(self, device):
        super().__init__(device, "mute", "Mute doorbell", "muted")

    @property
    def is_on(self):
        return binary_value(self.value)

    @property
    def available(self):
        return super().available and self.is_on is not None

    async def async_turn_on(self, **kwargs):
        await self._command("mute/1")

    async def async_turn_off(self, **kwargs):
        await self._command("mute/0")


class IntercomActionButton(IntercomActor, ButtonEntity):
    """A button that sends one command to the Intercom or one of its outputs."""

    _attr_icon = "mdi:gesture-tap-button"

    def __init__(self, device, key, name, command, target=None):
        super().__init__(device, key, name)
        self._command_value = command
        self._target = target

    async def async_press(self):
        await self._command(self._command_value, self._target)


class IntercomReply(IntercomActionButton):
    """Play the voice reply of one slot (``playTts/{idx}``)."""

    _attr_icon = "mdi:account-voice"

    def __init__(self, device, index):
        super().__init__(device, f"reply_{index}", f"Play reply {index + 1}", f"playTts/{index}")
        self._index = index
        self._state_key = "answers"

    @property
    def available(self):
        replies = voice_replies(self.value)
        online_uuid = self.device.states.get("deviceState")
        online = not online_uuid or device_state(self._values.get(online_uuid)) == 1
        return super().available and online and self._index < len(replies) and bool(replies[self._index])

    @callback
    def _updated(self):
        replies = voice_replies(self.value)
        self._attr_extra_state_attributes["message"] = replies[self._index] if self._index < len(replies) else None


REPLY_SEPARATOR = " | "


class IntercomReplies(IntercomActor, TextEntity):
    """All voice replies, separated by " | " (``setAnswers/{a0}/{a1}/...``).

    The spec allows no empty reply between two others, so empty parts are
    dropped; a "/" would split a reply and is refused.
    """

    _attr_icon = "mdi:account-voice"
    _attr_entity_category = EntityCategory.CONFIG
    _attr_native_max = 255

    def __init__(self, device):
        super().__init__(device, "replies", "Voice replies", "answers")

    @property
    def native_value(self):
        return REPLY_SEPARATOR.join(text for text in voice_replies(self.value) if text)

    async def async_set_value(self, value):
        replies = [part.strip() for part in value.split("|") if part.strip()]
        if any("/" in reply for reply in replies):
            raise HomeAssistantError("A voice reply must not contain '/'")
        await self._command("setAnswers/" + "/".join(replies))


class IntercomBellPreview(IntercomActor, SwitchEntity):
    """Live video instead of a still image on bell (``bellPreviewMode``, ``setbellpreview/{0|1}``, 17.1)."""

    _attr_icon = "mdi:video"
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, device):
        super().__init__(device, "bell-preview", "Live video on bell", "bellPreviewMode")

    @property
    def is_on(self):
        return binary_value(self.value)

    async def async_turn_on(self, **kwargs):
        await self._command("setbellpreview/1")

    async def async_turn_off(self, **kwargs):
        await self._command("setbellpreview/0")


def video_setting(value, part):
    """``videoSettingsIntern`` / ``Extern``: bytes 0-1 the frame rate, bytes 2-3 the resolution."""
    try:
        number = int(float(value))
    except (TypeError, ValueError):
        return None
    return number & 0xFFFF if part == "framerate" else (number >> 16) & 0xFFFF


def video_options(device, part):
    """{id: name} of ``details.optionsFramerate`` / ``optionsResolution``."""
    raw = device.details.get("optionsFramerate" if part == "framerate" else "optionsResolution")
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except (ValueError, RecursionError):
            raw = None
    options = {}
    for item in raw if isinstance(raw, list) else []:
        if isinstance(item, dict) and isinstance(item.get("id"), (int, float)) and not isinstance(item.get("id"), bool):
            options[int(item["id"])] = str(item.get("name") or item["id"])
    return options


class IntercomVideoSetting(IntercomActor, SelectEntity):
    """Frame rate or resolution of the internal or external stream
    (``setframerate/{internal 1|0}/{id}``, ``setresolution/{internal 1|0}/{id}``)."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, device, internal, part):
        where = "internal" if internal else "external"
        label = "frame rate" if part == "framerate" else "resolution"
        super().__init__(device, f"{where}-{part}", f"{where.capitalize()} {label}",
                         "videoSettingsIntern" if internal else "videoSettingsExtern")
        self._internal = internal
        self._part = part
        self._options = video_options(device, part)
        self._attr_options = list(dict.fromkeys(self._options.values()))
        self._attr_icon = "mdi:filmstrip" if part == "framerate" else "mdi:video-high-definition"

    @property
    def current_option(self):
        return self._options.get(video_setting(self.value, self._part))

    async def async_select_option(self, option):
        for ident, name in self._options.items():
            if name == option:
                command = "setframerate" if self._part == "framerate" else "setresolution"
                await self._command(f"{command}/{1 if self._internal else 0}/{ident}")
                return
        raise HomeAssistantError(f"Unknown option {option!r}")


class IntercomBellImages(IntercomActor, RestoreNumber):
    """How many images are kept per bell (``setnumberbellimages/{n}``).

    The structure file has no state for it (``getnumberbellimages`` is a
    request), so it shows the last value set here.
    """

    _attr_icon = "mdi:image-multiple"
    _attr_entity_category = EntityCategory.CONFIG
    _attr_native_min_value = 0
    _attr_native_max_value = 100
    _attr_native_step = 1
    _attr_mode = NumberMode.BOX

    def __init__(self, device):
        super().__init__(device, "bell-images", "Bell images")
        self._attr_native_value = None

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        if (last := await self.async_get_last_number_data()) and last.native_value is not None:
            self._attr_native_value = last.native_value

    async def async_set_native_value(self, value):
        await self._command(f"setnumberbellimages/{int(value)}")
        self._attr_native_value = int(value)
        self.async_write_ha_state()


def _writable(device):
    return not device.control.get("isSecured")


def device_texts(device):
    return [IntercomReplies(device)] if _writable(device) and device.states.get("answers") else []


def device_selects(device):
    if not _writable(device):
        return []
    entities = []
    for internal, state in ((True, "videoSettingsIntern"), (False, "videoSettingsExtern")):
        if device.states.get(state):
            entities += [IntercomVideoSetting(device, internal, part) for part in ("framerate", "resolution")
                         if video_options(device, part)]
    return entities


def device_numbers(device):
    return [IntercomBellImages(device)] if _writable(device) else []


def _devices(hass, entry):
    return list(intercom_devices(hass.data[DOMAIN][entry.entry_id], entry))


def devices_by_action(hass, entry):
    """The Intercom devices, keyed by their control's uuidAction.

    Uses the same filters and de-duplication as the whole list, so a control that
    the list leaves out has no device here either. The first device per
    uuidAction wins.
    """
    devices = {}
    for device in _devices(hass, entry):
        devices.setdefault(device.action_uuid, device)
    return devices


def device_binary_sensors(device):
    entities = []
    if device.states.get("bell"):
        entities.append(IntercomRinging(device))
    if device.states.get("deviceState"):
        entities.append(IntercomOnline(device))
    if device.states.get("jLocked"):
        entities.append(IntercomLocked(device))
    return entities


def detail_sensors(device):
    """The control's details as diagnostic sensors (spec: deviceType,
    serialNo, deviceName, deviceUuid; real files write serialNr)."""
    details = device.details
    entities = []
    if "deviceType" in details:
        entities.append(IntercomDeviceType(device))
    if serial := details.get("serialNo") or details.get("serialNr"):
        entities.append(IntercomDetail(device, "serial_number", "Serial number", str(serial), icon="mdi:barcode"))
    if name := details.get("deviceName"):
        entities.append(IntercomDetail(device, "device_name", "Device name", str(name), icon="mdi:tag"))
    if uuid := details.get("deviceUuid"):
        entities.append(IntercomDetail(device, "device_uuid", "Device UUID", str(uuid), icon="mdi:identifier",
                                       enabled=False))
    return entities


def device_sensors(device):
    entities = []
    if device.states.get("deviceState"):
        entities.append(IntercomDeviceStatus(device))
    if device.states.get("version"):
        entities.append(IntercomFirmware(device))
    if device.states.get("address"):
        entities.append(IntercomAddress(device))
    for internal, state in ((True, "videoSettingsIntern"), (False, "videoSettingsExtern")):
        if device.states.get(state):
            entities.append(IntercomVideoSettings(device, internal))
    return entities + detail_sensors(device)


def device_switches(device):
    entities = []
    if device.states.get("muted") and not device.control.get("isSecured"):
        entities.append(IntercomMute(device))
    if device.states.get("bellPreviewMode") and _writable(device):
        entities.append(IntercomBellPreview(device))
    return entities


def device_buttons(hass, device, async_add_entities):
    """The dismiss and output buttons of one Intercom; its reply buttons are added
    as they appear.

    The voice replies are only known from the ``answers`` state, so their
    buttons are created when that state arrives. A secured Intercom or
    output gets no button: its command needs the visualisation password
    (service ``loxone.event_secured_websocket_command``).
    """
    entry = device.entry
    devices = [] if device.control.get("isSecured") else [device]
    entities = []
    created = set()
    for device in devices:
        if device.states.get("bell"):
            button = IntercomActionButton(device, "dismiss", "Dismiss ringing", "answer")
            button._attr_icon = "mdi:bell-cancel"
            entities.append(button)
        sub_controls = device.control.get("subControls")
        for key, sub in (sub_controls if isinstance(sub_controls, dict) else {}).items():
            if not isinstance(sub, dict) or sub.get("type") not in {"Pushbutton", "IntercomSubControl"}:
                continue
            if sub.get("isSecured"):
                _LOGGER.info("Skipping a secured Intercom output; use the secured command service")
                continue
            uuid = sub.get("uuidAction") or key
            if not isinstance(uuid, str) or not uuid or (device.key, uuid) in created:
                continue
            created.add((device.key, uuid))
            entities.append(IntercomActionButton(device, f"{uuid}-output", sub.get("name") or "Output", "pulse", uuid))

    def new_replies(states):
        replies = []
        for device in devices:
            uuid = device.states.get("answers")
            if not uuid or uuid not in states:
                continue
            for index, text in enumerate(voice_replies(states[uuid])):
                identity = device.key, index
                if text and identity not in created:
                    created.add(identity)
                    replies.append(IntercomReply(device, index))
        return replies

    @callback
    def discover_replies(states):
        if replies := new_replies(states):
            async_add_entities(replies)

    if devices:
        entry.async_on_unload(async_dispatcher_connect(hass, intercom_state_signal(entry.entry_id), discover_replies))
        entities.extend(new_replies(devices[0].coordinator.intercom_state_values))
    return entities
