"""Declarative description of a Loxone control type.

A control module exports ``CONTROLS``: a tuple of :class:`ControlDef`. Each
definition names the Loxone control types it handles, the HA platform it
belongs to and, optionally, the states and commands it exposes. ``factory``
is the escape hatch for controls that need custom entity code.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import Any

from homeassistant.const import Platform


@dataclass(frozen=True)
class StateSpec:
    """A state of a control that is exposed as an entity (or attribute)."""

    key: str
    name: str
    platform: Platform | None = None


@dataclass(frozen=True)
class CommandSpec:
    """A command that can be sent to a control."""

    key: str
    name: str
    command: str


@dataclass(frozen=True)
class ControlDef:
    """Describes how one or more Loxone control types map to HA entities."""

    types: tuple[str, ...]
    platform: Platform
    states: tuple[StateSpec, ...] = ()
    commands: tuple[CommandSpec, ...] = ()
    factory: Callable[..., Sequence[Any]] | None = field(default=None, compare=False)
