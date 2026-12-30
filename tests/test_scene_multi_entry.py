"""Scenes are generated only from the light controllers of their own entry."""

import asyncio
import pytest
from types import SimpleNamespace
from unittest.mock import Mock

from custom_components.loxone.const import CONF_SCENE_GEN
from custom_components.loxone.lights.lightcontroller import LoxoneLightControllerV2
from custom_components.loxone.scene import _belongs_to_entry, async_setup_entry


def _light(entry_id):
    return SimpleNamespace(platform=SimpleNamespace(config_entry=SimpleNamespace(entry_id=entry_id)))


async def test_unload_cancels_pending_scene_generation():
    callbacks = []
    entry = SimpleNamespace(options={CONF_SCENE_GEN: True}, async_on_unload=callbacks.append)
    hass = SimpleNamespace(loop=Mock())
    await async_setup_entry(hass, entry, Mock())
    timer = hass.loop.call_later.return_value
    timer.cancel.assert_not_called()
    for callback in callbacks:
        callback()
    timer.cancel.assert_called_once_with()


def test_light_of_the_same_entry_is_used():
    assert _belongs_to_entry(_light("a"), SimpleNamespace(entry_id="a"))


def test_light_of_another_entry_is_skipped():
    assert not _belongs_to_entry(_light("b"), SimpleNamespace(entry_id="a"))


def test_light_without_platform_is_skipped():
    assert not _belongs_to_entry(SimpleNamespace(), SimpleNamespace(entry_id="a"))


@pytest.mark.parametrize("second_name", ["Dark", "Bright"])
def test_scenes_come_from_light_controllers_only(second_name):
    """A light circuit has type "LightControllerV2" too, but no moods."""
    entry = SimpleNamespace(entry_id="a", options={CONF_SCENE_GEN: True}, async_on_unload=Mock())
    controller = LoxoneLightControllerV2(
        uuidAction="lc-uuid", name="Living", states={}, room="", cat="", details={},
        async_add_devices=lambda *args, **kwargs: None, subControls={},
    )
    controller._moodlist = [{"id": 1, "name": "Bright"}, {"id": 2, "name": second_name}]
    controller.platform = _light("a").platform
    circuit = SimpleNamespace(type="LightControllerV2", platform=controller.platform)
    entities = {"light.living": controller, "light.circuit": circuit}

    scheduled = []
    tasks = []
    def call_later(delay, action):
        scheduled.append(action)
        return Mock()

    hass = SimpleNamespace(
        data={"light": SimpleNamespace(get_entity=entities.get)},
        states=SimpleNamespace(
            async_entity_ids=lambda domain: list(entities),
            get=lambda entity_id: SimpleNamespace(attributes={"platform": "loxone"}),
        ),
        loop=SimpleNamespace(call_later=call_later),
        async_create_task=tasks.append,
    )
    added = []

    async def run():
        await async_setup_entry(hass, entry, added.extend)
        scheduled[0]()
        await tasks[0]

    asyncio.run(run())

    assert [scene.name for scene in added] == ["Living-Bright", f"Living-{second_name}"]
    assert [scene.mood_id for scene in added] == [1, 2]
    assert len({scene.unique_id for scene in added}) == 2
