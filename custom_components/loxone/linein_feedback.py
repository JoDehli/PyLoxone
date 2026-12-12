# SPDX-License-Identifier: Apache-2.0
"""Pure observed Line-In tuple; caller retains native eligibility ownership."""
from datetime import datetime

def _linein_input(path):
    if not isinstance(path, str) or not path.startswith(('linein:', 'linein/')):
        return None
    value = path[7:]
    return value if 0 < len(value) <= 256 and not any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in value) else None

def linein_transport_feedback(snapshot, *, now, qualified):
    if qualified is not True:
        return None
    if snapshot is None:
        return None
    if type(snapshot.player_id) is not int or snapshot.player_id <= 0:
        return None
    if snapshot.source != 'Line-In':
        return None
    if snapshot.event_idle is not True:
        return None
    if snapshot.event_active is not False:
        return None
    if snapshot.native_mode not in ('play', 'pause'):
        return None
    input_id = _linein_input(snapshot.audio_path)
    if input_id is None:
        return None
    if not isinstance(now, datetime) or not isinstance(snapshot.received_at, datetime):
        return None
    if now.utcoffset() is None or snapshot.received_at.utcoffset() is None:
        return None
    age = (now - snapshot.received_at).total_seconds()
    if age < 0.0 or age > 30.0:
        return None
    return {
        'version': 1,
        'player_id': snapshot.player_id,
        'input_id': input_id,
        'mode': snapshot.native_mode,
        'observed_at': snapshot.received_at.timestamp(),
    }
