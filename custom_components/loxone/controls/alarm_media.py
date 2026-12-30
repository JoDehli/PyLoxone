# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""Alarm panels (Alarm) and audio zones (AudioZoneV2).

The entity classes stay in alarm_control_panel.py and media_player.py; the
factories import them lazily.
"""

from __future__ import annotations

from homeassistant.const import Platform

from ..const import AUDIO_PROVIDER_EXTERNAL, DOMAIN
from .base import ControlDef, SetupContext


def _alarm(control: dict, ctx: SetupContext) -> list:
    from ..alarm_control_panel import LoxoneAlarm

    return [LoxoneAlarm(hass=ctx.hass, **control)]


def _audio_zone(control: dict, ctx: SetupContext) -> list:
    coordinator = ctx.hass.data[DOMAIN][ctx.config_entry.entry_id]
    if coordinator.audio_provider == AUDIO_PROVIDER_EXTERNAL:
        return []

    from ..media_player import LoxoneAudioZoneV2

    return [LoxoneAudioZoneV2(**{**control, "hass": ctx.hass})]


CONTROLS = (
    ControlDef(types=("Alarm",), platform=Platform.ALARM_CONTROL_PANEL, factory=_alarm),
    ControlDef(types=("AudioZoneV2",), platform=Platform.MEDIA_PLAYER, factory=_audio_zone),
)
