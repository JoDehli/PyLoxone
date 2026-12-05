"""Synthetic audio fixtures; do not collect support modules as test suites."""
from pathlib import Path
import os
import sys

import pytest
ROOT=Path(__file__).resolve().parents[2]
os.environ.setdefault('PORT_HOST',str(ROOT))
sys.path.insert(0,str(Path(__file__).parent))
sys.path.insert(0,str(Path(__file__).parent/'support'))
collect_ignore=['support']


@pytest.fixture(autouse=True)
def audio_offline_firmware_check(offline_firmware_check):
    """Reuse upstream's synthetic firmware boundary for audio setups too."""



@pytest.fixture(autouse=True)
def audio_receipt_directory(tmp_path, monkeypatch):
    """Normal pytest needs no external runner to store synthetic receipts."""
    if "PORT_OUTPUT" not in os.environ:
        monkeypatch.setenv("PORT_OUTPUT", str(tmp_path))
