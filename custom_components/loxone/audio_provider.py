# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""Who creates the ``AudioZoneV2`` media players: PyLoxone or ``loxone_audio``.

With the entry option ``audio_provider`` set to ``external`` PyLoxone creates
no ``AudioZoneV2`` players (see ``controls/alarm_media.py``). Their entries in
the entity registry are kept, so the other integration can take them over and
going back to ``builtin`` restores the same entity IDs.

A repair issue is raised while no ``loxone_audio`` entry works. There is no
link between its entries and the Miniservers here: one loaded entry is enough.

``async_get_active_audio_provider`` is for ``loxone_audio``: it tells when an
entry really runs with the option, which is later than the option is stored.
"""

from __future__ import annotations

from homeassistant.config_entries import (
    SIGNAL_CONFIG_ENTRY_CHANGED,
    ConfigEntry,
    ConfigEntryChange,
    ConfigEntryState,
)
from homeassistant.core import CoreState, HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.start import async_at_started

from .const import (
    AUDIO_PROVIDER_EXTERNAL,
    CONF_AUDIO_PROVIDER,
    DEFAULT_AUDIO_PROVIDER,
    DOMAIN,
    EXTERNAL_AUDIO_DOMAIN,
)
from .issues import create_audio_provider_issue, delete_audio_provider_issue

_FAILED_STATES = (
    ConfigEntryState.SETUP_ERROR,
    ConfigEntryState.SETUP_RETRY,
    ConfigEntryState.MIGRATION_ERROR,
)


def uses_external_audio(entry: ConfigEntry) -> bool:
    """Return True if another integration provides the audio players."""
    return entry.options.get(CONF_AUDIO_PROVIDER, DEFAULT_AUDIO_PROVIDER) == AUDIO_PROVIDER_EXTERNAL


@callback
def async_get_active_audio_provider(hass: HomeAssistant, entry_id: str) -> str | None:
    """Return the provider the Loxone entry was set up with, for other integrations.

    ``None`` while the entry is not completely set up, and also if the setup of
    ``media_player`` failed: Home Assistant still marks the entry as loaded then.
    A changed option counts only after the reload it causes. Every change of the
    result comes with Home Assistant's ``SIGNAL_CONFIG_ENTRY_CHANGED`` for the entry.
    """
    entry = hass.config_entries.async_get_entry(entry_id)
    if entry is None or entry.domain != DOMAIN or entry.state is not ConfigEntryState.LOADED:
        return None
    return hass.data[DOMAIN][entry_id].audio_provider


@callback
def async_set_active_audio_provider(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Remember the option the ``media_player`` platform was just set up with."""
    hass.data[DOMAIN][entry.entry_id].audio_provider = entry.options.get(
        CONF_AUDIO_PROVIDER, DEFAULT_AUDIO_PROVIDER
    )


@callback
def async_watch_audio_provider(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Keep the repair issue in line with the state of ``loxone_audio``."""
    delete_audio_provider_issue(hass, entry)
    if not uses_external_audio(entry):
        return

    @callback
    def _check(_hass: HomeAssistant) -> None:
        states = [
            other.state
            for other in hass.config_entries.async_entries(
                EXTERNAL_AUDIO_DOMAIN, include_ignore=False, include_disabled=False
            )
        ]
        if ConfigEntryState.LOADED in states:
            delete_audio_provider_issue(hass, entry)
        elif all(state in _FAILED_STATES for state in states):
            # Also without any entry. Other states are on their way to one of these.
            create_audio_provider_issue(hass, entry)

    @callback
    def _entry_changed(_change: ConfigEntryChange, changed: ConfigEntry) -> None:
        if changed.domain == EXTERNAL_AUDIO_DOMAIN and hass.state is CoreState.running:
            _check(hass)

    # Not before Home Assistant has started: loxone_audio may load after PyLoxone.
    entry.async_on_unload(async_at_started(hass, _check))
    entry.async_on_unload(async_dispatcher_connect(hass, SIGNAL_CONFIG_ENTRY_CHANGED, _entry_changed))
    entry.async_on_unload(lambda: delete_audio_provider_issue(hass, entry))
