# Supported devices

This page lists the Loxone control types and the Home Assistant entities they become.

| Status | Meaning |
|---|---|
| ✅ Supported | Works as described by the Loxone documentation |
| 🟡 Partial | Works for the common use cases; some functions are missing (see Notes) |
| ❌ Not supported | No entity is created |

If your control is missing or only partly supported, please open a [feature request](https://github.com/JoDehli/PyLoxone/issues).

## Lighting

| Loxone control | Home Assistant | Status | Notes |
|---|---|---|---|
| `LightControllerV2` | `light`, `switch` | 🟡 Partial | Moods are exposed as light effects. An exact mood name takes precedence over a comma-separated list of moods. Supports master brightness (also for a controller with a single dimmer circuit, where Loxone adds no master). Sub-controls (dimmers, color pickers, switches) are created but **disabled by default**. Favorite and additional moods are not used. Presence detection can be switched with the `loxone.set_presence_detection` action; the attribute `presence` holds the current bits (value 2: switched on). |
| `Dimmer`, `EIBDimmer` | `light` | ✅ Supported | |
| `ColorPickerV2` | `light` | 🟡 Partial | HSV and color temperature work as a sub-control. Sequences and favorites are missing. The old `ColorPicker` is not supported. |
| `LightController` (V1) | – | ❌ Not supported | |

## Blinds, windows and gates

| Loxone control | Home Assistant | Status | Notes |
|---|---|---|---|
| `Jalousie` | `cover` | ✅ Supported | Can also be moved step by step with the `loxone.step_cover` action. |
| `Window` | `cover` | ✅ Supported | Includes the partially open (ventilation) position as the `loxone.window_slightly_open` service. Can also be moved step by step with the `loxone.step_cover` action. |
| `Gate` | `cover` | ✅ Supported | The attributes `prevent_open` and `prevent_close` show whether opening or closing is blocked in Loxone. The action `loxone.gate_partially_open` moves the gate to its partially open position (Miniserver 14.2.6.12 or newer). |
| `WindowMonitor` | `binary_sensor`, `sensor` | ✅ Supported | |

## Switches and inputs

| Loxone control | Home Assistant | Status | Notes |
|---|---|---|---|
| `Switch` | `switch` | ✅ Supported | |
| `TimedSwitch` | `switch` | ✅ Supported | Turning on starts the countdown. If it is already on, a stairwell light switch restarts the countdown and a comfort switch stays as it is. |
| `Pushbutton` | `button` | ✅ Supported | Buttons are stateless, see [Known limitations](known-limitations.md). |
| `Slider` | `number` | ✅ Supported | |
| `ValueSelector` | `number` | ✅ Supported | |
| `TextInput` | `text`, `sensor` | ✅ Supported | |
| `Radio` | `select` | ✅ Supported | A locked radio block rejects selections. "All off" is only offered if it has a name in Loxone Config. |

## Sensors

| Loxone control | Home Assistant | Status | Notes |
|---|---|---|---|
| `InfoOnlyAnalog` | `sensor` | ✅ Supported | Device class is detected from the unit, or set with [your own keywords](sensor-device-classes.md#own-keywords). |
| `InfoOnlyDigital` | `binary_sensor` | ✅ Supported | Shows `unknown` until the first value arrives. |
| `InfoOnlyText` | `sensor` | ✅ Supported | Also text memory flags once "Use" is ticked in Loxone Config. Texts without a real name (like "-") that belong to a system scheme are called "*scheme name* *position*"; this also applies to `TextState`. They are grouped under the scheme and disabled by default. |
| `TextState` | `sensor` | ✅ Supported | Read-only. State is limited to 255 characters; the full text is in the `text` attribute. |
| `Meter` | `sensor` | ✅ Supported | |
| `PresenceDetector` | `binary_sensor` | ✅ Supported | |
| `SmokeAlarm` | `binary_sensor` | ✅ Supported | Read-only; mute and confirm commands are not available. |

## Climate and ventilation

| Loxone control | Home Assistant | Status | Notes |
|---|---|---|---|
| `IRoomControllerV2` | `climate`, `switch`, `sensor` | 🟡 Partial | A fixed temperature for a chosen time is available as the `loxone.set_temporary_temperature` service. The comfort, economy offset and protection temperatures are read-only attributes, and so are the [effective target, temporary offsets, window state and active overrides](sensors.md#room-controller-diagnostics). |
| `IRoomController` | `climate` | 🟡 Partial | Timer commands are missing. |
| `AcControl` | `climate` | 🟡 Partial | |
| `ClimateController`, `ClimateControllerUS` | `sensor` | 🟡 Partial | Linked-room demand counts. [Stage, status, demand percentages and switch-on threshold](sensors.md#heating-diagnostics) are exposed on both types when reported, and so are operating mode, outdoor temperature limits and linked room controllers. The actions `loxone.set_climate_controller_mode` and `loxone.set_outdoor_temperature_limits` change them. Service mode, emergency heating and timers are read-only. |
| `Ventilation` | `fan` | 🟡 Partial | Speed and presets. The presets are the modes of the Loxone block; speed and preset apply for one hour. The additional preset `Auto` returns to automatic mode. When the fan is stopped and the mode is known, a plain `fan.turn_on` sets 30% for one hour in that mode. Also provides presence, humidity, air-quality and outdoor-temperature sensors. |

## Security, audio and intercom

| Loxone control | Home Assistant | Status | Notes |
|---|---|---|---|
| `Alarm` | `alarm_control_panel` | ✅ Supported | Arm night works like arm home, arm vacation like arm away; the state then shows as armed home or armed away (see [Known limitations](known-limitations.md)). |
| `AudioZoneV2` | `media_player` | 🟡 Partial | Play, pause, next, previous and volume. Text-to-speech, favorites and presence are missing. |
| `Intercom` | `switch` | 🟡 Partial | Sub-controls appear as switches; the doorbell is not visible. |
| `IntercomV2` (Gen 2) | `binary_sensor`, `switch`, `button`, `sensor`, `text` | 🟡 Partial | Experimental. Ringing, bell mute, dismiss, outputs, voice replies and diagnostics. No camera or two-way audio yet. Secured Intercoms and outputs get no entities. Output buttons are untested on hardware. See [Intercom Gen 2](intercom-gen2.md). |

## Other

| Loxone control | Home Assistant | Status | Notes |
|---|---|---|---|
| Message Center / System Status | `sensor`, repairs | ✅ Supported | See [Message Center and repairs](message-center.md) and the [blueprints](blueprints.md). |
| Miniserver firmware | `update` | ✅ Supported | Notification only, no install; disabled by default. See [Miniserver firmware update](setup.md#miniserver-firmware-update). |
| `AlarmChain`, `AlarmClock` | – | ❌ Not supported | |

## Energy

| Loxone control | Home Assistant | Status | Notes |
|---|---|---|---|
| `Wallbox2` (Wallbox Gen. 2) | `switch`, `select`, `number`, `binary_sensor` | ✅ Supported | Charging allow switch, charging mode, manual charging limit in kW, and connected / charging / load shedding / phase switching sensors. The kW range was verified on an 11 kW Wallbox Gen. 2 only. |
| `LoadManager` (Load Manager) | `sensor`, `binary_sensor` | ✅ Supported | Read-only. Current (or average, in the peak modes), available, maximum and maximum technical power in kW, named after the configured mode like in the Loxone app, the number of locked loads (with their names as an attribute), maximum power exceeded, and per load: locked and active (loads with a status input). Undocumented states (available peak power, reduced analog loads) are disabled by default. |
| `EFM`, `EnergyFlowMonitor` (Energy Flow Monitor) | `sensor` | 🟡 Partial | Read-only. Grid power: positive while drawing from the grid, negative while exporting. Attributes: grid, production and storage power (storage positive while discharging) in the unit `power_unit`, prices, CO2 factor and `nodes`, the meters and groups with the live value of each top-level node. The attributes are not recorded in the history. The action [`loxone.get_energy_flow`](advanced.md#values-of-an-energy-flow-monitor) returns the values inside groups, the storage level and the totals per day, week, month and year. |

## Timers, central objects and other blocks

| Loxone control | Home Assistant | Status | Notes |
|---|---|---|---|
| `CentralLightController` | `light` | 🟡 Partial | One light that switches all member controllers, on if any of them is on. The attribute `members` lists the members and their state. |
| `Daytimer` (Schedule) | `sensor` | 🟡 Partial | The sensor shows the output, with the mode and the end of a running override as attributes. [Actions](sensors.md#schedule-daytimer) override the output, confirm an entry that needs activation or change the schedule. Operating modes cannot be added or removed. |

!!! tip "Unsupported control?"
    You can still send commands to any control with the websocket direct command service. See [Advanced usage](advanced.md).
