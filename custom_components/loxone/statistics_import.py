"""Import the Miniserver's own statistics into Home Assistant.

``loxone.import_statistics`` reads the recorded history of a control with
``statisticV2`` (structure file 17.3 "StatisticV2", for example a Meter)
and adds it to Home Assistant's long-term statistics, so the history from
before Home Assistant ran shows in the energy dashboard and in statistics
graphs.

Only the accumulated groups (``accumulated: true``, such as the energy
counters ``total`` and ``totalNeg``) are imported: per output
``getStatistic/{uuid}/diff/{from}/{until}/hour/{group}/{output}`` returns
the hourly difference, read month by month from the group's
``activeSince`` (``getStatisticInfo/{uuid}``) until now. Each output becomes
an external statistic ``loxone:<uuid>_<output>`` (name "<control> <title>",
unit from the data point's format) with the hourly ``sum``, starting at 0.
Importing again recomputes the whole history, so the sums stay consistent.

The commands are HTTP GET requests (the spec says so for StatisticV2). They
use HTTP basic authentication with the Miniserver user: over plain HTTP
that sends the password unencrypted, so the action refuses that unless
``allow_unencrypted`` is set.

The binary result: entries of ``ts`` (Uint32, Unix UTC) and one Float64 per
requested output, little-endian.
"""

from __future__ import annotations

import datetime as dt
import logging
import re
import struct
from typing import Any

import voluptuous as vol
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .helpers import clean_unit

_LOGGER = logging.getLogger(__name__)

SERVICE_IMPORT_STATISTICS = "import_statistics"
ATTR_ENTITY_ID = "entity_id"
ATTR_UUID = "uuid"
ATTR_ALLOW_UNENCRYPTED = "allow_unencrypted"

SCHEMA = vol.Schema({
    vol.Optional(ATTR_ENTITY_ID): cv.entity_id,
    vol.Optional(ATTR_UUID): cv.string,
    vol.Optional(ATTR_ALLOW_UNENCRYPTED, default=False): cv.boolean,
    vol.Optional("config_entry_id"): cv.string,
})

ENTRY = struct.Struct("<Id")  # ts (Uint32), one value (Float64)
HOUR = 3600
# A control's uuid at the start of an entity's unique id ("{uuid}" or "{uuid}-{key}").
UUID_PREFIX = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{16}")


def parse_binary(data: bytes, outputs: int = 1) -> list[tuple[int, list[float]]]:
    """``[(unix ts, [value per output]), ...]`` of a binary statistic result."""
    size = 4 + 8 * outputs
    entries = []
    for offset in range(0, len(data) - size + 1, size):
        (ts,) = struct.unpack_from("<I", data, offset)
        values = list(struct.unpack_from(f"<{outputs}d", data, offset + 4))
        entries.append((ts, values))
    return entries


def accumulated_outputs(control: dict) -> list[dict]:
    """``[{group, output, title, unit}]`` of the accumulated groups of ``statisticV2``."""
    statistic = control.get("statisticV2")
    groups = statistic.get("groups") if isinstance(statistic, dict) else None
    result = []
    for group in groups if isinstance(groups, list) else []:
        if not isinstance(group, dict) or not group.get("accumulated"):
            continue
        for point in group.get("dataPoints") or []:
            if isinstance(point, dict) and point.get("output"):
                result.append({
                    "group": str(group.get("id")),
                    "output": str(point["output"]),
                    "title": str(point.get("title") or point["output"]),
                    "unit": clean_unit(point.get("format") or "") or None,
                })
    return result


def statistic_id(uuid: str, output: str) -> str:
    return f"{DOMAIN}:{re.sub(r'[^a-z0-9_]', '_', f'{uuid}_{output}'.lower())}"


def hourly_sums(entries: list[tuple[int, list[float]]]) -> list[dict]:
    """StatisticData rows: the running sum of the hourly differences, from 0."""
    rows = []
    total = 0.0
    for ts, values in sorted(entries):
        if ts % HOUR:
            ts -= ts % HOUR  # an hour starts on the hour
        total += values[0]
        rows.append({"start": dt_util.utc_from_timestamp(ts), "sum": total, "state": total})
    return rows


def month_ranges(first: dt.datetime, until: dt.datetime) -> list[tuple[int, int]]:
    """``[(from, until)]`` Unix seconds, one per calendar month (UTC)."""
    ranges = []
    start = first.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    while start <= until:
        following = (start + dt.timedelta(days=32)).replace(day=1)
        ranges.append((max(int(first.timestamp()), int(start.timestamp())),
                       min(int(until.timestamp()), int(following.timestamp()) - 1)))
        start = following
    return ranges


def _metadata(stat_id: str, name: str, unit: str | None) -> dict:
    metadata: dict[str, Any] = {"has_sum": True, "name": name, "source": DOMAIN, "statistic_id": stat_id,
                                "unit_of_measurement": unit}
    try:  # Home Assistant 2025.4 and later
        from homeassistant.components.recorder.models import StatisticMeanType
    except ImportError:
        metadata["has_mean"] = False
    else:
        metadata["mean_type"] = StatisticMeanType.NONE
        metadata["unit_class"] = _unit_class(unit)
    return metadata


