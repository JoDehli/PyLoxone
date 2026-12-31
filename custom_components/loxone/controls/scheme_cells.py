# SPDX-FileCopyrightText: 2017-2026 Joachim Dehli and PyLoxone contributors
# SPDX-License-Identifier: Apache-2.0

"""Names for the unnamed text cells of a ``SystemScheme``.

A system scheme places many text controls called ``-`` on an image. The text
sensors in ``basic.py`` get their name here. The scheme itself has no entity:
it has no states, only an image and the list of its controls.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from ..helpers import get_or_create_device, get_room_name_from_room_uuid
from .base import SetupContext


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
