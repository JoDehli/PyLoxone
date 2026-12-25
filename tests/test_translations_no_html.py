"""hassfest refuses translation strings that look like HTML, such as ``<month>``."""

import json
import pathlib
import re

import pytest

TRANSLATIONS = sorted((pathlib.Path(__file__).parent.parent / "custom_components/loxone/translations").glob("*.json"))
TAG = re.compile(r"<[^<>]+>")


def _strings(node, path=""):
    if isinstance(node, dict):
        for key, value in node.items():
            yield from _strings(value, f"{path}.{key}" if path else key)
    elif isinstance(node, str):
        yield path, node


@pytest.mark.parametrize("file", TRANSLATIONS, ids=lambda f: f.name)
def test_no_html_in_translations(file):
    found = [path for path, text in _strings(json.loads(file.read_text(encoding="utf-8"))) if TAG.search(text)]
    assert found == []
