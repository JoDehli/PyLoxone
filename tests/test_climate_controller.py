"""ClimateController and ClimateControllerUS against the structure file 17.3."""

import datetime as dt

from homeassistant.const import Platform

from tests.spec_helpers import build, make_control, push

UUID = "cl000000-0000-0000-ffff000000000001"
CC_STATES = ["controls", "currentMode", "autoMode", "currentAutomatic", "temperatureBoundaryInfo",
             "heatingTempBoundary", "coolingTempBoundary", "actualOutdoorTemp", "averageOutdoorTemp",
             "overwriteReason", "infoText", "serviceMode", "nextMaintenance", "ventilation", "excessEnergy",
             "standbyReason"]
US_STATES = ["mode", "controls", "currentStatus", "fanTimerUntil", "modeTimerUntil", "emergencyTimerUntil", "fan",
             "emergencyOverride", "humidity", "actualOutdoorTemp", "minimumTempCooling", "maximumTempHeating",
             "threshold", "demandCool", "demandHeat", "ExcessEnergy"]


def _all(control):
    built = {platform: build(platform, control) for platform in
             (Platform.SENSOR, Platform.BINARY_SENSOR, Platform.SELECT, Platform.NUMBER, Platform.SWITCH,
              Platform.BUTTON)}
    for entity in built[Platform.SENSOR]:
        if not hasattr(entity, "control"):  # the demand sensor (LoxoneEntity)
            entity.control = control
            entity.schedule_update_ha_state = lambda *a, **k: None
    return built


async def test_climate_controller_states_and_commands():
    control = make_control("ClimateController", UUID, CC_STATES, details={"capabilities": 3}, name="Climate")
    built = _all(control)
    entities = [e for group in built.values() for e in group]
    await push(entities, currentMode=3, autoMode=1, currentAutomatic=1, temperatureBoundaryInfo=1,
               heatingTempBoundary=15, coolingTempBoundary=24, actualOutdoorTemp=-1000, averageOutdoorTemp=8.5,
               overwriteReason=1, infoText="Boost button", serviceMode=0, nextMaintenance=1767225600,
               ventilation=1, excessEnergy=2, standbyReason=2)
    sensors = built[Platform.SENSOR].by_key()
    assert sensors["current-mode"].native_value == "heating_boost"
    assert sensors["current-automatic"].native_value == "average_temperature"
    assert sensors["boundary-info"].native_value == "ok"
    assert sensors["outdoor-temp"].native_value is None  # -1000: none
    assert sensors["average-outdoor-temp"].native_value == 8.5
    assert sensors["overwrite-reason"].native_value == "boost"
    assert sensors["info-text"].native_value == "Boost button"
    assert sensors["standby-reason"].native_value == "demand_below_threshold"
    assert sensors["next-maintenance"].native_value == dt.datetime(2026, 1, 1, tzinfo=dt.UTC)
    assert "auto-mode" not in sensors  # a select, the logic does not set it
    binary = built[Platform.BINARY_SENSOR].by_key()
    assert binary["excess-heat"].is_on is False and binary["excess-cool"].is_on is True
    selects = built[Platform.SELECT].by_key()
    assert selects["auto-mode"].current_option == "Heating"
    await selects["auto-mode"].async_select_option("Off")
    await selects["service-mode"].async_select_option("Fan on")
    assert built[Platform.SELECT].sent == ["autoMode/-1", "setServiceMode/4"]
    numbers = built[Platform.NUMBER].by_key()
    assert numbers["heating-boundary"].native_value == 15
    await numbers["cooling-boundary"].async_set_native_value(25)
    assert built[Platform.NUMBER].sent == ["setCoolingBoundary/25"]
    (ventilation,) = built[Platform.SWITCH]
    assert ventilation.is_on is True
    await ventilation.async_turn_off()
    await built[Platform.BUTTON].by_key()["reset-maintenance"].async_press()
    assert built[Platform.SWITCH].sent == ["ventilation/0"]
    assert built[Platform.BUTTON].sent == ["resetMaintenance"]
    # The demand sensor is still the main entity.
    assert sensors[""].native_value == "Idle"


def test_parameters_set_by_logic_are_sensors():
    control = make_control("ClimateController", UUID, CC_STATES,
                           details={"connectedParameters": (1 << 0) | (1 << 13)}, name="Climate")
    built = _all(control)
    assert "auto-mode" not in built[Platform.SELECT].by_key()
    assert "auto-mode" in built[Platform.SENSOR].by_key()
    assert set(built[Platform.NUMBER].by_key()) == {"cooling-boundary"}
    assert "heating-boundary" in built[Platform.SENSOR].by_key()


async def test_us_controller():
    control = make_control("ClimateControllerUS", UUID, US_STATES, details={"connectedInputs": 0}, name="HVAC")
    built = _all(control)
    entities = [e for group in built.values() for e in group]
    await push(entities, mode=2, currentStatus=0b1001, fanTimerUntil=-1, modeTimerUntil=0, humidity=45,
               threshold=20, demandHeat=60, demandCool=0, fan=1, emergencyOverride=0, ExcessEnergy=1,
               minimumTempCooling=18, maximumTempHeating=24, actualOutdoorTemp=5)
    sensors = built[Platform.SENSOR].by_key()
    assert sensors["current-status"].native_value == "Heating first stage, Cooling first stage"
    assert sensors["humidity"].native_value == 45
    assert sensors["demand-heat"].native_value == 60
    assert sensors["fan-timer"].native_value is None
    assert sensors["fan-timer"].extra_state_attributes["endless"] is True
    assert sensors["outdoor-temp"].native_value == 5
    selects = built[Platform.SELECT].by_key()
    assert selects["mode"].current_option == "Heating"
    await selects["mode"].async_select_option("Cooling")
    assert built[Platform.SELECT].sent == ["setMode/3"]
    switches = built[Platform.SWITCH].by_key()
    assert switches["fan"].is_on is True
    await switches["emergency"].async_turn_on()
    assert built[Platform.SWITCH].sent == ["useEmergency/1"]
    numbers = built[Platform.NUMBER].by_key()
    await numbers["min-temp-cooling"].async_set_native_value(17)
    assert built[Platform.NUMBER].sent == ["setMinimumTempCooling/17"]
    assert built[Platform.BINARY_SENSOR].by_key()["excess-heat"].is_on is True


def test_us_mode_set_by_logic_is_a_sensor():
    control = make_control("ClimateControllerUS", UUID, US_STATES, details={"connectedInputs": 0b10001},
                           name="HVAC")
    built = _all(control)
    assert "mode" not in built[Platform.SELECT].by_key() and "mode" in built[Platform.SENSOR].by_key()
    assert "emergency" not in built[Platform.SWITCH].by_key()
    assert "emergency" in built[Platform.BINARY_SENSOR].by_key()
