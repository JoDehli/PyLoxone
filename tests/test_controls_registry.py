"""The control registry is explicit, read-only and rejects duplicate types."""

import types

import pytest
from homeassistant.const import Platform

from custom_components.loxone.controls import INDEX, MODULES, build_index
from custom_components.loxone.controls.base import ControlDef, StateSpec


def _module(name, *definitions):
    module = types.ModuleType(name)
    module.CONTROLS = tuple(definitions)
    return module


def test_empty_modules_give_empty_index():
    assert MODULES == ()
    assert len(INDEX) == 0


def test_index_maps_platform_and_type_to_definition():
    definition = ControlDef(
        types=("Foo", "Bar"),
        platform=Platform.SENSOR,
        states=(StateSpec(key="value", name="Value"),),
    )
    index = build_index([_module("fake", definition)])

    assert index[(Platform.SENSOR, "Foo")] is definition
    assert index[(Platform.SENSOR, "Bar")] is definition
    assert (Platform.BUTTON, "Foo") not in index


def test_same_type_on_different_platforms_is_allowed():
    sensor = ControlDef(types=("Foo",), platform=Platform.SENSOR)
    button = ControlDef(types=("Foo",), platform=Platform.BUTTON)
    index = build_index([_module("fake", sensor, button)])

    assert index[(Platform.SENSOR, "Foo")] is sensor
    assert index[(Platform.BUTTON, "Foo")] is button


def test_duplicate_type_on_same_platform_raises():
    first = ControlDef(types=("Foo",), platform=Platform.SENSOR)
    second = ControlDef(types=("Foo",), platform=Platform.SENSOR)

    with pytest.raises(ValueError, match="'Foo'"):
        build_index([_module("a", first), _module("b", second)])


def test_index_is_read_only():
    index = build_index([])
    with pytest.raises(TypeError):
        index[(Platform.SENSOR, "Foo")] = None  # type: ignore[index]


def test_control_def_is_frozen():
    definition = ControlDef(types=("Foo",), platform=Platform.SENSOR)
    with pytest.raises(AttributeError):
        definition.platform = Platform.BUTTON  # type: ignore[misc]
