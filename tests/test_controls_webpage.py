"""Webpage (structure file 17.3, "Webpage"): the URL as a sensor, the HD URL as an attribute.

From upstream (feat/updownleftright-webpage-tracker). dev keeps its own
Tracker (controls/tracker.py) and UpDownLeftRight (controls/up_down_left_right.py).
"""

from homeassistant.const import Platform

from custom_components.loxone.controls import SetupContext, build_control_entities

LOXCONFIG = {
    "rooms": {},
    "cats": {},
    "controls": {
        "web": {
            "type": "Webpage",
            "uuidAction": "web",
            "name": "Camera",
            "room": "",
            "cat": "",
            "details": {"url": "http://cam/low", "urlHd": "http://cam/hd"},
        },
    },
}


def test_webpage_shows_low_res_url_and_hd_as_attribute():
    ctx = SetupContext(hass=None, config_entry=None, miniserver=None, loxconfig=LOXCONFIG, async_add_entities=None)
    (sensor,) = [e for e in build_control_entities(Platform.SENSOR, ctx) if e.unique_id == "web"]

    assert sensor.native_value == "http://cam/low"
    assert sensor.extra_state_attributes["url_hd"] == "http://cam/hd"
