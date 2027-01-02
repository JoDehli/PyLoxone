"""Control types are only looked up through the registry.

A platform module with its own ``get_all(loxconfig, ...)`` loop would create a
second entity for a registered type, and Home Assistant drops one of them (see
test_controls_baseline). This is the fast static pre-check.
"""

import re
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1] / "custom_components" / "loxone"

ALLOWED = {
    "helpers.py",  # the definition
    "controls/__init__.py",  # the registry
    "unique_id_migration.py",  # renames unique IDs, creates no entities
}


def test_only_the_registry_looks_up_control_types():
    found = {
        path.relative_to(PACKAGE).as_posix()
        for path in PACKAGE.rglob("*.py")
        if re.search(r"\bget_all\(", path.read_text(encoding="utf-8"))
    }
    assert found == ALLOWED
