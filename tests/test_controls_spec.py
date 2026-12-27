"""The declarative spec entities and sub-control discovery (controls/spec.py)."""

from __future__ import annotations

import datetime
from types import ModuleType, SimpleNamespace

import pytest

from homeassistant.const import Platform

from custom_components.loxone import controls, helpers
from custom_components.loxone.const import DOMAIN
from custom_components.loxone.controls import SetupContext, build_control_entities, build_index
from tests.device_info import field
from custom_components.loxone.controls.spec import (
    BinarySpec,
    ButtonSpec,
    NumberSpec,
    SelectSpec,
    SensorSpec,
    SwitchSpec,
    flag,
    format_value,
    json_value,
    loxone_time,
    mapped,
    spec_controls,
    temperature_unit,
    unit_from_format,
)

PARENT = "11111111-0000-0000-ffff000000000001"
CHILD = "11111111-0000-0000-ffff000000000002"


@pytest.fixture(autouse=True)
def _fresh_devices():
    helpers.device_registry.clear()
    yield
    helpers.device_registry.clear()


def _module(*definitions) -> ModuleType:
    module = ModuleType("fake_controls")
    module.CONTROLS = definitions
    return module


@pytest.fixture
def registry(monkeypatch):
    """Replace the registry index with the given definitions."""

    def use(*definitions):
        monkeypatch.setattr(controls, "INDEX", build_index([_module(*definitions)]))

    return use


def _build(platform, loxconfig):
    entities = build_control_entities(platform, SetupContext(None, None, None, loxconfig, None))
    sent = []
    for entity in entities:
        entity.async_write_ha_state = lambda: None
        entity.send = sent.append
    return entities, sent


def _event(**values):
    return SimpleNamespace(data=values)


def _loxconfig(*controls_):
    return {
        "controls": {c["uuidAction"]: c for c in controls_},
        "rooms": {"room-1": {"name": "Garden"}},
        "cats": {"cat-1": {"name": "Water"}},
    }


def _control(**over):
    control = {
        "name": "Block",
        "type": "TestBlock",
        "uuidAction": PARENT,
        "room": "room-1",
        "cat": "cat-1",
        "details": {"format": "%.1f h", "big": True},
        "states": {"value": "s-value", "active": "s-active", "mode": "s-mode"},
    }
    control.update(over)
    return control


async def test_entities_only_for_present_states_and_conditions(registry):
    registry(
        *spec_controls(
            ("TestBlock",),
            sensors=(
                SensorSpec(key="", state="value", name="", unit_fn=unit_from_format("format")),
                SensorSpec(key="missing", state="notThere", name="Missing"),
                SensorSpec(key="big", state="value", name="Big", when=lambda c: c["details"]["big"]),
                SensorSpec(key="small", state="value", name="Small", when=lambda c: not c["details"]["big"]),
            ),
        )
    )
    entities, _ = _build(Platform.SENSOR, _loxconfig(_control()))
    assert [e.unique_id for e in entities] == [PARENT, f"{PARENT}-big"]
    main, big = entities
    assert main.name == "Block"
    assert big.name == "Block Big"
    assert main.native_unit_of_measurement == "h"
    await main.event_handler(_event(**{"s-value": 2.5, "other": 1}))
    assert main.native_value == 2.5
    assert main.extra_state_attributes["device_type"] == "TestBlock"
    assert main.extra_state_attributes["state_key"] == "value"


