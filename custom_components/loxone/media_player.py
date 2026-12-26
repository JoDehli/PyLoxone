"""Support for Loxone Audio zone media player."""

from __future__ import annotations

import logging
from typing import Any

from urllib.parse import quote

from homeassistant.components.media_player import (
    MediaPlayerDeviceClass,
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
    MediaType,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import ConfigType, DiscoveryInfoType

from . import LoxoneEntity
from .const import DEFAULT_AUDIO_ZONE_V2_PLAY_STATE, DOMAIN, SENDDOMAIN
from homeassistant.const import Platform
from .controls import SetupContext, build_control_entities
from .helpers import get_or_create_device
from .miniserver import get_miniserver_from_hass

_LOGGER = logging.getLogger(__name__)

PARALLEL_UPDATES = 0
DEFAULT_FORCE_UPDATE = False

# This is the "optimistic" view of supported features and will be returned until the
# actual set of supported feature have been determined (will always be all or a subset
# of these).
SUPPORT_LOXONE_AUDIO_ZONE = (
    MediaPlayerEntityFeature.PAUSE
    | MediaPlayerEntityFeature.PLAY
    | MediaPlayerEntityFeature.NEXT_TRACK
    | MediaPlayerEntityFeature.PREVIOUS_TRACK
    | MediaPlayerEntityFeature.VOLUME_SET
    | MediaPlayerEntityFeature.VOLUME_STEP
    | MediaPlayerEntityFeature.STOP
)


# play_media media types: a zone favourite (its number) and a text to speak.
MEDIA_TYPE_FAVORITE = "favorite"
MEDIA_TYPE_TTS = "tts"
# details.volumeModes bit 2: the volume is changed by external up/down pulses.
EXTERNAL_VOLUME_PULSES = 0x04


def _state_uuid(states: dict, name: str) -> str | None:
    """Un-guarded ``states[name]`` indexing crashes the media player platform when a
    structure file omits an attribute; return ``None`` instead."""
    return states.get(name)


def play_state_to_media_player_state(play_state: int) -> MediaPlayerState:
    """Map a Loxone AudioZoneV2 ``playState`` value to the matching HA state.

    Unknown values fall back to ``IDLE`` (a non-playing state): the entity
    must never be left without a state just because the server sent a new
    value we do not know about.
    """
    match play_state:
        case 0:
            return MediaPlayerState.IDLE
        case 1:
            return MediaPlayerState.PAUSED
        case 2:
            return MediaPlayerState.PLAYING
        case -1:
            return MediaPlayerState.OFF
        case _:
            _LOGGER.debug("Unknown playState %r; defaulting to %s", play_state, MediaPlayerState.IDLE)
            return MediaPlayerState.IDLE


def audio_zone_stop_value() -> str:
    """Command value behind the ``STOP`` feature.

    AudioZoneV2 has no ``stop`` sub-command; pausing makes the zone silent,
    which is the closest stop semantic the device offers.
    """
    return "pause"


async def async_setup_platform(
    hass: HomeAssistant,
    config: ConfigType,
    async_add_entities: AddEntitiesCallback,
    discovery_info: DiscoveryInfoType | None = None,
) -> None:
    """Set up Loxone Audio zones."""


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Load Loxone Audio zones based on a config entry."""
    miniserver = get_miniserver_from_hass(hass, config_entry)
    loxconfig = miniserver.lox_config.json
    entities = []

    entities.extend(
        build_control_entities(
            Platform.MEDIA_PLAYER,
            SetupContext(hass, config_entry, miniserver, loxconfig, async_add_entities),
        )
    )
    async_add_entities(entities)


class LoxoneAudioZoneV2(LoxoneEntity, MediaPlayerEntity):
    """A Music Server zone (AudioZoneV2, structure file 17.3) as a speaker.

    State: ``off`` while the client's power is off (``power``), else from
    ``playState`` (0 stopped = idle, 1 paused, 2 playing; -1 unknown =
    idle, so the controls stay). Turning on sends ``play``, which turns the
    client on. Volume: ``volume`` (0-100), the step from ``volumeStep``; a
    zone with external up/down volume pulses (``details.volumeModes`` bit 2)
    only steps. ``play_media`` plays a zone favourite (media type
    ``favorite``, id = its number: ``playZoneFav/{id}``) or speaks a text
    (media type ``tts``, or ``announce`` with a text: ``tts/{text}``).
    ``group_members``: this zone and the zones of ``details.groupObjects``.
    """

    _attr_media_content_type = MediaType.MUSIC

    def __init__(self, **kwargs):
        _LOGGER.debug("Input AudioZoneV2 uuidAction=%s", kwargs.get("uuidAction"))
        super().__init__(**kwargs)
        self.hass = kwargs["hass"]

        self._attr_device_class = MediaPlayerDeviceClass.SPEAKER
        self._play_state = DEFAULT_AUDIO_ZONE_V2_PLAY_STATE
        self._power: bool | None = None
        self._volume = 0
        self._volume_step: float | None = None

        self.type = "AudioZoneV2"
        self._attr_device_info = get_or_create_device(self.unique_id, self.name, self.type, self.room)
        details = getattr(self, "details", None) or {}
        self._group_uuids = group_object_uuids(details)
        self._attr_extra_state_attributes.update(
            {
                key: value
                for key, value in (
                    ("group_name", details.get("groupName") or None),
                    ("player_group", details.get("playerGroup") or None),
                    # The linked zones (details.groupObjects); ``group_members``
                    # gives their media players.
                    ("group_member_uuids", self._group_uuids or None),
                    ("valid_outputs", details.get("validOutputs")),
                    ("disabled_features", disabled_features(details.get("disableFeature"))),
                )
                if value is not None
            }
        )

    @property
    def _details(self) -> dict:
        return getattr(self, "details", None) or {}

    @property
    def extra_state_attributes(self) -> dict:
        attributes = dict(self._attr_extra_state_attributes)
        # Home Assistant adds group_members only for players that can join and
        # leave groups; Loxone has no command for that, so it is added here.
        if (members := self.group_members) is not None:
            attributes["group_members"] = members
        return attributes

    @property
    def group_members(self) -> list[str] | None:
        """This zone and the zones linked with it (``groupObjects``), as media players."""
        if not self._group_uuids or getattr(self, "entity_id", None) is None:
            return None
        try:
            registry = er.async_get(self.hass)
        except (AttributeError, KeyError, TypeError):
            return None
        members = [self.entity_id]
        for uuid in self._group_uuids:
            entity_id = registry.async_get_entity_id("media_player", DOMAIN, uuid)
            if entity_id and entity_id not in members:
                members.append(entity_id)
        return members

    async def event_handler(self, event):
        should_update = False
        states = getattr(self, "states", None) or {}

        if (u := _state_uuid(states, "volume")) and u in event.data:
            self._volume = float(event.data[u]) / 100
            should_update = True

        if (u := _state_uuid(states, "playState")) and u in event.data:
            self._play_state = event.data[u]
            should_update = True

        if (u := _state_uuid(states, "power")) and u in event.data:
            self._power = bool(event.data[u])
            should_update = True

        if (u := _state_uuid(states, "volumeStep")) and u in event.data:
            try:
                step = float(event.data[u])
            except (TypeError, ValueError):
                step = 0
            self._volume_step = step / 100 if step > 0 else None
            should_update = True

        if should_update:
            self.async_schedule_update_ha_state()

    # properties
    @property
    def state(self) -> MediaPlayerState:
        """Return the playback state."""
        play_state = play_state_to_media_player_state(self._play_state)
        if self._power is False and play_state != MediaPlayerState.PLAYING:
            return MediaPlayerState.OFF
        # -1 is "unknown": the zone is there, keep its controls.
        return MediaPlayerState.IDLE if play_state == MediaPlayerState.OFF else play_state

    @property
    def volume_level(self) -> float | None:
        """Volume level of the media player (0..1)."""
        return self._volume

    @property
    def volume_step(self) -> float:
        """One volume step (``volumeStep``), else Home Assistant's default."""
        return self._volume_step if self._volume_step is not None else super().volume_step

    @property
    def supported_features(self) -> MediaPlayerEntityFeature:
        """Flag media player features that are supported."""
        features = SUPPORT_LOXONE_AUDIO_ZONE | MediaPlayerEntityFeature.TURN_ON | MediaPlayerEntityFeature.PLAY_MEDIA
        modes = self._details.get("volumeModes")
        if isinstance(modes, int) and not isinstance(modes, bool) and modes & EXTERNAL_VOLUME_PULSES:
            # The volume is set by up/down pulses only.
            features &= ~MediaPlayerEntityFeature.VOLUME_SET
        return features

    # commands
    def _send(self, value: str) -> None:
        self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value=value))
        self.async_schedule_update_ha_state()

    async def async_turn_on(self) -> None:
        """``play`` turns the client on."""
        self._send("play")

    async def async_media_play(self) -> None:
        """Send play command to device."""
        self._send("play")

    async def async_media_pause(self) -> None:
        """Send pause command to device."""
        self._send("pause")

    async def async_media_stop(self) -> None:
        """Send stop command to device."""
        self._send(audio_zone_stop_value())

    async def async_media_next_track(self) -> None:
        """Send next track command to device."""
        self._send("next")

    async def async_media_previous_track(self) -> None:
        """Send previous track command to device."""
        self._send("prev")

    async def async_set_volume_level(self, volume: float) -> None:
        """Send new volume_level to device."""
        self._send(f"volume/{int(volume * 100)}")

    async def async_volume_up(self) -> None:
        """Send volume UP to device."""
        self._send("volUp")

    async def async_volume_down(self) -> None:
        """Send volume DOWN to device."""
        self._send("volDown")

    async def async_play_media(self, media_type: str, media_id: str, **kwargs) -> None:
        """A zone favourite (``favorite``) or a spoken text (``tts``)."""
        extra = kwargs.get("extra") or {}
        self._send(audio_zone_play_media_command(media_type, media_id, kwargs.get("announce"),
                                                 volume=extra.get("volume")))


