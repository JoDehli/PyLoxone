"""The Loxone epoch (2009-01-01) is UTC, whatever the host time zone is."""

import time
from datetime import datetime, timezone

import pytest

from custom_components.loxone.helpers import get_datetime_from_loxone


@pytest.fixture
def host_tz(monkeypatch):
    """Run the test with a host time zone that is not UTC (UTC+1)."""
    monkeypatch.setenv("TZ", "Europe/Berlin")
    time.tzset()
    yield
    monkeypatch.delenv("TZ", raising=False)
    time.tzset()


def test_epoch_is_utc_on_a_non_utc_host(host_tz):
    # 0 ms after the epoch is 2009-01-01 00:00 UTC, not 2009-01-01 00:00 local
    assert get_datetime_from_loxone(0) == datetime(2009, 1, 1, tzinfo=timezone.utc)


def test_offset_is_counted_from_utc_epoch(host_tz):
    # 3600 s = 3,600,000 ms after the epoch
    assert get_datetime_from_loxone(3_600_000) == datetime(2009, 1, 1, 1, tzinfo=timezone.utc)
