"""User keyword rules for sensor device classes (#402).

The option ``sensor_device_class_keywords`` holds rules like
``feuchte=humidity``. A sensor whose name or category contains the keyword
gets that device class, but only if HA accepts its unit for the class.
"""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass

from custom_components.loxone import sensor as sensor_module
from custom_components.loxone.const import (CONF_SENSOR_KEYWORDS,
                                            SECTION_SENSOR_KEYWORDS)
from custom_components.loxone.helpers import parse_sensor_keyword_rules
from custom_components.loxone.sensor import (LoxoneSensor,
                                             build_custom_descriptions,
                                             match_sensor_description)

# ---------------------------------------------------------------------------
# parse_sensor_keyword_rules
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("text", [None, "", "  ", ",\n,"])
def test_parse_empty(text):
    assert parse_sensor_keyword_rules(text) == []


def test_parse_comma_and_newline_separated():
    text = "Feuchte=humidity, druck = pressure\nLuftqualität=volatile_organic_compounds_parts"
    assert parse_sensor_keyword_rules(text) == [
        ("feuchte", "humidity"),
        ("druck", "pressure"),
        ("luftqualität", "volatile_organic_compounds_parts"),
    ]


def test_parse_device_class_is_case_insensitive():
    assert parse_sensor_keyword_rules("x=Humidity") == [("x", "humidity")]


@pytest.mark.parametrize(
    "text",
    ["feuchte", "=humidity", "feuchte=", "feuchte=no_such_class", "datum=timestamp", "x=enum"],
)
def test_parse_invalid_rule_raises(text):
    with pytest.raises(ValueError):
        parse_sensor_keyword_rules(text)


# ---------------------------------------------------------------------------
# match_sensor_description with custom rules
# ---------------------------------------------------------------------------


def _custom(text: str):
    return build_custom_descriptions(parse_sensor_keyword_rules(text))


def test_custom_rule_matches_name():
    desc = match_sensor_description("%", name="Bad Luftfeuchte", custom=_custom("luftfeuchte=humidity"))
    assert desc.device_class == SensorDeviceClass.HUMIDITY
    assert desc.state_class == SensorStateClass.MEASUREMENT


def test_custom_rule_matches_category():
    desc = match_sensor_description("hPa", name="Wetter 1", category="Luftdruck", custom=_custom("druck=pressure"))
    assert desc.device_class == SensorDeviceClass.PRESSURE


def test_custom_rule_wins_over_builtin():
    """A user rule is checked before the built-in ones."""
    desc = match_sensor_description("%", name="Akku Feuchte", custom=_custom("akku=humidity"))
    assert desc.device_class == SensorDeviceClass.HUMIDITY


def test_custom_rule_ignored_when_unit_does_not_fit():
    """humidity only allows %, so a °C sensor keeps the built-in temperature class."""
    desc = match_sensor_description("°C", name="Feuchte Fühler", custom=_custom("feuchte=humidity"))
    assert desc.device_class == SensorDeviceClass.TEMPERATURE


def test_custom_rule_without_keyword_hit_falls_through():
    assert match_sensor_description("%", name="Ventil", custom=_custom("feuchte=humidity")) is None


