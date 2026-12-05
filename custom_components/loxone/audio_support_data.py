"""Privacy-minimised support archive projection. No transport or file access."""
from datetime import datetime, UTC
import json
import math
import re

STAGES = frozenset({'request', 'authenticated', 'send_attempt', 'send_completed', 'reply', 'echo_or_source_proof', 'error', 'cancelled', 'timeout', 'disconnected', 'feedback', 'restore_decision', 'source_confirmed', 'restore_failed', 'restore_echo', 'collection_started', 'collection_stopped', 'session_saved', 'ha_service_request', 'operation_started', 'operation_finished', 'state_snapshot', 'state_published', 'lock_acquired', 'connection_opened', 'session_reused', 'request_finished'})
ENUMS = {'operation': {'position', 'play', 'pause', 'stop', 'status', 'serviceplay', 'roomfav', 'library', 'volume', 'volUp', 'volDown', 'next', 'prev', 'volume_set', 'volume_up', 'volume_down', 'media_play', 'media_pause', 'media_stop', 'media_next_track', 'media_previous_track', 'media_seek', 'select_source', 'play_media', 'shuffle', 'repeat', 'shuffle_set', 'repeat_set', 'state', 'join', 'unjoin', 'audio_group_manage', 'audio_room_volume', 'audio_room_transport', 'browse_media', 'search_media', 'turn_on', 'turn_off', 'getservices', 'getradios', 'getroomfavs', 'getinputs', 'getmediafolder', 'getservicefolder', 'globalsearch', 'dgroup', 'playuploadedfile'}, 'transport': {'audio_server', 'miniserver', 'source', 'ha_service'}, 'source': {'spotify', 'library', 'tunein', 'loxoneradio', 'radio', 'linein', 'airplay', 'bluetooth', 'unknown'}, 'provider': {'tunein', 'loxoneradio'}, 'outcome': {'returned', 'error', 'cancelled', 'timeout'}, 'ha_state': {'playing', 'paused', 'idle', 'off', 'on', 'standby', 'buffering', 'unknown', 'unavailable'}, 'request_kind': {'transport', 'source_start', 'seek', 'status', 'browse', 'search', 'group_change', 'group_transport', 'announcement', 'mode', 'other'}, 'mode': {'play', 'pause', 'stop'}, 'repeat': {'off', 'all', 'one'}, 'phase': {'initial', 'post_auth', 'after_restore', 'before', 'after'}, 'reason': {'eligible', 'missing_session', 'no_confirmation', 'not_return', 'unavailable', 'missing_snapshot', 'player_mismatch', 'event_active', 'not_playing', 'source_mismatch', 'track_mismatch', 'account_mismatch', 'duration_missing', 'position_missing', 'position_invalid', 'seek_unsupported', 'announcement_fence', 'source_fence', 'superseded', 'rejected', 'transport_failed', 'invalid_reply'}}
NUMBERS = frozenset({'position', 'duration', 'saved_position', 'saved_duration', 'echo_position', 'volume', 'play_state', 'elapsed_ms', 'playback_restrictions', 'metadata_age_ms', 'group_size'})
BOOLEANS = frozenset({'saved_session', 'available', 'event_idle', 'event_active', 'seek_supported', 'shuffle', 'metadata_present', 'capability_present', 'capability_valid', 'signal_changed'})
IDENTITIES = frozenset({'player', 'room', 'entry', 'account', 'content', 'request_id', 'parent', 'operation_id', 'ha_context_id', 'ha_track', 'group_id', 'group_revision', 'leader'})
COUNTERS = ('expired_records','rotated_records','invalid_records','dropped_queue','dropped_storage','storage_failures','observer_failures','sampled_routine_records','dropped_important_queue','export_omitted_records','export_omitted_important_records','mapped_rooms','room_aliases_omitted')
VERSION_KEYS = ('audio_package','audio_code','host','api_package','api_code','home_assistant','backend_build','expected_ui')
NOTE = """PyLoxone-Audio support diagnostics

Contents: diagnostics.json (fixed error/state codes, timings and export-local anonymous references); versions.json (backend-load version snapshot and compiled build identity).
No continuous-coverage claim: first/last records are observations, not proof of complete collection. No commands before opt-in are captured. Counters show known gaps, drops and export omissions; disabled collection may retain earlier records. A returned command is not physical sound or successful playback.
Excluded: usernames, credentials, tokens, IP addresses, host/device/account identities, real room names, media titles/URLs, announcement text, raw home configuration and unrelated logs. Unknown fields and raw command routes are omitted. Aliases apply to this export only.
Downloaded locally at your request; nothing is uploaded. Check the ZIP before choosing where to share it.
"""

