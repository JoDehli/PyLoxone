"""Support for Loxone Audio zone media player."""

from __future__ import annotations

import logging
from typing import Any

from urllib.parse import quote

from homeassistant.components.media_player import (
    BrowseMedia,
    MediaClass,
    MediaPlayerDeviceClass,
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
    MediaType,
    RepeatMode,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import ConfigType, DiscoveryInfoType

from homeassistant.util import dt as dt_util

from . import LoxoneEntity
from .audioserver import (AUDIO_TYPES, CONNECTION, FAVORITES, STATE, AudioServerError, cover_url, favorites,
                          queue_items)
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
# With the Audioserver connection: a queue item (its unique id) and the browse folders.
MEDIA_TYPE_QUEUE = "queue"
BROWSE_ROOT, BROWSE_FAVORITES, BROWSE_QUEUE = "root", "favorites", "queue_folder"
# plrepeat of an audio_event <-> Home Assistant.
REPEAT_MODES = {0: RepeatMode.OFF, 1: RepeatMode.ALL, 3: RepeatMode.ONE}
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

    With the Audioserver connection (option ``audioserver``, see
    audioserver.py) also: what plays (title, artist, album, cover, position,
    duration, source) from its ``audio_event``, seek
    (``audio/{player}/position/{s}``), shuffle (``shuffle/1|0``), repeat
    (``repeat/0|1|3``), the zone favourites by name as sources (playing one
    is the Miniserver's ``playZoneFav/{slot}``) and a media browser with the
    favourites and the queue (``queue/play/{id}``).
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
        self._audioserver = kwargs.get("audioserver")
        self._player = kwargs.get("playerid")
        self._favorites: list[dict] = []
        details = getattr(self, "details", None) or {}
        self._group_uuids = group_object_uuids(details)
        self._attr_extra_state_attributes.update(
            {
                key: value
                for key, value in (
                    ("group_name", details.get("groupName") or None),
                    # Not in a group: Miniservers send the all-zero uuid.
                    ("player_group", player_group(details)),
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

    # Audioserver
    @property
    def _audio(self) -> dict:
        """The zone's last ``audio_event`` while the Audioserver is connected."""
        server = self._audioserver
        if server is None or not server.connected or self._player is None:
            return {}
        return server.zones.get(self._player) or {}

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        server = self._audioserver
        if server is not None and self._player is not None:
            # Told about its zone, and (as every listener) about the connection.
            self.async_on_remove(server.add_listener(self._player, self._audio_changed))
            if server.connected:
                self.hass.async_create_task(self._load_favorites())

    def _audio_changed(self, kind: str) -> None:
        if kind in (FAVORITES, CONNECTION) and self._audioserver.connected:
            self.hass.async_create_task(self._load_favorites())
        if kind in (STATE, CONNECTION, FAVORITES) and self.hass is not None and self.entity_id:
            self.async_write_ha_state()

    async def _load_favorites(self) -> None:
        try:
            self._favorites = favorites(await self._audioserver.request(f"audio/cfg/getroomfavs/{self._player}/0/50"))
        except AudioServerError as err:
            _LOGGER.debug("Zone favourites of %s: %s", self.entity_id, err)
            return
        if self.entity_id:
            self.async_write_ha_state()

    async def _audio_send(self, command: str) -> None:
        try:
            await self._audioserver.send(f"audio/{self._player}/{command}")
        except AudioServerError as err:
            raise ServiceValidationError(str(err)) from err

    @property
    def media_title(self) -> str | None:
        audio = self._audio
        return audio.get("title") or audio.get("station") or None

    @property
    def media_artist(self) -> str | None:
        audio = self._audio
        # A radio station has no artist; it is named in station while title is the song.
        return audio.get("artist") or (audio.get("station") if audio.get("title") else None) or None

    @property
    def media_album_name(self) -> str | None:
        return self._audio.get("album") or None

    @property
    def media_image_url(self) -> str | None:
        audio = self._audio
        return cover_url(self._audioserver.host, audio.get("coverurl")) if audio else None

    @property
    def media_image_remotely_accessible(self) -> bool:
        return False

    @property
    def media_content_id(self) -> str | None:
        return self._audio.get("audiopath") or None

    @property
    def media_duration(self) -> float | None:
        return _seconds(self._audio.get("duration"))

    @property
    def media_position(self) -> float | None:
        return _seconds(self._audio.get("time")) if self._audio.get("duration") else None

    @property
    def media_position_updated_at(self):
        if self.media_position is None:
            return None
        return dt_util.utc_from_timestamp(self._audioserver.updated.get(self._player, 0))

    @property
    def shuffle(self) -> bool | None:
        value = self._audio.get("plshuffle")
        return None if value is None else bool(value)

    @property
    def repeat(self) -> RepeatMode | None:
        return REPEAT_MODES.get(self._audio.get("plrepeat"))

    @property
    def source_list(self) -> list[str] | None:
        if self._audioserver is None or not self._audioserver.connected:
            return None
        return [favorite["name"] for favorite in self._favorites] or None

    @property
    def source(self) -> str | None:
        audio = self._audio
        if not audio:
            return None
        for favorite in self._favorites:
            if favorite["name"] in (audio.get("station"), audio.get("title")):
                return favorite["name"]
        return audio.get("sourceName") or AUDIO_TYPES.get(audio.get("audiotype"))

    async def async_media_seek(self, position: float) -> None:
        await self._audio_send(f"position/{max(0, int(position))}")

    async def async_set_shuffle(self, shuffle: bool) -> None:
        await self._audio_send(f"shuffle/{1 if shuffle else 0}")

    async def async_set_repeat(self, repeat: RepeatMode) -> None:
        mode = {value: key for key, value in REPEAT_MODES.items()}[RepeatMode(repeat)]
        await self._audio_send(f"repeat/{mode}")

    async def async_select_source(self, source: str) -> None:
        for favorite in self._favorites:
            if favorite["name"] == source:
                self._send(f"playZoneFav/{favorite['id']}")
                return
        raise ServiceValidationError(f"{source!r} is not a favourite of this zone")

    async def async_browse_media(self, media_content_type=None, media_content_id=None) -> BrowseMedia:
        if self._audioserver is None or not self._audioserver.connected:
            raise ServiceValidationError("The Audioserver is not connected")
        host = self._audioserver.host
        if media_content_id in (None, "", BROWSE_ROOT):
            return _folder(BROWSE_ROOT, "Loxone", [_folder(BROWSE_FAVORITES, "Favorites"),
                                                   _folder(BROWSE_QUEUE, "Queue")])
        if media_content_id == BROWSE_FAVORITES:
            await self._load_favorites()
            children = [_item(MEDIA_TYPE_FAVORITE, str(f["id"]), f["name"], cover_url(host, f["cover"]))
                        for f in self._favorites]
            return _folder(BROWSE_FAVORITES, "Favorites", children)
        if media_content_id == BROWSE_QUEUE:
            try:
                items = queue_items(await self._audioserver.request(f"audio/{self._player}/getqueue/0/50"))
            except AudioServerError as err:
                raise ServiceValidationError(str(err)) from err
            children = [_item(MEDIA_TYPE_QUEUE, str(i["id"]),
                              f"{i['name']} - {i['artist']}" if i["artist"] else i["name"], cover_url(host, i["cover"]))
                        for i in items]
            return _folder(BROWSE_QUEUE, "Queue", children)
        raise ServiceValidationError(f"Unknown folder {media_content_id!r}")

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
        if self._audioserver is not None and self._audioserver.connected and self._player is not None:
            features |= (MediaPlayerEntityFeature.SEEK | MediaPlayerEntityFeature.SHUFFLE_SET
                         | MediaPlayerEntityFeature.REPEAT_SET | MediaPlayerEntityFeature.BROWSE_MEDIA)
            if self._favorites:
                features |= MediaPlayerEntityFeature.SELECT_SOURCE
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
        """A zone favourite (``favorite``), a spoken text (``tts``) or a queue item (``queue``)."""
        if media_type == MEDIA_TYPE_QUEUE:
            if self._audioserver is None:
                raise ServiceValidationError("Queue items need the Audioserver connection")
            await self._audio_send(f"queue/play/{quote(str(media_id), safe='')}")
            return
        extra = kwargs.get("extra") or {}
        self._send(audio_zone_play_media_command(media_type, media_id, kwargs.get("announce"),
                                                 volume=extra.get("volume")))


def _seconds(value: Any) -> float | None:
    try:
        seconds = float(value)
    except (TypeError, ValueError):
        return None
    return seconds if seconds >= 0 else None


def _folder(ident: str, title: str, children: list | None = None) -> BrowseMedia:
    return BrowseMedia(media_class=MediaClass.DIRECTORY, media_content_id=ident, media_content_type="folder",
                       title=title, can_play=False, can_expand=True, children=children,
                       children_media_class=MediaClass.MUSIC if children else None)


def _item(media_type: str, ident: str, title: str, thumbnail: str | None) -> BrowseMedia:
    return BrowseMedia(media_class=MediaClass.MUSIC, media_content_id=ident, media_content_type=media_type,
                       title=title, can_play=True, can_expand=False, thumbnail=thumbnail)


def player_group(details: dict) -> str | None:
    """``details.playerGroup``, or None when it is empty or the all-zero uuid."""
    value = details.get("playerGroup") if isinstance(details, dict) else None
    return value if isinstance(value, str) and value.strip("0-") else None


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
