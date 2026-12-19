"""Information-only controls without states (structure file spec V17).

* Application: ``details.url`` / ``image`` / ``iconColor``
* MsShortcut (Miniserver shortcut): ``details`` with the addresses
* SystemScheme: ``details`` with the image and the referenced controls

None of them has states or commands; each becomes a sensor whose value
comes from the structure file. The module also names the unnamed text cells
of a system scheme (:func:`text_presentation`), for the text sensors in
``basic.py``.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.const import Platform

from ..helpers import get_or_create_device, get_room_name_from_room_uuid
from .base import ControlDef, ControlEntity, SetupContext

# Home Assistant rejects a state longer than 255 characters.
_STATE_MAX_LENGTH = 255

# --- unnamed text cells of a system scheme -------------------------------------


def has_meaningful_name(name: Any) -> bool:
    """False for names without any letter or digit, like ``-``."""
    return any(char.isalnum() for char in str(name or ""))


def _referenced_uuids(scheme: dict) -> list[str]:
    references = (scheme.get("details") or {}).get("controlReferences") or []
    uuids = [ref.get("uuidAction") if isinstance(ref, dict) else None for ref in references]
    return [uuid for uuid in uuids if isinstance(uuid, str)]


def scheme_references(loxconfig: dict) -> dict[str, tuple[dict, int]]:
    """Control uuid -> (SystemScheme control, 1-based position in its references)."""
    result: dict[str, tuple[dict, int]] = {}
    for scheme in (loxconfig.get("controls") or {}).values():
        if not isinstance(scheme, dict) or scheme.get("type") != "SystemScheme":
            continue
        for position, uuid in enumerate(_referenced_uuids(scheme), start=1):
            result.setdefault(uuid, (scheme, position))
    return result


@dataclass(frozen=True)
class TextPresentation:
    """How a text control is shown.

    System schemes place many unnamed text cells ("-") on an image; on
    their own they mean nothing, so they get the scheme's name and their
    position, live on the scheme's device and start disabled.
    """

    name: str
    original_name: str | None = None
    scheme: dict | None = None
    position: int | None = None


def text_presentation(ctx: SetupContext, control: dict) -> TextPresentation:
    """The name of a text control; an unnamed one gets a generated name."""
    name = control.get("name", "")
    if has_meaningful_name(name):
        return TextPresentation(name=name)
    references = ctx.cached("scheme_references", lambda: scheme_references(ctx.loxconfig))
    scheme, position = references.get(control["uuidAction"], (None, None))
    if scheme is None:
        return TextPresentation(name=f"{control.get('type', '')} {control['uuidAction'][:8]}", original_name=name)
    return TextPresentation(
        name=f"{scheme.get('name', '')} {position}", original_name=name, scheme=scheme, position=position
    )


def text_entity(create: Callable[..., Any], control: dict, ctx: SetupContext) -> Any:
    """``create(**control)``, with a generated name if the control has none."""
    presentation = text_presentation(ctx, control)
    if presentation.original_name is None:
        return create(**control)
    entity = create(**{**control, "name": presentation.name})
    entity._attr_entity_registry_enabled_default = False
    attributes: dict[str, Any] = {"original_name": presentation.original_name}
    scheme = presentation.scheme
    if scheme is not None:
        entity._attr_device_info = get_or_create_device(
            scheme["uuidAction"],
            scheme.get("name", ""),
            "SystemScheme",
            get_room_name_from_room_uuid(ctx.loxconfig, scheme.get("room", "")),
        )
        attributes["system_scheme"] = scheme.get("name")
        attributes["scheme_position"] = presentation.position
    entity._attr_extra_state_attributes.update(attributes)
    return entity


# --- controls without states ---------------------------------------------------


class LoxoneStaticInfoSensor(ControlEntity, SensorEntity):
    """A control without states: the value comes from the structure file."""

    def __init__(self, control: dict, value: Any, attributes: dict[str, Any], icon: str) -> None:
        super().__init__(control, icon=icon)
        self._attr_native_value = str(value)[:_STATE_MAX_LENGTH] if value not in (None, "") else None
        self._static_attributes = attributes

    def _extra_attributes(self) -> dict[str, Any]:
        return self._static_attributes


def _application(control: dict, ctx: SetupContext) -> list:
    details = control.get("details") or {}
    attributes = {"url": details.get("url"), "image": details.get("image"), "icon_color": details.get("iconColor")}
    return [LoxoneStaticInfoSensor(control, details.get("url"), attributes, "mdi:application-outline")]


def _ms_shortcut(control: dict, ctx: SetupContext) -> list:
    details = control.get("details") or {}
    trust = bool(details.get("trust"))
    # Trust members have no addresses; the serial number identifies them.
    value = details.get("serialNr") if trust else details.get("localUrl") or details.get("remoteUrl")
    attributes = {
        "serial_number": details.get("serialNr"),
        "trust": trust,
        "local_url": details.get("localUrl"),
        "remote_url": details.get("remoteUrl"),
    }
    return [LoxoneStaticInfoSensor(control, value, attributes, "mdi:server-network")]


def _shown_name(ctx: SetupContext, uuid: Any) -> str | None:
    """The name of a control's entity; the uuid if it is not in the structure."""
    found = (ctx.loxconfig.get("controls") or {}).get(uuid)
    if not isinstance(found, dict):
        return uuid
    if found.get("type") in ("InfoOnlyText", "TextState"):
        return text_presentation(ctx, found).name
    return found.get("name")


def _system_scheme(control: dict, ctx: SetupContext) -> list:
    details = control.get("details") or {}
    main = details.get("mainControl")
    attributes = {
        "main_control": main,
        "controls": [_shown_name(ctx, uuid) for uuid in _referenced_uuids(control)],
        "image_path": details.get("imagePath"),
        "image_version": details.get("imageVersion"),
    }
    value = _shown_name(ctx, main) if main in (ctx.loxconfig.get("controls") or {}) else None
    return [LoxoneStaticInfoSensor(control, value, attributes, "mdi:sitemap-outline")]


CONTROLS = (
    ControlDef(types=("Application",), platform=Platform.SENSOR, factory=_application),
    ControlDef(types=("MsShortcut",), platform=Platform.SENSOR, factory=_ms_shortcut),
    ControlDef(types=("SystemScheme",), platform=Platform.SENSOR, factory=_system_scheme),
)
