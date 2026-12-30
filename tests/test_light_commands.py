"""LightControllerV2 command encoding + mood state semantics.

Spec facts (Structure File, LightControllerV2, pages 95-98):
- mood playback `changeTo/{moodId}`, mood id **0 is always off**
- the ids 99 / 778 are NOT in the spec, see
  docs/IMPLEMENTED_CONTROL_TYPES_EN.md, section "LightControllerV2".
  `changeTo/99` is nevertheless the plain turn-on command (#539).
"""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

from custom_components.loxone.lights.lightcontroller import LoxoneLightControllerV2
from homeassistant.components.light import ATTR_BRIGHTNESS, ColorMode
from homeassistant.const import STATE_UNKNOWN


def _controller(moodlist=None, active_moods=None) -> tuple:
    sent: list = []
    controller = LoxoneLightControllerV2.__new__(LoxoneLightControllerV2)
    controller.hass = SimpleNamespace(
        bus=SimpleNamespace(
            fire=lambda domain, data: sent.append(data["value"]),
            async_fire=lambda domain, data: sent.append(data["value"]),
        )
    )
    controller.uuidAction = "lc-uuid"
    controller.name = "Licht"
    controller.states = {}
    controller._moodlist = moodlist if moodlist is not None else []
    controller._additional_moodlist = []
    controller._active_moods = active_moods if active_moods is not None else []
    controller._master_position_loxone = None
    controller._attr_state = STATE_UNKNOWN
    controller._attr_is_on = STATE_UNKNOWN
    controller._attr_available = False
    controller._attr_brightness = None
    controller._master_value = None
    controller._master_value_uuid = None
    controller._master_position_uuid = None
    controller._master_min_uuid = None
    controller._master_max_uuid = None
    controller._master_min = None
    controller._master_max = None
    controller._sub_controls = {}
    controller._uuid_dict = {}
    controller._circuit_state_uuids = {}
    controller._circuit_states = {}
    controller.schedule_update_ha_state = lambda: None
    controller.async_schedule_update_ha_state = lambda: None
    return controller, sent


# --- is_on semantics --------------------------------------------------------


def test_event_empty_active_moods_without_any_state_is_on():
    """Manual mood without a master dimmer and without any received
    circuit state: <= 0.9.24 reported on - entering the manual mood
    means the circuits were touched (JoDehli/PyLoxone#536). It must not
    fall back to a never-seen master position (stays None -> "off")."""
    controller, sent = _controller()
    controller.states = {"activeMoods": "uuid-activemoods"}

    asyncio.run(controller.event_handler(SimpleNamespace(data={"uuid-activemoods": "[]"})))

    assert controller._attr_is_on is True


def test_event_spec_off_mood_0_is_off():
    """The spec declares mood id 0 as *always off* - previously only the
    runtime id 778 switched the entity off, so [0] kept it 'on'."""
    controller, sent = _controller()
    controller.states = {"activeMoods": "uuid-activemoods"}

    asyncio.run(controller.event_handler(SimpleNamespace(data={"uuid-activemoods": "[0]"})))

    assert controller._attr_is_on is False


def test_event_778_runtime_off_id_is_off():
    """Regression: the observed runtime off id stays handled as off until
    empirically verified otherwise."""
    controller, sent = _controller()
    controller.states = {"activeMoods": "uuid-activemoods"}

    asyncio.run(controller.event_handler(SimpleNamespace(data={"uuid-activemoods": "[778]"})))

    assert controller._attr_is_on is False


def test_event_real_mood_is_on():
    controller, sent = _controller()
    controller.states = {"activeMoods": "uuid-activemoods"}

    asyncio.run(controller.event_handler(SimpleNamespace(data={"uuid-activemoods": "[3]"})))

    assert controller._attr_is_on is True


def test_event_mixed_off_and_real_mood_is_on():
    controller, sent = _controller()
    controller.states = {"activeMoods": "uuid-activemoods"}

    asyncio.run(controller.event_handler(SimpleNamespace(data={"uuid-activemoods": "[0, 3]"})))

    assert controller._attr_is_on is True


# --- turn_on/turn_off command encoding ---------------------------------------


def test_turn_on_without_kwargs_sends_change_to_99():
    """Regression for JoDehli/PyLoxone#539: 0.10.2 replaced `changeTo/99`
    with `changeTo/<first mood of moodList>` and the controller stayed
    dark. The id is not in the spec, but it is the command that switched
    the controller on in every release from 2023 up to 0.10.1."""
    controller, sent = _controller(
        moodlist=[{"id": 3, "name": "Eins"}, {"id": 5, "name": "Zwei"}]
    )
    controller._attr_is_on = False

    asyncio.run(controller.async_turn_on())

    assert sent == ["changeTo/99"]