async def test_binary_switch_button_number_select(registry):
    registry(
        *spec_controls(
            ("TestBlock",),
            binary_sensors=(BinarySpec(key="active", state="active", name="Active"),),
            switches=(SwitchSpec(key="on", state="active", name="Power", on="on", off="off"),),
            buttons=(ButtonSpec(key="reset", command="reset", name="Reset"),),
            numbers=(NumberSpec(key="value", state="value", name="Value", command="set/{value}"),),
            selects=(
                SelectSpec(key="mode", state="mode", name="Mode", command="mode/{value}",
                           options={0: "Off", 1: "Auto"}),
            ),
        )
    )
    cfg = _loxconfig(_control())

    (binary,), _ = _build(Platform.BINARY_SENSOR, cfg)
    await binary.event_handler(_event(**{"s-active": 1.0}))
    assert binary.is_on is True

    (switch,), sent = _build(Platform.SWITCH, cfg)
    await switch.event_handler(_event(**{"s-active": 0}))
    assert switch.is_on is False
    await switch.async_turn_on()
    await switch.async_turn_off()

    (button,), sent_button = _build(Platform.BUTTON, cfg)
    await button.async_press()

    (num,), sent_number = _build(Platform.NUMBER, cfg)
    await num.async_set_native_value(12.0)
    await num.async_set_native_value(1.5)

    (select,), sent_select = _build(Platform.SELECT, cfg)
    await select.event_handler(_event(**{"s-mode": 1}))
    assert select.current_option == "Auto"
    await select.async_select_option("Off")

    assert sent == ["on", "off"]
    assert sent_button == ["reset"]
    assert sent_number == ["set/12", "set/1.5"]
    assert sent_select == ["mode/0"]


async def test_sub_control_gets_its_own_device_below_the_parent(registry):
    registry(
        *spec_controls(
            ("TestChild",),
            subcontrols=True,
            sensors=(SensorSpec(key="", state="entries", name="", value=str),),
        )
    )
    child = {
        "name": "Log",
        "type": "TestChild",
        "uuidAction": CHILD,
        "states": {"entries": "s-entries"},
    }
    parent = _control(type="SomeParent", subControls={CHILD: child})
    standalone = _control(
        uuidAction="11111111-0000-0000-ffff000000000003", name="Standalone", type="TestChild",
        states={"entries": "s-other"},
    )
    entities, _ = _build(Platform.SENSOR, _loxconfig(parent, standalone))
    by_id = {e.unique_id: e for e in entities}
    assert set(by_id) == {CHILD, standalone["uuidAction"]}

    sub = by_id[CHILD]
    device = sub.device_info
    assert field(device, "model") == "TestChild"
    assert field(device, "name") == "Block Log"
    assert sub.name == "Block Log"
    assert field(device, "via_device") == (DOMAIN, PARENT)
    assert field(device, "suggested_area") == "Garden"
    assert sub.extra_state_attributes["parent_type"] == "SomeParent"
    assert sub.extra_state_attributes["parent_uuid"] == PARENT

    top = by_id[standalone["uuidAction"]].device_info
    assert field(top, "via_device") is None
    assert field(top, "model") == "TestChild"


def test_sub_controls_are_not_built_without_the_flag(registry):
    registry(*spec_controls(("TestChild",), sensors=(SensorSpec(key="", state="entries", name=""),)))
    child = {"name": "Log", "type": "TestChild", "uuidAction": CHILD, "states": {"entries": "s"}}
    entities, _ = _build(Platform.SENSOR, _loxconfig(_control(subControls={CHILD: child})))
    assert entities == []


def test_value_helpers():
    assert flag("1") is True and flag(0) is False and flag("off") is False and flag(None) is None
    assert loxone_time(0) is None
    assert loxone_time(86400) == datetime.datetime(2009, 1, 2, tzinfo=datetime.UTC)
    assert json_value('{"a": 1}') == {"a": 1}
    assert json_value("not json") is None
    assert mapped({1: "one"})(1.0) == "one"
    assert mapped({1: "one"})("x") is None
    assert format_value(3.0) == "3" and format_value(0.25) == "0.25"


def test_unknown_spec_group_is_refused():
    with pytest.raises(TypeError):
        spec_controls(("X",), lights=())


def test_temperature_unit():
    assert temperature_unit({"msInfo": {"tempUnit": 1}}) == "°F"
    assert temperature_unit({"msInfo": {"tempUnit": 0}}) == "°C"
    assert temperature_unit({}, "%.1f°F") == "°F"
    assert temperature_unit(None) == "°C"
