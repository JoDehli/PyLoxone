# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""
Loxone Scenes

For more details about this component, please refer to the documentation at
https://github.com/JoDehli/PyLoxone
"""

import logging

from homeassistant.components.scene import Scene
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import ConfigType, DiscoveryInfoType

from .const import (CONF_SCENE_GEN, CONF_SCENE_GEN_DELAY, DEFAULT_DELAY_SCENE,
                    DOMAIN, SENDDOMAIN)
from .lights.lightcontroller import LoxoneLightControllerV2

_LOGGER = logging.getLogger(__name__)


async def async_setup_platform(
    hass: HomeAssistant,
    config: ConfigType,
    async_add_entities: AddEntitiesCallback,
    discovery_info: DiscoveryInfoType | None = None,
) -> None:
    """Set up Scenes."""
    return True


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Scenes after all other platforms are loaded."""
    delay_scene = config_entry.options.get(CONF_SCENE_GEN_DELAY, DEFAULT_DELAY_SCENE)
    create_scene = config_entry.options.get(CONF_SCENE_GEN, False)

    if not create_scene:
        return True

    async def gen_scenes():
        """Generate scenes from light entities."""
        _LOGGER.debug("Loading scenes...")
        scenes = []

        # Wait for light platform to be ready
        if "light" not in hass.data:
            _LOGGER.warning("Light platform not ready, skipping scene generation")
            return

        entity_ids = hass.states.async_entity_ids("light")

        for entity_id in entity_ids:
            state = hass.states.get(entity_id)
            if not state:
                continue

            att = state.attributes
            if att.get("platform") != DOMAIN:
                continue

            entity = hass.data["light"].get_entity(entity_id)
            if not isinstance(entity, LoxoneLightControllerV2):
                continue

            # With several Miniservers every entry runs this generation:
            # only use the light controllers of this entry, otherwise each
            # entry would add the same scenes again ("does not generate
            # unique IDs ... already exists").
            if not _belongs_to_entry(entity, config_entry):
                continue

            for mood_id, effect in entity.iter_moods():
                uuid = entity.uuidAction
                scenes.append(
                    Loxonelightscene(
                        f"{entity.name}-{effect}",
                        mood_id,
                        uuid,
                        entity.unique_id,
                    )
                )

        if scenes:
            async_add_entities(scenes)
            _LOGGER.info(f"Generated {len(scenes)} scenes")
        else:
            # Issue #514: emitting WARNING for the common case of "no
            # LightControllerV2 entities present" spams the log on every
            # reconnect. Demote to DEBUG so users only see this when they
            # enable debug logging.
            _LOGGER.debug("No scenes generated")

    # Wait for platforms to be ready and then generate scenes
    timer = hass.loop.call_later(delay_scene, lambda: hass.async_create_task(gen_scenes()))
    config_entry.async_on_unload(timer.cancel)

    return True


def _belongs_to_entry(entity, config_entry: ConfigEntry) -> bool:
    """Return True if ``entity`` was added by ``config_entry``."""
    platform = getattr(entity, "platform", None)
    entry = getattr(platform, "config_entry", None)
    return entry is not None and entry.entry_id == config_entry.entry_id


class Loxonelightscene(Scene):
    """Representation of a Loxone light scene."""

    def __init__(self, name, mood_id, uuid, light_controller_id):
        """Initialize the scene."""
        self.name = name
        self.mood_id = mood_id
        self.uuidAction = uuid
        self._light_controller_id = light_controller_id

    @property
    def unique_id(self) -> str:
        """Return a unique ID."""
        return f"{self._light_controller_id}-{self.mood_id}"

    async def async_activate(self, **kwargs):
        """Activate scene. Try to get entities into requested state."""
        self.hass.bus.async_fire(
            SENDDOMAIN,
            {"uuid": self.uuidAction, "value": f"changeTo/{self.mood_id}"},
        )
