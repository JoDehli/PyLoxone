"""Entry/server-local presentation only; native grouping remains sole authority."""
from __future__ import annotations

import asyncio
from copy import deepcopy
from hashlib import sha256
import unicodedata
import re
import json
from uuid import uuid4
from homeassistant.core import callback
import voluptuous as vol
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store
from homeassistant.helpers import entity_registry as er
from pyloxone_audio.grouping import uuid_key


def clean_name(value, *, empty=False):
    """Bound ordinary Unicode names; never accept controls or surrogate data."""
    if not isinstance(value, str):
        raise HomeAssistantError('A name must be text.')
    value = value.strip()
    if (not empty and not value) or len(value) > 100 or any(
        unicodedata.category(c).startswith('C') for c in value
    ):
        raise HomeAssistantError('Use a name of 1–100 characters without control characters.')
    return value


class PresetStore(Store):
    """Lossless major migration; older components must refuse the new major."""

    async def _async_migrate_func(self, major, minor, data):
        if major != 1 or minor != 1 or not isinstance(data, dict):
            raise HomeAssistantError('Unsupported audio group storage version.')
        return deepcopy(data)


def valid_volumes(record):
    levels = record.get('volumes')
    return (isinstance(levels, dict) and set(levels) == set(record['players'])
            and all(type(v) is int and 0 <= v <= 100 for v in levels.values()))


def record_revision(record):
    return sha256(json.dumps(record, sort_keys=True, ensure_ascii=True, separators=(',', ':')).encode()).hexdigest()


def register_preset_service(hass):
    """One explicit entry/server route, independent of any available speaker."""
    if hass.services.has_service('loxone', 'audio_preset_edit'):
        return

    async def handle(call):
        data = dict(call.data)
        entry_id = data.pop('entry_id')
        host = hass.data.get('loxone', {}).get(entry_id)
        owner = getattr(host, 'audio_grouping', None)
        if owner is None:
            raise HomeAssistantError('Audio preset owner is unavailable.')
        # An entry-scoped service must retain the entity-service permission
        # boundary even when no saved leader is currently available. Internal
        # automation calls retain HA's normal user-less service semantics.
        if call.context.user_id:
            from homeassistant.auth.permissions.const import POLICY_CONTROL
            from homeassistant.exceptions import Unauthorized
            user = await hass.auth.async_get_user(call.context.user_id)
            if user is None:
                raise Unauthorized(context=call.context)
            if not user.is_admin:
                original = owner.presentation.data['presets'].get(data['preset_id'], {})
                players = set(data.get('players', ())) | set(original.get('players', ()))
                rooms = {r['identity']: r for r in owner.presentation.inventory()}
                if not players or any(not rooms.get(p, {}).get('entity_id') or not user.permissions.check_entity(rooms[p]['entity_id'], POLICY_CONTROL) for p in players):
                    raise Unauthorized(context=call.context)
        await owner.presentation.async_edit(**data)

    hass.services.async_register('loxone', 'audio_preset_edit', handle, schema=vol.Schema({
        vol.Required('entry_id'): str, vol.Required('owner'): str,
        vol.Required('inventory_revision'): str,
        vol.Required('action'): vol.In(('create', 'update', 'delete')),
        vol.Required('preset_id'): str,
        vol.Optional('record_revision'): str, vol.Optional('name'): str,
        vol.Optional('players'): [str], vol.Optional('volumes'): dict,
    }))


