"""Keep repository test setup and HA audio metadata coherent."""
import json
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
COMPONENT = ROOT / "custom_components" / "loxone"


def test_runtime_requirements_include_every_manifest_pin():
    manifest = json.loads((COMPONENT / "manifest.json").read_text())
    installed = {
        line.strip()
        for line in (ROOT / "requirements.txt").read_text().splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    }
    assert set(manifest["requirements"]) <= installed


@pytest.mark.parametrize("name", ["strings.json", "translations/en.json"])
def test_audio_service_descriptions_have_no_outer_whitespace(name):
    services = json.loads((COMPONENT / name).read_text())["services"]
    for name in ("audio_group_manage", "audio_group_presentation", "audio_preset_edit"):
        text = services[name]["description"]
        assert text == text.strip(), name


def test_optional_audio_frontend_dependencies_are_declared():
    if not (COMPONENT / "audio_frontend.py").exists():
        return  # The backend-only contribution has no frontend imports.
    manifest = json.loads((COMPONENT / "manifest.json").read_text())
    declared = set(manifest.get("dependencies", [])) | set(manifest.get("after_dependencies", []))
    assert {"http", "lovelace"} <= declared


def test_audio_receipt_directory_is_available_without_external_runner():
    path = os.environ.get("PORT_OUTPUT")
    assert path is not None, "ordinary pytest must supply an audio evidence directory"
    assert Path(path).is_dir()