@pytest.mark.parametrize(
    ("rule", "room", "name", "category", "matches"),
    [
        ("keller/raumklima", "Keller", "Raumklima", "", True),
        ("Keller / Raumklima", "Keller", "Raumklima", "", True),
        ("keller/klima", "Keller", "Sensor 1", "Klima", True),
        ("keller/raumklima", "Bad", "Raumklima", "", False),
        ("keller/raumklima", "Keller Nord", "Raumklima", "", False),
        ("keller/raumklima", "", "Raumklima", "", False),
        ("keller/raumklima", "Keller", "Ventil", "", False),
        # A slash in the name of the sensor or of the room.
        ("zu/abluft", "Technik", "Zu/Abluft", "", True),
        ("flur/diele/raumklima", "Flur/Diele", "Raumklima", "", True),
        # Wildcards.
        ("luft*garten", "", "Luftfeuchte Garten", "", True),
        ("luft*garten", "", "Garten Luftfeuchte", "", False),
        ("*klima*", "", "Raumklima 2", "", True),
        ("wetter*außen", "", "Sensor 1", "Wetter (außen)", True),
        ("keller/*", "Keller", "Sensor 1", "", True),
        ("keller/*", "Bad", "Sensor 1", "", False),
        ("keller*/raumklima", "Keller Nord", "Raumklima", "", True),
        ("keller*/raumklima", "Weinkeller", "Raumklima", "", False),
        ("*/raumklima", "Bad", "Raumklima", "", True),
        # Anything else is plain text, not a regular expression.
        ("klima.", "", "Klima 1", "", False),
        ("(sued)*klima", "", "Fenster (Sued) Klima", "", True),
    ],
)
def test_rooms_and_wildcards(rule, room, name, category, matches):
    desc = match_sensor_description("%", name=name, category=category, room=room, custom=_custom(f"{rule}=moisture"))
    # A built-in keyword may match instead, so look for the class of the rule.
    assert (desc is not None and desc.device_class == SensorDeviceClass.MOISTURE) is matches


@pytest.mark.parametrize("rule", ["keller/=humidity", "/raumklima=humidity", "/=humidity"])
def test_incomplete_room_rule_is_invalid(rule):
    with pytest.raises(ValueError):
        parse_sensor_keyword_rules(rule)


def test_custom_total_class_gets_total_increasing():
    """energy does not allow measurement, so the rule picks total_increasing."""
    desc = match_sensor_description("kWh", name="PV Ertrag", custom=_custom("ertrag=energy"))
    assert desc.state_class == SensorStateClass.TOTAL_INCREASING


@pytest.mark.parametrize(
    ("unit", "rule", "device_class", "state_class"),
    [
        ("m³", "zähler=gas", SensorDeviceClass.GAS, SensorStateClass.TOTAL_INCREASING),
        ("°", "zähler=wind_direction", SensorDeviceClass.WIND_DIRECTION, SensorStateClass.MEASUREMENT_ANGLE),
    ],
)
def test_rule_replaces_the_state_class_of_an_unclassified_sensor(unit, rule, device_class, state_class):
    """Without a match the sensor starts as measurement; the rule's class must win."""
    sensor = LoxoneSensor(
        name="Zähler", type="analog", uuidAction="z", room="", cat="",
        details={"format": f"%.1f {unit}"}, states={"value": "z-value"},
    )
    sensor.classify(build_custom_descriptions(parse_sensor_keyword_rules(rule)))
    assert (sensor.device_class, sensor.state_class) == (device_class, state_class)


# ---------------------------------------------------------------------------
# Setup: rules from the config entry options reach the sensors
# ---------------------------------------------------------------------------


def _loxconfig() -> dict:
    def analog(uuid, name, fmt):
        return {
            "name": name,
            "type": "InfoOnlyAnalog",
            "uuidAction": uuid,
            "room": "",
            "cat": "",
            "details": {"format": fmt},
            "states": {"value": f"{uuid}-value"},
        }

    return {
        "controls": {
            "a": analog("a", "Keller Raumklima", "%.1f%%"),
            "c": {**analog("c", "Klima", "%.0f%%"), "room": "r1"},
            "d": {**analog("d", "Klima", "%.0f%%"), "room": "r2"},
            "b": analog("b", "Ventilstellung", "%.0f%%"),
        },
        "rooms": {"r1": {"name": "Küche", "uuid": "r1"}, "r2": {"name": "Bad", "uuid": "r2"}},
        "cats": {},
    }


