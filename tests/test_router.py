"""The message router: delivery, lifecycle and the path a live message takes."""

from __future__ import annotations

from homeassistant.core import callback

from custom_components.loxone.const import DOMAIN
from custom_components.loxone.router import MessageRouter, build_subscription_index


class Recorder:
    """An entity stand-in: counts the events its handler receives."""

    def __init__(self, name: str = "entity") -> None:
        self.name = name
        self.events: list = []

    async def event_handler(self, event) -> None:
        self.events.append(event)


class Failing(Recorder):
    """A ``@callback`` handler runs inside ``dispatch``: its error is synchronous.

    (An ``async def`` handler raises inside its task, which Home Assistant
    logs, exactly as for a bus listener; the other entities are not affected.)
    """

    @callback
    def event_handler(self, event) -> None:
        msg = "boom"
        raise RuntimeError(msg)


STRUCTURE = {
    "controls": {
        "c1": {
            "uuidAction": "a1",
            "states": {"x": "s1", "y": "s2"},
            "subControls": {"sub": {"uuidAction": "a1-sub", "states": {"z": "s3"}}},
        },
        "c2": {"uuidAction": "a2", "states": {"x": "t1"}},
    }
}


def test_index_maps_every_control_and_sub_control_to_its_uuids():
    index = build_subscription_index(STRUCTURE)
    assert index["a1"] == {"a1", "s1", "s2", "a1-sub", "s3"}
    assert index["a1-sub"] == {"a1-sub", "s3"}
    assert index["a2"] == {"a2", "t1"}


def test_index_merges_duplicated_structure_entries():
    structure = {
        "controls": {
            "c1": {"uuidAction": "a", "states": {"x": "s1"}},
            "c2": {"uuidAction": "a", "states": {"x": "s2"}},
        }
    }
    assert build_subscription_index(structure)["a"] == {"a", "s1", "s2"}


def test_uuids_for_is_none_for_unknown_or_missing_actions(hass):
    router = MessageRouter(hass, STRUCTURE)
    assert router.uuids_for("unknown") is None
    assert router.uuids_for(None) is None
    assert router.uuids_for("") is None


async def test_message_reaches_only_subscribed_entities(hass):
    router = MessageRouter(hass, STRUCTURE)
    one, two = Recorder("one"), Recorder("two")
    router.subscribe(one, router.uuids_for("a1"))
    router.subscribe(two, router.uuids_for("a2"))

    router.dispatch({"s1": 1})
    await hass.async_block_till_done()

    assert len(one.events) == 1
    assert two.events == []


async def test_entity_is_called_once_per_message_with_the_whole_message(hass):
    router = MessageRouter(hass, STRUCTURE)
    entity = Recorder()
    router.subscribe(entity, router.uuids_for("a1"))

    message = {"s1": 1, "s2": 2, "unrelated": 3}
    router.dispatch(message)
    await hass.async_block_till_done()

    assert len(entity.events) == 1
    assert entity.events[0].data == message
    assert entity.events[0].event_type == "loxone_event"


async def test_unsubscribe_removes_the_entity_and_empties_the_table(hass):
    router = MessageRouter(hass, STRUCTURE)
    entity = Recorder()
    unsubscribe = router.subscribe(entity, router.uuids_for("a1"))
    assert router.subscribers == [entity]

    unsubscribe()
    unsubscribe()  # a second call is harmless
    router.dispatch({"s1": 1})
    await hass.async_block_till_done()

    assert entity.events == []
    assert router.subscribers == []
    assert router._by_uuid == {}  # noqa: SLF001


async def test_unsubscribing_one_entity_keeps_the_others(hass):
    router = MessageRouter(hass, STRUCTURE)
    first, second = Recorder("first"), Recorder("second")
    unsubscribe_first = router.subscribe(first, router.uuids_for("a1"))
    router.subscribe(second, router.uuids_for("a1"))

    unsubscribe_first()
    router.dispatch({"s1": 1})
    await hass.async_block_till_done()

    assert first.events == []
    assert len(second.events) == 1