def _unit_class(unit: str | None) -> str | None:
    from homeassistant.util import unit_conversion

    for converter in (unit_conversion.EnergyConverter, unit_conversion.VolumeConverter,
                      unit_conversion.PowerConverter):
        if unit in converter.VALID_UNITS:
            return converter.UNIT_CLASS
    return None


class StatisticsClient:
    """HTTP GET requests to the Miniserver, with the connection's settings."""

    def __init__(self, hass: HomeAssistant, api: Any, allow_unencrypted: bool) -> None:
        if api.scheme != "https" and not allow_unencrypted:
            raise ServiceValidationError(
                "The Miniserver connection is not encrypted (http): the statistics are read with the user's "
                "password in HTTP basic authentication. Set allow_unencrypted to read them anyway."
            )
        from pyloxone_api.loxone_http_client import LoxoneAsyncHttpClient

        self._client = LoxoneAsyncHttpClient(url=api.url, username=api.username, password=api.password,
                                             scheme=api.scheme, verify_ssl=api.verify_ssl,
                                             session=async_get_clientsession(hass))

    async def get(self, command: str) -> bytes:
        try:
            async with self._client.get(f"/{command}") as response:
                return await response.read()
        except Exception as err:  # noqa: BLE001 - the library raises several kinds
            raise HomeAssistantError(f"{command.split('/')[2]} failed: {err}") from err

    async def info(self, uuid: str) -> dict[str, int]:
        """group id -> activeSince (Unix UTC)."""
        from . import operating_mode_schedule as oms

        value = oms.parse_reply(await self.get(f"jdev/sps/getStatisticInfo/{uuid}"), "getStatisticInfo")
        groups = value if isinstance(value, list) else []
        return {str(g.get("id")): int(g.get("activeSince") or 0) for g in groups if isinstance(g, dict)}

    async def hourly_diff(self, uuid: str, start: int, until: int, group: str, output: str) -> list:
        data = await self.get(f"jdev/sps/getStatistic/{uuid}/diff/{start}/{until}/hour/{group}/{output}")
        if data.lstrip()[:1] == b"{":  # an LL error instead of binary data
            from . import operating_mode_schedule as oms

            oms.parse_reply(data, "getStatistic")
            return []
        return parse_binary(data)


def _resolve(hass: HomeAssistant, call: ServiceCall) -> tuple[Any, dict]:
    """The coordinator and the control of the call."""
    from .coordinator import LoxoneCoordinator

    uuid = call.data.get(ATTR_UUID)
    if call.data.get(ATTR_ENTITY_ID):
        entry = er.async_get(hass).async_get(call.data[ATTR_ENTITY_ID])
        if entry is None or entry.platform != DOMAIN:
            raise ServiceValidationError(f"{call.data[ATTR_ENTITY_ID]} is not a Loxone entity")
        match = UUID_PREFIX.match(entry.unique_id or "")
        uuid = match.group(0) if match else entry.unique_id
    if not uuid:
        raise ServiceValidationError("Give entity_id or uuid")
    for coordinator in hass.data.get(DOMAIN, {}).values():
        if not isinstance(coordinator, LoxoneCoordinator):
            continue
        entry_id = call.data.get("config_entry_id")
        if entry_id and coordinator.config_entry.entry_id != entry_id:
            continue
        controls = (coordinator.api.structure_file or {}).get("controls") or {}
        if uuid in controls:
            return coordinator, controls[uuid]
    raise ServiceValidationError(f"No Loxone control {uuid}")


async def async_handle_import(hass: HomeAssistant, call: ServiceCall) -> dict:
    if "recorder" not in hass.config.components:
        raise HomeAssistantError("The recorder is not running")
    from homeassistant.components.recorder.statistics import async_add_external_statistics

    coordinator, control = _resolve(hass, call)
    uuid = control["uuidAction"]
    outputs = accumulated_outputs(control)
    if not outputs:
        raise ServiceValidationError(f"{control.get('name')} has no accumulated statistics (statisticV2)")
    client = StatisticsClient(hass, coordinator.api, call.data[ATTR_ALLOW_UNENCRYPTED])
    active_since = await client.info(uuid)
    now = dt_util.utcnow()
    imported = {}
    for item in outputs:
        since = active_since.get(item["group"])
        if not since:
            continue
        entries = []
        for start, until in month_ranges(dt_util.utc_from_timestamp(since), now):
            entries.extend(await client.hourly_diff(uuid, start, until, item["group"], item["output"]))
        rows = hourly_sums(entries)
        if not rows:
            continue
        stat_id = statistic_id(uuid, item["output"])
        async_add_external_statistics(
            hass, _metadata(stat_id, f"{control.get('name')} {item['title']}", item["unit"]), rows)
        imported[stat_id] = len(rows)
    return {"imported": imported}


def async_register_statistics_actions(hass: HomeAssistant) -> None:
    if not hass.services.has_service(DOMAIN, SERVICE_IMPORT_STATISTICS):
        async def handler(call: ServiceCall) -> dict:
            return await async_handle_import(hass, call)

        hass.services.async_register(DOMAIN, SERVICE_IMPORT_STATISTICS, handler, schema=SCHEMA,
                                     supports_response=SupportsResponse.OPTIONAL)
