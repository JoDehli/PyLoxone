"""Repair issues of the Loxone integration.

* ``https_available``: the Miniserver supports HTTPS/WSS (``httpsStatus`` 1
  in its apiKey reply), but the entry connects over plain HTTP.
* ``certificate_expired``: the Miniserver's TLS certificate has expired
  (``httpsStatus`` 2).
* ``remote_connect_denied``: Loxone Remote Connect refused to give out the
  Miniserver's address (``LoxoneRemoteConnectDeniedError``, e.g. remote
  access only permitted for the Loxone App and Loxone Config).
"""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir

from .const import DOMAIN

ISSUE_HTTPS_AVAILABLE = "https_available"
ISSUE_CERTIFICATE_EXPIRED = "certificate_expired"
ISSUE_REMOTE_CONNECT_DENIED = "remote_connect_denied"

HTTPS_STATUS_AVAILABLE = 1
HTTPS_STATUS_EXPIRED = 2


def issue_id(kind: str, entry: ConfigEntry) -> str:
    return f"{kind}_{entry.entry_id}"


def _placeholders(entry: ConfigEntry, **extra: str) -> dict[str, str]:
    return {"title": entry.title, **extra}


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


def delete_all_issues(hass: HomeAssistant, entry: ConfigEntry) -> None:
    for kind in (
        ISSUE_HTTPS_AVAILABLE,
        ISSUE_CERTIFICATE_EXPIRED,
        ISSUE_REMOTE_CONNECT_DENIED,
    ):
        ir.async_delete_issue(hass, DOMAIN, issue_id(kind, entry))
