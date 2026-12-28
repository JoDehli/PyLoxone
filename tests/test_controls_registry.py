"""The control registry is explicit, read-only and rejects duplicate types."""

import types

import pytest
from homeassistant.const import Platform

from custom_components.loxone.controls import INDEX, MODULES, build_index
from custom_components.loxone.controls.base import ControlDef


def _noop(control, ctx):
    return []


def _module(name, *definitions):
    module = types.ModuleType(name)
    module.CONTROLS = tuple(definitions)
    return module


def test_modules_are_listed_explicitly_and_indexed():
    """Every module of the package that defines CONTROLS is in MODULES, once, sorted.

    Derived from the package instead of a hard-coded tuple, so a branch that
    adds a control module does not have to edit this test as well.
    """
    import importlib
    import pkgutil

    from custom_components.loxone import controls

    defining = []
    for info in pkgutil.iter_modules(controls.__path__):
        module = importlib.import_module(f"{controls.__name__}.{info.name}")
        if hasattr(module, "CONTROLS"):
            defining.append(module)

    names = [module.__name__.rsplit(".", 1)[1] for module in MODULES]
    assert names == sorted(names)
    assert len(set(MODULES)) == len(MODULES)
    assert set(MODULES) == set(defining)
    assert (Platform.LIGHT, "CentralLightController") in INDEX
    assert (Platform.SENSOR, "InfoOnlyAnalog") in INDEX


def test_index_maps_platform_and_type_to_definition():
    definition = ControlDef(types=("Foo", "Bar"), platform=Platform.SENSOR, factory=_noop)
    index = build_index([_module("fake", definition)])

    assert index[(Platform.SENSOR, "Foo")] is definition
    assert index[(Platform.SENSOR, "Bar")] is definition
    assert (Platform.BUTTON, "Foo") not in index


def test_same_type_on_different_platforms_is_allowed():
    sensor = ControlDef(types=("Foo",), platform=Platform.SENSOR, factory=_noop)
    button = ControlDef(types=("Foo",), platform=Platform.BUTTON, factory=_noop)
    index = build_index([_module("fake", sensor, button)])

    assert index[(Platform.SENSOR, "Foo")] is sensor
    assert index[(Platform.BUTTON, "Foo")] is button


def test_duplicate_type_on_same_platform_raises():
    first = ControlDef(types=("Foo",), platform=Platform.SENSOR, factory=_noop)
    second = ControlDef(types=("Foo",), platform=Platform.SENSOR, factory=_noop)

    with pytest.raises(ValueError, match="'Foo'"):
        build_index([_module("a", first), _module("b", second)])


def test_index_is_read_only():
    index = build_index([])
    with pytest.raises(TypeError):
        index[(Platform.SENSOR, "Foo")] = None  # type: ignore[index]


def test_control_def_is_frozen():
    definition = ControlDef(types=("Foo",), platform=Platform.SENSOR, factory=_noop)
    with pytest.raises(AttributeError):
        definition.platform = Platform.BUTTON  # type: ignore[misc]


def test_build_control_entities_uses_factory_on_copies(monkeypatch):
    from homeassistant.const import Platform as Platform

    from custom_components.loxone import controls

    seen = []

    def factory(control, ctx):
        seen.append(control)
        return [("entity", control["uuidAction"])]

    definition = ControlDef(types=("Foo",), platform=Platform.SENSOR, factory=factory)
    monkeypatch.setattr(controls, "INDEX", build_index([_module("fake", definition)]))

    loxconfig = {
        "rooms": {"r1": {"name": "Kitchen"}},
        "cats": {},
        "controls": {"u1": {"type": "Foo", "uuidAction": "u1", "room": "r1"}},
    }

    def ctx():
        return controls.SetupContext(None, None, None, loxconfig, None)

    entities = controls.build_control_entities(Platform.SENSOR, ctx())

    assert entities == [("entity", "u1")]
    assert seen[0]["room"] == "Kitchen"
    assert loxconfig["controls"]["u1"]["room"] == "r1"  # original untouched
    assert controls.build_control_entities(Platform.BUTTON, ctx()) == []


def test_definition_without_factory_is_refused():
    """A definition without a factory would create nothing and fail silently."""
    definition = ControlDef(types=("Foo",), platform=Platform.SENSOR)
    with pytest.raises(ValueError, match="no factory"):
        build_index([_module("fake", definition)])


def test_identity_creates_entities_once_and_skips_none(monkeypatch):
    """Controls with the same identity share one set of entities; None skips."""
    from custom_components.loxone import controls

    calls = []

    def factory(control, ctx):
        calls.append(control["uuidAction"])
        return [control["uuidAction"]]

    def identity(control, ctx):
        return {"a": "device-1", "b": "device-1", "c": None}[control["uuidAction"]]

    definition = ControlDef(types=("Foo",), platform=Platform.SENSOR, factory=factory, identity=identity)
    monkeypatch.setattr(controls, "INDEX", build_index([_module("fake", definition)]))
    loxconfig = {"controls": {
        "1": {"type": "Foo", "uuidAction": "a"},
        "2": {"type": "Foo", "uuidAction": "b"},
        "3": {"type": "Foo", "uuidAction": "c"},
    }}
    entities = controls.build_control_entities(Platform.SENSOR, controls.SetupContext(None, None, None, loxconfig, None))
    assert entities == ["a"]
    assert calls == ["a"]


def test_failing_factory_skips_only_that_control(monkeypatch, caplog):
    """One broken control is logged and skipped; the others are still created."""
    import logging

    from custom_components.loxone import controls

    def factory(control, ctx):
        if control["uuidAction"] == "bad":
            raise KeyError("details")
        return [control["uuidAction"]]

    definition = ControlDef(types=("Foo",), platform=Platform.SENSOR, factory=factory)
    monkeypatch.setattr(controls, "INDEX", build_index([_module("fake", definition)]))
    loxconfig = {"controls": {
        "1": {"type": "Foo", "uuidAction": "ok-1"},
        "2": {"type": "Foo", "uuidAction": "bad", "name": "Broken"},
        "3": {"type": "Foo", "uuidAction": "ok-2"},
    }}
    with caplog.at_level(logging.ERROR):
        entities = controls.build_control_entities(
            Platform.SENSOR, controls.SetupContext(None, None, None, loxconfig, None)
        )

    assert entities == ["ok-1", "ok-2"]
    assert "Skipping Foo control Broken (bad)" in caplog.text


def test_setup_context_cached_computes_once_per_context():
    """``ctx.cached`` runs a lookup once per platform setup, not once per control."""
    from custom_components.loxone import controls

    calls = []

    def compute():
        calls.append(1)
        return ["value"]

    ctx = controls.SetupContext(None, None, None, {}, None)
    assert ctx.cached("key", compute) == ["value"]
    assert ctx.cached("key", compute) is ctx.cached("key", compute)
    assert calls == [1]

    # A new platform setup gets a new context and computes again.
    assert controls.SetupContext(None, None, None, {}, None).cached("key", compute) == ["value"]
    assert calls == [1, 1]
