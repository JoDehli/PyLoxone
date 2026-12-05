"""A migrated control type must not also be handled by a legacy loop.

Otherwise both the registry and the old loop create an entity for it, and
Home Assistant drops one of them (see test_controls_baseline). This is the
fast static pre-check. It scans source text for ``get_all(loxconfig, ...)``
calls, resolves ``*_TYPE`` constants and ``for x in (...)`` loop tuples.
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


def scan(sources: dict[str, str]) -> dict[str, set[str]]:
    """Control type names handled by legacy loops, per source name."""
    constants: dict[str, str] = {}
    for text in sources.values():
        constants.update(dict(_CONSTANT.findall(text)))

    found: dict[str, set[str]] = {}
    for name, text in sources.items():
        names: set[str] = set()
        for match in _GET_ALL.finditer(text):
            arg = match.group(1)
            names.update(_QUOTED.findall(arg))
            names.update(constants[ident] for ident in _IDENTIFIER.findall(arg) if ident in constants)
        for loop in _LOOP_TUPLE.finditer(text):
            variable, values = loop.groups()
            if re.search(rf"get_all\(\s*\w+\s*,\s*{variable}\s*\)", text):
                names.update(_QUOTED.findall(values))
        if names:
            found[name] = names
    return found


def _package_sources() -> dict[str, str]:
    return {
        str(path.relative_to(PACKAGE)): path.read_text(encoding="utf-8")
        for path in sorted(PACKAGE.rglob("*.py"))
    }


def test_legacy_loops_do_not_handle_registered_types():
    registered = {control_type for _, control_type in INDEX}
    found = scan(_package_sources())
    clashes = {name: sorted(names & registered) for name, names in found.items() if names & registered}
    assert not clashes, f"registered types still handled by legacy loops: {clashes}"


def test_scanner_resolves_constants_and_loop_tuples():
    """Runs on an in-memory sample, so it does not depend on which loops still exist."""
    sample = {
        "a.py": (
            'SOME_TYPE = "Alpha"\n'
            'def f(loxconfig):\n'
            '    get_all(loxconfig, SOME_TYPE)\n'
            '    get_all(loxconfig, ["Beta", "Gamma"])\n'
            '    get_all(loxconfig, "Delta")\n'
            '    for kind in ("Epsilon", "Zeta"):\n'
            '        get_all(loxconfig, kind)\n'
        ),
        "b.py": 'for kind in ("Unused",):\n    print(kind)\n',
    }
    found = scan(sample)
    assert found["a.py"] == {"Alpha", "Beta", "Gamma", "Delta", "Epsilon", "Zeta"}
    assert "b.py" not in found  # a loop tuple without get_all is not a legacy loop


def test_scanner_sees_legacy_loops_in_the_package():
    # Guards the scanner on the real package: a vacuous pass would hide clashes.
    found = scan(_package_sources())
    assert "Wallbox2" in found["wallbox2.py"]
    assert "LoadManager" in found["load_manager.py"]
    assert "WindowMonitor" in found["window_monitor.py"]