def _setup(options: dict) -> dict[str, LoxoneSensor]:
    miniserver = SimpleNamespace(
        lox_config=SimpleNamespace(json=_loxconfig()),
        serial="12345678",
        device_info={"identifiers": {("loxone", "12345678")}},
        listeners=[],
        async_signal_new_device=lambda new_type: "loxone-new-device",
    )
    created: list = []
    original = sensor_module.get_miniserver_from_hass
    sensor_module.get_miniserver_from_hass = lambda hass, entry: miniserver
    try:
        with patch.object(sensor_module.entity_platform, "async_get_current_platform"):
            asyncio.run(
                sensor_module.async_setup_entry(
                    hass=SimpleNamespace(data={}),
                    config_entry=SimpleNamespace(options=options, entry_id="e1"),
                    async_add_entities=lambda es, update_before_add=False: created.extend(es),
                )
            )
    finally:
        sensor_module.get_miniserver_from_hass = original
    return {e.unique_id: e for e in created if isinstance(e, LoxoneSensor)}


def test_setup_without_option_leaves_unknown_percent_unclassified():
    sensors = _setup({})
    assert sensors["a"].device_class is None
    assert sensors["a"].state_class == SensorStateClass.MEASUREMENT


def test_setup_applies_option_rules():
    sensors = _setup({CONF_SENSOR_KEYWORDS: "raumklima=humidity"})
    assert sensors["a"].device_class == SensorDeviceClass.HUMIDITY
    assert sensors["a"].state_class == SensorStateClass.MEASUREMENT
    assert sensors["b"].device_class is None


def test_setup_applies_a_rule_to_one_room():
    """Two sensors with the same name, only the one in the kitchen is meant."""
    sensors = _setup({CONF_SENSOR_KEYWORDS: "küche/klima=humidity"})
    assert sensors["c"].device_class == SensorDeviceClass.HUMIDITY
    assert sensors["d"].device_class is None


def test_setup_ignores_invalid_option():
    sensors = _setup({CONF_SENSOR_KEYWORDS: "raumklima=bogus"})
    assert sensors["a"].device_class is None


# ---------------------------------------------------------------------------
# Options flow validation
# ---------------------------------------------------------------------------


def _options_input(keywords):
    return {
        "connection": {"username": "u", "host": "192.0.2.1", "port": 80, "verify_ssl": True},
        "lights": {"generate_scenes": False, "generate_lightcontroller_subcontrols": False},
        "room_controller": {},
        "audio": {},
        "contacts": {},
        SECTION_SENSOR_KEYWORDS: {} if keywords is None else {CONF_SENSOR_KEYWORDS: keywords},
    }


def _shown_keywords(result):
    fields = next(v for k, v in result["data_schema"].schema.items() if k == SECTION_SENSOR_KEYWORDS)
    marker = next(k for k in fields.schema.schema if k == CONF_SENSOR_KEYWORDS)
    return marker.description["suggested_value"]


async def test_options_form(hass, mock_entry):
    """Save rules, see them again, refuse a wrong one, clear them."""
    mock_entry.add_to_hass(hass)
    flow = hass.config_entries.options

    form = await flow.async_init(mock_entry.entry_id)
    assert _shown_keywords(form) == ""
    await flow.async_configure(form["flow_id"], _options_input("raumklima=humidity"))
    # Stored flat, the section only exists in the form.
    assert mock_entry.options[CONF_SENSOR_KEYWORDS] == "raumklima=humidity"
    assert SECTION_SENSOR_KEYWORDS not in mock_entry.options

    form = await flow.async_init(mock_entry.entry_id)
    assert _shown_keywords(form) == "raumklima=humidity"
    form = await flow.async_configure(form["flow_id"], _options_input("feuchte=bogus"))
    assert form["errors"] == {"base": "invalid_sensor_keywords"}
    assert _shown_keywords(form) == "feuchte=bogus"
    assert mock_entry.options[CONF_SENSOR_KEYWORDS] == "raumklima=humidity"

    # The frontend leaves out an emptied field.
    await flow.async_configure(form["flow_id"], _options_input(None))
    assert mock_entry.options[CONF_SENSOR_KEYWORDS] == ""
