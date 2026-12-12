"""Read-only, administrator-only local support ZIP over HA's authenticated WS."""
from __future__ import annotations

import base64
from importlib import metadata
from io import BytesIO
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

import probatio as vol
from homeassistant.components import websocket_api
from homeassistant.const import __version__ as HA_VERSION
from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er

from ._audio_build import BACKEND_BUILD, HOST_VERSION, UI_BUILD
from .audio_support_data import VERSION_KEYS, prepare_members, project_report, version_value

_DATA = 'loxone_audio_support_snapshot'
_MAX_BYTES = 1024 * 1024 + 65536


def _snapshot():
    """Called once in the executor at backend setup, never on About reads.

    Package metadata is labelled separately from imported code's own report.
    Neither is promoted into proof of an already-loaded module's exact bytes.
    The host assembly identity is a compiled constant, not a later disk read.
    """
    values = {'host': HOST_VERSION, 'home_assistant': HA_VERSION,
              'backend_build': BACKEND_BUILD, 'expected_ui': UI_BUILD}
    for key, distribution, module in (
        ('audio', 'pyloxone-audio', 'pyloxone_audio'),
        ('api', 'pyloxone-api', 'pyloxone_api'),
    ):
        try:
            values[key + '_package'] = metadata.version(distribution)
        except metadata.PackageNotFoundError:
            values[key + '_package'] = None
        values[key + '_code'] = getattr(sys.modules.get(module), '__version__', None)
    return {key: version_value(key, values.get(key)) for key in VERSION_KEYS}


def _archive(report, versions):
    members = prepare_members(report, versions)
    if set(members) != {'diagnostics.json', 'versions.json', 'README.txt'} or sum(map(len, members.values())) > _MAX_BYTES:
        raise ValueError('support_size_limit')
    output = BytesIO()
    with ZipFile(output, 'w') as archive:
        for name in ('diagnostics.json', 'versions.json', 'README.txt'):
            info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            info.external_attr = 0o600 << 16
            archive.writestr(info, members[name])
    return base64.b64encode(output.getvalue()).decode('ascii')


def _owner(hass, entry_id):
    entry = hass.config_entries.async_get_entry(entry_id)
    coordinator = hass.data.get('loxone', {}).get(entry_id)
    collector = getattr(coordinator, 'audio_diagnostics', None)
    if entry is None or entry.domain != 'loxone' or entry.disabled_by is not None or collector is None or collector.closed:
        return None
    return entry, coordinator, collector


@websocket_api.websocket_command({
    'type': 'loxone/audio_support',
    vol.Required('entry_id'): str,
    vol.Required('action'): vol.In(['status', 'download']),
})
@websocket_api.require_admin
@websocket_api.async_response
async def websocket_support(hass, connection, msg):
    """Explicit download only; no collection changes, uploads or device calls."""
    original = _owner(hass, msg['entry_id'])
    if original is None:
        connection.send_error(msg['id'], 'unavailable', 'Audio diagnostics are unavailable.')
        return
    entry, coordinator, collector = original
    try:
        # A single existing bounded exporter call per request. Its flush/journal
        # maintenance and all JSON/ZIP preparation use the existing executor.
        report = await collector.async_export()
        versions = hass.data[_DATA]
        if msg['action'] == 'download':
            payload = {'filename': 'pyloxone-audio-diagnostics.zip',
                       'zip_base64': await hass.async_add_executor_job(_archive, report, versions)}
        else:
            projected = await hass.async_add_executor_job(project_report, report)
            payload = {
                'available': True, 'versions': dict(versions),
                'coverage': {key: value for key, value in projected.items() if key != 'events'},
                'diagnostics_entity': er.async_get(hass).async_get_entity_id(
                    'switch', 'loxone', entry.entry_id + '_audio_diagnostics'),
            }
    except Exception:
        # Never expose exception text or the generic HA diagnostic envelope.
        connection.send_error(msg['id'], 'export_failed', 'Unable to prepare audio diagnostics. Try again later.')
        return
    current = _owner(hass, msg['entry_id'])
    if current is None or any(a is not b for a, b in zip(original, current)):
        connection.send_error(msg['id'], 'unavailable', 'Audio diagnostics changed while preparing the download. Open About again.')
        return
    connection.send_result(msg['id'], payload)


async def async_setup(hass):
    """Capture versions once at backend setup, not on opening About."""
    if _DATA not in hass.data:
        snapshot = await hass.async_add_executor_job(_snapshot)
        hass.data.setdefault(_DATA, snapshot)
    async_register(hass)


@callback
def async_register(hass):
    """Register once for HA lifetime; resolve exact entries on every request."""
    if 'loxone_audio_support_registered' not in hass.data:
        websocket_api.async_register_command(hass, websocket_support)
        hass.data['loxone_audio_support_registered'] = True
