"""Handler-vs-subscription check for a future UUID router (see notiz.md).

Every entity listens to ``loxone_event`` and reads some keys of the message.
A router that delivers a message only to the entities subscribed to one of its
UUIDs is correct only if each entity subscribes to *every* key its handler reads.
A missing key is silent: the attribute simply never updates.

This test finds the handlers by their bus listeners and feeds each one a
message with a single UUID, for every UUID in the structure file. A handler
*reacts* if it writes its state or changes its own attributes. The set of
UUIDs it reacts to is compared with ``collect_uuids(control)``: all UUIDs the
structure file assigns to the entity's control (action, states, sub-controls).
Measuring the reaction instead of the reads also covers handlers that iterate
over the message or intersect its keys.

``collect_uuids`` is the production helper in ``controls/base.py``.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from homeassistant.helpers.entity_platform import async_get_platforms

from custom_components.loxone.const import DOMAIN, EVENT
from custom_components.loxone import LoxoneEntity
from custom_components.loxone.controls.base import collect_uuids


@pytest.fixture(scope="session")
def loxapp3() -> dict:
    """The harness structure; ``LOXONE_STRUCTURE=<file>`` checks another one (a real installation)."""
    path = os.environ.get("LOXONE_STRUCTURE")
    if path:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    return json.loads((Path(__file__).resolve().parent / "fixtures" / "LoxAPP3_harness.json").read_text())


def _all_uuids(structure: dict) -> dict[str, str]:
    """Every key-like string in the controls -> where it was found.

    No UUID regex: fixtures and real structures vary in the group lengths
    (a regex missed ``2d646464-7265-9c096-4cff-...``). A key-like string has no
    whitespace, a dash and at least 16 characters; extra hits (names with a
    dash) cost only time, no handler reacts to them.
    """
    found: dict[str, str] = {}

    def walk(x, path):
        if isinstance(x, str):
            if len(x) >= 16 and "-" in x and not any(c.isspace() for c in x):
                found.setdefault(x, path)
        elif isinstance(x, dict):
            for k, v in x.items():
                walk(v, f"{path}.{k}" if path else k)
        elif isinstance(x, list):
            for v in x:
                walk(v, f"{path}[]")

    walk(structure.get("controls", {}), "")
    return found


def _control_index(structure: dict) -> dict:
    """uuidAction -> control, for controls and sub-controls."""
    index: dict = {}

    def add(ctl):
        if ctl.get("uuidAction"):
            index.setdefault(ctl["uuidAction"], ctl)
        for sub in (ctl.get("subControls") or {}).values():
            add(sub)

    for ctl in structure["controls"].values():
        add(ctl)
    return index


def _bus_entities(hass) -> list:
    """The objects whose bound method listens to ``loxone_event`` on the bus."""
    listeners = hass.bus._listeners.get(EVENT, [])  # noqa: SLF001  (HassJob, event_filter) pairs; no public API lists listeners
    owners = []
    for job, _filter in listeners:
        owner = getattr(job.target, "__self__", None)
        if owner is not None and owner not in owners:
            owners.append(owner)
    return owners


def _router(hass):
    """The router of the (single) loxone config entry."""
    (coordinator,) = hass.data[DOMAIN].values()
    return coordinator.router


async def _reacts_to(entity, uuids) -> tuple[set, set]:
    """(UUIDs the handler writes state for, UUIDs that only change attributes).

    The entity is restored after each probe, so an earlier probe cannot hide a
    later one (a value that was already set would look like "no reaction").
    The second set is a hint: a handler that mutates without writing (for
    example ``_attr_is_on`` recomputed on every message) needs no subscription.
    """
    writes = []
    wrote, mutated = set(), set()
    spy = lambda *a, **k: writes.append(1)  # noqa: E731
    with (
        patch.object(entity, "async_write_ha_state", spy, create=True),
        patch.object(entity, "async_schedule_update_ha_state", spy, create=True),
        patch.object(entity, "schedule_update_ha_state", spy, create=True),
    ):
        saved = dict(vars(entity))  # after patching: the spies must survive the restore
        for u in uuids:
            for value in (1.0, "x"):  # numbers and texts: handlers type-check their values
                n = len(writes)
                try:
                    result = entity.event_handler(SimpleNamespace(data={u: value}))
                    if hasattr(result, "__await__"):
                        await result
                except Exception:  # noqa: BLE001  a handler that raises on a dummy value still reacted to the key
                    wrote.add(u)
                else:
                    if len(writes) != n:
                        wrote.add(u)
                    elif vars(entity) != saved:
                        mutated.add(u)
                finally:
                    for k in set(vars(entity)) - set(saved):
                        del entity.__dict__[k]
                    entity.__dict__.update(saved)
    return wrote, mutated - wrote


async def _report(hass, structure) -> list[dict]:
    index = _control_index(structure)
    where = _all_uuids(structure)
    router = _router(hass)
    routed = router.subscribers
    rows = []
    for entity in routed + [e for e in _bus_entities(hass) if e not in routed]:
        reacts, mutated = await _reacts_to(entity, list(where))
        control = index.get(getattr(entity, "uuidAction", None))
        if entity in routed:
            subscribed = router.subscribed_uuids(entity)  # what production registered
        else:
            subscribed = collect_uuids(control) if control else None
        rows.append(
            {
                "entity": entity,
                "routed": entity in routed,
                "cls": f"{type(entity).__module__.rsplit('.', 1)[-1]}.{type(entity).__name__}",
                "ctype": control.get("type") if control else None,
                "reacts": reacts,
                "mutated": mutated,
                "missing": (reacts - subscribed) if subscribed is not None else None,
                "where": {u: where[u] for u in reacts},
            }
        )
    return rows


def _all_controls(structure: dict):
    """Every control and sub-control of the structure."""
    def walk(ctl):
        yield ctl
        for sub in (ctl.get("subControls") or {}).values():
            yield from walk(sub)

    for ctl in structure["controls"].values():
        yield from walk(ctl)


# Handlers that react to nothing the structure file contains. They are not
# covered by this test, so a router needs a hand-written subscription for them.
UNCHECKED = {
    "LoxoneKeepAliveSensor": "listens to the literal key 'keep_alive', not a UUID of the structure",
    "LoxoneMessageCenterSensor": "needs a structured value and a message center control; dummy values are ignored",
    "LoxoneNotificationsSensor": "needs a structured value; dummy values are ignored",
    "LoxoneVersionSensor": "does not read the message",
}


async def test_handlers_react_only_to_subscribed_uuids(
    hass, mock_connection, mock_entry, setup_loxone_entry, loxapp3
):
    """A router that delivers by ``collect_uuids`` must lose no update.

    An entity with a control: everything it reacts to is in ``collect_uuids``.
    An entity without one (a sensor made from one state of a control): all its
    UUIDs belong to one control, the one it would subscribe by.
    """
    await setup_loxone_entry(mock_entry)
    rows = await _report(hass, loxapp3)
    assert rows, "no entity listens to loxone_event"

    controls = [(c, collect_uuids(c)) for c in _all_controls(loxapp3)]
    problems = []
    routed = [r for r in rows if r["routed"]]
    assert routed, "no entity is routed: the router would be switched off"
    bus = _bus_entities(hass)
    problems += [
        f"{r['cls']} is routed and also on the bus: it would get every message twice"
        for r in routed
        if r["entity"] in bus
    ]
    problems += [
        f"{r['cls']} is routed but listed in UNCHECKED"
        for r in routed
        if r["cls"].rsplit(".", 1)[-1] in UNCHECKED
    ]
    # Every entity with its own handler must be reachable one way or the other.
    delivered = {id(r["entity"]) for r in rows}
    for platform in async_get_platforms(hass, DOMAIN):
        for entity in platform.entities.values():
            handler = getattr(type(entity), "event_handler", None)
            if handler is not None and handler is not LoxoneEntity.event_handler and id(entity) not in delivered:
                problems.append(f"{type(entity).__name__} has an event_handler and is neither routed nor on the bus")
    for r in rows:
        name = r["cls"].rsplit(".", 1)[-1]
        if not r["reacts"]:
            # Routed and reacting to nothing (a button, a detail sensor read from
            # the details): nothing can be lost. On the bus it needs a reason.
            if not r["routed"] and name not in UNCHECKED:
                problems.append(f"{r['cls']}: reacts to no UUID of the structure (add to UNCHECKED with a reason?)")
        elif r["missing"] is not None:
            if r["missing"]:
                problems.append(
                    f"{r['cls']} ({r['ctype']}): reacts to UUIDs outside collect_uuids: "
                    + ", ".join(sorted(r["where"][u] for u in r["missing"]))
                )
        elif not any(r["reacts"] <= owned for _ctl, owned in controls):
            problems.append(
                f"{r['cls']}: its UUIDs belong to no single control: "
                + ", ".join(sorted(r["where"][u] for u in r["reacts"]))
            )
    assert not problems, "\n" + "\n".join(problems)
