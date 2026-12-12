"""Existing-entry adapter for shared native group state (no transport ownership)."""

from pyloxone_audio.grouping import (
    AudioGroupCoordinator,
    GroupMembershipConflict,
    AudioPlayerIdentity,
    parse_group_snapshot,
    project_group_members,
    uuid_key,
    mean_volume_percent,
    plan_manage,
)
from homeassistant.exceptions import HomeAssistantError
from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er
from pyloxone_audio import AudioCommandError
from .const import DOMAIN, SENDDOMAIN
import asyncio
from dataclasses import dataclass


@dataclass(frozen=True)
class FixedAudioGroup:
    control_uuid: str
    name: str
    players: tuple[int, ...]


def fixed_group_bindings(structure, identities):
    """Validate Config identity and reciprocal membership; never guess by name."""
    controls = structure['controls']
    zones = {uuid_key(i.control_uuid): i for i in identities}
    result = []
    for key, control in controls.items():
        if not isinstance(control, dict) or control.get('type') != 'AudioPlayerGroup':
            continue
        identity = uuid_key(key)
        details = control.get('details')
        refs = details.get('controls') if isinstance(details, dict) else None
        name = control.get('name')
        if (identity in (None, '0' * 32) or uuid_key(control.get('uuidAction')) != identity
            or not isinstance(name, str) or not name.strip() or len(name) > 100
            or not isinstance(refs, list) or not 2 <= len(refs) <= 256):
            continue
        keys = [uuid_key(ref.get('uuid')) if isinstance(ref, dict) else None for ref in refs]
        if len(set(keys)) != len(keys) or any(k not in zones for k in keys):
            continue
        reciprocal = {uuid_key(k) for k, c in controls.items() if isinstance(c, dict)
                      and c.get('type') == 'AudioZoneV2' and isinstance(c.get('details'), dict)
                      and uuid_key(c['details'].get('playerGroup')) == identity}
        if set(keys) != reciprocal:
            continue
        result.append(FixedAudioGroup(control['uuidAction'], name.strip(), tuple(zones[k].player_id for k in keys)))
    return tuple(result)


def grouping_binding(structure):
    """A single modern server and an unambiguous existing-room inventory only."""
    if not isinstance(structure, dict) or not isinstance(
        structure.get("controls"), dict
    ):
        return None
    servers = structure.get("mediaServer")
    if not isinstance(servers, dict) or len(servers) != 1:
        return None
    server, details = next(iter(servers.items()))
    if (
        not isinstance(details, dict)
        or type(details.get("type")) is not int
        or details["type"] != 2
    ):
        return None
    states = details.get("states")
    if not isinstance(states, dict):
        return None
    state = states.get("grouping")
    if (
        uuid_key(state) in (None, "0" * 32)
        or uuid_key(server) in (None, "0" * 32)
        or uuid_key(state) == uuid_key(server)
        or uuid_key(details.get("uuidAction", server)) != uuid_key(server)
    ):
        return None
    identities = []
    for key, control in structure["controls"].items():
        if not isinstance(control, dict) or not isinstance(control.get("type"), str):
            return None
        if control["type"] != "AudioZoneV2":
            continue
        if uuid_key(key) != uuid_key(control.get("uuidAction")) or uuid_key(
            key
        ) == uuid_key(state):
            return None
        values = control.get("details")
        if not isinstance(values, dict) or uuid_key(values.get("server")) != uuid_key(
            server
        ):
            return None
        fixed = bool(values.get("groupObjects")) or values.get("playerGroup") not in (
            None,
            "00000000-0000-0000-0000000000000000",
            "00000000-0000-0000-0000-000000000000",
        )
        identities.append(
            AudioPlayerIdentity(
                values.get("playerid"), control.get("uuidAction"), server, fixed
            )
        )
    identities = tuple(identities)
    if (
        not identities
        or parse_group_snapshot({"audio_sync_event": []}, server, identities) is None
    ):
        return None
    return server, state, identities, fixed_group_bindings(structure, identities)


