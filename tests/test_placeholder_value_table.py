"""#613: all-zero placeholder value tables after a Miniserver program start."""

from __future__ import annotations

from custom_components.loxone.helpers import is_placeholder_value_table


def test_placeholder_table_is_dropped_once_text_uuid_is_known():
    text_uuids: set = set()
    assert not is_placeholder_value_table({"mood": '[{"id":1}]', "other": 1.0}, text_uuids)
    assert is_placeholder_value_table({"mood": 0.0, "meter": 0.0, "sw": 0.0}, text_uuids)


def test_real_all_zero_table_without_text_uuid_passes():
    text_uuids = {"mood"}
    assert not is_placeholder_value_table({"sw1": 0.0, "sw2": 0.0}, text_uuids)


def test_mixed_table_passes():
    text_uuids = {"mood"}
    assert not is_placeholder_value_table({"mood": 0.0, "meter": 4620.2}, text_uuids)


def test_first_message_after_reload_passes_with_empty_set():
    assert not is_placeholder_value_table({"mood": 0.0, "meter": 0.0}, set())


def test_text_message_never_dropped_and_is_learned():
    text_uuids: set = set()
    assert not is_placeholder_value_table({"mood": "x"}, text_uuids)
    assert "mood" in text_uuids


def test_empty_message_passes():
    assert not is_placeholder_value_table({}, {"mood"})
