"""A migrated control type must not also be handled by a legacy loop.

Otherwise both the registry and the old platform loop would create entities
for it. Legacy loops are ``get_all(loxconfig, ...)`` calls in the platform
modules; their literal type names must not be in the registry index.
"""

import re
from pathlib import Path

from custom_components.loxone.controls import INDEX

LOXONE = Path(__file__).resolve().parents[1] / "custom_components" / "loxone"
_GET_ALL = re.compile(r"get_all\(\s*\w+\s*,\s*(\[[^\]]*\]|\"[^\"]*\"|'[^']*')")
_NAME = re.compile(r"[\"']([A-Za-z0-9_]+)[\"']")


def _legacy_types() -> dict[str, set[str]]:
    found: dict[str, set[str]] = {}
    for path in sorted(LOXONE.glob("*.py")):
        for match in _GET_ALL.finditer(path.read_text(encoding="utf-8")):
            found.setdefault(path.name, set()).update(_NAME.findall(match.group(1)))
    return found


def test_legacy_loops_do_not_handle_registered_types():
    registered = {control_type for _, control_type in INDEX}
    clashes = {
        file: sorted(names & registered)
        for file, names in _legacy_types().items()
        if names & registered
    }
    assert not clashes, f"registered types still handled by legacy loops: {clashes}"


def test_the_scan_sees_legacy_loops():
    # Guards the regex: if it stops matching, the check above passes vacuously.
    found = _legacy_types()
    assert "Jalousie" in found.get("cover.py", set())
