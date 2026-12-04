"""Support for Loxone Audio zone media player."""

from __future__ import annotations

import logging
import asyncio
from contextlib import asynccontextmanager, suppress
from dataclasses import replace
from hashlib import sha256
from uuid import uuid4
from aiohttp import ClientError
import voluptuous as vol
from pyloxone_audio import selection as audio_selection
from pyloxone_audio.catalogue import ConfiguredSource
from pyloxone_audio.projection import qualified_native_reference
from pyloxone_audio.content_id import encode_native_content_id, decode_native_content_id
from typing import TYPE_CHECKING, Any
from homeassistant.components.media_player import (
    BrowseError,
    BrowseMedia,
    MediaPlayerDeviceClass,
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
    MediaType,
    RepeatMode,
    SearchError,
    SearchMedia,
    SearchMediaQuery,
)
from homeassistant.core import HomeAssistant, SupportsResponse, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_platform
from homeassistant.helpers.event import async_call_later
from homeassistant.util import dt as dt_util
from . import LoxoneEntity, audio_announcement, audio_sources
from .audio import AudioMetadataCoordinator
from urllib.parse import urlsplit
from .audio_artwork import async_bounded_cover, async_configured_local_cover_url, async_fitted_radio_cover, decoded_cover, music_placeholder
from .audio_models import to_ha_browse, to_ha_search
from .audio_radio import RADIO_MEDIA_TYPE
from .audio_catalogue import BROWSE_ARTWORK, LINE_IN_FIT_ARTWORK, AudioCatalogue, CatalogueTarget
from .linein_feedback import linein_transport_feedback
from .audio_diagnostics import audio_operation, fire_audio_command
from .const import (
    CONF_AUDIOSERVER_HOST,
    CONF_AUDIOSERVER_PLAYBACK,
    DEFAULT_AUDIO_ZONE_V2_PLAY_STATE,
    DOMAIN,
    SENDDOMAIN,
)
from pyloxone_audio import (
    AudioCommandError, AudioRepeatMode, AudioServerCommands, audio_mode_supported, audioserver_uri,
)
from pyloxone_audio.native import audio_player_id, audio_skip_supported
from .spotify_continuity import (
    async_restore_dispatch_fences, spotify_room_uncertain,
)