class AudioGroupPresentation:
    """One HA Store for labels and (later) exact membership presets."""

    def __init__(self, owner):
        self.owner = owner
        self.server = uuid_key(owner.binding[0])
        scope = sha256(repr((owner.host.config_entry.entry_id, self.server)).encode()).hexdigest()
        self.store = PresetStore(owner.host.hass, 2, 'loxone_audio_groups.' + scope)
        self.data = {'server': self.server, 'labels': {}, 'presets': {}}
        self.loaded = False
        self.closed = False
        self._seen = {}
        self._serial = 0
        self._lock = asyncio.Lock()

    async def async_load(self):
        saved = await self.store.async_load()
        if isinstance(saved, dict) and saved.get('server') == self.server:
            self.data = deepcopy(saved)
            self.data['labels'] = {}
            self.data['presets'] = {}
            labels = saved.get('labels')
            if isinstance(labels, dict):
                for key, value in labels.items():
                    if not isinstance(key, str) or not isinstance(value, dict):
                        continue
                    try:
                        name = clean_name(value.get('name'))
                    except HomeAssistantError:
                        continue
                    players = value.get('players')
                    if (isinstance(players, list) and len(players) >= 2
                        and all(isinstance(p, str) and re.fullmatch(r'[0-9a-f]{32}', p) for p in players)
                        and len(set(players)) == len(players)):
                        self.data['labels'][key] = {**deepcopy(value), 'name': name, 'players': players}
            presets = saved.get('presets')
            if isinstance(presets, dict):
                for key, value in list(presets.items())[:64]:
                    if not isinstance(key, str) or not re.fullmatch(r'[0-9a-f]{32}', key) or not isinstance(value, dict):
                        continue
                    try:
                        name = clean_name(value.get('name'))
                    except HomeAssistantError:
                        continue
                    players = value.get('players')
                    if (isinstance(players, list) and 2 <= len(players) <= 256
                        and all(isinstance(p, str) and re.fullmatch(r'[0-9a-f]{32}', p) for p in players)
                        and len(set(players)) == len(players)):
                        self.data['presets'][key] = {**deepcopy(value), 'name': name, 'players': players}
        self.loaded = True

    def _authority(self):
        if (not self.loaded or self.closed or self.owner.disabled or self.owner.native._closed
            or self.owner.host.audio_grouping is not self.owner):
            raise HomeAssistantError('Audio group presentation is unavailable.')
        # A changed structure must be reconciled by the owning integration, not
        # guessed by a draft or a name match. Grouping feedback need not be ready.
        from .audio_grouping import grouping_binding
        host = self.owner.host
        if grouping_binding(getattr(host.api, 'structure_file', host.miniserver.lox_config.json)) != self.owner.binding:
            raise HomeAssistantError('Audio room inventory changed; reload the integration before editing.')
        return self.owner.context()

    @property
    def owner_id(self):
        return sha256(repr((self.owner.host.config_entry.entry_id, self.owner.binding[0])).encode()).hexdigest()

    def inventory(self):
        """Stable display identities; these rows never grant command authority."""
        registry = er.async_get(self.owner.host.hass)
        structure = getattr(self.owner.host.api, 'structure_file', self.owner.host.miniserver.lox_config.json)
        controls = structure.get('controls', {})
        static = {p for g in self.owner.native.snapshot.groups if g.kind == 'static' for p in g.players} if self.owner.native.snapshot else set()
        result = []
        for identity in self.owner.binding[2]:
            key = uuid_key(identity.control_uuid)
            entity = self.owner.entities.get(identity.player_id)
            reg = registry.async_get(entity.entity_id) if entity else None
            bound = bool(entity and reg and reg.platform == 'loxone'
                         and reg.config_entry_id == self.owner.host.config_entry.entry_id
                         and reg.unique_id == entity.unique_id
                         and uuid_key(entity.uuidAction) == key)
            state = self.owner.host.hass.states.get(entity.entity_id) if bound else None
            control = next((c for k, c in controls.items() if uuid_key(k) == key), {})
            label = (state.attributes.get('friendly_name') if state else None) or (entity.name if bound else None) or control.get('name') or 'Unknown room [' + key + ']'
            usable = bool(bound and reg.disabled_by is None and entity.available and not entity._audio_removed
                          and entity._audio_commands is self.owner.native.commands and entity._audio_commands_enabled
                          and not identity.fixed and identity.player_id not in static)
            result.append({'identity': key, 'entity_id': entity.entity_id if bound else None,
                           'name': label, 'available': usable, 'supported': not identity.fixed and identity.player_id not in static})
        return result

    def display(self):
        try:
            context = self._authority()
        except HomeAssistantError:
            return None
        rooms = self.inventory()
        by_key = {r['identity']: r for r in rooms}
        def room(key, record=None):
            return deepcopy(by_key.get(key) or {'identity': key, 'entity_id': None,
                'name': (record or {}).get('room_names', {}).get(key) or 'Unknown room [' + key + ']',
                'available': False, 'supported': False})
        presets = []
        for key, record in sorted(self.data['presets'].items(), key=lambda kv: (kv[1]['name'].casefold(), kv[0])):
            presets.append({'id': key, 'name': record['name'], 'players': list(record['players']),
                            'rooms': [room(p, record) for p in record['players']],
                            'record_revision': record_revision(record),
                            **({'volumes': deepcopy(record['volumes']) if valid_volumes(record) else None} if 'volumes' in record else {})})
        groups = []
        native = self.owner.native
        if native.snapshot is not None and not native.uncertain:
            identities = {i.player_id: uuid_key(i.control_uuid) for i in self.owner.binding[2]}
            for group in native.snapshot.groups:
                if group.kind == 'dynamic' and len(group.players) > 1:
                    keys = [identities[p] for p in group.players]
                    groups.append({'id': group.group_id, 'label': self.label(group.group_id),
                                   'players': keys, 'rooms': [room(p) for p in keys]})
        return {'version': 1, 'owner': self.owner_id, 'entry_id': self.owner.host.config_entry.entry_id,
                'inventory_revision': sha256(repr(context).encode()).hexdigest(),
                'rooms': rooms, 'presets': presets, 'groups': groups}

    def _unique(self, data, name, except_id=None):
        if any(key != except_id and value['name'] == name for key, value in data['presets'].items()):
            raise HomeAssistantError('A saved preset with this name already exists. Choose a unique name.')

    async def async_edit(self, **data):
        """Latch authority before queuing, including an authentication ABA."""
        context = self._authority()
        valid = True
        @callback
        def current(_event=None):
            nonlocal valid
            if valid:
                try:
                    valid = self._authority() == context
                except HomeAssistantError:
                    valid = False
            return valid
        self.owner.native._requests.add(current)
        remove = self.owner.host.hass.bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, current)
        try:
            await self._async_edit(request_current=current, **data)
        finally:
            self.owner.native._requests.discard(current)
            remove()

    async def _async_edit(self, action, owner, inventory_revision, preset_id, record_revision=None, name=None, players=None, volumes=None, request_current=lambda: True):
        """Definition-only persistence. No native command method is reachable."""
        expected = record_revision
        async with self._lock:
            if not request_current():
                raise HomeAssistantError('Audio preset context changed while queued; reopen the editor.')
            context = self._authority()
            if owner != self.owner_id or inventory_revision != sha256(repr(context).encode()).hexdigest():
                raise HomeAssistantError('Audio preset owner or room inventory changed. Reopen the editor.')
            if not isinstance(preset_id, str) or not re.fullmatch(r'[0-9a-f]{32}', preset_id):
                raise HomeAssistantError('Invalid preset identity.')
            original = self.data['presets'].get(preset_id)
            if action not in ('create', 'update', 'delete'):
                raise HomeAssistantError('Unknown preset edit action.')
            if action != 'create' and (original is None or expected != globals()['record_revision'](original)):
                raise HomeAssistantError('Saved preset changed. Reopen it before saving or deleting.')
            candidate = deepcopy(self.data)
            if action == 'delete':
                del candidate['presets'][preset_id]
            else:
                name = clean_name(name)
                if (not isinstance(players, list) or not 2 <= len(players) <= 256
                    or any(not isinstance(p, str) or not re.fullmatch(r'[0-9a-f]{32}', p) for p in players)
                    or len(set(players)) != len(players)):
                    raise HomeAssistantError('Choose 2–256 distinct stable room identities and a leader.')
                rooms = {r['identity']: r for r in self.inventory()}
                for p in players:
                    if not rooms.get(p, {}).get('available') and (not original or p not in original['players']):
                        raise HomeAssistantError('A newly selected room is unavailable or unsupported.')
                if original and players[0] != original['players'][0] and not rooms.get(players[0], {}).get('available'):
                    raise HomeAssistantError('Choose a current available replacement leader.')
                record = deepcopy(original) if original else {}
                record.update(name=name, players=list(players))
                if volumes is None:
                    record.pop('volumes', None)
                else:
                    record['volumes'] = deepcopy(volumes)
                    if not valid_volumes(record):
                        raise HomeAssistantError('Every saved room needs an integer volume from 0 to 100.')
                # Compare user-owned definition before refreshing optional name hints.
                definition = lambda r: {k: r[k] for k in ('name', 'players', 'volumes') if k in r}
                if original and definition(record) == definition(original):
                    return
                if action == 'create' and original:
                    raise HomeAssistantError('Preset identity already exists; nothing was overwritten.')
                if action == 'create' and len(candidate['presets']) >= 64:
                    raise HomeAssistantError('At most 64 group presets can be saved.')
                self._unique(candidate, name, preset_id)
                record['room_names'] = {p: rooms[p]['name'] if p in rooms else original.get('room_names', {}).get(p, 'Unknown room [' + p + ']') for p in players}
                candidate['presets'][preset_id] = record
            before = self._serial
            valid = True
            @callback
            def current(_event=None):
                nonlocal valid
                if valid:
                    try:
                        valid = request_current() and self._authority() == context and self._serial == before
                    except HomeAssistantError:
                        valid = False
                return valid
            await self._persist(candidate, current)

    async def _persist(self, candidate, current):
        """Lock held by caller through real disk settlement, even cancellation."""
        self.owner.native._requests.add(current)
        remove = self.owner.host.hass.bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, current)
        write = asyncio.create_task(self.store.async_save(candidate))
        try:
            await asyncio.shield(write)
            if await self.store.async_load() != candidate:
                # async_save can absorb WriteError: never acknowledge that as saved.
                raise HomeAssistantError('Audio preset could not be persisted. Try again after storage recovers.')
            if not current():
                await self.store.async_save(deepcopy(self.data))
                raise HomeAssistantError('Audio preset context changed while saving; try again.')
            self.data = candidate
            self._serial += 1
            self.owner.notify()
        except asyncio.CancelledError:
            for pending in (write, None):
                task = pending if pending is not None else asyncio.create_task(self.store.async_save(deepcopy(self.data)))
                while not task.done():
                    try:
                        await asyncio.shield(task)
                    except asyncio.CancelledError:
                        continue
                task.result()
            raise
        finally:
            self.owner.native._requests.discard(current)
            remove()

    def _groups(self):
        native = self.owner.native
        if self.closed or self.owner.disabled or native.snapshot is None or native.uncertain:
            return None
        identities = {i.player_id: uuid_key(i.control_uuid) for i in self.owner.binding[2]}
        return {g.group_id: [identities[p] for p in g.players]
                for g in native.snapshot.groups if g.kind == 'dynamic' and len(g.players) > 1}

    def reconcile(self):
        """Retire observed disappeared/replaced groups, never turn labels into authority."""
        if not self.loaded or (groups := self._groups()) is None:
            return
        changed = False
        for key, record in list(self.data['labels'].items()):
            players = groups.get(key)
            before = self._seen.get(key)
            matches = players is not None and (
                bool(set(before) & set(players)) if before else set(players) == set(record['players'])
            )
            if not matches:
                del self.data['labels'][key]
                changed = True
            elif record['players'] != players:
                record['players'] = players
                changed = True
        self._seen = groups
        if changed:
            self._serial += 1
            self.store.async_delay_save(lambda: deepcopy(self.data), 1)

    def label(self, group_id):
        groups = self._groups()
        record = self.data['labels'].get(group_id)
        return record['name'] if self.loaded and groups and group_id in groups and record else None

    def _descriptor(self, entity, revision=None, group_id=None):
        if (not self.loaded or self.closed or self.owner.disabled or self.owner.native._closed
            or self.owner.host.audio_grouping is not self.owner):
            raise HomeAssistantError('Audio group presentation is unavailable.')
        player = self.owner._resolve(entity.entity_id)
        descriptor = self.owner.control_descriptor(player)
        if (descriptor is None or (revision is not None and descriptor['revision'] != revision)
            or descriptor['busy'] or (group_id is not None and descriptor['group_id'] != group_id)):
            raise HomeAssistantError('Audio group changed. Open the current group and try again.')
        return descriptor

    def presets(self):
        if not self.loaded or self.closed:
            return []
        return self._presets_for_eligible(self.owner.eligible())

    def _presets_for_eligible(self, eligible):
        """Project one synchronous caller's fresh eligibility, never cache it."""
        if not self.loaded or self.closed:
            return []
        entities = {uuid_key(i.control_uuid): self.owner.entities[i.player_id].entity_id
                    for i in self.owner.binding[2] if i.player_id in eligible}
        return [{'id': key, 'name': value['name'],
                 'leader': entities.get(value['players'][0]),
                 'members': [entities.get(p) for p in value['players']],
                 'eligible': all(p in entities for p in value['players']) and ('volumes' not in value or valid_volumes(value)),
                 **({'volumes': {entities.get(p, p): v for p, v in value['volumes'].items()}}
                    if 'volumes' in value and valid_volumes(value) else {'volumes': None} if 'volumes' in value else {})}
                for key, value in sorted(self.data['presets'].items(), key=lambda kv: (kv[1]['name'].casefold(), kv[0]))]

    async def _commit(self, entity, change, revision=None, group_id=None):
        async with self._lock:
            descriptor = self._descriptor(entity, revision, group_id)
            before = self._serial
            candidate = deepcopy(self.data)
            extra_current = change(candidate, descriptor)
            valid = True
            def current():
                nonlocal valid
                if valid:
                    try:
                        self._descriptor(entity, descriptor['revision'], descriptor['group_id'])
                        valid = before == self._serial and (extra_current is None or extra_current())
                    except HomeAssistantError:
                        valid = False
                return valid
            self.owner.native._requests.add(current)
            remove = self.owner.host.hass.bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, lambda _e: current())
            write = asyncio.create_task(self.store.async_save(candidate))
            try:
                await asyncio.shield(write)
                if await self.store.async_load() != candidate:
                    raise HomeAssistantError('Audio group name or preset could not be persisted. Try again after storage recovers.')
                if not current():
                    await self.store.async_save(deepcopy(self.data))
                    raise HomeAssistantError('Audio group context changed while saving; try again.')
                self.data = candidate
                self._serial += 1
                self.owner.notify()
            except asyncio.CancelledError:
                # A cancelled executor-backed save may still own disk I/O.
                # Drain it before restoring the last confirmed presentation,
                # retaining this model's lock through repeated cancellation.
                for pending in (write, None):
                    task = pending if pending is not None else asyncio.create_task(self.store.async_save(deepcopy(self.data)))
                    while not task.done():
                        try:
                            await asyncio.shield(task)
                        except asyncio.CancelledError:
                            continue
                    task.result()
                raise
            finally:
                self.owner.native._requests.discard(current)
                remove()

    async def async_action(self, entity, action, *, name=None, revision=None, group_id=None, preset_id=None, override_existing_membership=False, include_volumes=False):
        if type(include_volumes) is not bool:
            raise HomeAssistantError('Volume preset acknowledgement must be a boolean.')
        if action == 'recall_preset':
            descriptor = self._descriptor(entity, revision, group_id)
            preset = next((p for p in self.presets() if p['id'] == preset_id), None)
            if preset is None or not preset['eligible'] or preset['leader'] != entity.entity_id:
                raise HomeAssistantError('Preset requires its current registered eligible leader and every saved room.')
            record = deepcopy(self.data['presets'][preset_id])
            context = self._authority()
            valid = True
            @callback
            def current(_event=None):
                nonlocal valid
                if valid:
                    try:
                        valid = self._authority() == context and self.data['presets'].get(preset_id) == record
                    except HomeAssistantError:
                        valid = False
                return valid
            self.owner.native._requests.add(current)
            remove = self.owner.host.hass.bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, current)
            try:
                if 'volumes' in preset:
                    if not include_volumes or not override_existing_membership:
                        raise HomeAssistantError('Recall with saved levels requires explicit volume acknowledgement and membership override; selected rooms will be paused.')
                    await self.owner.async_recall_volumes(entity, descriptor, record, current)
                else:
                    await self.owner.async_manage(entity, 'create', descriptor['revision'], preset['members'][1:],
                                                  override_existing_membership=override_existing_membership)
                # Native operation confirmed the roster; never guess a returned
                # group ID or label a current but unrelated group after an await.
                try:
                    after = self._descriptor(entity)
                    players = self._groups().get(after['group_id'])
                    if (not current() or not players or players[0] != record['players'][0]
                        or set(players) != set(record['players'])):
                        raise HomeAssistantError('Confirmed group or saved preset changed before its name could be restored.')
                    def label(data, now):
                        if not current() or self._groups().get(now['group_id']) != players:
                            raise HomeAssistantError('Restored group changed before its name could be saved.')
                        data['labels'][now['group_id']] = {'name': record['name'], 'players': list(players)}
                        return current
                    await self._commit(entity, label, after['revision'], after['group_id'])
                except HomeAssistantError as err:
                    raise HomeAssistantError('Grouping/levels completed, but the saved name was not restored: ' + str(err) + ' No household command was retried.') from err
            finally:
                self.owner.native._requests.discard(current)
                remove()
            return
        if action not in ('rename_group', 'save_preset', 'rename_preset', 'delete_preset'):
            raise HomeAssistantError('Unknown presentation action.')
        if action != 'delete_preset':
            name = clean_name(name, empty=action == 'rename_group')
        def change(data, descriptor):
            if action in ('rename_preset', 'delete_preset'):
                if preset_id not in data['presets']:
                    raise HomeAssistantError('Unknown audio group preset.')
                if action == 'delete_preset':
                    del data['presets'][preset_id]
                else:
                    if data['presets'][preset_id]['name'] != name:
                        self._unique(data, name, preset_id)
                    data['presets'][preset_id]['name'] = name
                return
            group = descriptor['group_id']
            if not group or len(descriptor['members']) < 2:
                raise HomeAssistantError('A confirmed dynamic group is required.')
            if action == 'save_preset':
                self._unique(data, name)
                if len(data['presets']) >= 64:
                    raise HomeAssistantError('At most 64 group presets can be saved.')
                players = list(self._groups()[group])
                record = {'name': name, 'players': players}
                if include_volumes:
                    by_uuid = {uuid_key(i.control_uuid): i.player_id for i in self.owner.binding[2]}
                    if not all(by_uuid[p] in self.owner._volume_valid for p in players):
                        raise HomeAssistantError('Every saved room needs current actual volume feedback.')
                    record['volumes'] = {p: self.owner.entities[by_uuid[p]]._room_volume_percent for p in players}
                    if not valid_volumes(record):
                        raise HomeAssistantError('Every saved room needs an integer volume from 0 to 100.')
                data['presets'][uuid4().hex] = record
                if include_volumes:
                    return lambda: all(by_uuid[p] in self.owner._volume_valid and self.owner.entities[by_uuid[p]]._room_volume_percent == record['volumes'][p] for p in players)
                return
            if name:
                data['labels'][group] = {'name': name, 'players': list(self._groups()[group])}
            else:
                data['labels'].pop(group, None)
        await self._commit(entity, change, revision, group_id)

    async def async_close(self):
        self.closed = True
        async with self._lock:
            if self.loaded:
                await self.store.async_save(deepcopy(self.data))