def test_turn_on_without_kwargs_does_not_depend_on_the_mood_list():
    controller, sent = _controller(moodlist=[])
    controller._attr_is_on = False

    asyncio.run(controller.async_turn_on())

    assert sent == ["changeTo/99"]


def test_turn_on_without_kwargs_while_on_is_a_noop():
    controller, sent = _controller(
        moodlist=[{"id": 3, "name": "Eins"}]
    )
    controller._attr_is_on = True

    asyncio.run(controller.async_turn_on())

    assert sent == []


def test_turn_off_sends_spec_change_to_0():
    controller, sent = _controller()

    asyncio.run(controller.async_turn_off())

    assert sent == ["changeTo/0"]


def _manual_controller(position_uuid="uuid-master"):
    controller, sent = _controller()
    controller.states = {"activeMoods": "uuid-activemoods"}
    controller._master_position_uuid = position_uuid
    return controller


def test_manual_mode_with_lit_master_is_on():
    """Moving the master directly clears activeMoods ("Stimmung Manuell"),
    the circuits stay lit - empty mood list must follow the master value."""
    controller = _manual_controller()

    asyncio.run(controller.event_handler(SimpleNamespace(data={
        "uuid-master": 57.0, "uuid-activemoods": "[]",
    })))

    assert controller._attr_is_on is True


def test_manual_mode_with_master_at_zero_is_off():
    controller = _manual_controller()

    asyncio.run(controller.event_handler(SimpleNamespace(data={
        "uuid-master": 0.0, "uuid-activemoods": "[]",
    })))

    assert controller._attr_is_on is False


def test_master_position_change_alone_switches_manual_mode_off():
    controller = _manual_controller()
    asyncio.run(controller.event_handler(SimpleNamespace(data={
        "uuid-master": 57.0, "uuid-activemoods": "[]",
    })))

    asyncio.run(controller.event_handler(SimpleNamespace(data={"uuid-master": 0.0})))

    assert controller._attr_is_on is False


# --- manual mood via push button (#536): the per-circuit subcontrol
# --- states (Switch "active", Dimmer "position") decide ------------------


def _circuit_controller():
    """Manual-mode controller with one Switch and one Dimmer circuit."""
    controller = _manual_controller()
    controller._circuit_state_uuids = {
        "uuid-circuit-switch-active": "active",
        "uuid-circuit-dimmer-position": "position",
    }
    return controller


def test_pushbutton_switched_circuit_in_manual_mode_is_on():
    """Regression for JoDehli/PyLoxone#536: a push button on the
    controller's input enters the manual mood (activeMoods = []) with a
    lit Switch circuit - without a master dimmer the entity showed off."""
    controller = _circuit_controller()

    asyncio.run(controller.event_handler(SimpleNamespace(data={
        "uuid-activemoods": "[]",
        "uuid-circuit-switch-active": 1.0,
    })))

    assert controller._attr_is_on is True


def test_manual_mode_with_all_circuits_off_is_off():
    controller = _circuit_controller()

    asyncio.run(controller.event_handler(SimpleNamespace(data={
        "uuid-activemoods": "[]",
        "uuid-circuit-switch-active": 0.0,
        "uuid-circuit-dimmer-position": 0.0,
    })))

    assert controller._attr_is_on is False


def test_manual_mode_with_lit_dimmer_circuit_is_on():
    controller = _circuit_controller()

    asyncio.run(controller.event_handler(SimpleNamespace(data={
        "uuid-activemoods": "[]",
        "uuid-circuit-switch-active": 0.0,
        "uuid-circuit-dimmer-position": 42.0,
    })))

    assert controller._attr_is_on is True


def test_circuit_event_in_mood_mode_only_updates_the_state():
    """Subcontrol state events outside the manual mood must not flip
    is_on - the active moods decide."""
    controller = _circuit_controller()
    controller.states = {"activeMoods": "uuid-activemoods"}

    asyncio.run(controller.event_handler(SimpleNamespace(data={
        "uuid-activemoods": "[3]",
        "uuid-circuit-switch-active": 0.0,
    })))

    assert controller._attr_is_on is True


# --- init: collect the per-circuit subcontrol state uuids ----------------