async def test_a_failing_handler_does_not_stop_the_others(hass, caplog):
    router = MessageRouter(hass, STRUCTURE)
    bad, good = Failing(), Recorder()
    router.subscribe(bad, router.uuids_for("a1"))
    router.subscribe(good, router.uuids_for("a1"))

    router.dispatch({"s1": 1})
    await hass.async_block_till_done()

    assert len(good.events) == 1
    assert "Error delivering a Miniserver message" in caplog.text


async def test_message_without_a_subscribed_uuid_creates_no_event(hass):
    router = MessageRouter(hass, STRUCTURE)
    entity = Recorder()
    router.subscribe(entity, router.uuids_for("a1"))

    router.dispatch({"somebody-else": 1})
    router.dispatch({})
    await hass.async_block_till_done()

    assert entity.events == []


async def test_routers_of_two_entries_are_independent(hass):
    first, second = MessageRouter(hass, STRUCTURE), MessageRouter(hass, STRUCTURE)
    on_first, on_second = Recorder(), Recorder()
    first.subscribe(on_first, first.uuids_for("a1"))
    second.subscribe(on_second, second.uuids_for("a1"))

    first.dispatch({"s1": 1})
    await hass.async_block_till_done()

    assert len(on_first.events) == 1
    assert on_second.events == []


async def test_live_message_reaches_a_routed_entity_exactly_once(
    hass, mock_connection, mock_entry, setup_loxone_entry
):
    """The path of a live message: message_callback -> router -> handler."""
    from custom_components.loxone import LoxoneEntity

    await setup_loxone_entry(mock_entry)
    router = hass.data[DOMAIN][mock_entry.entry_id].router
    routed = [e for e in router.subscribers if hasattr(e, "uuidAction")]
    assert routed, "no routed entity in the fixture"

    # Count deliveries by wrapping the handler the router will call: the
    # subscription holds a job made at subscribe time, so re-subscribe.
    entity = routed[0]
    uuids = router.subscribed_uuids(entity)
    calls = []
    original = entity.event_handler

    async def counting(event):
        calls.append(event)
        await original(event)

    entity.event_handler = counting
    router.subscribe(entity, uuids)  # replaces the job: same entity, same UUIDs

    uuid = next(iter(uuids))
    await mock_connection.callback({uuid: 1.0})
    await hass.async_block_till_done()

    assert len(calls) == 1, "the entity was delivered to more than once, or not at all"
    assert isinstance(entity, LoxoneEntity)


async def test_unloading_the_entry_leaves_an_empty_router(
    hass, mock_connection, mock_entry, setup_loxone_entry
):
    await setup_loxone_entry(mock_entry)
    router = hass.data[DOMAIN][mock_entry.entry_id].router
    assert router.subscribers

    assert await hass.config_entries.async_unload(mock_entry.entry_id)
    await hass.async_block_till_done()

    assert router.subscribers == []
    assert router._by_uuid == {}  # noqa: SLF001


async def test_entity_that_cannot_be_routed_still_gets_bus_messages(
    hass, mock_connection, mock_entry, setup_loxone_entry
):
    """The fallback: an entity outside the router keeps its ``loxone_event`` listener."""
    from tests.test_handler_subscription import _bus_entities

    await setup_loxone_entry(mock_entry)
    router = hass.data[DOMAIN][mock_entry.entry_id].router
    on_bus = [e for e in _bus_entities(hass) if e not in router.subscribers]
    assert on_bus, "the fixture has no entity that stays on the bus"

    entity = next(e for e in on_bus if type(e).__name__ == "LoxoneKeepAliveSensor")
    mock_connection.feed("keep_alive", "received")
    await hass.async_block_till_done()
    assert entity.native_value is not None
