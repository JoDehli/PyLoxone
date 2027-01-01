# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""Repair issues of the Loxone integration.

* ``public_key_changed``: the Miniserver presented another public key than
  the one pinned on the first connection (pyloxone-api raises
  ``LoxonePublicKeyMismatchError``). Fixable: after the user confirmed the
  change, the pin is dropped and the next connection pins the new key.
* ``https_available``: the Miniserver supports HTTPS/WSS (``httpsStatus`` 1
  in its apiKey reply), but the entry connects over plain HTTP.
* ``certificate_expired``: the Miniserver's TLS certificate has expired
  (``httpsStatus`` 2).
* ``remote_connect_denied``: Loxone Remote Connect refused to give out the
  Miniserver's address (``LoxoneRemoteConnectDeniedError``, e.g. remote
  access only permitted for the Loxone App and Loxone Config).
* ``audio_provider_missing``: the option ``audio_provider`` is ``external``,
  but no ``loxone_audio`` entry works (see ``audio_provider.py``).
* ``removed_controls``: devices whose control is no longer in the structure
  file (see ``structure_changes.py``).
* ``loxone_device_status``: an active entry of the Miniserver's message
  center, created in ``sensor.py``. ``config_entry_id`` in its data names the
  Miniserver it belongs to.
"""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir

from .const import DOMAIN

ISSUE_PUBLIC_KEY_CHANGED = "public_key_changed"
ISSUE_HTTPS_AVAILABLE = "https_available"
ISSUE_CERTIFICATE_EXPIRED = "certificate_expired"
ISSUE_REMOTE_CONNECT_DENIED = "remote_connect_denied"
ISSUE_AUDIO_PROVIDER_MISSING = "audio_provider_missing"
ISSUE_REMOVED_CONTROLS = "removed_controls"
# Devices named in the issue ``removed_controls``.
REMOVED_CONTROLS_MAX = 20
# Translation key of the repair issues created from message center entries.
MESSAGE_CENTER_ISSUE_KEY = "loxone_device_status"

HTTPS_STATUS_AVAILABLE = 1
HTTPS_STATUS_EXPIRED = 2


def issue_id(kind: str, entry: ConfigEntry) -> str:
    return f"{kind}_{entry.entry_id}"


def _placeholders(entry: ConfigEntry, **extra: str) -> dict[str, str]:
    return {"title": entry.title, **extra}


def create_public_key_issue(hass: HomeAssistant, entry: ConfigEntry, err: Exception) -> None:
    ir.async_create_issue(
        hass,
        DOMAIN,
        issue_id(ISSUE_PUBLIC_KEY_CHANGED, entry),
        is_fixable=True,
        is_persistent=True,
        severity=ir.IssueSeverity.ERROR,
        translation_key=ISSUE_PUBLIC_KEY_CHANGED,
        translation_placeholders=_placeholders(entry, message=str(err) or "-"),
        data={"entry_id": entry.entry_id},
    )


def delete_public_key_issue(hass: HomeAssistant, entry: ConfigEntry) -> None:
    ir.async_delete_issue(hass, DOMAIN, issue_id(ISSUE_PUBLIC_KEY_CHANGED, entry))


def update_https_issues(hass: HomeAssistant, entry: ConfigEntry, api: Any) -> None:
    """Raise or clear the HTTPS hints from the connection's ``httpsStatus``."""
    status = getattr(api, "https_status", None)
    scheme = getattr(api, "scheme", None)
    hostname = getattr(api, "tls_hostname", None)

    available_id = issue_id(ISSUE_HTTPS_AVAILABLE, entry)
    if status == HTTPS_STATUS_AVAILABLE and scheme == "http":
        ir.async_create_issue(
            hass,
            DOMAIN,
            available_id,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_HTTPS_AVAILABLE,
            translation_placeholders=_placeholders(entry, hostname=hostname or "-"),
        )
    else:
        ir.async_delete_issue(hass, DOMAIN, available_id)

    expired_id = issue_id(ISSUE_CERTIFICATE_EXPIRED, entry)
    if status == HTTPS_STATUS_EXPIRED:
        ir.async_create_issue(
            hass,
            DOMAIN,
            expired_id,
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_CERTIFICATE_EXPIRED,
            translation_placeholders=_placeholders(entry),
        )
    else:
        ir.async_delete_issue(hass, DOMAIN, expired_id)


