"""``collect_uuids``: every UUID the structure file assigns to one control."""

from custom_components.loxone.controls.base import collect_uuids


def test_action_and_states():
    control = {"uuidAction": "a", "states": {"x": "s1", "y": "s2"}}
    assert collect_uuids(control) == {"a", "s1", "s2"}


def test_nested_lists_and_dicts_in_states():
    control = {"uuidAction": "a", "states": {"x": ["s1", ["s2"]], "y": {"z": "s3"}}}
    assert collect_uuids(control) == {"a", "s1", "s2", "s3"}


def test_empty_strings_are_dropped():
    # The Miniserver leaves some states empty, e.g. a Jalousie without shade.
    control = {"uuidAction": "a", "states": {"x": "", "y": "s1"}}
    assert collect_uuids(control) == {"a", "s1"}


def test_sub_controls_are_included_recursively():
    control = {
        "uuidAction": "a",
        "states": {"x": "s1"},
        "subControls": {"b": {"uuidAction": "b", "states": {"y": "s2"}, "subControls": {"c": {"uuidAction": "c"}}}},
    }
    assert collect_uuids(control) == {"a", "s1", "b", "s2", "c"}


def test_references_that_are_no_states_are_not_collected():
    control = {
        "uuidAction": "a",
        "room": "room-uuid",
        "cat": "cat-uuid",
        "links": ["linked-control"],
        "details": {"windows": [{"uuid": "window-uuid"}]},
    }
    assert collect_uuids(control) == {"a"}


def test_missing_parts_do_not_raise():
    assert collect_uuids({}) == set()
    assert collect_uuids({"states": None, "subControls": None}) == set()
