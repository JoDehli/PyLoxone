"""PoolController against the structure file 17.3."""

from homeassistant.const import Platform

from tests.spec_helpers import build, make_control, push

UUID = "pp000000-0000-0000-ffff000000000001"
STATES = ["currentOpMode", "currentTempMode", "tempActual", "tempModeCycleActive", "tempTarget", "waterLevel",
          "custom1", "custom2", "heatingApproved", "coolingApproved", "ecoActive", "swimmingMachine",
          "coverPosition", "coverOpening", "coverClosing", "currentCycle", "remainingTime", "valvePosition",
          "pump", "drainValve", "delayTime", "filterTime", "backwashTime", "rinseTime", "circulateTime",
          "drainTime", "error", "cycleAbortable"]
DETAILS = {"hasHeating": True, "hasCooling": False, "hasCover": True, "hasCustom1": True, "hasCustom2": False,
           "customName1": "pH", "customUnit1": "pH", "waterLevelUnit": "cm", "swimmingMachineType": 2,
           "filterBounds": {"min": 60, "max": 7200}}
CONTROL = make_control("PoolController", UUID, STATES, details=DETAILS, name="Pool")


async def test_sensors_follow_details():
    sensors = build(Platform.SENSOR, CONTROL).by_key()
    assert "custom2" not in sensors
    await push(list(sensors.values()), tempActual=26.5, custom1=7.2, coverPosition=0.25, currentCycle=1,
               valvePosition=-1, currentTempMode=4, error=0, waterLevel=120)
    assert sensors[""].native_value == 26.5
    assert sensors["custom1"].name == "Pool pH"
    assert sensors["custom1"].native_unit_of_measurement == "pH"
    assert sensors["cover-position"].native_value == 25
    assert sensors["cycle"].native_value == "filter"
    assert sensors["valve-position"].native_value == "moving"
    assert sensors["temp-mode"].native_value == "manual_heating"
    assert sensors["water-level"].native_unit_of_measurement == "cm"


async def test_controls():
    switches = build(Platform.SWITCH, CONTROL)
    keys = switches.by_key()
    assert "cooling" not in keys and "swimming-machine" not in keys  # no cooling, analog machine
    for key in ("eco", "heating", "drain-valve"):
        await keys[key].async_turn_on()
    selects = build(Platform.SELECT, CONTROL)
    s = selects.by_key()
    await s["operating-mode"].async_select_option("Service mode")
    await s["valve-position"].async_select_option("Backwash")
    numbers = build(Platform.NUMBER, CONTROL)
    n = numbers.by_key()
    assert (n["filter-time"].native_min_value, n["filter-time"].native_max_value) == (60, 7200)
    await n["filter-time"].async_set_native_value(900)
    await n["swimming-machine"].async_set_native_value(0.5)
    await n["target-temp"].async_set_native_value(28)
    buttons = build(Platform.BUTTON, CONTROL)
    assert {"cover-open", "cover-close", "skip-delay", "ack-error"} <= set(buttons.by_key())
    assert switches.sent == ["eco/1", "approveHeating/1", "drainValve/0"]
    assert selects.sent == ["operatingMode/2", "valvePos/1"]
    assert numbers.sent == ["filterTime/900", "swimmingMachine/0.5", "targetTemp/28"]