def create_remote_connect_issue(hass: HomeAssistant, entry: ConfigEntry, err: Exception) -> None:
    ir.async_create_issue(
        hass,
        DOMAIN,
        issue_id(ISSUE_REMOTE_CONNECT_DENIED, entry),
        is_fixable=False,
        severity=ir.IssueSeverity.ERROR,
        translation_key=ISSUE_REMOTE_CONNECT_DENIED,
        translation_placeholders=_placeholders(
            entry, code=str(getattr(err, "code", None) or "-"), message=str(err) or "-"
        ),
    )


def delete_remote_connect_issue(hass: HomeAssistant, entry: ConfigEntry) -> None:
    ir.async_delete_issue(hass, DOMAIN, issue_id(ISSUE_REMOTE_CONNECT_DENIED, entry))


def create_audio_provider_issue(hass: HomeAssistant, entry: ConfigEntry) -> None:
    ir.async_create_issue(
        hass,
        DOMAIN,
        issue_id(ISSUE_AUDIO_PROVIDER_MISSING, entry),
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key=ISSUE_AUDIO_PROVIDER_MISSING,
        translation_placeholders=_placeholders(entry),
    )


def delete_audio_provider_issue(hass: HomeAssistant, entry: ConfigEntry) -> None:
    ir.async_delete_issue(hass, DOMAIN, issue_id(ISSUE_AUDIO_PROVIDER_MISSING, entry))


def update_removed_controls_issue(hass: HomeAssistant, entry: ConfigEntry, names: list[str]) -> None:
    """List the devices whose control is gone, or clear the issue."""
    id_ = issue_id(ISSUE_REMOVED_CONTROLS, entry)
    if not names:
        ir.async_delete_issue(hass, DOMAIN, id_)
        return
    lines = [f"- {name}" for name in names[:REMOVED_CONTROLS_MAX]]
    if len(names) > REMOVED_CONTROLS_MAX:
        lines.append(f"- … (+{len(names) - REMOVED_CONTROLS_MAX})")
    ir.async_create_issue(
        hass,
        DOMAIN,
        id_,
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key=ISSUE_REMOVED_CONTROLS,
        translation_placeholders=_placeholders(entry, devices="\n".join(lines)),
    )


def message_center_issue_ids(
    hass: HomeAssistant, entry_id: str, *, include_unowned: bool = False
) -> set[str]:
    """Return the ids of the message center issues of one config entry.

    ``include_unowned`` adds issues without an owner, stored by versions that
    did not save the config entry.
    """
    owners = {entry_id, None} if include_unowned else {entry_id}
    return {
        id_
        for (domain, id_), issue in ir.async_get(hass).issues.items()
        if domain == DOMAIN
        and issue.translation_key == MESSAGE_CENTER_ISSUE_KEY
        and (issue.data or {}).get("config_entry_id") in owners
    }


def delete_all_issues(hass: HomeAssistant, entry: ConfigEntry) -> None:
    for kind in (
        ISSUE_PUBLIC_KEY_CHANGED,
        ISSUE_HTTPS_AVAILABLE,
        ISSUE_CERTIFICATE_EXPIRED,
        ISSUE_REMOTE_CONNECT_DENIED,
        ISSUE_AUDIO_PROVIDER_MISSING,
        ISSUE_REMOVED_CONTROLS,
    ):
        ir.async_delete_issue(hass, DOMAIN, issue_id(kind, entry))
    for id_ in message_center_issue_ids(hass, entry.entry_id):
        ir.async_delete_issue(hass, DOMAIN, id_)
