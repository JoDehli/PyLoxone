"""CarCharger (Wallbox Gen. 1) against the structure file 17.3."""

from homeassistant.const import Platform

from tests.spec_helpers import build, make_control, push

UUID = "aa000000-0000-0000-ffff000000000007"
STATES = ["status", "charging", "connected", "chargingFinished", "power", "energySession", "limitMode",
          "currentLimit", "minLimit", "maxLimit", "chargeDuration"]
CONTROL = make_control("CarCharger", UUID, STATES, name="Wallbox")


async def test_states():
    sensors = build(Platform.SENSOR, CONTROL).by_key()
    binary = build(Platform.BINARY_SENSOR, CONTROL).by_key()
    select = build(Platform.SELECT, CONTROL)[0]
    await push([*sensors.values(), *binary.values(), select], status=2, charging=1, connected=1,
               chargingFinished=0, power=7.4, energySession=12.5, limitMode=1, chargeDuration=3600)
    assert sensors[""].native_value == "online"
    assert sensors["power"].native_value == 7.4
    assert sensors["energy-session"].native_value == 12.5
    assert binary["connected"].is_on is True
    assert binary["charging"].is_on is True
    assert binary["finished"].is_on is False
    assert select.current_option == "Manual"


async def test_limit_follows_min_and_max():
    numbers = build(Platform.NUMBER, CONTROL)
    (limit,) = numbers
    await push([limit], minLimit=1.4, maxLimit=11, currentLimit=6)
    assert (limit.native_min_value, limit.native_max_value, limit.native_value) == (1.4, 11, 6)
    await limit.async_set_native_value(7.5)
    assert numbers.sent == ["limit/7.5"]


async def test_commands():
    switches = build(Platform.SWITCH, CONTROL)
    await switches[0].async_turn_on()
    await switches[0].async_turn_off()
    selects = build(Platform.SELECT, CONTROL)
    await selects[0].async_select_option("Automatic")
    assert switches.sent == ["charge/on", "charge/off"]
    assert selects.sent == ["limitMode/2"]


BMW = make_control("CarCharger", UUID, [*STATES, "showLoadManagement", "profiles", "currentProfile"],
                   details={"chargerType": 1, "limitAllowed": False}, name="BMW Wallbox")


async def test_details_and_load_management():
    sensors = build(Platform.SENSOR, BMW).by_key()
    await push([sensors[""]], status=2)
    assert sensors[""].extra_state_attributes["charger_type"] == "bmw"
    assert sensors[""].extra_state_attributes["limit_allowed"] is False
    binary = build(Platform.BINARY_SENSOR, BMW).by_key()
    await push([binary["load-management"]], showLoadManagement=1)
    assert binary["load-management"].is_on is True


def test_automatic_needs_the_limit_input():
    selects = build(Platform.SELECT, BMW).by_key()
    assert selects["limit-mode"].options == ["Maximum", "Manual"]
    assert build(Platform.SELECT, CONTROL).by_key()["limit-mode"].options == ["Maximum", "Manual", "Automatic"]


async def test_bmw_profiles():
    selects = build(Platform.SELECT, BMW)
    profile = selects.by_key()["profile"]
    assert profile.options == ["Profile 1", "Profile 2"]
    await push([profile], profiles="Home|Work", currentProfile=1)
    assert profile.options == ["Home", "Work"]
    assert profile.current_option == "Work"
    await profile.async_select_option("Home")
    assert selects.sent == ["profile/0"]


def test_no_profile_on_a_keba():
    keba = make_control("CarCharger", UUID, [*STATES, "currentProfile"], details={"chargerType": 0})
    assert "profile" not in build(Platform.SELECT, keba).by_key()
