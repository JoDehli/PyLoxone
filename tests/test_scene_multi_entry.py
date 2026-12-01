"""Scenes are generated only from the light controllers of their own entry."""

from types import SimpleNamespace

from custom_components.loxone.scene import _belongs_to_entry


def _light(entry_id):
    return SimpleNamespace(platform=SimpleNamespace(config_entry=SimpleNamespace(entry_id=entry_id)))


def test_light_of_the_same_entry_is_used():
    assert _belongs_to_entry(_light("a"), SimpleNamespace(entry_id="a"))


def test_light_of_another_entry_is_skipped():
    assert not _belongs_to_entry(_light("b"), SimpleNamespace(entry_id="a"))


def test_light_without_platform_is_skipped():
    assert not _belongs_to_entry(SimpleNamespace(), SimpleNamespace(entry_id="a"))
