"""Parsing shared by the scene-based light blocks."""

from __future__ import annotations

import re
from typing import Any

from .spec import integer, number

_HSV = re.compile(r"^\s*hsv\s*\(([^()]*)\)\s*$", re.IGNORECASE)


def scene_names(scene_list: Any) -> dict[int, str]:
    """Scene number -> name, from a list (numbered from 1) or a ``{number: name}`` object."""
    if isinstance(scene_list, dict):
        result = {}
        for key, name in scene_list.items():
            scene = integer(key)
            if scene is not None and name:
                result[scene] = str(name)
        return result
    if isinstance(scene_list, list):
        return {i + 1: str(name) for i, name in enumerate(scene_list) if name}
    return {}


def parse_hsv(text: Any) -> tuple[float, float, float] | None:
    """``hsv(0, 100, 100)`` -> ``(0.0, 100.0, 100.0)``."""
    if isinstance(text, dict):
        text = text.get("text")
    match = _HSV.match(text) if isinstance(text, str) else None
    if not match:
        return None
    values = [number(v) for v in match.group(1).split(",")]
    if len(values) != 3 or any(v is None for v in values):
        return None
    return values[0], values[1], values[2]
