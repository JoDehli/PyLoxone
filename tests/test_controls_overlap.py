"""A migrated control type must not also be handled by a legacy loop.

Otherwise both the registry and the old loop create an entity for it, and
Home Assistant drops one of them (see test_controls_baseline). This is the
fast static pre-check: it scans every module in the package, including
subpackages, and resolves ``*_TYPE`` constants used as ``get_all`` arguments.
"""

import re
from pathlib import Path

from custom_components.loxone.controls import INDEX

PACKAGE = Path(__file__).resolve().parents[1] / "custom_components" / "loxone"
_CONSTANT = re.compile(r"^([A-Z][A-Z0-9_]*)\s*(?::[^=\n]+)?=\s*[\"']([A-Za-z0-9_]+)[\"']", re.MULTILINE)
_GET_ALL = re.compile(r"get_all\(\s*\w+\s*,\s*(\[[^\]]*\]|[^)\n]+)")
_QUOTED = re.compile(r"[\"']([A-Za-z0-9_]+)[\"']")
_IDENTIFIER = re.compile(r"[A-Z][A-Z0-9_]*")
# ``for ctrl_type in ("A", "B"): ... get_all(loxconfig, ctrl_type)``
_LOOP_TUPLE = re.compile(r"for\s+(\w+)\s+in\s+\(([^)]*)\)\s*:")


def _modules() -> dict[Path, str]:
    return {path: path.read_text(encoding="utf-8") for path in sorted(PACKAGE.rglob("*.py"))}


def _constants(sources: dict[Path, str]) -> dict[str, str]:
    constants: dict[str, str] = {}
    for text in sources.values():
        constants.update(dict(_CONSTANT.findall(text)))
    return constants


def _legacy_types() -> dict[str, set[str]]:
    sources = _modules()
    constants = _constants(sources)
    found: dict[str, set[str]] = {}
    for path, text in sources.items():
        names: set[str] = set()
        for match in _GET_ALL.finditer(text):
            arg = match.group(1)
            names.update(_QUOTED.findall(arg))
            names.update(constants[name] for name in _IDENTIFIER.findall(arg) if name in constants)
        for loop in _LOOP_TUPLE.finditer(text):
            variable, values = loop.groups()
            if re.search(rf"get_all\(\s*\w+\s*,\s*{variable}\s*\)", text):
                names.update(_QUOTED.findall(values))
        if names:
            found[str(path.relative_to(PACKAGE))] = names
    return found


def test_legacy_loops_do_not_handle_registered_types():
    registered = {control_type for _, control_type in INDEX}
    clashes = {file: sorted(names & registered) for file, names in _legacy_types().items() if names & registered}
    assert not clashes, f"registered types still handled by legacy loops: {clashes}"


def test_the_scan_resolves_constants_and_loop_tuples():
    # Guards the scanner: if it stops finding these, the check above passes vacuously.
    found = _legacy_types()
    assert "Intercom" in found["switch.py"]
    assert "Wallbox2" in found["wallbox2.py"]  # via WALLBOX2_TYPE
    assert "LoadManager" in found["load_manager.py"]  # via LOAD_MANAGER_TYPE
    assert "WindowMonitor" in found["window_monitor.py"]  # via WINDOW_MONITOR_TYPE
    assert "Alarm" in found["alarm_control_panel.py"]  # still a legacy get_all loop