def group_object_uuids(details: dict) -> list[str]:
    """The uuids of ``details.groupObjects`` (the linked zones of a group)."""
    group = details.get("groupObjects") if isinstance(details, dict) else None
    uuids = []
    for item in group if isinstance(group, list) else []:
        uuid = item.get("uuid") if isinstance(item, dict) else None
        if isinstance(uuid, str) and uuid and uuid not in uuids:
            uuids.append(uuid)
    return uuids


# details.disableFeature: the features switched off in Loxone Config (no command switches them).
DISABLED_FEATURES = {0: "spotify", 1: "airplay", 2: "bluetooth", 3: "wlan", 4: "equalizer"}


def disabled_features(mask) -> list[str] | None:
    """The names of the bits of ``details.disableFeature``, or None without it."""
    if isinstance(mask, bool) or not isinstance(mask, (int, float)):
        return None
    return [name for bit, name in DISABLED_FEATURES.items() if int(mask) & (1 << bit)]


def audio_zone_play_media_command(media_type: str, media_id: str, announce: bool | None = None,
                                  volume: Any = None) -> str:
    """The AudioZoneV2 command for ``media_player.play_media``.

    ``favorite``: ``playZoneFav/{id}`` (the number of the zone favourite);
    ``tts`` (or an announcement with a plain text): ``tts/{text}``, or with
    ``extra: {volume: n}`` ``tts/{text}/{volume}`` (0-100).
    """
    media_id = str(media_id).strip()
    if media_type == MEDIA_TYPE_FAVORITE:
        if not media_id.isdigit():
            raise ServiceValidationError(f"A zone favourite is its number, not {media_id!r}")
        return f"playZoneFav/{media_id}"
    if media_type == MEDIA_TYPE_TTS or (announce and "://" not in media_id):
        if not media_id:
            raise ServiceValidationError("No text to speak")
        text = quote(media_id, safe="")
        if volume is None:
            return f"tts/{text}"
        try:
            level = int(volume)
        except (TypeError, ValueError):
            raise ServiceValidationError(f"The announcement volume is a number 0-100, not {volume!r}") from None
        if not 0 <= level <= 100:
            raise ServiceValidationError(f"The announcement volume is a number 0-100, not {volume!r}")
        return f"tts/{text}/{level}"
    raise ServiceValidationError(
        f"The Loxone zone plays favourites (media type {MEDIA_TYPE_FAVORITE!r}) and texts "
        f"(media type {MEDIA_TYPE_TTS!r}), not {media_type!r}"
    )