def test_init_collects_circuit_state_uuids_and_skips_master():
    """The master value keeps its dedicated handling (#e43301f); only the
    real circuits (Switch "active", Dimmer "position") are tracked for
    the manual mood (#536)."""
    controller = LoxoneLightControllerV2(
        uuidAction="lc-uuid",
        name="Licht",
        states={"activeMoods": "uuid-activemoods"},
        room="", cat="", details={},
        async_add_devices=lambda *args, **kwargs: None,
        subControls={
            "lc-uuid/masterValue": {
                "uuidAction": "lc-uuid/masterValue",
                "name": "Master", "type": "Dimmer",
                "states": {"position": "uuid-master-pos", "min": "uuid-min", "max": "uuid-max"},
            },
            "lc-uuid/1": {
                "name": "Kreis 1", "type": "Switch",
                "states": {"active": "uuid-circuit-1-active"},
            },
            "lc-uuid/2": {
                "name": "Kreis 2", "type": "Dimmer",
                "states": {"active": "uuid-circuit-2-active", "position": "uuid-circuit-2-pos"},
            },
        },
    )

    assert controller._circuit_state_uuids == {
        "uuid-circuit-1-active": "active",
        "uuid-circuit-2-active": "active",
        "uuid-circuit-2-pos": "position",
    }
    assert controller._master_value_uuid == "lc-uuid/masterValue"


# --- single circuit: the circuit is the master brightness -----------------


def _single_circuit_controller(circuit_type="Dimmer", extra=None):
    sub_controls = {
        "lc-uuid/AI1": {
            "uuidAction": "lc-uuid/AI1",
            "name": "Taklamper", "type": circuit_type,
            "states": {"position": "uuid-c1-pos", "min": "uuid-c1-min", "max": "uuid-c1-max"},
        },
    }
    sub_controls.update(extra or {})
    return LoxoneLightControllerV2(
        uuidAction="lc-uuid",
        name="Gang",
        states={"activeMoods": "uuid-activemoods"},
        room="", cat="", details={},
        async_add_devices=lambda *args, **kwargs: None,
        subControls=sub_controls,
    )


def test_single_dimmer_circuit_becomes_the_master_brightness():
    """The Miniserver adds no masterValue to a controller with only one
    circuit; that dimmer circuit then carries the master brightness."""
    controller = _single_circuit_controller()

    assert controller._master_value_uuid == "lc-uuid/AI1"
    assert controller._master_position_uuid == "uuid-c1-pos"
    assert controller._master_min_uuid == "uuid-c1-min"
    assert controller._master_max_uuid == "uuid-c1-max"
    assert controller._attr_supported_color_modes == {ColorMode.BRIGHTNESS}


def test_single_dimmer_circuit_brightness_command_goes_to_the_circuit():
    controller = _single_circuit_controller()
    sent = []
    controller.hass = SimpleNamespace(
        bus=SimpleNamespace(async_fire=lambda domain, data: sent.append(data))
    )
    controller.async_schedule_update_ha_state = lambda: None

    asyncio.run(controller.async_turn_on(**{ATTR_BRIGHTNESS: 255}))

    assert sent == [{"uuid": "lc-uuid/AI1", "value": 100}]


def test_single_switch_circuit_stays_on_off():
    controller = _single_circuit_controller(circuit_type="Switch")

    assert controller._master_value_uuid is None
    assert controller._attr_supported_color_modes == {ColorMode.ONOFF}


def test_two_circuits_without_master_get_no_brightness():
    controller = _single_circuit_controller(
        extra={"lc-uuid/AI2": {"name": "Kreis 2", "type": "Dimmer", "states": {}}}
    )

    assert controller._master_value_uuid is None


def test_master_color_is_not_counted_as_a_circuit():
    controller = _single_circuit_controller(
        extra={"lc-uuid/masterColor": {"name": "Master color", "type": "ColorPickerV2", "states": {}}}
    )

    assert controller._master_value_uuid == "lc-uuid/AI1"


def test_exact_mood_name_takes_precedence_over_a_list():
    controller, sent = _controller([
        {"id": 7, "name": "Evening, warm"}, {"id": 1, "name": "Evening"}, {"id": 2, "name": "warm"},
    ])
    asyncio.run(controller.async_turn_on(effect="Evening, warm"))
    assert sent == ["changeTo/7"]


def test_multiple_moods_are_resolved_before_sending():
    controller, sent = _controller([{"id": 0, "name": "Off"}, {"id": 2, "name": "Reading"}])
    asyncio.run(controller.async_turn_on(effect="Off, Reading"))
    assert sent == ["changeTo/0", "addMood/2"]
    sent.clear()
    asyncio.run(controller.async_turn_on(effect="Reading, Missing"))
    asyncio.run(controller.async_turn_on(effect="Missing,Other"))
    assert sent == []
