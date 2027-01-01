"""Actions of the Light Controller V2: the commands match what the Loxone web
interface sends (captured on a Miniserver 17.2, December 2026)."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
import voluptuous as vol
import yaml
from homeassistant.exceptions import ServiceValidationError
from test_light_commands import _controller

from custom_components.loxone.light_actions import ACTIONS, async_handle_action
from custom_components.loxone.lights.lightcontroller import LoxoneLightControllerV2

COMPONENT = Path(__file__).parent.parent / "custom_components" / "loxone"
UUID = "lc-uuid"

MOODS = [
    {"id": 2, "name": "1", "static": False},
    {"id": 3, "name": "2", "static": False},
    {"id": 777, "name": "Viel Licht", "static": True},
    {"id": 778, "name": "Aus", "static": True},
]


def _lc(moods=MOODS):
    controller, sent = _controller(moodlist=[dict(m) for m in moods])
    controller.entity_id = "light.test"
    sent_to: list = []
    controller.hass.bus.fire = lambda domain, data: (
        sent.append(data["value"]),
        sent_to.append(data["uuid"]),
    )
    controller._circuits = [
        {"key": "AI2", "uuid": f"{UUID}/AI2", "name": "2", "type": "Switch", "picker": None},
        {"key": "AI13", "uuid": f"{UUID}/AI13", "name": "SMART-Aktor", "type": "Dimmer", "picker": None},
        {"key": "AI14", "uuid": f"{UUID}/AI14", "name": "LUMiTEC", "type": "ColorPickerV2", "picker": "Lumitech"},
    ]
    controller._master_value_uuid = f"{UUID}/masterValue"
    controller._pickers = {
        "AI14": {"uuid": f"{UUID}/AI14", "name": "LUMiTEC", "picker": "Lumitech", "tw_min": 2200, "tw_max": 6500},
        "AI15": {"uuid": f"{UUID}/AI15", "name": "RGB", "picker": "Rgb", "tw_min": 2200, "tw_max": 6500},
        "AI16": {"uuid": f"{UUID}/AI16", "name": "Weiss", "picker": "TunableWhite", "tw_min": 2700, "tw_max": 6500},
        "masterColor": {"uuid": f"{UUID}/masterColor", "name": "Master-Farbe", "picker": "Rgb", "tw_min": 2200, "tw_max": 6500},
    }
    controller._daylight_config = None
    controller._circuit_names_state = None
    controller._favorite_moods = None
    return controller, sent, sent_to


# --- moods -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("method", "command"),
    [
        ("select_mood", "changeTo/2"),
        ("add_mood", "addMood/2"),
        ("remove_mood", "removeMood/2"),
    ],
)
def test_mood_commands(method, command):
    controller, sent, sent_to = _lc()
    getattr(controller, method)(2)
    assert sent == [command] and sent_to == [UUID]


def test_built_in_moods_have_fixed_ids():
    controller, sent, _ = _lc()
    controller.select_mood(777)
    controller.select_mood(778)
    controller.remove_mood(777)
    assert sent == ["changeTo/777", "changeTo/778", "removeMood/777"]


def test_unknown_mood_is_refused():
    controller, sent, _ = _lc()
    with pytest.raises(ServiceValidationError):
        controller.select_mood(55)
    assert sent == []


def test_create_mood_sends_a_free_id_and_the_name():
    controller, sent, _ = _lc()
    controller.create_mood("ZZ Test")
    assert sent == ["learn/9/ZZ Test"]


def test_create_mood_skips_ids_in_use():
    moods = MOODS + [{"id": 9, "name": "Neun", "static": False}, {"id": 10, "name": "Zehn", "static": False}]
    controller, sent, _ = _lc(moods)
    controller.create_mood("Neu")
    assert sent == ["learn/11/Neu"]


def test_create_mood_refuses_a_name_in_use():
    controller, sent, _ = _lc()
    with pytest.raises(ServiceValidationError):
        controller.create_mood("Aus")
    assert sent == []


def test_save_mood_relearns_under_its_own_name():
    controller, sent, _ = _lc()
    controller.save_mood(3)
    assert sent == ["learn/3/2"]


def test_rename_mood():
    controller, sent, _ = _lc()
    controller.rename_mood(3, "ZZ Test B")
    assert sent == ["setmoodname/3/ZZ Test B"]


def test_rename_to_the_name_of_another_mood_is_refused():
    controller, sent, _ = _lc()
    with pytest.raises(ServiceValidationError):
        controller.rename_mood(3, "1")
    assert sent == []


def test_delete_mood():
    controller, sent, _ = _lc()
    controller.delete_mood(3)
    assert sent == ["delete/3"]


@pytest.mark.parametrize("method", ["delete_mood", "save_mood"])
def test_static_moods_cannot_be_changed(method):
    controller, sent, _ = _lc()
    with pytest.raises(ServiceValidationError):
        getattr(controller, method)(778)
    assert sent == []


def test_rename_a_static_mood_is_refused():
    controller, sent, _ = _lc()
    with pytest.raises(ServiceValidationError):
        controller.rename_mood(777, "Hell")
    assert sent == []


def test_move_mood_counts_from_zero():
    controller, sent, _ = _lc()
    controller.move_mood(3, 0)
    assert sent == ["moveMood/3/0"]


def test_move_mood_beyond_the_list_is_refused():
    controller, sent, _ = _lc()
    with pytest.raises(ServiceValidationError):
        controller.move_mood(3, len(MOODS))
    assert sent == []


def test_next_mood_flag():
    controller, sent, _ = _lc()
    controller.set_next_mood(3, False)
    controller.set_next_mood(3, True)
    assert sent == ["removeFromFavoriteMood/3", "addToFavoriteMood/3"]


def test_plus_and_minus():
    controller, sent, _ = _lc()
    controller.next_mood()
    controller.previous_mood()
    assert sent == ["plus", "minus"]


# --- circuits ---------------------------------------------------------------


def test_switch_circuit_goes_to_the_circuit_uuid():
    controller, sent, sent_to = _lc()
    controller.set_circuit("AI2", on=True)
    controller.set_circuit("AI2", on=False)
    assert sent == ["on", "off"]
    assert sent_to == [f"{UUID}/AI2"] * 2


def test_dimmer_circuit():
    controller, sent, sent_to = _lc()
    controller.set_circuit("AI13", brightness=30)
    assert sent == ["30.000000"] and sent_to == [f"{UUID}/AI13"]


def test_dimmer_off_is_zero_and_on_alone_is_refused():
    controller, sent, _ = _lc()
    controller.set_circuit("AI13", on=False)
    assert sent == ["0.000000"]
    with pytest.raises(ServiceValidationError):
        controller.set_circuit("AI13", on=True)


@pytest.mark.parametrize(
    "kwargs", [{"circuit": "AI2", "brightness": 50}, {"circuit": "AI2"}, {"circuit": "AI14", "on": True}, {"circuit": "AI99", "on": True}]
)
def test_circuit_misuse_is_refused(kwargs):
    controller, sent, _ = _lc()
    with pytest.raises(ServiceValidationError):
        controller.set_circuit(**kwargs)
    assert sent == []


def test_master_brightness():
    controller, sent, sent_to = _lc()
    controller.set_master_brightness(50)
    assert sent == ["50.000000"] and sent_to == [f"{UUID}/masterValue"]


def test_master_brightness_needs_a_master():
    controller, sent, _ = _lc()
    controller._master_value_uuid = None
    with pytest.raises(ServiceValidationError):
        controller.set_master_brightness(50)


def test_rename_circuit_sends_all_names_compact():
    controller, sent, _ = _lc()
    controller.rename_circuit("AI2", "Decke")
    assert sent == [
        'setcircuitnames/{"lc-uuid/AI2":"Decke","lc-uuid/AI13":"SMART-Aktor","lc-uuid/AI14":"LUMiTEC"}'
    ]


def test_rename_circuit_keeps_names_changed_earlier():
    controller, sent, _ = _lc()
    controller._circuit_names_state = {f"{UUID}/AI13": "Spots"}
    controller.rename_circuit("AI2", "Decke")
    assert json.loads(sent[0].split("/", 1)[1])[f"{UUID}/AI13"] == "Spots"


# --- colours -----------------------------------------------------------------


def test_color_sends_hsv_with_whole_numbers():
    controller, sent, sent_to = _lc()
    controller.set_color("AI14", hue=313.2, saturation=85.7, brightness=100)
    assert sent == ["hsv(313,86,100)"] and sent_to == [f"{UUID}/AI14"]


def test_hue_360_wraps_to_0():
    controller, sent, _ = _lc()
    controller.set_color("AI14", hue=360, saturation=88, brightness=100)
    assert sent == ["hsv(0,88,100)"]


def test_white_tone_sends_brightness_then_kelvin():
    controller, sent, _ = _lc()
    controller.set_color("AI14", color_temp_kelvin=4586, brightness=82)
    assert sent == ["temp(82,4586)"]


def test_master_colour_goes_to_the_master_uuid():
    controller, sent, sent_to = _lc()
    controller.set_color("masterColor", hue=0, saturation=88, brightness=51)
    controller.set_color("masterColor", color_temp_kelvin=3691, brightness=51)
    assert sent == ["hsv(0,88,51)", "temp(51,3691)"]
    assert sent_to == [f"{UUID}/masterColor"] * 2


@pytest.mark.parametrize(
    "kwargs",
    [
        {"circuit": "AI2", "hue": 1, "saturation": 1},  # a switch is no colour circuit
        {"circuit": "AI14"},  # neither colour nor white tone
        {"circuit": "AI14", "hue": 1, "saturation": 1, "color_temp_kelvin": 3000},
        {"circuit": "AI14", "color_temp_kelvin": 1800},  # below TWMin
        {"circuit": "AI14", "color_temp_kelvin": 7000},  # above TWMax
        {"circuit": "AI16", "hue": 1, "saturation": 1},  # tunable white has no colours
    ],
)
def test_colour_misuse_is_refused(kwargs):
    controller, sent, _ = _lc()
    with pytest.raises(ServiceValidationError):
        controller.set_color(**kwargs)
    assert sent == []


def test_hue_needs_saturation():
    with pytest.raises(vol.Invalid):
        vol.Schema(ACTIONS["set_color"][0])({"circuit": "AI14", "hue": 10})


def test_daylight():
    controller, sent, sent_to = _lc()
    controller.start_daylight("AI14", 82)
    assert sent == ["daylight(82)"] and sent_to == [f"{UUID}/AI14"]


def test_daylight_config_is_compact_json():
    controller, sent, _ = _lc()
    controller.set_daylight_config("sun", 487, 987)
    controller.set_daylight_config("custom", 360, 1200)
    assert sent == [
        'setdaylightconfig/{"mode":0,"from":487,"until":987}',
        'setdaylightconfig/{"mode":1,"from":360,"until":1200}',
    ]


def test_daylight_config_keeps_the_times_left_out():
    controller, sent, _ = _lc()
    controller._daylight_config = {"mode": 0, "from": 434, "until": 1013}
    controller.set_daylight_config("custom", from_minutes=480)
    assert sent == ['setdaylightconfig/{"mode":1,"from":480,"until":1013}']


def test_daylight_config_without_known_times_is_refused():
    controller, sent, _ = _lc()
    with pytest.raises(ServiceValidationError):
        controller.set_daylight_config("custom", from_minutes=480)
    assert sent == []


def test_daylight_config_keeps_the_mode_left_out():
    controller, sent, _ = _lc()
    controller._daylight_config = {"mode": 1, "from": 434, "until": 1013}
    controller.set_daylight_config(until_minutes=1200)
    assert sent == ['setdaylightconfig/{"mode":1,"from":434,"until":1200}']


def test_daylight_config_needs_a_field():
    controller, sent, _ = _lc()
    controller._daylight_config = dict(DAYLIGHT)
    with pytest.raises(ServiceValidationError):
        controller.set_daylight_config()
    assert sent == []


DAYLIGHT = {"mode": 0, "from": 434, "until": 1013, "minTemp": 2700, "maxTemp": 6500}


@pytest.mark.parametrize(
    ("fields", "command"),
    [
        ({"min_temp": 2200, "max_temp": 5000}, '{"minTemp":2200,"maxTemp":5000}'),
        ({"min_temp": 2200}, '{"minTemp":2200,"maxTemp":6500}'),
        ({"max_temp": 5000}, '{"minTemp":2700,"maxTemp":5000}'),
        ({"min_temp": 3900, "max_temp": 4000}, '{"minTemp":3900,"maxTemp":4000}'),
    ],
)
def test_daylight_temperatures_do_not_send_the_mode_and_times(fields, command):
    controller, sent, sent_to = _lc()
    controller._daylight_config = dict(DAYLIGHT)
    controller.set_daylight_config(**fields)
    assert sent == [f"setdaylightconfig/{command}"] and sent_to == [UUID]


def test_daylight_times_and_temperatures_are_two_commands():
    controller, sent, _ = _lc()
    controller._daylight_config = dict(DAYLIGHT)
    controller.set_daylight_config("custom", 480, 1200, 2200, 5000)
    assert sent == [
        'setdaylightconfig/{"mode":1,"from":480,"until":1200}',
        'setdaylightconfig/{"minTemp":2200,"maxTemp":5000}',
    ]


@pytest.mark.parametrize(
    "config",
    [
        None,
        {"mode": 0, "from": 434, "until": 1013},
        {"mode": 0, "from": 434, "until": 1013, "minTemp": 2700},
        {"mode": 0, "from": 434, "until": 1013, "maxTemp": 6500},
    ],
)
def test_daylight_temperatures_need_a_miniserver_that_has_them(config):
    controller, sent, _ = _lc()
    controller._daylight_config = config
    with pytest.raises(ServiceValidationError):
        controller.set_daylight_config("sun", 434, 1013, min_temp=2200, max_temp=5000)
    # Nothing is sent, not even the times, when a part is refused.
    assert sent == []


def test_daylight_temperatures_need_a_distance():
    controller, sent, _ = _lc()
    controller._daylight_config = {**DAYLIGHT, "maxTemp": 4000}
    for fields in ({"min_temp": 4000}, {"min_temp": 3950}, {"min_temp": 4000, "max_temp": 4050}):
        with pytest.raises(ServiceValidationError):
            controller.set_daylight_config(**fields)
    assert sent == []


@pytest.mark.parametrize(
    "data",
    [
        {"min_temp": 950},
        {"min_temp": 4050},
        {"min_temp": 2710},
        {"max_temp": 3950},
        {"max_temp": 12050},
        {"max_temp": 6525},
        {"mode": "off"},
    ],
)
def test_daylight_config_is_validated(data):
    with pytest.raises(vol.Invalid):
        vol.Schema(ACTIONS["set_daylight_config"][0])(data)


@pytest.mark.parametrize(
    "data", [{"min_temp": 1000, "max_temp": 12000}, {"min_temp": 4000}, {"max_temp": 4000}, {"mode": "sun"}]
)
def test_daylight_config_accepts_the_limits(data):
    assert vol.Schema(ACTIONS["set_daylight_config"][0])(data) == data


def test_colour_sequence_puts_the_interval_first():
    controller, sent, sent_to = _lc()
    controller.set_color_sequence(
        "masterColor", 30, ["hsv(355,97,80)", "hsv(198,50,80)", "hsv(137,57,80)"]
    )
    assert sent == ["setSequence/30/hsv(355,97,80)/hsv(198,50,80)/hsv(137,57,80)"]
    assert sent_to == [f"{UUID}/masterColor"]


@pytest.mark.parametrize(
    "data",
    [
        {"circuit": "x", "interval": 0, "colors": ["hsv(1,1,1)", "hsv(2,2,2)"]},
        {"circuit": "x", "interval": 3601, "colors": ["hsv(1,1,1)", "hsv(2,2,2)"]},
        {"circuit": "x", "interval": 60, "colors": ["hsv(1,1,1)"]},
        {"circuit": "x", "interval": 60, "colors": ["hsv(1,1,1)", "red/../x"]},
        {"circuit": "x", "interval": 60, "colors": ["hsv(1,1,1)"] * 21},
    ],
)
def test_colour_sequence_is_validated(data):
    with pytest.raises(vol.Invalid):
        vol.Schema(ACTIONS["set_color_sequence"][0])(data)


def test_favourite_colour():
    controller, sent, sent_to = _lc()
    controller.set_favorite_color("masterColor", 14, "hsv(302,56,100)")
    controller.remove_favorite_color("masterColor", 14)
    assert sent == ["setFav/14/hsv(302,56,100)", "setFav/14"]
    assert sent_to == [f"{UUID}/masterColor"] * 2


def test_unknown_colour_circuit_is_refused():
    controller, sent, _ = _lc()
    for call in (
        lambda: controller.start_daylight("AI2"),
        lambda: controller.set_favorite_color("AI2", 1, "hsv(1,1,1)"),
        lambda: controller.set_color_sequence("nope", 60, ["hsv(1,1,1)", "hsv(2,2,2)"]),
    ):
        with pytest.raises(ServiceValidationError):
            call()
    assert sent == []


# --- schemas ----------------------------------------------------------------


@pytest.mark.parametrize("bad", ["", "   ", "a/b", "x\ny", "x" * 65])
def test_names_are_validated(bad):
    schema = vol.Schema(ACTIONS["create_mood"][0])
    with pytest.raises(vol.Invalid):
        schema({"name": bad})


def test_name_is_trimmed():
    assert vol.Schema(ACTIONS["create_mood"][0])({"name": "  Abend "}) == {"name": "Abend"}


def test_percent_is_limited():
    schema = vol.Schema(ACTIONS["set_master_brightness"][0])
    assert schema({"brightness": "50"}) == {"brightness": 50.0}
    for bad in (-1, 101):
        with pytest.raises(vol.Invalid):
            schema({"brightness": bad})


def test_other_lights_get_a_clear_error():
    call = SimpleNamespace(data={"mood_id": 2})
    with pytest.raises(ServiceValidationError):
        asyncio.run(
            async_handle_action(
                SimpleNamespace(entity_id="light.other"), call, method="select_mood", fields=["mood_id"]
            )
        )


def test_handler_passes_only_given_fields():
    controller, sent, _ = _lc()
    call = SimpleNamespace(data={"circuit": "AI13", "brightness": 40.0})
    asyncio.run(
        async_handle_action(controller, call, method="set_circuit", fields=["circuit", "on", "brightness"])
    )
    assert sent == ["40.000000"]


# --- description and translations --------------------------------------------


def test_every_action_is_described_and_translated():
    described = yaml.safe_load((COMPONENT / "services.yaml").read_text())
    for lang in ("en", "de"):
        translated = json.loads((COMPONENT / "translations" / f"{lang}.json").read_text())["services"]
        for name, (schema, _method) in ACTIONS.items():
            assert name in described, name
            assert set(described[name].get("fields", {})) == {str(k) for k in schema}, name
            assert name in translated, (lang, name)
            assert set(translated[name].get("fields", {})) == {str(k) for k in schema}, (lang, name)


# --- attributes the card reads -----------------------------------------------


def test_attributes_from_the_states():
    controller, _sent, _ = _lc()
    controller.states = {
        "activeMoods": "u-active",
        "moodList": "u-list",
        "favoriteMoods": "u-fav",
        "circuitNames": "u-names",
        "presence": "u-pres",
        "daylightConfig": "u-day",
    }
    controller._value_state_uuids = {
        "u-sw": ("AI2", "active"),
        "u-pos": ("AI13", "position"),
        "u-col": ("AI14", "color"),
        "u-seq": ("AI14", "sequence"),
        "u-mcol": ("masterColor", "color"),
        "u-mpos": ("masterValue", "position"),
    }
    controller._values = {"AI2": {}, "AI13": {}, "AI14": {}, "masterColor": {}, "masterValue": {}}
    controller._master_position_uuid = "u-mpos"
    controller._attr_extra_state_attributes = {}
    controller.type = "LightControllerV2"
    controller._sub_controls = {}
    controller._additional_moodlist = [3]
    data = {
        "u-active": "[3]",
        "u-list": json.dumps(MOODS),
        "u-fav": "[2, 3]",
        "u-names": json.dumps({f"{UUID}/AI2": "Decke"}),
        "u-pres": 3,
        "u-day": '{"mode":0,"from":487,"until":987}',
        "u-sw": 1.0,
        "u-pos": 60.0,
        "u-col": "hsv(313,86,100)",
        "u-seq": '{"colors":["hsv(0,100,100)"],"interval":30,"type":0}',
        "u-mcol": "temp(51,3691)",
        "u-mpos": 50.0,
    }
    asyncio.run(controller.event_handler(SimpleNamespace(data=data)))

    attrs = controller.extra_state_attributes
    assert attrs["moods"][0] == {"id": 2, "name": "1", "static": False}
    assert attrs["active_moods"] == [3]
    assert attrs["favorite_moods"] == [2, 3]
    assert attrs["presence"] == 3
    assert attrs["daylight_config"] == {"mode": 0, "from": 487, "until": 987}
    by_key = {c["key"]: c for c in attrs["circuits"]}
    assert by_key["AI2"]["name"] == "Decke" and by_key["AI2"]["on"] is True
    assert by_key["AI13"]["position"] == 60.0
    assert by_key["AI14"]["color"] == "hsv(313,86,100)"
    assert by_key["AI14"]["sequence"]["interval"] == 30
    assert by_key["AI14"]["picker"] == "Lumitech"
    assert attrs["master_brightness"] == {"position": 50.0}
    assert attrs["master_color"] == {
        "picker": "Rgb",
        "tw_min": 2200,
        "tw_max": 6500,
        "color": "temp(51,3691)",
    }


@pytest.mark.parametrize(
    ("value", "expected"),
    [(-1.0, -1), (0.0, 0), (2.0, 2), ("1", 1)],
)
def test_sequence_index_of_circuits_and_master_color(value, expected):
    def picker(name, key):
        return {
            "name": name,
            "type": "ColorPickerV2",
            "uuidAction": f"{UUID}/{key}",
            "details": {"pickerType": "Rgb"},
            "states": {
                "color": f"{key}-color",
                "sequence": f"{key}-seq",
                "sequenceColorIdx": f"{key}-idx",
            },
        }

    controller = LoxoneLightControllerV2(
        uuidAction=UUID,
        name="Light",
        states={},
        room="", cat="", details={},
        async_add_devices=lambda *args, **kwargs: None,
        subControls={
            f"{UUID}/AI14": picker("RGB", "AI14"),
            f"{UUID}/masterColor": picker("Master", "masterColor"),
        },
    )
    controller.async_schedule_update_ha_state = lambda *_: None

    def attributes():
        attrs = controller.extra_state_attributes
        return attrs["circuits"][0], attrs["master_color"]

    # Nothing received yet: no claim that a sequence runs or not.
    assert all("sequence_index" not in values for values in attributes())

    for key in ("AI14", "masterColor"):
        asyncio.run(controller.event_handler(SimpleNamespace(data={f"{key}-idx": value})))
    assert [values["sequence_index"] for values in attributes()] == [expected, expected]
    assert all(type(values["sequence_index"]) is int for values in attributes())

    # A value that is no number leaves the last one.
    asyncio.run(controller.event_handler(SimpleNamespace(data={"AI14-idx": ""})))
    assert attributes()[0]["sequence_index"] == expected


# --- manual mood with colour circuits ----------------------------------------


def _manual(states: dict, kinds: dict):
    controller, _sent, _ = _lc()
    controller._active_moods = []
    controller._circuit_state_uuids = kinds
    controller._circuit_states = states
    controller._master_position_uuid = None
    controller._update_is_on()
    return controller._attr_is_on


def test_manual_mood_is_on_when_a_colour_circuit_is_lit():
    kinds = {"sw": "active", "pos": "position", "col": "color"}
    assert _manual({"sw": 0, "pos": 0.0, "col": "hsv(313,86,100)"}, kinds) is True
    assert _manual({"sw": 0, "pos": 0.0, "col": "temp(82,4586)"}, kinds) is True


def test_manual_mood_is_off_when_the_colour_circuit_has_no_brightness():
    kinds = {"sw": "active", "pos": "position", "col": "color"}
    assert _manual({"sw": 0, "pos": 0.0, "col": "hsv(0,88,0)"}, kinds) is False
    assert _manual({"sw": 0, "pos": 0.0, "col": ""}, kinds) is False


# --- presence ----------------------------------------------------------------


@pytest.mark.parametrize(("enabled", "command"), [(True, "presence/on"), (False, "presence/off")])
def test_set_presence_detection(enabled, command):
    controller, sent, sent_to = _lc()
    controller.states = {**controller.states, "presence": "presence-state-uuid"}
    controller.set_presence_detection(enabled)
    assert sent == [command] and sent_to == [UUID]


def test_presence_detection_needs_the_state():
    controller, sent, _ = _lc()
    controller.states = {}
    with pytest.raises(ServiceValidationError):
        controller.set_presence_detection(True)
    assert sent == []