class AudioGroupingOwner:
    """One owner per existing entry; entities register actual HA identities."""

    def __init__(self, coordinator, binding, commands):
        self.host = coordinator
        self.binding = binding
        self.disabled = False
        self.entities = {}
        self._membership = {}
        self._registry_generation = 0
        self._volume_valid = set()
        self._volume_sequence = {}
        self._play_feedback = {}
        self._preset_membership = None
        self._transport_task = None
        self._content_reservations = {}
        self.native = AudioGroupCoordinator(
            binding[0],
            binding[2],
            commands,
            eligible=self.control_eligible,
            context=self.context,
        )
        from .audio_group_presentation import AudioGroupPresentation
        self.presentation = AudioGroupPresentation(self)

    def context(self):
        """Fence queued/authenticating work against token, topology and registration."""
        return (
            self.host.api.get_token_dict().get("token"),
            self._registry_generation,
            grouping_binding(
                getattr(
                    self.host.api,
                    "structure_file",
                    self.host.miniserver.lox_config.json,
                )
            ),
            tuple(
                (
                    p,
                    e.entity_id,
                    (r.platform, r.config_entry_id, r.unique_id, r.disabled_by)
                    if r
                    else None,
                )
                for p, e in self.entities.items()
                for r in (er.async_get(self.host.hass).async_get(e.entity_id),)
            ),
        )

    @classmethod
    def create(cls, coordinator, structure, commands):
        binding = grouping_binding(structure)
        return (
            cls(coordinator, binding, commands)
            if commands is not None and binding is not None
            else None
        )

    def register(self, entity):
        self._registry_generation += 1
        self.entities[entity._audio_player_id] = entity
        self.notify()

    def unregister(self, entity):
        self._volume_valid.discard(entity._audio_player_id)
        self._play_feedback.pop(entity._audio_player_id, None)
        if self.entities.get(entity._audio_player_id) is entity:
            self._registry_generation += 1
            self.entities.pop(entity._audio_player_id)
        self.notify()

    def eligible(self, *, pause_target=None):
        """Editable topology participants only; fixed interiors remain locked."""
        return self.control_eligible(pause_target=pause_target, include_fixed=False)

    def fixed_group(self, player):
        snapshot = self.native.snapshot
        if snapshot is None or self.disabled or self.native.uncertain:
            return None
        groups = [g for g in snapshot.groups if player in g.players and g.kind == 'static']
        if len(groups) != 1:
            return None
        group = groups[0]
        configs = [c for c in self.binding[3] if set(c.players) == set(group.players)]
        return (group, configs[0]) if len(configs) == 1 else None

    def control_eligible(self, *, pause_target=None, include_fixed=True, content_actor=None, report_task=None):
        if self.disabled or self.native.snapshot is None or self.native.uncertain or grouping_binding(getattr(self.host.api, "structure_file", self.host.miniserver.lox_config.json)) != self.binding:
            return frozenset()
        fixed = {identity.player_id for identity in self.binding[2] if identity.fixed}
        fixed.update(
            player
            for group in self.native.snapshot.groups
            if group.kind == "static"
            for player in group.players
        )
        identities = {identity.player_id: identity for identity in self.binding[2]}
        registry = er.async_get(self.host.hass)
        return frozenset(
            player
            for player, entity in self.entities.items()
            for record in (registry.async_get(entity.entity_id),)
            if (player not in fixed or include_fixed and self.fixed_group(player) is not None)
            and entity.available
            and not entity._audio_removed
            and record is not None
            and record.platform == DOMAIN
            and record.config_entry_id == self.host.config_entry.entry_id
            and record.unique_id == entity.unique_id
            and record.disabled_by is None
            and player in identities
            and uuid_key(entity.uuidAction) == uuid_key(identities[player].control_uuid)
            and entity._audio_commands is self.native.commands
            and entity._audio_commands_enabled
            and (entity._source_task is None or player == pause_target)
            and entity._announcement_task is report_task
            and (player == pause_target or not (entity._transport_tasks - {self._transport_task}))
            and (
                player not in self.native.commands.source_fences
                or (
                    player == pause_target
                    and entity._source_task is not None
                    and not entity._source_task.done()
                    and self.native.commands.source_fence_owners.get(player)
                    == (self.native.commands.source_fences[player], entity._source_task)
                )
            )
            and (player not in self.native.commands.announcement_fences
                 or report_task is not None and entity._announcement_task is report_task)
            and (player not in self._content_reservations or content_actor is not None
                 and self._content_reservations[player] == (content_actor, self.entities[content_actor]._source_task))
        )

    def _member_projection(self):
        """One fresh synchronous authority projection, never retained across awaits."""
        eligible = self.eligible()
        if not eligible:
            return {}
        ids = {
            p: entity.entity_id
            for p, entity in self.entities.items()
            if p in eligible
        }
        return project_group_members(self.native.snapshot.groups, ids)

    def members(self, player):
        return self._member_projection().get(player)

    def control_descriptor(self, player):
        """Optional UI projection; eligibility is still enforced on every service."""
        from hashlib import sha256
        fixed = self.fixed_group(player)
        if fixed is not None and player in self.control_eligible():
            group, config = fixed
            if set(group.players) <= self.control_eligible():
                candidates = [self.entities[p].entity_id for p in self.eligible()]
                signature = tuple((g.group_id, g.kind, g.players) for g in self.native.snapshot.groups)
                return {
                    'version': 4, 'kind': 'static', 'membership_locked': True,
                    'fixed_id': config.control_uuid, 'label': config.name,
                    'shared_source': 'Source and playback modes are shared by all Config group rooms.',
                    'group_volume': True, 'transport_completion': 2, 'preset_volumes': False,
                    'volume_revision': self.native.volume_revision,
                    'owner': sha256(repr((self.host.config_entry.entry_id, self.binding[0])).encode()).hexdigest(),
                    'revision': sha256(repr((signature, self.native.revision, self.context(), candidates)).encode()).hexdigest(),
                    'members': [self.entities[p].entity_id for p in group.players],
                    'candidates': candidates, 'group_id': group.group_id,
                    'busy': bool(self.native._scope), 'presets': [],
                }
        projection = self._member_projection()
        members = projection.get(player)
        if members is None:
            return None
        candidates = [self.entities[p].entity_id for p, members in projection.items() if members is not None]
        group = next((g for g in self.native.snapshot.groups if player in g.players and g.kind == "dynamic"), None)
        signature = tuple((g.group_id, g.kind, g.players) for g in self.native.snapshot.groups)
        return {
            "version": 3,
            "group_volume": True,
            "volume_completion": 2 if group is not None else 1,
            "volume_revision": self.native.volume_revision,
            # Response-enabled exact-entity guarded transport; no receipt store.
            "transport_completion": 2,
            "preset_volumes": True,
            "owner": sha256(repr((self.host.config_entry.entry_id, self.binding[0])).encode()).hexdigest(),
            "revision": sha256(repr((signature, self.native.revision, self.context(), candidates)).encode()).hexdigest(),
            "members": list(members),
            "candidates": candidates,
            "group_id": group.group_id if group is not None else None,
            "busy": bool(self.native._scope),
            "label": self.presentation.label(group.group_id) if group is not None else None,
            # The synchronous projection already validated this exact roster.
            # Reuse it only in this call, never across an await or service guard.
            "presets": self.presentation._presets_for_eligible(projection),
        }

    def independent(self, player):
        """Enhanced playback/announcement ownership is only proven for single rooms."""
        return bool(
            not self.disabled
            and self.native.snapshot is not None
            and not self.native.uncertain
            and player not in self.native._scope
            and any(i.player_id == player and not i.fixed for i in self.binding[2])
            and not any(
                player in group.players
                and (group.kind == "static" or len(group.players) > 1)
                for group in self.native.snapshot.groups
            )
        )

    def _static_report_binding(self, group):
        """Exact reciprocal Config/native roster, not a fixed-group leader."""
        structure = getattr(self.host.api, "structure_file", self.host.miniserver.lox_config.json)
        controls = structure.get("controls", {})
        identities = {i.player_id: i for i in self.binding[2]}
        expected = {uuid_key(identities[p].control_uuid) for p in group.players}
        group_keys = set()
        for p in group.players:
            control = controls.get(identities[p].control_uuid)
            if not isinstance(control, dict) or not isinstance(control.get("details"), dict):
                return None
            key = uuid_key(control["details"].get("playerGroup"))
            if key in (None, "0" * 32):
                return None
            group_keys.add(key)
        if len(group_keys) != 1:
            return None
        key = next(iter(group_keys))
        matches = [(k, c) for k, c in controls.items() if uuid_key(k) == key]
        if len(matches) != 1:
            return None
        control_key, control = matches[0]
        if (not isinstance(control, dict) or control.get("type") != "AudioPlayerGroup"
            or uuid_key(control.get("uuidAction")) != key
            or not isinstance(control.get("details"), dict)):
            return None
        refs = control["details"].get("controls")
        if not isinstance(refs, list) or not refs or any(not isinstance(r, dict) for r in refs):
            return None
        refs = tuple(uuid_key(r.get("uuid")) for r in refs)
        if None in refs or len(set(refs)) != len(refs) or set(refs) != expected:
            return None
        reciprocal = {uuid_key(k) for k, c in controls.items()
                      if isinstance(c, dict) and c.get("type") == "AudioZoneV2"
                      and isinstance(c.get("details"), dict)
                      and uuid_key(c["details"].get("playerGroup")) == key}
        if reciprocal != expected:
            return None
        return control_key, refs


    def report_members(self, player):
        """Explicit report scope only; never relax ordinary source/group guards."""
        if self.native._closed or player not in self.control_eligible():
            return None
        groups = [g for g in self.native.snapshot.groups if player in g.players]
        if len(groups) > 1:
            return None
        group = groups[0] if groups else None
        members = group.players if group is not None else (player,)
        # Overlapping static/dynamic content domains are deliberately not
        # qualified by this narrow report-only path, even from an outer member.
        if any(g is not group and set(g.players) & set(members) for g in self.native.snapshot.groups):
            return None
        if group is not None and group.kind == "static":
            if self._static_report_binding(group) is None:
                return None
            eligible = self.control_eligible()
        else:
            eligible = self.eligible()
        if (not set(members) <= eligible or set(members) & self.native._scope
            or any(self.entities[p]._audio_player_id != p
                   or self.entities[p]._audio_metadata is not self.host.audio_metadata for p in members)):
            return None
        return members


    def announcement_scope(self, player, kind, *, task=None):
        """Exact recipients separate from the shared-content conflict domain."""
        if (self.native._closed or player not in self.control_eligible(report_task=task)
            or self.native.snapshot is None or self.native.uncertain):
            return None
        groups = [g for g in self.native.snapshot.groups if player in g.players]
        if len(groups) > 1:
            return None
        group = groups[0] if groups else None
        domain = group.players if group is not None else (player,)
        if (not set(domain) <= self.control_eligible(report_task=task)
            or set(domain) & self.native._scope
            or any(g is not group and set(g.players) & set(domain) for g in self.native.snapshot.groups)
            or group is not None and group.kind == "static" and self._static_report_binding(group) is None):
            return None
        if kind == "speaker":
            return (player,), domain
        if group is None or group.kind != {"dynamic_group": "dynamic", "fixed_group": "static"}.get(kind):
            return None
        return group.players, domain

    async def async_explicit_announcement(self, entity, media_id, options):
        """Reserve full conflict domain, send only selected recipients, never regroup."""
        from pyloxone_audio.announcement_options import validate_announcement_members
        from pyloxone_audio.report import async_group_report
        from . import audio_announcement
        from .spotify_continuity import spotify_room_uncertain

        player = entity._audio_player_id
        scope = self.announcement_scope(player, options.kind)
        if scope is None or self.entities.get(player) is not entity:
            raise AudioCommandError("Exact announcement scope unavailable")
        recipients, domain = scope
        recipients = validate_announcement_members(recipients, singleton=options.kind == "speaker")
        entities = tuple(self.entities[p] for p in domain)
        if any(spotify_room_uncertain(e.hass, e.unique_id, p) for e, p in zip(entities, domain, strict=True)):
            raise AudioCommandError("Exact announcement scope unavailable")
        task = asyncio.current_task()
        metadata, commands = self.host.audio_metadata, self.native.commands
        generations = tuple(e._source_generation for e in entities)
        context_guard, remove_context = self.watch_source_context()
        valid = True
        result = {}
        removers = []
        sibling_originals = {p: metadata.get(p) for p in domain if p not in recipients}
        if any(r is None or not r.event_idle or r.event_active is not False for r in sibling_originals.values()):
            remove_context()
            raise AudioCommandError("Shared announcement domain unavailable")

        def current():
            nonlocal valid
            valid = bool(valid and context_guard()
                and self.native.commands is commands and self.host.audio_metadata is metadata
                and self.announcement_scope(player, options.kind, task=task) == scope
                and all(self.entities.get(p) is e and e._audio_player_id == p
                        and e._audio_metadata is metadata and e._audio_commands is commands
                        and e._source_generation == generation and e._announcement_task is task
                        for p,e,generation in zip(domain,entities,generations,strict=True)))
            return valid

        sibling_samples = dict(sibling_originals)

        def sibling_updated(p, row):
            nonlocal valid
            old = sibling_originals[p]
            previous = sibling_samples[p]
            fields = ("audio_path", "parent_id", "source_name", "native_mode", "volume", "repeat", "shuffle")
            valid = bool(valid and row is not None and row.event_idle and row.event_active is False
                         and all(getattr(row,k) == getattr(old,k) for k in fields))
            if valid and previous.position is not None:
                # Siblings keep playing during the temporary event. Use the
                # same three-second native timing tolerance as return proof,
                # plus actual observation elapsed time only while playing.
                elapsed = 0
                if (old.native_mode == "play" and previous.position_updated_at is not None
                    and row.position_updated_at is not None):
                    elapsed = max(0, (row.position_updated_at - previous.position_updated_at).total_seconds())
                valid = bool(row.position is not None
                             and previous.position - 3 <= row.position <= previous.position + 3 + elapsed)
            if valid:
                sibling_samples[p] = row

        def progress(value):
            result.clear()
            result.update(value)

        for e in entities:
            e._announcement_task = task
        self.native._requests.add(current)
        try:
            for p in sibling_originals:
                removers.append(metadata.async_add_observer(p, lambda row,p=p: sibling_updated(p,row)))
            if not current():
                raise AudioCommandError("Exact announcement scope changed")
            data, duration = await audio_announcement.async_prepare_announcement(entity.hass, media_id, entity.entity_id)
            if not current():
                raise AudioCommandError("Exact announcement scope changed")
            await async_group_report(lambda: audio_announcement.aiohttp_client.async_get_clientsession(entity.hass),
                                     commands, metadata, recipients, data, duration,
                                     is_current=current, progress=progress,
                                     volume=options.volume_percent, report_policy=False)
            if not current() or result.get("status") != "PASS":
                raise AudioCommandError("Announcement return unverified; no replay was sent")
        finally:
            self.native._requests.discard(current)
            remove_context()
            for remove in removers:
                remove()
            for e in entities:
                if e._announcement_task is task:
                    e._announcement_task = None
            self.notify()

    async def async_report(self, entity, media_id, report_id):
        """Reserve all current members using existing entity/event ownership."""
        from . import audio_announcement
        from .spotify_continuity import spotify_room_uncertain

        members = self.report_members(entity._audio_player_id)
        if (not members or self.entities.get(entity._audio_player_id) is not entity
            or not audio_announcement.report_allowed()):
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_announcement_unavailable")
        entities = tuple(self.entities[p] for p in members)
        if any(spotify_room_uncertain(e.hass, e.unique_id, e._audio_player_id) for e in entities):
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_announcement_unavailable")
        task = asyncio.current_task()
        generations = tuple(e._source_generation for e in entities)
        context_guard, remove_context = self.watch_source_context()
        signature = tuple((g.group_id, g.kind, g.players) for g in self.native.snapshot.groups if set(g.players) & set(members))
        static_group = next((g for g in self.native.snapshot.groups if g.kind == "static" and entity._audio_player_id in g.players), None)
        static_binding = self._static_report_binding(static_group) if static_group is not None else None
        commands, metadata = self.native.commands, self.host.audio_metadata
        valid = True

        def current():
            nonlocal valid
            snapshot = self.native.snapshot
            valid = bool(valid and audio_announcement.report_allowed() and context_guard() and snapshot is not None and not self.native.uncertain
                and signature == tuple((g.group_id, g.kind, g.players) for g in snapshot.groups if set(g.players) & set(members))
                and (static_group is None or self._static_report_binding(static_group) == static_binding)
                and self.native.commands is commands and self.host.audio_metadata is metadata
                and set(members) <= self.control_eligible(report_task=task)
                and not set(members) & self.native._scope
                and all(e._audio_player_id == p and e._audio_metadata is metadata
                        and e._source_generation == generation and e._announcement_task is task
                        and self.entities.get(p) is e
                        for p, e, generation in zip(members, entities, generations, strict=True)))
            return valid

        def progress(value):
            entity._daily_report = {"id": report_id, **value}
            if not entity._audio_removed:
                entity.async_write_ha_state()

        for e in entities:
            e._announcement_task = task
        self.native._requests.add(current)
        try:
            progress({"status": "PENDING", "members": len(members), "started": 0, "completed": 0,
                      "restored": 0, "reason": "preparing_audio"})
            data, duration = await audio_announcement.async_prepare_announcement(entity.hass, media_id, entity.entity_id, report=True)
            await audio_announcement.async_send_group_report(
                entity.hass, entity._audio_commands, entity._audio_metadata, members, data, duration,
                is_current=current, progress=progress,
                repeat_scope=members if static_group is not None and static_binding is not None else None,
            )
        except BaseException:
            if getattr(entity, "_daily_report", {}).get("reason") == "preparing_audio":
                progress({"status": "ERROR", "members": len(members), "started": 0, "completed": 0,
                          "restored": 0, "reason": "no_playback_sent"})
            raise
        finally:
            self.native._requests.discard(current)
            remove_context()
            for e in entities:
                if e._announcement_task is task:
                    e._announcement_task = None
            self.notify()


    def watch_source_context(self):
        """Latch an initiating source action's auth/registration context, including ABA."""
        before = self.context()
        valid = True
        def current():
            nonlocal valid
            valid = bool(valid and not self.disabled and not self.native._closed and self.context() == before)
            return valid
        self.native._requests.add(current)
        return current, lambda: self.native._requests.discard(current)

    def media_source_leader(self, player):
        """Only an independent player or its confirmed dynamic group's leader."""
        if self.independent(player):
            return True
        if self.disabled or self.native._closed or self.native.snapshot is None or self.native.uncertain:
            return False
        if self.fixed_group(player) is not None:
            return self.fixed_content_members(player) is not None
        group = next((g for g in self.native.snapshot.groups if player in g.players), None)
        return bool(
            group is not None and group.kind == "dynamic" and group.players[0] == player
            and not (set(group.players) & self.native._scope)
            and set(group.players) <= self.eligible(pause_target=player)
        )

    def mode_target(self, player):
        """Resolve modes only to a confirmed, eligible native playback owner."""
        if self.disabled or self.native._closed or self.native.snapshot is None or self.native.uncertain:
            return None
        if self.fixed_group(player) is not None:
            return self.entities.get(player) if self.fixed_content_members(player) is not None else None
        group = next((g for g in self.native.snapshot.groups if player in g.players), None)
        if group is not None and group.kind != "dynamic":
            return None
        players = group.players if group is not None else (player,)
        target = players[0]
        if set(players) & self.native._scope or not set(players) <= self.eligible(pause_target=target):
            return None
        return self.entities.get(target)

    def fixed_content_members(self, player):
        """Selected-member commands affect the whole fixed content domain."""
        fixed = self.fixed_group(player)
        if fixed is None:
            return None
        players = fixed[0].players
        if any(g.kind == 'dynamic' and set(g.players) & set(players) for g in self.native.snapshot.groups):
            return None
        if (set(players) & self.native._scope
            or not set(players) <= self.control_eligible(pause_target=player, content_actor=player)):
            return None
        return players

    def reserve_fixed_content(self, entity):
        """Synchronous domain reservation before source/mode cancellation awaits."""
        player = entity._audio_player_id
        if self.fixed_group(player) is None:
            return lambda: True, lambda: None
        players = self.fixed_content_members(player)
        if players is None:
            raise HomeAssistantError('The complete Config content group is not available.')
        task = asyncio.current_task()
        token = (player, task)
        entities = tuple(self.entities[p] for p in players)
        context = self.context()
        signature = tuple((g.group_id, g.kind, g.players) for g in self.native.snapshot.groups)
        for e in entities:
            if e is not entity:
                e._source_generation += 1
                e._source_feedback = None
            self._content_reservations[e._audio_player_id] = token
        generations = tuple(e._source_generation for e in entities)
        def identity(e):
            row = e._audio_metadata.get(e._audio_player_id) if e._audio_metadata else None
            return None if row is None else tuple(getattr(row, f) for f in ('source', 'source_name', 'audio_path', 'parent_id'))
        originals = tuple(identity(e) for e in entities)
        def content_current(e, original):
            if identity(e) == original:
                return True
            from .audio_sources import source_matches
            target = entity._source_target
            if target is None or player not in self.native.commands.source_fences:
                return False
            favourite = getattr(target, 'favourite', None)
            path = favourite.audio_path if favourite is not None else target.audio_path
            account = getattr(target, 'account', None)
            users = {r.get('user') for r in entity._radio_catalogue._source_accounts if r.get('id') == account}
            user = next(iter(users)) if len(users) == 1 else None
            row = e._audio_metadata.get(e._audio_player_id) if e._audio_metadata else None
            return bool(row is not None and source_matches(row, path,
                is_context=getattr(favourite or target, 'is_context', False), account_user=user))
        valid = True
        @callback
        def current(_event=None):
            nonlocal valid
            valid = bool(valid and all(content_current(e, original) for e, original in zip(entities, originals, strict=True))
                and not self.disabled and not self.native._closed
                and self.context() == context and self.fixed_content_members(player) == players
                and self.native.snapshot is not None
                and signature == tuple((g.group_id, g.kind, g.players) for g in self.native.snapshot.groups)
                and all(self.entities.get(e._audio_player_id) is e and e._source_generation == generation
                    and self._content_reservations.get(e._audio_player_id) == token
                    and (e._audio_metadata is None or e._audio_metadata.get(e._audio_player_id) is None
                         or e._audio_metadata.get(e._audio_player_id).event_active is not True)
                    for e, generation in zip(entities, generations, strict=True)))
            return valid
        self.native._requests.add(current)
        removers = [self.host.hass.bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, current)]
        for e in entities:
            if e._audio_metadata is not None:
                removers.append(e._audio_metadata.async_add_listener(e._audio_player_id, current))
        def release():
            nonlocal valid
            valid = False
            for p in players:
                if self._content_reservations.get(p) == token:
                    self._content_reservations.pop(p)
            self.native._requests.discard(current)
            for remove in removers:
                remove()
        return current, release

    def watch_mode_context(self, player):
        """Latch membership, identity and authentication before a mode's first await."""
        target, context = self.mode_target(player), self.context()
        def membership():
            return tuple((g.group_id, g.kind, g.players) for g in self.native.snapshot.groups
                         if player in g.players) if self.native.snapshot is not None else None
        before = membership()
        valid = target is not None
        def current():
            nonlocal valid
            valid = bool(valid and self.mode_target(player) is target
                         and self.context() == context and membership() == before)
            return valid
        self.native._requests.add(current)
        remove_registry = self.host.hass.bus.async_listen(
            er.EVENT_ENTITY_REGISTRY_UPDATED, lambda _event: current(),
        )
        def remove():
            self.native._requests.discard(current)
            remove_registry()
        return current, remove

    def volume_level(self, player):
        """Explicit group-volume attribute: complete confirmed-room mean."""
        fixed = self.fixed_group(player)
        if fixed is not None:
            mean = mean_volume_percent([
                self.entities[p]._room_volume_percent
                if p in self.entities and p in self._volume_valid else None
                for p in fixed[0].players
            ])
            return mean / 100 if mean is not None else None
        group = next((g for g in self.native.snapshot.groups
                      if g.kind == "dynamic" and player in g.players and len(g.players) > 1), None) if self.native.snapshot else None
        if group is None:
            return self.entities[player]._volume
        if self.members(player) is None:
            return None
        mean = mean_volume_percent([self.entities[p]._room_volume_percent for p in group.players])
        return mean / 100 if mean is not None else None

    def _resolve(self, entity_id, *, room_only=False, pause_takeover=False, control=False):
        entity = next(
            (e for e in self.entities.values() if e.entity_id == entity_id), None
        )
        registry = er.async_get(self.host.hass).async_get(entity_id)
        identity = next(
            (
                i
                for i in self.binding[2]
                if entity is not None and i.player_id == entity._audio_player_id
            ),
            None,
        )
        if (
            entity is None
            or registry is None
            or identity is None
            or registry.platform != DOMAIN
            or registry.config_entry_id != self.host.config_entry.entry_id
            or registry.unique_id != entity.unique_id
            or uuid_key(entity.uuidAction) != uuid_key(identity.control_uuid)
            or entity._audio_commands is not self.native.commands
            or not entity._audio_commands_enabled
            or (identity.player_id not in self.control_eligible(pause_target=identity.player_id if pause_takeover else None) if room_only or control else self.members(identity.player_id) is None)
        ):
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="audioserver_grouping_unavailable",
            )
        if control and not room_only:
            groups = sorted(
                (g for g in self.native.snapshot.groups if identity.player_id in g.players),
                key=lambda g: g.kind != 'dynamic',
            )
            if groups and not set(groups[0].players) <= self.control_eligible():
                raise HomeAssistantError(
                    translation_domain=DOMAIN,
                    translation_key="audioserver_grouping_unavailable",
                )
        return identity.player_id

    async def async_manage(self, entity, action, revision=None, members=(), group_id=None, *, override_existing_membership=False):
        target = self._resolve(entity.entity_id)
        if not isinstance(members, (list, tuple)) or any(not isinstance(m, str) for m in members):
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_grouping_unavailable")
        players = tuple(self._resolve(m) for m in members)
        initial = self.control_descriptor(target)
        if initial is None:
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_grouping_unavailable")
        # Capture the ACTUAL current guard before any await; never rebase a
        # queued request or replace a caller's explicit stale literal.
        if revision is None:
            revision = initial["revision"]
        if group_id is None and action != "create":
            group_id = initial["group_id"]
        def planner():
            descriptor = self.control_descriptor(target)
            if descriptor is None or descriptor['revision'] != revision:
                raise ValueError("Stale management revision")
            return plan_manage(self.native.snapshot, action, target, players, group_id, self.eligible(),
                               override_existing_membership=override_existing_membership)
        try:
            await self.native._async_operation(planner)
        except GroupMembershipConflict:
            raise HomeAssistantError(
                "Selected rooms already belong to an audio group. Enable "
                "Override any existing group membership to move them, or choose free rooms."
            ) from None
        except (AudioCommandError, ValueError, TimeoutError):
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_grouping_failed") from None
        finally:
            self.notify()

    async def async_join(self, entity, group_members):
        if not isinstance(group_members, (tuple, list)) or any(
            not isinstance(x, str) for x in group_members
        ):
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="audioserver_grouping_unavailable",
            )
        target = self._resolve(entity.entity_id)
        members = tuple(self._resolve(entity_id) for entity_id in group_members)
        try:
            await self.native.async_join(target, members)
        except (AudioCommandError, ValueError, TimeoutError):
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="audioserver_grouping_failed"
            ) from None
        finally:
            self.notify()

    async def async_room_pause_takeover(self, entity):
        """Drain only an independent room's previous source/ordinary transport.

        Keep request revocation observed while the established cancellation
        helper awaits socket cleanup. No source start or sibling cancellation.
        """
        target = self._resolve(entity.entity_id, room_only=True, pause_takeover=True)
        if not self.independent(target):
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_playback_unavailable")
        context, generation, before = self.context(), self.native._generation, self.native.snapshot
        commands, task = self.native.commands, asyncio.current_task()
        previous, source_generation = entity._source_task, entity._source_generation
        source_fence = commands.source_fences.get(target)
        source_owner = commands.source_fence_owners.get(target)
        def identity():
            m = entity._audio_metadata.get(target) if entity._audio_metadata else None
            return None if m is None else tuple(getattr(m, f) for f in ("source", "source_name", "audio_path", "parent_id"))
        original, valid = identity(), True
        @callback
        def current(_event=None):
            nonlocal valid
            metadata = entity._audio_metadata.get(target) if entity._audio_metadata else None
            valid = bool(valid and not self.native._closed and not self.disabled
                         and not entity._audio_removed and entity.available
                         and entity._audio_commands_enabled and entity._audio_commands is self.native.commands
                         and entity._announcement_task is None and entity._room_transport_supported("pause")
                         and not self.native.uncertain
                         and entity._source_generation == source_generation
                         and entity._source_task in (previous, task, None)
                         and target not in commands.announcement_fences
                         and (target not in commands.source_fences or (
                             source_fence is not None and commands.source_fences[target] is source_fence
                             and commands.source_fence_owners.get(target) == source_owner))
                         and context == self.context() and generation == self.native._generation
                         and before == self.native.snapshot and identity() == original
                         and (metadata is None or metadata.event_active is not True))
            return valid
        self.native._requests.add(current)
        removers = [self.host.hass.bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, current)]
        if entity._audio_metadata is not None:
            removers.append(entity._audio_metadata.async_add_listener(target, current))
        owner = False
        try:
            if not current():
                raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_playback_unavailable")
            # The established helper increments synchronously before its first
            # cancellation await. Observe this intent across the entire drain.
            source_generation += 1
            _generation, owner = await entity._async_begin_source_action()
            entity._finish_source_action(owner)
            if not current():
                raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_playback_failed")
            await self.async_transport(entity, "pause", room_only=True)
        finally:
            entity._finish_source_action(owner)
            for remove in removers:
                remove()
            self.native._requests.discard(current)

    async def async_transport(self, entity, action, *, room_only=False):
        """Shared host ownership, with explicit target-only or all-member scope."""
        target = self._resolve(entity.entity_id, room_only=room_only, control=True)
        if not room_only and self.fixed_group(target) is not None and any(g.kind == 'dynamic' and target in g.players for g in self.native.snapshot.groups):
            raise HomeAssistantError('Fixed groups inside temporary groups do not support complete-group actions yet.')
        task = asyncio.current_task()

        def qualification(entities):
            generations = tuple(e._source_generation for e in entities)
            def identity(e):
                m = e._audio_metadata.get(e._audio_player_id) if e._audio_metadata else None
                return None if m is None else tuple(getattr(m, f) for f in ("source", "source_name", "audio_path", "parent_id"))
            originals = tuple(identity(e) for e in entities)
            qualified = [None] * len(entities)
            observed_qualified = [False] * len(entities)
            valid = True

            def identity_current(index, e, original):
                observed = identity(e)
                if qualified[index] is not None and observed == qualified[index]:
                    observed_qualified[index] = True
                    return True
                # One exact status-qualified enrichment, not a missing-field
                # merge. Once observed, returning to the sparse original is ABA.
                return not observed_qualified[index] and observed == original

            def current():
                nonlocal valid
                valid = bool(valid and all(
                    not e._audio_removed and e._source_generation == generation
                    and (not room_only or e._room_transport_supported(action))
                    and identity_current(index, e, original)
                    and e._source_task is None and e._announcement_task is None
                    and (action != "play" or not e._audio_source_uncertain(ignore_group_reservation=True))
                    and (e._audio_metadata is None or e._audio_metadata.get(e._audio_player_id) is None
                         or e._audio_metadata.get(e._audio_player_id).event_active is not True)
                    for index, (e, generation, original) in enumerate(zip(entities, generations, originals, strict=True))
                ))
                return valid

            async def prepare(is_current):
                for index, (e, original) in enumerate(zip(entities, originals, strict=True)):
                    if (room_only or action != "play" or original is None
                        or original[3] is not None or not all(original[:3])):
                        continue
                    if not is_current():
                        raise AudioCommandError("Grouped status qualification was superseded")
                    async with asyncio.timeout(self.native.timeout):
                        status = await self.native.commands.async_player_status(e._audio_player_id, is_current=is_current)
                    observed = tuple(getattr(status, f) for f in ("source", "source_name", "audio_path", "parent_id"))
                    if (not is_current() or status.player_id != e._audio_player_id
                        or status.event_idle is not True or status.event_active is not False
                        or observed[:3] != original[:3]):
                        raise AudioCommandError("Grouped status did not qualify the exact existing content")
                    # A valid exact-content status may truthfully have no parent.
                    # Preserve the original STRICT identity guard in that case;
                    # no enrichment is permitted and no value is fabricated.
                    if observed[3] is not None:
                        qualified[index] = observed

            removers = []
            for e in entities:
                if e._audio_metadata is not None:
                    removers.append(e._audio_metadata.async_add_listener(e._audio_player_id, current))
            return current, removers, prepare

        # Bind EVERY participant's content and intent before the first await,
        # including the group-lock wait. Reservation must not rebind newer
        # metadata after an observed source/account/parent A->B->A.
        group = next((g for g in self.native.snapshot.groups
                      if target in g.players and g.kind == "dynamic"), None)
        if group is None:
            group = next((g for g in self.native.snapshot.groups if target in g.players and g.kind == 'static'), None)
        initial_players = (target,) if room_only or group is None else group.players
        initial_entities = tuple(self.entities[p] for p in initial_players)
        early_current, early_removers, preparation = qualification(initial_entities)
        self.native._requests.add(early_current)
        @callback
        def registry_changed(_event):
            self.native.observe_current()
        early_removers.append(self.host.hass.bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, registry_changed))

        def reserve(players):
            if players != initial_players or tuple(self.entities[p] for p in players) != initial_entities:
                raise AudioCommandError("Grouped participants changed before reservation")
            entities = initial_entities
            self._transport_task = task
            for e in entities:
                e._transport_tasks.add(task)
            def cleanup():
                for e in entities:
                    e._transport_tasks.discard(task)
                self._transport_task = None
            return early_current, cleanup
        async def prepare(players, is_current):
            await preparation(is_current)
        try:
            if (action == "pause" and not self.native._closed and not self.native.commands._closed
                and not set(initial_players).intersection(self.native._scope) and early_current()):
                from pyloxone_audio.pause import pause_already_satisfied
                from homeassistant.util import dt as dt_util
                now = dt_util.utcnow()
                if all(
                    e.available and not e._audio_source_uncertain(ignore_group_reservation=True)
                    and pause_already_satisfied(
                        e._audio_metadata.get(e._audio_player_id) if e._audio_metadata is not None else None,
                        e._audio_player_id, now,
                    )
                    for e in initial_entities
                ):
                    return True
            if room_only:
                await self.native.async_room_transport(target, action, reserve)
            else:
                await self.native.async_transport(target, action, reserve, prepare=prepare)
        except (AudioCommandError, ValueError, TimeoutError):
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_playback_failed") from None
        finally:
            self.native._requests.discard(early_current)
            for remove in early_removers:
                remove()
            self.notify()
        return True

    async def async_volume(self, entity, percent, *, room_only=False):
        target = self._resolve(entity.entity_id, room_only=room_only, control=True)
        group = next((g for g in self.native.snapshot.groups if g.kind == "dynamic" and target in g.players), None)
        fixed = self.fixed_group(target)
        if not room_only and fixed is not None:
            group = fixed[0]
        players = group.players if group is not None and not room_only else (target,)
        entities = [self.entities[p] for p in players]
        def identity(e):
            m = e._audio_metadata.get(e._audio_player_id) if e._audio_metadata else None
            return None if m is None else tuple(getattr(m, f) for f in ("source", "source_name", "audio_path", "parent_id"))
        originals = [(e._source_generation, identity(e)) for e in entities]
        valid = True
        def qualified():
            nonlocal valid
            valid = bool(valid and all(
                not e._audio_removed and e.available and e._source_generation == generation
                and identity(e) == original and e._source_task is None
                and e._announcement_task is None and not e._transport_tasks
                and (e._audio_metadata is None or e._audio_metadata.get(e._audio_player_id) is None
                     or e._audio_metadata.get(e._audio_player_id).event_active is not True)
                for e, (generation, original) in zip(entities, originals, strict=True)))
            return valid
        removers = [self.host.hass.bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, self._observe_registry)]
        for e in entities:
            if e._audio_metadata is not None:
                removers.append(e._audio_metadata.async_add_listener(e._audio_player_id, self.native.observe_current))
        def send(player, value):
            self.notify()
            self.host.hass.bus.async_fire(SENDDOMAIN, {"uuid": self.entities[player].uuidAction, "value": f"volume/{value}"})
        try:
            if not room_only and fixed is not None:
                await self.native.async_fixed_volume(target, percent,
                    lambda p: (self.entities[p]._room_volume_percent if p in self._volume_valid else None, self._volume_sequence.get(p, 0)),
                    qualified=qualified)
            else:
                await self.native.async_volume(target, percent, lambda p: self.entities[p]._room_volume_percent,
                                               send, room_only=room_only, qualified=qualified)
        except (AudioCommandError, ValueError, TimeoutError):
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="audioserver_volume_failed") from None
        finally:
            for remove in removers:
                remove()
            self.notify()

    async def async_recall_volumes(self, entity, descriptor, record, record_current):
        """One existing reservation: confirmed regroup, exact levels then pause."""
        native = self.native
        by_uuid = {uuid_key(i.control_uuid): i.player_id for i in self.binding[2]}
        players = tuple(by_uuid[p] for p in record['players'])
        levels = {by_uuid[p]: v for p, v in record['volumes'].items()}
        plan = plan_manage(native.snapshot, 'create', players[0], players[1:], None,
                           self.eligible(), override_existing_membership=True)
        chosen = set(players)
        if any(len(set(g.players) - chosen) == 1 for g in native.snapshot.groups if chosen.intersection(g.players)):
            raise HomeAssistantError('Cannot preserve an unselected singleton remainder; change the selection before Recall.')
        entities = {p: self.entities[p] for p in plan.scope}
        generations = {p: e._source_generation for p, e in entities.items()}
        def identity(e):
            m = e._audio_metadata.get(e._audio_player_id) if e._audio_metadata else None
            return None if m is None else tuple(getattr(m, f) for f in ('source','source_name','audio_path','parent_id'))
        identities = {p: identity(e) for p, e in entities.items()}
        initial = {p: entities[p]._room_volume_percent for p in players}
        if not (chosen <= self._volume_valid and chosen <= self._play_feedback.keys()
                and all(type(v) is int and 0 <= v <= 100 for v in initial.values())
                and all(self._play_feedback[p][0] in (-1,0,1,2) and entities[p]._room_transport_supported('pause') for p in players)):
            raise HomeAssistantError('Every selected room needs current volume and known playback feedback.')
        task = asyncio.current_task()
        generation, context = native._generation, self.context()
        before = native.snapshot
        sent_values, confirmed = {}, set()
        valid, acquired, sent, completed = True, False, False, False
        grouping = True
        def current():
            nonlocal valid
            valid = bool(valid and record_current() and not native._closed and not self.disabled
                and native._generation == generation and self.context() == context
                and native.snapshot is not None and not native.uncertain
                and plan.scope <= self.eligible() and chosen <= self._volume_valid
                and all(self._play_feedback.get(p, (None,))[0] in (-1,0,1) for p in confirmed)
                and all(self.entities.get(p) is e and e._source_generation == generations[p]
                        and identity(e) == identities[p] and e._source_task is None and e._announcement_task is None
                        and not (e._transport_tasks - {task})
                        and (e._audio_metadata is None or e._audio_metadata.get(p) is None or e._audio_metadata.get(p).event_active is not True)
                        for p, e in entities.items())
                and (grouping or native.snapshot == before)
                and all(entities[p]._room_volume_percent in ({levels[p]} if p in confirmed else {initial[p],sent_values.get(p,initial[p])}) for p in players))
            if acquired and not valid:
                native._conflict = True
            return valid
        def owned_membership(p, old):
            step = native._step
            if (valid and acquired and grouping and p in generations and generations[p] == old
                and step is not None and step['sent'] and step['confirmed'] is not None
                and not native._conflict and self.context() == context):
                generations[p] = old + 1
                return True
            return False
        def on_send():
            nonlocal sent
            sent = True
        native._requests.add(current)
        native._tasks.add(task)
        removers = [self.host.hass.bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, self._observe_registry)]
        for p,e in entities.items():
            if e._audio_metadata is not None:
                removers.append(e._audio_metadata.async_add_listener(p, native.observe_current))
        try:
            async with asyncio.timeout(native.timeout) as deadline, native._lock:
                if not current() or native.snapshot != before or self.control_descriptor(players[0])['revision'] != descriptor['revision']:
                    raise AudioCommandError('Preset superseded while waiting')
                acquired = True
                self._preset_membership = owned_membership
                self._transport_task = task
                for e in entities.values(): e._transport_tasks.add(task)
                native._scope, native._context, native._conflict = plan.scope, context, False
                await native._async_apply(plan)
                native._scope = plan.scope
                grouping = False
                before = native.snapshot
                native._transport_before = {g.group_id:(g.kind,g.players) for g in before.groups}
                if not current(): raise AudioCommandError('Preset grouping superseded')
                for p in (*players[1:], players[0]):
                    deadline.reschedule(asyncio.get_running_loop().time() + native.timeout)
                    if not current() or not native._current(): raise AudioCommandError('Partial preset superseded')
                    changed = initial[p] != levels[p]
                    play_before = self._play_feedback.get(p)
                    if changed:
                        sent_values[p] = levels[p]
                        await native.commands.async_room_volume(p, levels[p], is_current=current, on_send=on_send)
                    if changed or self._play_feedback.get(p, (None,))[0] not in (-1,0,1):
                        await native.commands.async_execute(p, 'pause', is_current=current, on_send=on_send, guard_cleanup=True)
                    else:
                        play_before = None
                    while True:
                        if not current() or not native._current(): raise AudioCommandError('Partial preset superseded')
                        playback = self._play_feedback.get(p)
                        if (entities[p]._room_volume_percent == levels[p] and playback is not None
                            and playback[0] in (-1,0,1) and (play_before is None or playback[1] > play_before[1])):
                            confirmed.add(p)
                            break
                        native._changed.clear()
                        await native._changed.wait()
                if not current() or any(self._play_feedback.get(p,(None,))[0] not in (-1,0,1) for p in players):
                    raise AudioCommandError('A selected room is not confirmed nonplaying')
                completed = True
        except (AudioCommandError, ValueError, TimeoutError):
            raise HomeAssistantError('Preset Recall failed or was superseded. Grouping, levels or playback may be partially changed; no retry or rollback was sent.') from None
        finally:
            if acquired:
                self._preset_membership = None
                self._transport_task = None
                for e in entities.values(): e._transport_tasks.discard(task)
                native._scope = frozenset()
                native._transport_before = None
            if sent and not completed: native._generation += 1
            native._requests.discard(current)
            native._tasks.discard(task)
            for remove in removers: remove()
            self.notify()

    @callback
    def _observe_registry(self, _event):
        self.native.observe_current()

    async def async_unjoin(self, entity):
        target = self._resolve(entity.entity_id)
        try:
            await self.native.async_unjoin(target)
        except (AudioCommandError, ValueError, TimeoutError):
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="audioserver_grouping_failed"
            ) from None
        finally:
            self.notify()

    def connection_state(self, state):
        self._volume_valid.clear()
        self._play_feedback.clear()
        current = getattr(
            self.host.api, "structure_file", self.host.miniserver.lox_config.json
        )
        self._refresh_binding(current)
        self.native.invalidate()
        self.notify()

    async def async_close(self):
        self.disabled = True
        try:
            await self.presentation.async_close()
        finally:
            try:
                await self.native.async_close()
            finally:
                self.notify()

    def observe(self, message):
        current = getattr(
            self.host.api, "structure_file", self.host.miniserver.lox_config.json
        )
        if not self._refresh_binding(current):
            return
        if (
            not self.disabled
            and isinstance(message, dict)
            and self.binding[1] in message
        ):
            self.native.observe(message[self.binding[1]])
            self.notify()

    def _refresh_binding(self, structure):
        binding = grouping_binding(structure)
        if binding == self.binding:
            return not self.disabled
        # Revoke the old context before adopting a same-inventory Config edit.
        self.native.invalidate()
        self._volume_valid.clear()
        self._play_feedback.clear()
        def stable(b):
            return b[0], b[1], tuple((i.control_uuid, i.player_id) for i in b[2])
        if binding is None or stable(binding) != stable(self.binding):
            self.disabled = True
            self.notify()
            return False
        self.binding = binding
        self.native.identities = tuple(binding[2])
        self.notify()
        return not self.disabled

    def notify(self):
        self.presentation.reconcile()
        self.native.observe_current()
        for entity in tuple(self.entities.values()):
            player = entity._audio_player_id
            membership = (
                tuple(
                    (group.group_id, group.kind, group.players)
                    for group in self.native.snapshot.groups
                    if player in group.players
                )
                if self.native.snapshot is not None and not self.disabled
                else None
            )
            if self._membership.get(player) != membership:
                owned_preset = self._preset_membership is not None and self._preset_membership(player, entity._source_generation)
                entity._source_generation += 1
                entity._source_feedback = None
                for task in {
                    *entity._transport_tasks,
                    entity._source_task,
                    entity._announcement_task,
                }:
                    if task is not None and task is not asyncio.current_task() and not (owned_preset and task is self._transport_task):
                        task.cancel()
            self._membership[player] = membership
            entity.async_schedule_update_ha_state()