def number(value):
    return type(value) in (int,float) and 0 <= value <= 1e12 and math.isfinite(value)

def utc(value):
    if type(value) is not str or len(value)>40:
        return None
    try:
        stamp=datetime.fromisoformat(value)
        return stamp.astimezone(UTC).isoformat() if stamp.tzinfo is not None and 2000 <= stamp.year <= 2100 else None
    except (ValueError,OverflowError):
        return None

def version_value(key, value):
    if type(value) is not str:
        return None
    pattern = r'[0-9a-f]{64}' if key in ('backend_build','expected_ui') else r'[0-9]{1,4}\.[0-9]{1,4}\.[0-9]{1,4}(?:\.dev[0-9]{1,6})?(?:\+private[0-9]{1,6})?'
    return value if re.fullmatch(pattern,value) else None

def project_report(report):
    data = report if type(report) is dict else {}
    result = {'schema': 1, 'enabled': data.get('enabled') is True, 'status': data.get('status') if data.get('status') in ('off', 'collecting', 'storage_unavailable') else 'unavailable', 'complete_24h': False}
    for key in COUNTERS:
        value = data.get(key)
        if type(value) is int and 0 <= value <= 1000000000000:
            result[key] = value
    result['preference_restart_risk'] = data.get('preference_restart_risk') is True
    rows = data.get('events')
    rows = rows if type(rows) is list else []
    events = []
    aliases = {}
    omitted = 0
    origin = None
    for row in rows[:10000]:
        if type(row) is not dict or type(row.get('schema')) is not int or row.get('schema') != 1 or type(row.get('stage')) is not str or row.get('stage') not in STAGES or type(row.get('sequence')) is not int or not number(row.get('sequence')) or utc(row.get('utc')) is None:
            omitted += 1
            continue
        event = {'schema': 1, 'stage': row['stage'], 'sequence': row['sequence'], 'utc': utc(row['utc'])}
        if number(row.get('monotonic')):
            if origin is None:
                origin = row['monotonic']
            event['relative_seconds'] = max(0, row['monotonic'] - origin)
        for key, value in row.items():
            if key in IDENTITIES and type(value) is str and re.fullmatch(re.escape(key) + r'-[0-9a-f]{20}', value):
                if value not in aliases:
                    aliases[value] = 'ref-' + str(len(aliases) + 1)
                event[key] = aliases[value]
            elif key in NUMBERS and number(value):
                event[key] = value
            elif key in BOOLEANS and type(value) is bool:
                event[key] = value
            elif key in ENUMS and type(value) is str and value in ENUMS[key]:
                event[key] = value
        events.append(event)
    result['events'] = events
    result['sanitised_omitted_records'] = omitted + max(0, len(rows) - 10000)
    result['record_count'] = len(events)
    result['oldest_utc'] = min([event['utc'] for event in events]) if events else None
    result['newest_utc'] = max([event['utc'] for event in events]) if events else None
    return result

def prepare_members(report, versions):
    if type(versions) is not dict:
        versions = {}
    projected = {}
    for key in VERSION_KEYS:
        projected[key] = version_value(key, versions.get(key))
    members = {}
    members['diagnostics.json'] = json.dumps(project_report(report), indent=2, allow_nan=False).encode('utf-8')
    members['versions.json'] = json.dumps(projected, indent=2, allow_nan=False).encode('utf-8')
    members['README.txt'] = NOTE.encode('utf-8')
    return members