from homeassistant.components.media_player import (
    MediaPlayerDeviceClass,
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import ConfigType, DiscoveryInfoType

from . import LoxoneEntity
from .const import DEFAULT_AUDIO_ZONE_V2_PLAY_STATE, SENDDOMAIN
from .helpers import add_room_and_cat_to_value_values, get_all, get_or_create_device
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
    entity_platform.async_get_current_platform().async_register_entity_service(
        "audio_room_transport",
        {vol.Required("action"): vol.In(("play", "pause"))},
        "async_audio_room_transport",
        required_features=[MediaPlayerEntityFeature.PLAY, MediaPlayerEntityFeature.PAUSE],
    )
    entity_platform.async_get_current_platform().async_register_entity_service(
        "audio_transport",
        {vol.Required("action"): vol.In(("play", "pause")),
         vol.Required("scope"): vol.In(("room", "group"))},
        "async_audio_transport",
        required_features=[MediaPlayerEntityFeature.PLAY, MediaPlayerEntityFeature.PAUSE],
        supports_response=SupportsResponse.OPTIONAL,
    )
    await async_restore_dispatch_fences(hass)
    entity_platform.async_get_current_platform().async_register_entity_service(
        "audio_room_volume",
        {vol.Required("volume_percent"): _integer_volume_percent},
        "async_audio_room_volume",
        required_features=MediaPlayerEntityFeature.VOLUME_SET,
    )
    entity_platform.async_get_current_platform().async_register_entity_service(
        "audio_group_volume",
        {vol.Required("volume_percent"): _integer_volume_percent},
        "async_audio_group_volume",
        required_features=MediaPlayerEntityFeature.VOLUME_SET,
    )
    entity_platform.async_get_current_platform().async_register_entity_service(
        "audio_group_manage",
        {vol.Required("action"): vol.In(("create", "add", "remove", "destroy")),
         vol.Optional("revision"): str, vol.Optional("group_id"): str,
         vol.Optional("override_existing_membership", default=False): bool,
         vol.Optional("members", default=[]): [str]},
        "async_audio_group_manage",
        required_features=MediaPlayerEntityFeature.GROUPING,
    )
    miniserver = get_miniserver_from_hass(hass, config_entry)
    from .audio_group_presentation import register_preset_service
    register_preset_service(hass)
    entity_platform.async_get_current_platform().async_register_entity_service(
        "audio_group_presentation",
        {vol.Required("action"): vol.In(("rename_group", "save_preset", "rename_preset", "delete_preset", "recall_preset")),
         vol.Optional("name"): str, vol.Optional("revision"): str,
         vol.Optional("group_id"): str, vol.Optional("preset_id"): str,
         vol.Optional("override_existing_membership", default=False): bool,
         vol.Optional("include_volumes", default=False): bool},
        "async_audio_group_presentation",
        required_features=MediaPlayerEntityFeature.GROUPING,
    )
    loxconfig = miniserver.lox_config.json
    entities = []

    audio_metadata = None
    if host := config_entry.options.get(CONF_AUDIOSERVER_HOST):
        try:
            audio_metadata = AudioMetadataCoordinator(host)
        except Exception as err:
            _LOGGER.warning("Optional Audioserver metadata unavailable (%s); keeping Miniserver-only media controls", type(err).__name__)
        else:
            hass.data[DOMAIN][config_entry.entry_id].audio_metadata = audio_metadata

    coordinator = hass.data[DOMAIN][config_entry.entry_id]
    diagnostics = getattr(coordinator, "audio_diagnostics", None)
    if audio_metadata is not None:
        audio_metadata.diagnostics = diagnostics
    playback_enabled = config_entry.options.get(CONF_AUDIOSERVER_PLAYBACK, False) is True
    audio_commands = None
    if playback_enabled:
        import inspect
        try:
            guarded = inspect.signature(coordinator.api.send_websocket_command).parameters.get("is_current")
        except (TypeError, ValueError, AttributeError):
            guarded = None
        if guarded is None or guarded.kind not in (
            inspect.Parameter.KEYWORD_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD
        ):
            _LOGGER.warning("Optional enhanced audio requires private reviewed API guarded-send capability; enhanced controls unavailable")
        else:
            try:
                audio_commands = AudioServerCommands(
                    config_entry.options.get(CONF_AUDIOSERVER_HOST, ""),
                    coordinator.audio_credentials,
                )
            except Exception as err:
                _LOGGER.warning("Optional Audio Server playback unavailable (%s); play/pause will not fall back to room start", type(err).__name__)
            else:
                coordinator.audio_commands = audio_commands
                audio_commands.reuse_session = True
                audio_commands.diagnostics = diagnostics


    from .audio_grouping import AudioGroupingOwner
    grouping = None
    try:
        grouping = AudioGroupingOwner.create(coordinator, loxconfig, audio_commands)
        if grouping is not None:
            # Cancellation of platform setup must retire the partial owner too.
            coordinator.audio_grouping = grouping
            await grouping.presentation.async_load()
            # HA shields the platform coroutine. It can finish this await after
            # the entry's cancelled setup has already unloaded its owners.
            if (hass.data.get(DOMAIN, {}).get(config_entry.entry_id) is not coordinator
                    or coordinator.audio_grouping is not grouping):
                return
    except Exception as err:
        _LOGGER.warning("Optional audio grouping unavailable (%s)", type(err).__name__)
        if grouping is not None:
            try:
                await grouping.async_close()
            except Exception as cleanup_err:
                _LOGGER.warning("Partial audio grouping cleanup failed (%s)", type(cleanup_err).__name__)
        grouping = None
    # A shielded store load can also fail after cancellation; that exception
    # must not let the abandoned platform create entities after entry unload.
    if hass.data.get(DOMAIN, {}).get(config_entry.entry_id) is not coordinator:
        return
    coordinator.audio_grouping = grouping

    configured_host = config_entry.options.get(CONF_AUDIOSERVER_HOST)

    def artwork_origin_binding():
        """Capture an obligation, not a setup-wide permanently poisoned guard."""
        options = config_entry.options
        origin = audioserver_uri(configured_host).replace("ws://", "http://", 1) if configured_host else None
        valid = True

        def current():
            nonlocal valid
            valid = bool(valid and origin is not None
                         and hass.config_entries.async_get_entry(config_entry.entry_id) is config_entry
                         and config_entry.options is options
                         and options.get(CONF_AUDIOSERVER_HOST) == configured_host
                         and hass.data.get(DOMAIN, {}).get(config_entry.entry_id) is coordinator
                         and coordinator.audio_commands is audio_commands
                         and coordinator.audio_metadata is audio_metadata
                         and audio_commands is not None and audio_metadata is not None
                         and audio_commands._uri == audioserver_uri(configured_host)
                         and audio_metadata._http_origin == origin)
            return valid

        return origin, current

    for audioZone in get_all(loxconfig, "AudioZoneV2"):
        audioZone = add_room_and_cat_to_value_values(loxconfig, audioZone)
        audioZone.update(
            {
                "hass": hass,
            }
        )
        entities.append(
            LoxoneAudioZoneV2(
                audio_metadata=audio_metadata,
                audio_commands=audio_commands,
                audio_commands_enabled=playback_enabled,
                audio_content_server=(sha256((config_entry.entry_id + '\0' + configured_host).encode()).hexdigest() if isinstance(configured_host, str) and configured_host else None),
                audio_grouping=grouping,
                audio_diagnostics=diagnostics,
                audio_artwork_origin_binding=artwork_origin_binding,

                **audioZone,
            )
        )

    coordinator.audio_entities = [entity for entity in entities if isinstance(entity, LoxoneAudioZoneV2)]
    async_add_entities(entities)
    if audio_metadata is not None:
        audio_metadata.async_start(hass, config_entry)


if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable
    from datetime import datetime
    from .audio_radio import RadioTarget
    from pyloxone_audio import AudioZoneMetadata


ARTWORK_RETRY_SECONDS = 30


def _integer_volume_percent(value):
    if type(value) is not int or not 0 <= value <= 100:
        raise vol.Invalid("Expected integer percentage 0..100")
    return value


class LoxoneAudioZoneV2(LoxoneEntity, MediaPlayerEntity):
    """Representation of a AudioZoneV2 Loxone device."""

    def __init__(
        self,
        audio_metadata: AudioMetadataCoordinator | None = None,
        *,
        audio_commands: AudioServerCommands | None = None,
        audio_commands_enabled: bool = False,
        audio_content_server: str | None = None,
        audio_grouping=None,
        audio_diagnostics=None,
        audio_artwork_origin_binding=None,

        **kwargs: Any,
    ) -> None:
        """Retain native controls and optionally bind an exact metadata player ID."""
        super().__init__(**kwargs)
        self.hass = kwargs["hass"]

        self._attr_device_class = MediaPlayerDeviceClass.SPEAKER
        self._state = play_state_to_media_player_state(DEFAULT_AUDIO_ZONE_V2_PLAY_STATE)
        self._volume = 0
        self._room_volume_percent = None
        self._audio_metadata = audio_metadata
        self._audio_artwork_origin_binding = audio_artwork_origin_binding
        self._audio_diagnostics = audio_diagnostics
        self._audio_commands = audio_commands
        self._audio_grouping = audio_grouping
        self._audio_commands_enabled = audio_commands_enabled
        self._audio_content_server = audio_content_server
        self._announcement_task = None
        self._source_task = None
        self._source_context_guard = None
        self._source_context_release = None
        self._source_generation = 0
        self._source_target = None
        self._source_feedback = None
        self._audio_state_feedback = None
        self._audio_state_generation = None
        self._audio_state_identity = None
        self._linein_observed_identity = None
        self._linein_identity_revision = 0
        self._source_return_rejection = None
        self._transport_tasks: set[asyncio.Task] = set()
        self._discovery_tasks: set[asyncio.Task] = set()
        self._browse_artwork_active = 0
        self._browse_artwork_decodes = set()
        self._browse_artwork_waiters = []
        self._browse_artwork_capacity = asyncio.Event()
        self._browse_artwork_revision = 0
        self._browse_artwork_identity = None
        self._source_favourites = ()
        self._attr_source_list = None
        self._audio_sources_ready = False
        self._audio_removed = False
        self._audio_timing_sample = None
        self._audio_timing_identity = None
        self._audio_track_revision = 0
        self._cover_lock = asyncio.Lock()
        self._cover_cache = None
        self._cover_metadata_hash = None
        self._cover_retry_cancel: Callable[[], None] | None = None
        self._audio_timing_mode = None
        details = kwargs.get("details")
        self._audio_player_id = audio_player_id(details.get("playerid")) if isinstance(details, dict) else None
        self._radio_catalogue = (
            AudioCatalogue(audio_commands, self._audio_player_id)
            if audio_commands_enabled and audio_commands is not None and self._audio_player_id is not None else None
        )


        self.type = "AudioZoneV2"
        self._attr_device_info = get_or_create_device(self.unique_id, self.name, self.type, self.room)

    def _native_reference_for(self, snapshot):
        """Qualify observed content, separately from clocks and command ownership."""
        catalogue = self._radio_catalogue
        if (snapshot is None or catalogue is None or not self._can_source_control()
                or self._audio_content_server is None or snapshot.player_id != self._audio_player_id):
            return None
        if self._audio_artwork_origin_binding is not None:
            _, current = self._audio_artwork_origin_binding()
            if not current():
                return None
        service = {"Local Library": "library", "Spotify": "spotify", "TuneIn": "tunein", "Loxone Radio": "loxoneradio"}.get(snapshot.source)
        account = ""
        if service == "spotify":
            accounts = [row for row in catalogue._source_accounts if row.get("user") == snapshot.source_name]
            if len(accounts) != 1:
                return None
            account = accounts[0]["id"]
        descriptor = ConfiguredSource(service, account)
        if descriptor not in catalogue.source_descriptors.values() or descriptor in catalogue._unavailable_source_sessions:
            return None
        return qualified_native_reference(snapshot, descriptor, self._audio_content_server,
                                          account_bound=True, available=True)

    @property
    def media_content_id(self) -> str | None:
        """A stable scoped native item, never an intent token or arbitrary URL."""
        snapshot = self._audio_metadata.get(self._audio_player_id) if self._audio_metadata is not None else None
        reference = self._native_reference_for(snapshot)
        return encode_native_content_id(reference, self._audio_player_id) if reference else None

    @property
    def media_content_type(self) -> str | None:
        snapshot = self._audio_metadata.get(self._audio_player_id) if self._audio_metadata is not None else None
        reference = self._native_reference_for(snapshot)
        return reference.media_type if reference else self._attr_media_content_type

    def _native_replay_target(self, reference):
        """Only an exact current/last-good room item can enter existing playback."""
        catalogue = self._radio_catalogue
        if catalogue is None:
            return None
        descriptor = ConfiguredSource(reference.service, reference.account)
        snapshots = (self._audio_metadata.get(self._audio_player_id), catalogue.source_sessions.get(descriptor))
        snapshot = next((row for row in snapshots if self._native_reference_for(row) == reference), None)
        if snapshot is None:
            return None
        path = reference.native_id
        if reference.service == "spotify":
            path = "spotify@" + reference.account + ":" + path.removeprefix("spotify:")
        return catalogue._recent_target({"audiopath": path, "type": 2, "title": snapshot.title or snapshot.source})

    async def event_handler(self, event):
        should_update = False

        if (u := _state_uuid(self.states, "volume")) and u in event.data:
            value = event.data[u]
            self._room_volume_percent = int(value) if type(value) in (int, float) and 0 <= value <= 100 and value == int(value) else None
            self._volume = self._room_volume_percent / 100 if self._room_volume_percent is not None else None
            if self._audio_grouping is not None:
                self._audio_grouping._volume_sequence[self._audio_player_id] = self._audio_grouping._volume_sequence.get(self._audio_player_id, 0) + 1
                if self._room_volume_percent is None:
                    self._audio_grouping._volume_valid.discard(self._audio_player_id)
                else:
                    self._audio_grouping._volume_valid.add(self._audio_player_id)
                self._audio_grouping.notify()
            should_update = True

        if (u := _state_uuid(self.states, "playState")) and u in event.data:
            if self._audio_grouping is not None:
                prior = self._audio_grouping._play_feedback.get(self._audio_player_id, (None, 0))
                raw = event.data[u]
                self._audio_grouping._play_feedback[self._audio_player_id] = (raw if type(raw) in (int, float) and raw in (-1,0,1,2) else None, prior[1] + 1)
                self._audio_grouping.native.observe_current()
            state = play_state_to_media_player_state(event.data[u])
            native = self._native_feedback_state()
            if native is None and state != self._state:
                if self._state == MediaPlayerState.PLAYING:
                    self._freeze_audio_position(dt_util.utcnow())
                elif self.media_position is not None:
                    self._attr_media_position_updated_at = dt_util.utcnow()
                # Only a transition is resume; repeated playing feedback must
                # not undo an earlier Audio Server stop during transport lag.
                self._audio_timing_mode = "play" if state == MediaPlayerState.PLAYING else "stop"
            self._state = state
            if self._audio_metadata is not None and self._audio_player_id is not None:
                self._audio_metadata.set_playing(self._audio_player_id, (native or state) == MediaPlayerState.PLAYING)
                if self._audio_metadata.get(self._audio_player_id) is None:
                    self._update_audio_metadata()
            should_update = True

        if should_update:
            self.async_schedule_update_ha_state()

    # properties
    @property
    def state(self) -> MediaPlayerState:
        """Prefer current qualified native feedback, never a command receipt."""
        return self._native_feedback_state() or self._state

    @property
    def volume_level(self) -> float | None:
        """Native HA controls always show this room's observed volume (0..1)."""
        return self._volume

    @property
    def supported_features(self) -> MediaPlayerEntityFeature:
        """Report controls using the same current owner as dispatch."""
        features = SUPPORT_LOXONE_AUDIO_ZONE
        if not self._can_skip("next"):
            features &= ~MediaPlayerEntityFeature.NEXT_TRACK
        if not self._can_skip("prev"):
            features &= ~MediaPlayerEntityFeature.PREVIOUS_TRACK
        if self._can_source_control() and self._radio_catalogue is not None and self._radio_catalogue.source_descriptors:
            features |= MediaPlayerEntityFeature.SELECT_SOURCE
        if self._can_source_control():
            features |= MediaPlayerEntityFeature.PLAY_MEDIA
            features |= MediaPlayerEntityFeature.BROWSE_MEDIA | MediaPlayerEntityFeature.SEARCH_MEDIA
        if self._can_announce():
            features |= MediaPlayerEntityFeature.MEDIA_ANNOUNCE
        if self._audio_grouping is not None and self._audio_grouping.report_members(self._audio_player_id):
            features |= MediaPlayerEntityFeature.MEDIA_ANNOUNCE | MediaPlayerEntityFeature.PLAY_MEDIA
        if self._can_seek():
            features |= MediaPlayerEntityFeature.SEEK
        if self._can_set_audio_mode("shuffle"):
            features |= MediaPlayerEntityFeature.SHUFFLE_SET
        if self.group_members is not None:
            features |= MediaPlayerEntityFeature.GROUPING
        if self._can_set_audio_mode("repeat"):
            features |= MediaPlayerEntityFeature.REPEAT_SET
        return features

    # commands
    @audio_operation('media_play')
    async def async_media_play(self) -> None:
        """Send play command to device."""
        if not await self._async_audio_command("play"):
            fire_audio_command(self, dict(uuid=self.uuidAction, value="play"))
        self.async_schedule_update_ha_state()

    @audio_operation('media_pause')
    async def async_media_pause(self) -> None:
        """Cancel a pending source return, then pause without clearing uncertainty."""
        if self._audio_commands_enabled and self._audio_grouping is not None and not self._audio_grouping.independent(self._audio_player_id):
            await self._async_audio_command("pause")
            return
        observed = self._audio_state_feedback if self._native_feedback_state() is not None else None
        previous_generation = self._source_generation
        _generation, owner = await self._async_begin_source_action()
        # Cancelling a source return is an intent change, not a new observation.
        # Preserve only an already-qualified, unchanged native row across this
        # single pause intent; do not turn its ACK into raw-state rollback.
        if (observed is not None and _generation == previous_generation + 1
            and self._audio_state_feedback is observed
            and self._audio_metadata.get(self._audio_player_id) is observed):
            self._audio_state_generation = _generation
        try:
            if not await self._async_audio_command("pause"):
                fire_audio_command(self, dict(uuid=self.uuidAction, value="pause"))
        finally:
            self._finish_source_action(owner)
        self.async_schedule_update_ha_state()

    @audio_operation('media_stop')
    async def async_media_stop(self) -> None:
        """Send stop command to device and invalidate a pending provider return."""
        if self._audio_removed:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_playback_unavailable")
        _generation, owner = await self._async_begin_source_action()
        try:
            fire_audio_command(self, dict(uuid=self.uuidAction, value=audio_zone_stop_value()))
        finally:
            self._finish_source_action(owner)
        self.async_schedule_update_ha_state()

    @audio_operation('media_next_track')
    async def async_media_next_track(self) -> None:
        """Send next track command to device."""
        await self._async_skip("next")
        self.async_schedule_update_ha_state()

    @audio_operation('media_previous_track')
    async def async_media_previous_track(self) -> None:
        """Send previous track command to device."""
        await self._async_skip("prev")
        self.async_schedule_update_ha_state()

    @audio_operation('volume_set')
    async def async_set_volume_level(self, volume: float) -> None:
        """Send new volume_level to device."""
        if self._audio_removed:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_playback_unavailable")
        if self._audio_grouping is not None and not self._audio_grouping.independent(self._audio_player_id):
            import math
            if type(volume) not in (int, float) or not math.isfinite(volume) or not 0 <= volume <= 1:
                raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_playback_unavailable")
            return await self._audio_grouping.async_volume(self, math.floor(volume * 100 + .5), room_only=True)
        volume_int = int(volume * 100)
        fire_audio_command(self, dict(uuid=self.uuidAction, value=f"volume/{volume_int}"))
        self.async_schedule_update_ha_state()

    @audio_operation('volume_up')
    async def async_volume_up(self) -> None:
        """Send volume UP to device."""
        if self._audio_removed:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_playback_unavailable")
        fire_audio_command(self, dict(uuid=self.uuidAction, value="volUp"))
        self.async_schedule_update_ha_state()

    @audio_operation('volume_down')
    async def async_volume_down(self) -> None:
        """Send volume DOWN to device."""
        if self._audio_removed:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_playback_unavailable")
        fire_audio_command(self, dict(uuid=self.uuidAction, value="volDown"))
        self.async_schedule_update_ha_state()


    async def async_added_to_hass(self) -> None:
        """Keep the existing Miniserver listener and add exact-player metadata."""
        # Registry entity-ID changes remove and re-add this same instance.
        await async_restore_dispatch_fences(self.hass)
        self._audio_removed = False

        await super().async_added_to_hass()
        if self._audio_grouping is not None:
            self._audio_grouping.register(self)
            self.async_on_remove(lambda: self._audio_grouping.unregister(self))
        if self._audio_metadata is not None and self._audio_player_id is not None:
            self.async_on_remove(
                self._audio_metadata.async_add_listener(self._audio_player_id, self._update_audio_metadata)
            )
            if self._audio_commands_enabled and self._audio_commands is not None:
                self.async_on_remove(self._audio_metadata.async_add_reconciler(
                    self._audio_player_id, self._audio_commands, intent=lambda: self._source_generation,
                    available=lambda: (self._can_source_control() and self._audio_mode_entity() is self
                                       and self._source_task is None
                                       and self._announcement_task is None and not self._transport_tasks
                                       and self._audio_player_id not in self._audio_commands.source_fences
                                       and self._audio_player_id not in self._audio_commands.announcement_fences),
                    context=(lambda: self._audio_grouping.watch_mode_context(self._audio_player_id))
                    if self._audio_grouping is not None else None,
                ))
            self._update_audio_metadata()
        if self._can_announce():
            await self._async_refresh_audio_sources()

    @asynccontextmanager
    async def _async_discovery(self, *, source_control: bool = False) -> AsyncIterator[None]:
        """Own read-only requests as well as playback during entity removal."""
        if self._audio_removed:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_playback_unavailable")
        generation = self._source_generation
        context = self._audio_grouping.context() if source_control and self._audio_grouping else None
        if source_control and not self._can_source_control():
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_playback_unavailable")
        task = asyncio.current_task()
        self._discovery_tasks.add(task)
        try:
            yield
            if self._audio_removed or (source_control and (
                generation != self._source_generation or not self._can_source_control()
                or (self._audio_grouping is not None and context != self._audio_grouping.context())
            )):
                raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_playback_unavailable")
        finally:
            self._discovery_tasks.discard(task)

    async def _async_refresh_audio_sources(self) -> None:
        """Keep optional startup discovery cancellable and entry-owned."""
        async with self._async_discovery():
            try:
                self._source_favourites = audio_sources.parse_room_favourites(
                    await self._audio_commands.async_room_favourites(self._audio_player_id), self._audio_player_id
                )
            except (AudioCommandError, ValueError, TimeoutError):  # fmt: skip
                _LOGGER.warning("Optional configured Audio Server favourites unavailable; keeping other controls")
            if self._radio_catalogue is not None:
                await self._async_refresh_native_sources()

    async def _async_refresh_native_sources(self) -> None:
        """Allow a later browse to recover optional startup discovery, without polling."""
        self._audio_sources_ready = False
        try:
            await self._radio_catalogue.async_refresh_sources()
            self._attr_source_list = list(self._radio_catalogue.previous_source_labels) or None
            self._audio_sources_ready = self._radio_catalogue.source_inventory_complete
        except (AudioCommandError, ValueError, TimeoutError):
            _LOGGER.warning("Optional native source history unavailable; keeping browse and other controls")
        finally:
            # Presence can be known even when optional content history fails.
            self._attr_source_list = list(self._radio_catalogue.previous_source_labels) or None

    async def async_will_remove_from_hass(self) -> None:
        """Cancel preparation/event waiting before removing this entity."""
        self._audio_removed = True
        self._cancel_cover_retry()
        self._cover_metadata_hash = None
        self._cover_cache = None
        self._source_generation += 1

        cancelled = False
        for task in {*self._discovery_tasks, *self._transport_tasks, self._announcement_task, self._source_task}:
            if task is not None and task is not asyncio.current_task():
                try:
                    await self._async_cancel_audio_task(task)
                except asyncio.CancelledError:
                    cancelled = True
        removal = asyncio.create_task(super().async_will_remove_from_hass())
        try:
            await self._async_cancel_audio_task(removal, cancel=False)
        except asyncio.CancelledError:
            cancelled = True
        removal.result()
        if cancelled:
            raise asyncio.CancelledError

    def _update_audio_metadata(self) -> None:
        """Publish qualified native feedback while retaining Miniserver fallback."""
        if self._audio_removed or self._audio_metadata is None or self._audio_player_id is None:
            return
        metadata = self._audio_metadata.get(self._audio_player_id)
        artwork_identity = (metadata.source, metadata.source_name, metadata.audio_path, metadata.parent_id) if metadata else None
        if artwork_identity != self._browse_artwork_identity:
            self._browse_artwork_identity = artwork_identity
            self._browse_artwork_revision += 1

        self._attr_shuffle = metadata.shuffle if metadata else None
        self._attr_repeat = (
            {AudioRepeatMode.OFF: RepeatMode.OFF, AudioRepeatMode.ALL: RepeatMode.ALL,
             AudioRepeatMode.ONE: RepeatMode.ONE}.get(metadata.repeat) if metadata else None
        )
        self._attr_media_title = metadata.title if metadata else None
        self._attr_media_artist = metadata.artist if metadata else None
        self._attr_media_album_name = metadata.album if metadata else None
        identity = audio_selection.native_track_identity(metadata)
        timing = (
            (identity, metadata.position, metadata.duration, metadata.received_at, metadata.playback_mode)
            if metadata else None
        )
        if identity != self._audio_timing_identity:
            self._audio_track_revision += 1
        if timing != self._audio_timing_sample:
            # Event-end callbacks retain the original wire sample. Reapplying
            # it would undo a newer native pause/resume clock adjustment.
            previous_timing = self._audio_timing_sample
            self._audio_timing_sample = timing
            continuous = False
            if (
                metadata and identity is not None and identity == self._audio_timing_identity
                and metadata.duration is not None and metadata.duration == self.media_duration
                and metadata.playback_mode == self._audio_timing_mode
                and self.media_position is not None and self.media_position_updated_at is not None
            ):
                expected = self.media_position
                if self._state == MediaPlayerState.PLAYING and metadata.playback_mode == "play":
                    expected = min(metadata.duration, expected + max(
                        0, (dt_util.utcnow() - self.media_position_updated_at).total_seconds()
                    ))
                # Only advancing native samples may reuse a playing anchor.
                # Zero/unchanged placeholders retain their established clock
                # repair path; paused offsets (even subsecond corrections)
                # remain exact. Raw samples and diagnostic freshness survive.
                if self._state == MediaPlayerState.PLAYING and metadata.playback_mode == "play":
                    continuous = bool(
                        metadata.position is not None and metadata.position > 0
                        and previous_timing is not None and metadata.position != previous_timing[1]
                        and abs(metadata.position - expected) <= 0.5
                    )
                else:
                    continuous = metadata.position is not None and metadata.position == self.media_position
            if continuous:
                pass
            elif (
                metadata
                and (metadata.position == 0 or (
                    metadata.playback_mode in ("pause", "stop") and metadata.position is None
                ) or (
                    previous_timing is not None
                    and metadata.position is not None
                    and metadata.position == previous_timing[1]
                ))
                and identity is not None
                and identity == self._audio_timing_identity and self.media_position is not None
            ):
                # Zero placeholders and unchanged offsets aren't fresh clock
                # anchors. Pause can resend the old positive offset before its
                # corrected position; preserve elapsed time through that gap.
                # A changed positive offset (including a rewind) is accepted.
                self._freeze_audio_position(dt_util.utcnow())
            else:
                self._attr_media_position = metadata.position if metadata else None
                self._attr_media_duration = metadata.duration if metadata else None
                self._attr_media_position_updated_at = metadata.position_updated_at if metadata else None
            self._audio_timing_identity = identity
            self._audio_timing_mode = metadata.playback_mode if metadata else None
        # Match the tested pilot: HA's native music subtitle needs this hint.
        # Clear it on events, unsupported/unknown metadata and stream loss.
        self._attr_media_content_type = (
            MediaType.MUSIC
            if metadata
            and metadata.event_active is False
            and (
                metadata.artist
                or metadata.album
                or metadata.source in {"Spotify", "AirPlay", "TuneIn", "Loxone Radio"}
            )
            else None
        )
        self._attr_media_image_url = self._audio_metadata.artwork_url(metadata.cover_url if metadata else None)
        # A player-specific image endpoint can keep its URL when the track changes.
        # Event-only timer transitions must not invalidate unchanged artwork.
        artwork_metadata = (
            replace(metadata, event=None, event_active=None, position=None, duration=None,
                    position_updated_at=None, playback_mode=None, received_at=None, playback_restrictions=None,
                    native_mode=None, native_power=None, shuffle=None, repeat=None, shuffle_switch_supported=None)
            if metadata
            else None
        )
        metadata_hash = sha256(repr(artwork_metadata).encode()).hexdigest()
        if metadata_hash != self._cover_metadata_hash:
            self._cancel_cover_retry()
            self._cover_metadata_hash = metadata_hash
            self._cover_cache = None
            # A fresh generation also avoids a browser's old failed-cover cache
            # when the same track returns after reload or another source.
            self._attr_media_image_hash = f"{metadata_hash}-{uuid4().hex}"
        # Once an HA action settles, genuine other-app playback can become
        # last-good too. Unexpected identity changes need a second playing
        # sample: one delayed old reply must not replace a confirmed visit.
        previous = self._source_feedback
        state_identity = (
            (metadata.player_id, metadata.source, metadata.source_name, metadata.audio_path, metadata.parent_id)
            if metadata and metadata.source and metadata.audio_path else None
        )
        # Invalidation is separate from native readiness. A changed input can
        # be observed while the first new row is intentionally unqualified;
        # retain that fact even if HA coalesces an A -> B -> A publication.
        # Empty rows and same-input reservations do not invent a new identity.
        observed_identity = (
            (metadata.player_id, metadata.source, metadata.source_name, metadata.audio_path, metadata.parent_id)
            if metadata and metadata.source else None
        )
        if observed_identity is not None and observed_identity != self._linein_observed_identity:
            self._linein_observed_identity = observed_identity
            self._linein_identity_revision += 1
        identity_current = self._audio_state_identity in (None, state_identity)
        self._audio_state_feedback = (
            metadata if state_identity is not None and identity_current else None
        )
        self._audio_state_identity = state_identity
        self._audio_state_generation = self._source_generation
        if self._source_task is None and self._announcement_task is None:
            self._audio_metadata.refresh_incomplete_modes(self._audio_player_id, previous)
        settled = self._source_task is None
        eligible = audio_sources.passive_history_eligible(
            metadata, previous, settled=settled, initial_generation=self._source_generation == 0,
        )
        accept_return = True
        if settled and self._source_return_rejection is not None and metadata is not None:
            saved, rejected = self._source_return_rejection
            if metadata.source == saved.source and metadata.source_name == saved.source_name:
                identity = metadata.audio_path
                if metadata.audio_path == saved.audio_path and eligible:
                    self._source_return_rejection = None
                elif metadata.audio_path:
                    if rejected is None or identity == rejected:
                        # Continuing a rejected return is truthful now-playing,
                        # not permission to replace the preceding bookmark.
                        self._source_return_rejection = (saved, identity)
                        accept_return = False
                    elif eligible:
                        # A different later selection can qualify by the normal
                        # passive two-sample rule. This is not an issuer claim.
                        self._source_return_rejection = None
                    else:
                        accept_return = False
        source_label = self._radio_catalogue.remember_source(
            metadata, intent=None if settled else self._source_target,
            accept=accept_return and eligible and self._can_source_control(),
        ) if self._radio_catalogue is not None else None
        self._source_feedback = metadata
        if self._radio_catalogue is not None:
            self._attr_source_list = list(self._radio_catalogue.previous_source_labels) or None
        self._attr_source = source_label or (metadata.source if metadata else None)
        # Preserve common Loxone attributes and native playback state. None is
        # unknown (including disconnect), not an observed event completion.
        self._attr_extra_state_attributes.update(
            audio_event=metadata.event if metadata else None,
            audio_event_active=metadata.event_active if metadata else None,
        )
        self.async_schedule_update_ha_state()

        # Leader mode feedback also changes followers' native HA mode indicators.
        if self._audio_grouping is not None:
            for entity in tuple(self._audio_grouping.entities.values()):
                if entity is not self and entity._audio_mode_entity() is self:
                    entity.async_schedule_update_ha_state()

    async def async_get_media_image(self) -> tuple[bytes | None, str | None]:
        """Supply a valid native HA cover without global URL-only caching."""
        async with self._cover_lock:
            key = (self.media_image_url, self.media_image_hash)
            if self._cover_cache is not None and self._cover_cache[0] == key:
                return self._cover_cache[1]
            image = None
            if key[0] and not self._audio_removed:
                try:
                    content, _ = await self._async_fetch_image(key[0])
                    image = await self.hass.async_add_executor_job(decoded_cover, content)
                except (ClientError, TimeoutError):
                    pass
            if key != (self.media_image_url, self.media_image_hash) or self._audio_removed:
                # An older in-flight fetch must not paint over a new track.
                image = None
            elif image is not None:
                if self._cover_retry_cancel is not None:
                    # Another client can recover before the retry fires. Publish
                    # a new URL for browsers which already cached the fallback.
                    self._cancel_cover_retry()
                    self._attr_media_image_hash = f"{self._cover_metadata_hash}-{uuid4().hex}"
                    key = (self.media_image_url, self.media_image_hash)
                    self.async_schedule_update_ha_state()
                self._cover_cache = (key, image)
                return image
            elif key[0]:
                self._schedule_cover_retry(key)
            # Core caches successful image responses for an hour. A failed
            # endpoint gets one demand-triggered URL refresh, not network polling.
            return await self.hass.async_add_executor_job(music_placeholder)

    @callback
    def _cancel_cover_retry(self) -> None:
        """Cancel the single entity-owned image retry, if any."""
        if self._cover_retry_cancel is not None:
            self._cover_retry_cancel()
            self._cover_retry_cancel = None

    @callback
    def _schedule_cover_retry(self, key: tuple[str, str]) -> None:
        """Let native clients retry a failed cover through a fresh cache key."""
        if self._cover_retry_cancel is not None:
            return

        @callback
        def retry(_now: datetime) -> None:
            if self._audio_removed or key != (self.media_image_url, self.media_image_hash):
                return
            self._cover_retry_cancel = None
            self._attr_media_image_hash = f"{self._cover_metadata_hash}-{uuid4().hex}"
            self.async_schedule_update_ha_state()

        self._cover_retry_cancel = async_call_later(self.hass, ARTWORK_RETRY_SECONDS, retry)

    def _freeze_audio_position(self, now: datetime) -> None:
        """Freeze once whichever feedback transport reports a stop first."""
        if self.media_position is not None and self.media_position_updated_at is not None:
            if self._audio_timing_mode == "play" and (
                self._audio_commands_enabled or self._state == MediaPlayerState.PLAYING
            ):
                elapsed = max(0, (now - self.media_position_updated_at).total_seconds())
                self._attr_media_position = min(self.media_duration, self.media_position + elapsed)
            self._attr_media_position_updated_at = now

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose the clock freeze without overriding native playback state."""
        attrs = super().extra_state_attributes or {}

        if self._audio_metadata is None:
            return attrs
        linein = linein_transport_feedback(
            self._audio_state_feedback, now=dt_util.utcnow(),
            qualified=self.available and self._native_feedback_state() is not None,
        )
        if linein is not None:
            linein["intent"] = self._source_generation
        return {
            **attrs,
            "loxone_linein_feedback": linein,
            "loxone_linein_identity_revision": self._linein_identity_revision,
            "daily_report_protocol": 2 if self._audio_grouping is not None and self._audio_commands_enabled else None,
            **({"daily_report": self._daily_report} if hasattr(self, "_daily_report") else {}),
            "loxone_group_control": self._audio_grouping.control_descriptor(self._audio_player_id) if self._audio_grouping is not None else None,
            "loxone_group_presentation": self._audio_grouping.presentation.display() if self._audio_grouping is not None else None,
            "loxone_room_volume_level": self._room_volume_percent / 100 if self._room_volume_percent is not None else None,
            "loxone_group_volume_level": (
                self._audio_grouping.volume_level(self._audio_player_id)
                if self._audio_grouping is not None and self._audio_player_id in self._audio_grouping.entities else None
            ),
            "audio_track_id": (
                sha256(repr((self._audio_timing_identity, self._audio_track_revision)).encode()).hexdigest()
                if self._audio_timing_identity is not None else None
            ),
            "audio_position_frozen": (
                self._audio_timing_mode != "play" if self.media_position is not None else None
            ),
        }

    def _native_feedback_state(self) -> MediaPlayerState | None:
        """Bound native precedence to this room, content, intent and live cache."""
        row = self._audio_state_feedback
        if (
            not self._audio_commands_enabled or self._audio_removed
            or row is None or self._audio_metadata is None
            or self._audio_metadata.get(self._audio_player_id) is not row
            or self._audio_state_generation != self._source_generation
            or self._source_target is not None or self._announcement_task is not None
            or self._audio_source_uncertain() or not row.event_idle
            or row.event_active is not False or row.player_id != self._audio_player_id
            or row.received_at is None
            or not 0 <= (dt_util.utcnow() - row.received_at).total_seconds() <= 30
        ):
            return None
        return {"play": MediaPlayerState.PLAYING, "pause": MediaPlayerState.PAUSED}.get(row.control_mode)

    async def async_audio_group_presentation(self, action, name=None, revision=None, group_id=None, preset_id=None, override_existing_membership=False, include_volumes=False):
        if self._audio_grouping is None:
            raise HomeAssistantError('Audio grouping unavailable.')
        await self._audio_grouping.presentation.async_action(
            self, action, name=name, revision=revision, group_id=group_id,
            preset_id=preset_id, override_existing_membership=override_existing_membership, include_volumes=include_volumes)

    @audio_operation('audio_group_manage')
    async def async_audio_group_manage(self, action, revision=None, members=(), group_id=None, override_existing_membership=False):
        if self._audio_grouping is None:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_grouping_unavailable")
        await self._audio_grouping.async_manage(self, action, revision, members, group_id,
                                              override_existing_membership=override_existing_membership)

    @audio_operation('join')
    async def async_join_players(self, group_members):
        """Standard HA additive join through this entry's native owner only."""
        if self._audio_grouping is None:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_grouping_unavailable")
        await self._audio_grouping.async_join(self, group_members)

    @audio_operation('unjoin')
    async def async_unjoin_player(self):
        """Detach this player, preserving the remaining native membership."""
        if self._audio_grouping is None:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_grouping_unavailable")
        await self._audio_grouping.async_unjoin(self)

    @property
    def group_members(self):
        members = self._audio_grouping.members(self._audio_player_id) if self._audio_grouping is not None else None
        return list(members) if members is not None else None

    def _audio_mode_entity(self):
        """Keep mode ownership separate from source, announcement and room controls."""
        return self._audio_grouping.mode_target(self._audio_player_id) if self._audio_grouping is not None else self

    def _audio_mode_metadata(self):
        target = self._audio_mode_entity()
        return target._audio_metadata.get(target._audio_player_id) if target is not None and target._audio_metadata is not None else None

    @property
    def shuffle(self) -> bool | None:
        metadata = self._audio_mode_metadata()
        return metadata.shuffle if metadata is not None else None

    @property
    def repeat(self) -> RepeatMode | None:
        metadata = self._audio_mode_metadata()
        return {AudioRepeatMode.OFF: RepeatMode.OFF, AudioRepeatMode.ALL: RepeatMode.ALL,
                AudioRepeatMode.ONE: RepeatMode.ONE}.get(metadata.repeat) if metadata is not None else None

    def _can_set_audio_mode(self, operation: str) -> bool:
        """Only the current playback owner's native capability enables a mode."""
        target = self._audio_mode_entity()
        row = self._audio_mode_metadata()
        return bool(target is not None and not self._audio_removed
                    and target._audio_commands_enabled and target._audio_commands is not None
                    and not target._audio_removed and target._audio_player_id is not None
                    and row is not None and row.event_active is False and row.received_at is not None
                    and 0 <= (dt_util.utcnow() - row.received_at).total_seconds() <= 30
                    and audio_mode_supported(row, operation))

    @audio_operation('shuffle_set')
    async def async_set_shuffle(self, shuffle: bool) -> None:
        """Set a literal mode; feedback, not this request, owns the HA indicator."""
        if type(shuffle) is not bool:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_playback_unavailable")
        await self._async_set_audio_mode("shuffle", shuffle)

    @audio_operation('repeat_set')
    async def async_set_repeat(self, repeat: RepeatMode) -> None:
        """Map HA's standard Off/All/One to native 0/1/3 explicitly."""
        modes = {RepeatMode.OFF: AudioRepeatMode.OFF, RepeatMode.ALL: AudioRepeatMode.ALL,
                 RepeatMode.ONE: AudioRepeatMode.ONE}
        if not isinstance(repeat, str) or repeat not in modes:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_playback_unavailable")
        await self._async_set_audio_mode("repeat", modes[repeat])

    async def _async_set_audio_mode(self, operation: str, value: bool | AudioRepeatMode) -> None:
        """Share existing newest-action transport ownership, without playback."""
        target = self._audio_mode_entity()
        if (target is None or not self._can_set_audio_mode(operation)
            or self._announcement_task is not None or self._audio_source_uncertain()
            or target._announcement_task is not None or target._audio_source_uncertain()):
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_playback_unavailable")
        commands, metadata, player = target._audio_commands, target._audio_metadata, target._audio_player_id
        original = metadata.get(player)
        observed = target._audio_state_feedback if target._native_feedback_state() is not None else None
        observed_generation = target._source_generation
        generation, owner = None, False
        valid = True
        requester_generation = self._source_generation
        context_current, release_context = (
            self._audio_grouping.watch_mode_context(self._audio_player_id)
            if self._audio_grouping is not None else (lambda: True, lambda: None)
        )

        def current() -> bool:
            nonlocal valid
            snapshot = metadata.get(player)
            valid = bool(
                valid and context_current() and self._audio_mode_entity() is target
                and (generation is None or generation == target._source_generation)
                and (target is self or requester_generation == self._source_generation)
                and self._can_set_audio_mode(operation) and self._announcement_task is None
                and target._announcement_task is None and not target._audio_removed
                and not self._audio_source_uncertain() and not target._audio_source_uncertain()
                and snapshot is not None
                and all(getattr(original, field) == getattr(snapshot, field)
                        for field in ("audio_path", "source_name", "parent_id", "native_mode"))
            )
            return valid

        # Observe original native validity even while the previous owner's socket
        # drains. Ownership is checked once acquired; stable takeover is valid.
        # A matching later frame must never revive a native-invalidated request.
        remove = metadata.async_add_listener(player, current)
        remove_requester = metadata.async_add_listener(self._audio_player_id, current) if target is not self else lambda: None
        try:
            generation, owner = await target._async_begin_source_action()
            # A mode request supersedes transport ownership, not playback.
            # Carry only the already-qualified, unchanged observation across
            # this single intent; its clock, raw state and freshness stay native.
            if (observed is not None and generation == observed_generation + 1
                and target._audio_state_feedback is observed
                and metadata.get(player) is observed and current()):
                target._audio_state_generation = generation
            if operation == "shuffle":
                await commands.async_set_shuffle(player, value, is_current=current)
            else:
                await commands.async_set_repeat(player, value, is_current=current)
            if not current():
                raise AudioCommandError("Native mode context changed before completion")
        except (AudioCommandError, ValueError, TimeoutError):
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_playback_failed") from None
        finally:
            remove()
            remove_requester()
            release_context()
            target._finish_source_action(owner)

    def _can_source_control(self) -> bool:
        """Native group content belongs to its leader, not to each follower."""
        return bool(
            self._audio_commands_enabled and self._audio_commands is not None
            and self._audio_metadata is not None and self._audio_player_id is not None
            and not self._audio_removed
            and (self._source_context_guard is None or self._source_context_guard())
            and (self._audio_grouping is None or self._audio_grouping.media_source_leader(self._audio_player_id))
        )

    def _can_announce(self) -> bool:
        """Require opt-in control and exact-player event completion ownership."""
        return bool(
            self._audio_commands_enabled
            and self._audio_commands is not None
            and self._audio_metadata is not None
            and self._audio_player_id is not None
            and not self._audio_removed
            and (self._audio_grouping is None or self._audio_grouping.independent(self._audio_player_id))
        )

    async def _async_cancel_audio_task(self, task: asyncio.Task, *, cancel: bool = True) -> None:
        """Cancellation requests never detach an owned transport's cleanup."""
        if cancel and not task.cancelling():
            task.cancel()
        waiter = asyncio.gather(task, return_exceptions=True)
        cancelled = False
        while not waiter.done():
            try:
                await asyncio.shield(waiter)
            except asyncio.CancelledError:
                cancelled = True
        if cancelled:
            raise asyncio.CancelledError

    async def _async_begin_source_action(self) -> tuple[int, bool]:
        """One owner for Source/Browse/Seek; newest explicit intent supersedes it."""
        if self._audio_grouping is not None and self._audio_player_id in self._audio_grouping.native._scope:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_grouping_busy")
        task = asyncio.current_task()
        if self._source_task is task:
            return self._source_generation, False
        previous = self._source_task
        # Transfer an unresolved exact-return obligation before invalidating its
        # owner or awaiting socket cleanup. The departed caller must not write
        # this state later, nor may its wrong feedback become a native no-op.
        self._retain_unconfirmed_source_return(self._source_target)
        self._source_generation += 1
        generation = self._source_generation
        self._source_task = task
        self._source_target = None
        if self._source_context_release is not None:
            self._source_context_release()
        self._source_context_guard = None
        self._source_context_release = None
        try:
            if self._audio_grouping is not None:
                self._source_context_guard, self._source_context_release = self._audio_grouping.watch_source_context()
                if self._audio_grouping.fixed_group(self._audio_player_id) is not None:
                    base_guard, base_release = self._source_context_guard, self._source_context_release
                    content_guard, content_release = self._audio_grouping.reserve_fixed_content(self)
                    self._source_context_guard = lambda: base_guard() and content_guard()
                    self._source_context_release = lambda: (content_release(), base_release())
            if previous is not None:
                await self._async_cancel_audio_task(previous)
            # Ordinary play/skip controls also own native transports, even
            # when they did not start a Source action. Drain those sockets
            # before this newer intent dispatches; the same shielded cleanup
            # survives an intervening third selection.
            for pending in tuple(self._transport_tasks):
                if pending is not task and pending is not previous:
                    await self._async_cancel_audio_task(pending)
            if self._source_task is not task or generation != self._source_generation or self._audio_removed:
                raise asyncio.CancelledError
            # Supersede only this player's old source observer, AFTER its
            # transport cleanup. Announcement and durable provider ownership
            # remain separate; this is a new explicit action, never replay A.
            release = (
                self._audio_commands.source_fences.get(self._audio_player_id)
                if self._audio_commands is not None else None
            )
            if release is not None:
                release()
        except BaseException:
            self._finish_source_action(True)
            raise
        return generation, True

    def _retain_unconfirmed_source_return(self, target: RadioTarget | None) -> None:
        """Carry an unresolved exact target, never authority to replay its write."""
        if (
            isinstance(target, CatalogueTarget) and target.return_session is not None
            and self._audio_commands is not None and self._audio_metadata is not None
            and self._audio_player_id is not None
            and self._audio_player_id in self._audio_commands.source_fences
        ):
            saved = target.return_session
            snapshot = self._audio_metadata.get(self._audio_player_id)
            rejected = (
                snapshot.audio_path
                if snapshot is not None and snapshot.source == saved.source
                and snapshot.source_name == saved.source_name and snapshot.audio_path else None
            )
            self._source_return_rejection = (saved, rejected)

    def _finish_source_action(self, owner: bool) -> None:
        """Obsolete and nested actions cannot clear a newer intent's ownership."""
        if owner and self._source_task is asyncio.current_task():
            if self._source_context_release is not None:
                self._source_context_release()
            self._source_context_guard = None
            self._source_context_release = None
            self._source_task = None
            self._source_target = None
            if self._radio_catalogue is not None:
                self._attr_source_list = list(self._radio_catalogue.previous_source_labels) or None

    @audio_operation('select_source')
    async def async_select_source(self, source: str) -> None:
        """Return to the exact room's last native provider selection or input."""
        if (
            not self._can_source_control()
            or self._radio_catalogue is None
            or (
                source not in self._radio_catalogue.source_choices
                and source not in self._radio_catalogue.source_descriptors
            )
            or self._announcement_task is not None
        ):
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_playback_unavailable")
        generation, owns_action = await self._async_begin_source_action()

        def selected(target: RadioTarget) -> None:
            self._source_target = target

        def native_available() -> bool:
            return (
                self._source_generation == generation
                and self._can_source_control() and self._announcement_task is None
                and self._audio_player_id not in self._audio_commands.announcement_fences
            )

        try:
            route = await audio_selection.async_source_route(
                self._audio_commands, self._audio_metadata, self._radio_catalogue, self._audio_player_id, source,
                is_current=lambda: generation == self._source_generation,
                ensure_snapshot=lambda: self._async_ensure_source_snapshot(generation),
                native_is_available=native_available,
                on_target=selected, environment=audio_sources.environment,
                allow_native_noop=self._source_return_rejection is None,
            )
            if route.media_id is not None:
                await self._async_play_radio(route.media_id, expected_native=route.original, source_return=True)
        except audio_selection.SourceContentRequiredError:
            descriptor = self._radio_catalogue.source_descriptors.get(source)
            folder = {
                "tunein": "Radio", "loxoneradio": "Loxone Radio",
                "library": "Local Library", "spotify": "Spotify",
            }.get(getattr(descriptor, "service", None), "Radio")
            raise HomeAssistantError(
                f"Choose and play content in Browse media > {folder}. "
                "Then use Source to return to this room's selection."
            ) from None
        except (AudioCommandError, ValueError, TimeoutError, ClientError):  # fmt: skip
            _LOGGER.warning("Audio source selection failed; no automatic retry was sent")
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_playback_failed") from None
        finally:
            self._finish_source_action(owns_action)

    async def _async_ensure_source_snapshot(self, generation: int) -> None:
        """Bootstrap only absent metadata, never replace a newer household state."""
        if self._audio_metadata.get(self._audio_player_id) is not None:
            return

        def current() -> bool:
            return (
                self._can_source_control() and self._source_generation == generation
                and self._announcement_task is None
                and self._audio_player_id not in self._audio_commands.source_fences
                and self._audio_player_id not in self._audio_commands.announcement_fences
            )

        await self._audio_metadata.async_ensure_snapshot(
            self._audio_commands, self._audio_player_id, is_current=current,
        )

    @audio_operation('browse_media')
    async def async_browse_media(
        self, media_content_type: str | None = None, media_content_id: str | None = None,
    ) -> BrowseMedia:
        """Expose native source discovery through HA's standard media browser."""
        if not self._can_source_control() or self._radio_catalogue is None:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_playback_unavailable")
        if media_content_type not in (None, RADIO_MEDIA_TYPE):
            message = "Only the native Audio Server catalogue can be browsed"
            raise BrowseError(message)
        try:
            async with self._async_discovery(source_control=True):
                cold_root = not self._audio_sources_ready and media_content_id in (None, "", "pyloxone-radio:root")
                if cold_root:
                    await self._async_refresh_native_sources()
                result = to_ha_browse(await self._radio_catalogue.async_browse(media_content_id))
                if not self._audio_sources_ready and not cold_root:
                    await self._async_refresh_native_sources()
                if self._audio_removed:
                    raise HomeAssistantError(
                        translation_domain=DOMAIN, translation_key="audioserver_playback_unavailable"
                    )
                if self._radio_catalogue.favourites is not None:
                    self._source_favourites = self._radio_catalogue.favourites
                self._attr_source_list = list(self._radio_catalogue.previous_source_labels) or None
                self.async_write_ha_state()
                self._proxy_browse_artwork([result])
        except (AudioCommandError, ValueError, TimeoutError):
            message = "Audio sources could not be loaded; browse again"
            raise BrowseError(message) from None
        return result

    @audio_operation('search_media')
    async def async_search_media(self, query: SearchMediaQuery) -> SearchMedia:
        """Search native indexed providers, restricted by the requested folder."""
        if not self._can_source_control() or self._radio_catalogue is None:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_playback_unavailable")
        if query.media_content_type not in (None, RADIO_MEDIA_TYPE):
            message = "Only the native Audio Server catalogue can be searched"
            raise SearchError(message)
        try:
            async with self._async_discovery(source_control=True):
                native_result = await self._radio_catalogue.async_search(
                    query.search_query, query.media_content_id,
                    media_filter_classes=query.media_filter_classes,
                )
                result = to_ha_search(native_result)
                self._proxy_browse_artwork(result.result)
                return result
        except (AudioCommandError, ValueError, TimeoutError):
            message = "Audio search failed; refine the query and try again"
            raise SearchError(message) from None

    def _proxy_browse_artwork(self, items: list[BrowseMedia]) -> None:
        """Reuse HA's token-protected image route, including HTTP native covers."""
        for item in items:
            if item.thumbnail:
                image_id = None
                if item.media_class == "channel" and self._radio_catalogue.artwork(item.media_content_id) == LINE_IN_FIT_ARTWORK:
                    image_id = "line-in-native-inset-v1"
                item.thumbnail = self.get_browse_image_url(
                    RADIO_MEDIA_TYPE, item.media_content_id, media_image_id=image_id,
                )
            if item.children:
                self._proxy_browse_artwork(item.children)

    async def async_get_browse_image(
        self, media_content_type: str, media_content_id: str, media_image_id: str | None = None,  # noqa: ARG002
    ) -> tuple[bytes | None, str | None]:
        """Return artwork only for this entity's currently discovered catalogue."""
        if self._audio_removed or self._radio_catalogue is None or media_content_type != RADIO_MEDIA_TYPE:
            return None, None
        try:
            image = self._radio_catalogue.artwork(media_content_id)
        except ValueError:
            return None, None
        catalogue = self._radio_catalogue
        target = None
        try:
            target = catalogue.resolve(media_content_id)
        except ValueError:
            pass  # Navigation SVGs are not registered media targets.
        if isinstance(target, CatalogueTarget) and target.service in ("library", "spotify"):
            fallback_image = catalogue.artwork(media_content_id, fallback=True)
            fallback = (BROWSE_ARTWORK[fallback_image], "image/svg+xml")
            if not self._can_source_control():
                return fallback
            commands, metadata = self._audio_commands, self._audio_metadata
            generation, revision = self._source_generation, self._browse_artwork_revision
            origin, origin_current = (self._audio_artwork_origin_binding()
                                      if self._audio_artwork_origin_binding else (None, lambda: False))
            release_context = None
            ticket = None
            admitted = False
            try:
                async with self._async_discovery(source_control=True), asyncio.timeout(10):
                    authenticated = commands.authentication_guard()
                    context_current, release_context = self._audio_grouping.watch_source_context() if self._audio_grouping else (lambda: True, lambda: None)

                    def current():
                        try:
                            return bool(
                                not self._audio_removed and self._radio_catalogue is catalogue
                                and self._audio_commands is commands and self._audio_metadata is metadata
                                and self._source_generation == generation and self._browse_artwork_revision == revision
                                and authenticated() and context_current() and self._can_source_control()
                                and catalogue.resolve(media_content_id) is target
                            )
                        except ValueError:
                            return False

                    if not current():
                        return None, None
                    if self._browse_artwork_waiters or self._browse_artwork_active + len(self._browse_artwork_decodes) >= 2:
                        if len(self._browse_artwork_waiters) >= 64:
                            return fallback
                        ticket = object()
                        self._browse_artwork_waiters.append(ticket)
                        while (self._browse_artwork_waiters[0] is not ticket
                               or self._browse_artwork_active + len(self._browse_artwork_decodes) >= 2):
                            self._browse_artwork_capacity.clear()
                            if not current():
                                return None, None
                            await self._browse_artwork_capacity.wait()
                            if not current():
                                return None, None
                        self._browse_artwork_waiters.remove(ticket)
                        ticket = None
                    self._browse_artwork_active += 1
                    admitted = True
                    self._browse_artwork_capacity.set()
                    if not current():
                        return None, None
                    candidates = await catalogue.async_artwork_candidates(media_content_id)
                    alias_attempted = False
                    for candidate in candidates:
                        if not current():
                            return None, None
                        url = metadata.artwork_url(candidate)
                        if url is None or candidate.startswith("//"):
                            continue
                        configured_alias = target.service == "library" and urlsplit(url)[:2] != urlsplit(metadata.artwork_url("/"))[:2]
                        def alias_current():
                            return current() and origin_current()
                        try:
                            async with asyncio.timeout(3):
                                if configured_alias:
                                    if (alias_attempted or target.account != "nouser"
                                            or not ((target.kind == "item" and not target.is_context)
                                                    or (not target.thumbnail and target.kind == "folder"))):
                                        continue
                                    alias_attempted = True
                                    url = await async_configured_local_cover_url(
                                        self.hass, candidate, origin=origin, current=alias_current,
                                    )
                                    if url is None:
                                        continue
                                    if urlsplit(url)[:2] != urlsplit(metadata.artwork_url("/"))[:2]:
                                        continue
                                result = await async_bounded_cover(
                                    self.hass, url, decodes=self._browse_artwork_decodes,
                                    on_capacity=self._browse_artwork_capacity.set,
                                    **({"configured_alias": True, "current": alias_current} if configured_alias else {}),
                                )
                        except (ClientError, TimeoutError, ValueError):
                            result = None
                        if not current() or (configured_alias and not origin_current()):
                            return None, None
                        if result:
                            return result
                    if not current():
                        return None, None
            except (ValueError, ClientError, TimeoutError, AudioCommandError, HomeAssistantError):
                pass
            finally:
                try:
                    if release_context is not None:
                        release_context()
                finally:
                    if ticket is not None:
                        self._browse_artwork_waiters.remove(ticket)
                    if admitted:
                        self._browse_artwork_active -= 1
                    self._browse_artwork_capacity.set()
            return fallback
        if image in BROWSE_ARTWORK:
            return BROWSE_ARTWORK[image], "image/svg+xml"
        # Native local covers may be root-relative. Reuse the same entry-bound
        # origin resolver as now-playing; never resolve them against HA itself.
        image_url = self._audio_metadata.artwork_url(image)
        if image_url is None:
            return None, None
        catalogue = self._radio_catalogue
        target = catalogue.resolve(media_content_id)
        if isinstance(target, CatalogueTarget) and target.audio_path and (
            target.service == "loxoneradio"
            or (target.kind == "station" and target.audio_path.startswith("tunein:")
                and target.audio_path.partition(":")[2].strip())
        ):
            try:
                result = await async_fitted_radio_cover(self.hass, image_url)
                if (self._audio_removed or self._radio_catalogue is not catalogue
                        or catalogue.resolve(media_content_id) != target):
                    return None, None
                return result
            except (ValueError, ClientError, TimeoutError):
                return None, None
        return await self._async_fetch_image(image_url)

    async def _async_play_radio(  # noqa: PLR0912, PLR0915 - one dispatch boundary
        self, media_id: str, *, expected_native: AudioZoneMetadata | None = None, source_return: bool = False,
        native_current: Callable[[], bool] | None = None,
        native_environment: audio_sources.SourceEnvironment | None = None,
    ) -> None:
        """Select only this entity's discovered station, under its source fence."""
        commands, metadata, player = self._audio_commands, self._audio_metadata, self._audio_player_id
        if (
            not self._can_source_control() or self._radio_catalogue is None
            or commands is None or metadata is None or player is None
            or self._announcement_task is not None
        ):
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_playback_unavailable")
        try:
            target = self._radio_catalogue.resolve(media_id)
            if not self._radio_catalogue._item(target).can_play:
                raise ValueError("The discovered item is not playable")
        except ValueError:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_playback_failed") from None
        generation, owns_action = await self._async_begin_source_action()


        try:

            self._source_target = target

            def available() -> bool:
                return (
                    self._can_source_control() and self._announcement_task is None
                    and self._source_generation == generation
                    and (native_current is None or native_current())
                )

            def confirmed(snapshot: AudioZoneMetadata) -> None:
                # The observer qualifies post-dispatch playback. A matching
                # frame during preparation is not this visit's success.
                if available():
                    self._radio_catalogue.remember_source(snapshot, intent=None if source_return else target)
                    if self._source_return_rejection is not None:
                        saved, _ = self._source_return_rejection
                        if snapshot.source == saved.source and snapshot.source_name == saved.source_name:
                            self._source_return_rejection = None

            await self._async_ensure_source_snapshot(generation)
            current = expected_native if expected_native is not None else metadata.get(player)
            if current is None:
                msg = "Initial native source identity is missing; no command was sent"
                raise AudioCommandError(msg)  # noqa: TRY301 - translated source-action boundary


            if target.kind == "favourite" and target.favourite is not None:
                await audio_sources.async_select_favourite(
                    commands, metadata, target.favourite, is_available=available,
                    expected_native=current, on_confirmed=confirmed, source_return=source_return,
                )
            elif target.kind == "station":
                await audio_sources.async_select_radio_station(
                    commands, metadata, player,
                    target.service, target.audio_path, is_available=available,
                    expected_native=current, on_confirmed=confirmed, source_return=source_return,
                    **({"environment": native_environment} if native_environment is not None else {}),
                )
            elif isinstance(target, CatalogueTarget):
                await audio_sources.async_select_catalogue(
                    commands, metadata, player, target, is_available=available, expected_native=current,
                    on_confirmed=confirmed, source_return=source_return,
                    **({"environment": native_environment} if native_environment is not None else {}),
                )
            else:
                raise ValueError  # noqa: TRY301 - share the translated unsupported-selection error


        except (AudioCommandError, ValueError, TimeoutError, ClientError):
            _LOGGER.warning("Audio content selection failed; no automatic retry was sent")
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_playback_failed") from None
        finally:
            if source_return and available():
                self._retain_unconfirmed_source_return(target)
            self._finish_source_action(owns_action)

    @audio_operation('play_media')
    async def async_play_media(self, media_type: str, media_id: str, **kwargs: Any) -> None:
        """Replay qualified native items or preserve existing Browse/announcement paths."""
        if ((isinstance(media_id, str) and media_id.startswith("pyloxone-native:"))
                or (media_type in ("music", "podcast", "channel") and kwargs.get("announce") is not True)):
            reference = decode_native_content_id(media_id, self._audio_content_server, self._audio_player_id)
            if (reference is None or media_type != reference.media_type or kwargs.get("announce") is True
                    or kwargs.get("enqueue") not in (None, "play")):
                raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_playback_unavailable")
            target = self._native_replay_target(reference)
            if target is None:
                raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_playback_unavailable")
            catalogue = self._radio_catalogue
            inventory = catalogue._source_inventory_revision
            # Bind occurrence before source takeover or discovery can yield.
            # Equality after A -> B -> A cannot revive this pending request.
            identity_revision = self._linein_identity_revision
            dispatched = False
            valid = True

            def native_current():
                nonlocal valid
                valid = bool(valid and self._radio_catalogue is catalogue
                             and catalogue._source_inventory_revision == inventory
                             and (dispatched or self._linein_identity_revision == identity_revision)
                             and self._native_replay_target(reference) is not None)
                return valid

            class NativeReplayEnvironment(audio_sources.SourceEnvironment):
                async def async_observed_change(environment, commands, metadata, player_id, send, matches, **options):
                    async def native_send(guard, sent):
                        def on_send():
                            nonlocal dispatched
                            # The real transport calls this after its final
                            # guard, immediately before its one playback write.
                            sent()
                            dispatched = True

                        await send(guard, on_send)

                    return await super().async_observed_change(
                        commands, metadata, player_id, native_send, matches, **options,
                    )

            media_id = catalogue._item(target).media_content_id
            await self._async_play_radio(
                media_id, native_current=native_current, native_environment=NativeReplayEnvironment(),
            )
            return
        if media_type == RADIO_MEDIA_TYPE:
            if kwargs.get("announce") is True or kwargs.get("enqueue") not in (None, "play"):
                raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_playback_unavailable")
            await self._async_play_radio(media_id)
            return
        extra = kwargs.get("extra")
        if isinstance(extra, dict) and "announcement_target" in extra:
            try:
                from pyloxone_audio.announcement_options import normalize_announcement_options
                options = normalize_announcement_options(extra, self.volume_level)
                if (kwargs.get("announce") is not True or kwargs.get("enqueue") not in (None, "play")
                    or not isinstance(media_id, str) or not media_id.strip()
                    or self._audio_grouping is None):
                    raise ValueError("Explicit announcement unavailable")
                await self._audio_grouping.async_explicit_announcement(self, media_id, options)
            except (AudioCommandError, ValueError, TimeoutError, OSError, ClientError):
                raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_announcement_failed") from None
            return
        if extra is None:
            extra = {}
        if isinstance(extra, dict) and extra.get("daily_report_group") is True:
            from pyloxone_audio.report import REPORT_VOLUME
            report_id = extra.get("report_id")
            if (kwargs.get("announce") is not True or extra.get("volume") != REPORT_VOLUME / 100
                or not isinstance(report_id, str) or len(report_id) != 32
                or any(c not in "0123456789abcdef" for c in report_id)
                or not isinstance(media_id, str) or not media_id.strip()
                or self._audio_grouping is None):
                raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_announcement_unavailable")
            try:
                await self._audio_grouping.async_report(self, media_id, report_id)
            except (AudioCommandError, ValueError, TimeoutError, OSError, ClientError):
                raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_announcement_failed") from None
            return
        volume = extra.get("volume", self.volume_level) if isinstance(extra, dict) else None
        if (
            not self._can_announce()
            or kwargs.get("announce") is not True
            or self._announcement_task is not None
            or self._source_task is not None
            or spotify_room_uncertain(self.hass, self.unique_id, self._audio_player_id)
            or self._audio_player_id in getattr(self._audio_commands, "source_fences", {})
            or self._audio_player_id in getattr(self._audio_commands, "announcement_fences", {})
            or not isinstance(media_id, str)
            or not media_id.strip()
            or isinstance(volume, bool)
            or not isinstance(volume, (int, float))
            or not 0 <= volume <= 1
        ):
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_announcement_unavailable")
        self._announcement_task = asyncio.current_task()
        generation = self._source_generation
        try:
            data, duration = await audio_announcement.async_prepare_announcement(self.hass, media_id, self.entity_id)
            await audio_announcement.async_send_announcement(
                self.hass,
                self._audio_commands,
                self._audio_metadata,
                self._audio_player_id,
                data,
                duration,
                round(volume * 100),
                is_available=lambda: self._can_announce() and self._source_generation == generation,
            )
        except (AudioCommandError, HomeAssistantError, ValueError, TimeoutError, OSError, ClientError):  # fmt: skip
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="audioserver_announcement_failed"
            ) from None
        finally:
            self._announcement_task = None

    def _can_seek(self) -> bool:
        """Require an explicit track-seek bit on a current supported snapshot."""
        metadata = (
            self._audio_metadata.get(self._audio_player_id)
            if (self._audio_metadata is not None and self._audio_player_id is not None)
            else None
        )
        return bool(
            self._can_source_control()
            and audio_selection.manual_seek_supported(metadata)
        )

    @audio_operation('media_seek')
    async def async_media_seek(self, position: float) -> None:
        """Seek within the track and require observed progress, never just an echo."""
        commands, metadata = self._audio_commands, self._audio_metadata
        duration = self.media_duration
        if (
            commands is None or metadata is None or duration is None or not self._can_seek()
            or self._audio_removed or self._announcement_task is not None
            or self._audio_source_uncertain()
        ):
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_seek_unavailable")
        # Contributor measurements show that even duration itself can advance
        # the queue. Invalid negatives/non-finite inputs are rejected, not sent.
        try:
            position = audio_selection.manual_seek_position(position, duration)
        except ValueError:
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="audioserver_seek_unavailable",
            ) from None
        identity, revision = self._audio_timing_identity, self._audio_track_revision
        original = metadata.get(self._audio_player_id)
        qualification = audio_selection.ManualSeekQualification(original, identity, revision, duration)
        generation, owner = await self._async_begin_source_action()
        # Retain the initiating reservation through final proof and publication.
        source_context_current = self._source_context_guard

        def is_current() -> bool:
            return bool(
                not self._audio_removed
                and generation == self._source_generation
                and self._can_seek()
                and (source_context_current is None or source_context_current())
                and qualification.is_current(
                    metadata.get(self._audio_player_id), identity=self._audio_timing_identity,
                    revision=self._audio_track_revision, duration=self.media_duration,
                    enabled=self._audio_commands_enabled and self._audio_commands is not None,
                )
            )

        try:
            observed = await audio_sources.async_seek_track(
                commands, metadata, self._audio_player_id, position, is_available=is_current,
            )
        except (AudioCommandError, ValueError, TimeoutError):
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_seek_failed") from None
        else:
            if not is_current():
                raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_seek_failed")
            # Use qualified seek evidence and its newer positive progress, never
            # the last raw zero placeholder. A confirmed zero can override the
            # passive filter; native seek may itself resume pause.
            self._attr_media_position = observed.position
            self._attr_media_position_updated_at = observed.position_updated_at
            if self._radio_catalogue is not None:
                self._radio_catalogue.remember_source(observed, position_confirmed=True)
            self.async_schedule_update_ha_state()
        finally:
            self._finish_source_action(owner)

    def _audio_source_uncertain(self, *, ignore_group_reservation: bool = False) -> bool:
        """Keep native fences; old Spotify writes cannot disable proven Library."""
        snapshot = self._audio_metadata.get(self._audio_player_id) if self._audio_metadata is not None else None
        saved = self._radio_catalogue.source_session("Local Library") if self._radio_catalogue is not None else None
        confirmed_library = audio_selection.confirmed_library_session(snapshot, saved)
        return bool(
            (not ignore_group_reservation and self._audio_grouping is not None and self._audio_player_id in self._audio_grouping.native._scope)
            or (not confirmed_library and (
                spotify_room_uncertain(self.hass, self.unique_id, self._audio_player_id)

            ))
            or (self._audio_commands is not None and (
                self._audio_player_id in self._audio_commands.source_fences
                or self._audio_player_id in self._audio_commands.announcement_fences
            ))
        )

    async def _async_audio_command(self, action: str) -> bool:
        """Use explicitly enabled player commands without a source-changing fallback."""
        if self._audio_commands_enabled and self._audio_grouping is not None and not self._audio_grouping.independent(self._audio_player_id):
            return await self._audio_grouping.async_transport(self, action, room_only=self._audio_grouping.fixed_group(self._audio_player_id) is not None)
        if (
            (self._audio_grouping is not None and self._audio_player_id in self._audio_grouping.native._scope)
            or self._audio_removed or self._source_task not in (None, asyncio.current_task()) or self._announcement_task is not None
            or (action == "play" and (self._audio_source_uncertain() or self._transport_tasks))
        ):
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_playback_unavailable")
        if not self._audio_commands_enabled:
            return False
        if self._audio_commands is None:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_playback_unavailable")
        generation = self._source_generation
        original = self._audio_metadata.get(self._audio_player_id) if self._audio_metadata is not None else None

        def is_current() -> bool:
            current = self._audio_metadata.get(self._audio_player_id) if self._audio_metadata is not None else None
            return bool(
                not self._audio_removed and generation == self._source_generation
                and self._source_task in (None, task) and self._announcement_task is None
                and (action != "play" or not self._audio_source_uncertain())
                and (original is None) == (current is None)
                and (original is None or all(
                    getattr(original, field) == getattr(current, field)
                    for field in ("source", "source_name", "audio_path", "parent_id", "native_mode")
                ))
            )

        task = asyncio.current_task()
        self._transport_tasks.add(task)
        try:
            if action == "pause" and self.available and not self._audio_commands._closed and not self._audio_source_uncertain():
                from pyloxone_audio.pause import pause_already_satisfied
                if is_current() and pause_already_satisfied(original, self._audio_player_id, dt_util.utcnow()):
                    return True
            await self._audio_commands.async_execute(self._audio_player_id, action, is_current=is_current)
        except (AudioCommandError, ValueError):
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_playback_failed") from None
        finally:
            self._transport_tasks.discard(task)
        return True

    def _room_transport_supported(self, action: str) -> bool:
        if not isinstance(action, str):
            return False
        feature = {"play": MediaPlayerEntityFeature.PLAY, "pause": MediaPlayerEntityFeature.PAUSE}.get(action)
        return bool(feature and self.supported_features & feature)

    async def async_audio_transport(self, action: str, scope: str) -> dict[str, str]:
        """Return only this invocation's guarded result; never cache a receipt."""
        if (scope not in ("room", "group") or not self._room_transport_supported(action)
            or not self._audio_commands_enabled or self._audio_grouping is None):
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_playback_unavailable")
        if scope == "room":
            await self.async_audio_room_transport(action)
        else:
            await self._audio_grouping.async_transport(self, action)
        return {"action": action, "scope": scope}

    @audio_operation('audio_room_transport')
    async def async_audio_room_transport(self, action: str) -> None:
        """Resume/pause only this registered native room, never its group/leader."""
        if not self._room_transport_supported(action) or self._audio_grouping is None:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_playback_unavailable")
        if action == "pause" and (self._source_task is not None or self._transport_tasks) and self._audio_grouping.independent(self._audio_player_id):
            await self._audio_grouping.async_room_pause_takeover(self)
            return
        await self._audio_grouping.async_transport(self, action, room_only=True)

    def _can_skip(self, direction: str, *, owner=None) -> bool:
        """One direction contract for HA flags and command eligibility."""
        if (
            self._audio_removed or self._source_task is not None or self._announcement_task is not None
            or self._transport_tasks - {owner} or self._audio_source_uncertain()
        ):
            return False
        if not self._audio_commands_enabled:
            row = self._audio_metadata.get(self._audio_player_id) if self._audio_metadata is not None else None
            return not (row and row.source in {"Loxone Radio", "TuneIn"})
        target = self._audio_mode_entity()
        return bool(
            target is not None and target._audio_commands is not None
            and target._audio_commands_enabled and not target._audio_removed and target.available and self.available
            and target._source_task is None and target._announcement_task is None
            and not target._transport_tasks - {owner} and not target._audio_source_uncertain()
            and audio_skip_supported(self._audio_mode_metadata(), direction)
        )

    async def _async_skip(self, direction: str) -> None:
        """Keep room-only Miniserver routing, fenced through its existing queue."""
        if not self._can_skip(direction):
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_playback_unavailable")
        if not self._audio_commands_enabled:
            fire_audio_command(self, dict(uuid=self.uuidAction, value=direction))
            return
        from . import _coordinator_for_uuid
        host = _coordinator_for_uuid(self.hass, self.uuidAction)
        target = self._audio_mode_entity()
        metadata, player = target._audio_metadata, target._audio_player_id
        original = metadata.get(player)
        generation, target_generation = self._source_generation, target._source_generation
        authenticated = target._audio_commands.authentication_guard()
        context, release = (self._audio_grouping.watch_mode_context(self._audio_player_id)
                            if self._audio_grouping is not None else (lambda: True, lambda: None))
        task = asyncio.current_task()
        valid = True
        def current():
            nonlocal valid
            row = metadata.get(player)
            valid = bool(
                valid and authenticated() and context()
                and self._source_generation == generation and target._source_generation == target_generation
                and self._audio_mode_entity() is target and self._can_skip(direction, owner=task)
                and row is not None and all(getattr(row, field) == getattr(original, field)
                    for field in ("player_id", "source", "source_name", "audio_path", "parent_id", "native_mode"))
            )
            return valid
        remove = metadata.async_add_listener(player, current)
        remove_requester = metadata.async_add_listener(self._audio_player_id, current) if target is not self else lambda: None
        self._discovery_tasks.add(task)
        target._transport_tasks.add(task)
        try:
            if host is None or not current():
                raise RuntimeError("Native skip authority is unavailable")
            await host.async_send_command(self.uuidAction, direction, is_current=current)
        except (RuntimeError, ValueError, TimeoutError):
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_playback_unavailable") from None
        finally:
            remove()
            remove_requester()
            release()
            self._discovery_tasks.discard(task)
            target._transport_tasks.discard(task)

    @audio_operation('audio_room_volume')
    async def async_audio_room_volume(self, volume_percent):
        """Explicit raw-room integer volume, matching the native HA room slider."""
        if self._audio_grouping is None:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_playback_unavailable")
        await self._audio_grouping.async_volume(self, _integer_volume_percent(volume_percent), room_only=True)

    @audio_operation('volume_set')
    async def async_audio_group_volume(self, volume_percent):
        """Explicit additive group volume; generic volume diagnostics stay compatible."""
        if self._audio_grouping is None:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_playback_unavailable")
        await self._audio_grouping.async_volume(self, _integer_volume_percent(volume_percent), room_only=False)
