# Supported devices

This page lists the Loxone control types and the Home Assistant entities they become.

| Status | Meaning |
|---|---|
| ✅ Supported | Works as described by the Loxone documentation |
| 🟡 Partial | Works for the common use cases; some functions are missing (see Notes) |
| ❌ Not supported | No entity is created |

Devices that report whether they are online have a diagnostic binary sensor **Online** (connectivity) on their device: blinds (`Jalousie`), the Steak thermometer, the Touch Nightlight of an alarm clock (**Nightlight online**), the Music Server and Audioserver zones (**Music Server online** / **Audioserver online**, and **Client online**), the Wallbox (`CarCharger`), the pool controller, Fronius, the NFC Code Touch and the Intercom. It is unknown while the device reports no state (e.g. no device connected).

If your control is missing or only partly supported, please open a [feature request](https://github.com/JoDehli/PyLoxone/issues).

## Lighting

| Loxone control | Home Assistant | Status | Notes |
|---|---|---|---|
| `LightControllerV2` | `light`, `switch`, `select`, `sensor`, `button` | 🟡 Partial | Moods are exposed as light effects, plus master brightness (also for a controller with a single dimmer circuit, where Loxone adds no master). On the controller's device: the master sub-components as lights **Master brightness** and **Master color** (enabled), the select **Mood**, the sensor **Active moods** ("Manual" when none is active), the buttons **Next mood** and **Previous mood**, and the diagnostic sensor **Daylight** (sunrise to sunset, or the custom time). Sub-controls (dimmers, color pickers, switches) are created but **disabled by default**; each light circuit is its own device (with its Loxone type) below the light controller. Presence detection can be switched with the `loxone.set_presence_detection` action; the attribute `presence` holds the current bits (value 2: switched on). Mood actions also: `loxone.move_mood` with `list` favorite or additional, `loxone.set_mood_id`, `loxone.set_mood_short_name`. |
| `Dimmer`, `EIBDimmer` | `light`, `number`, `sensor` | ✅ Supported | A dimmable light with the attributes `position`, `min`, `max` and `step`. Every dimmer, also a circuit of a light controller, gets the number **Position** (0–100 %) and the diagnostic sensors **Position**, **Minimum position**, **Maximum position** and **Step** on its device; the Miniserver keeps the position between the minimum and maximum. For a light controller circuit they are disabled by default like the circuit's light (option *generate light controller sub-controls*). The master brightness of a light controller gets them too, enabled, on the controller's device (**Master brightness Position** …). |
| `ColorPickerV2` | `light` | 🟡 Partial | HSV and color temperature work as a sub-control. Sequences and favorites are missing. The old `ColorPicker` is listed with the V1 lighting controller. Actions `loxone.set_favorite_sequence` and `loxone.set_daylight_type` (direct or indirect). |
| `LightController` (V1) | – | ❌ Not supported | |

## Blinds, windows and gates

| Loxone control | Home Assistant | Status | Notes |
|---|---|---|---|
| `Jalousie` | `cover`, `button`, `switch`, `binary_sensor`, `sensor` | ✅ Supported | What is shown depends on the block's configuration. **Animation**: blinds and shutters get the buttons **Full up** / **Full down**; a curtain on both sides **Fully open** / **Fully close**; a curtain on one side **Full left** / **Full right** (it opens towards its side; attribute `open_direction`). Only blinds have slats (tilt, **Shade**, **Target slat position**). **Automatic blinds** get the switch **Automatic** and **Automatic allowed**. A roof window shading is a `shade`. All: **Stop**, **Locked**, **Safety shutdown**, **Info** (what caused the lock or the safety shutdown), **Target position** and the **Device state**; the cover has the attributes `locked`, `safety_active` and `locked_reason`. Can also be moved step by step with the `loxone.step_cover` action. The end position adjustment (expert mode) is not supported. Expert entities, disabled by default: the switch **End position adjustment** with **Adjust up** / **Adjust down**, and diagnostic sensors of the configuration mode. Action `loxone.set_position_and_tilt` sets the position and the slats in one command. |
| `Window` | `cover` | ✅ Supported | Includes the partially open (ventilation) position as the `loxone.window_slightly_open` service. Can also be moved step by step with the `loxone.step_cover` action. |
| `Gate` | `cover`, `binary_sensor`, `button` | ✅ Supported | Also the binary sensors **Opening prevented** and **Closing prevented**, and the buttons **Force open**, **Force close** and **Partially open**. |
| `WindowMonitor` | `binary_sensor`, `sensor` | ✅ Supported | The monitor's own sensor is on while one of its windows or doors is open or tilted; the attribute `windows` gives the state of each (closed, tilted, open, locked, unlocked), `open_windows` the open ones. Every window and door is a device connected to the monitor, with a window sensor and a **State** sensor; a window in several monitors (a room and a central one) sits below the first. A window that is a Loxone control of its own (e.g. a digital input) keeps that control's device. Counters of open, tilted, closed, locked, unlocked and offline windows. |

## Switches and inputs

| Loxone control | Home Assistant | Status | Notes |
|---|---|---|---|
| `Switch` | `switch`, `binary_sensor` | ✅ Supported | The diagnostic binary sensor **Locked on** (and the attribute `locked_on`) shows when logic keeps the switch on. |
| `TimedSwitch` | `switch` | ✅ Supported | Turning on sends a pulse. |
| `Pushbutton` | `button`, `binary_sensor`, `sensor` | ✅ Supported | The button itself is stateless, see [Known limitations](known-limitations.md); the binary sensor **Active** shows the current state from Loxone. Diagnostic sensor **Button type** (push button, scene or virtual input) with the other details (lockable, history) as attributes. |
| `Slider` | `number` | ✅ Supported | |
| `ValueSelector` | `number` | ✅ Supported | |
| `TextInput` | `text`, `sensor` | ✅ Supported | |
| `Radio` | `select`, `sensor`, `button` | ✅ Supported | A locked radio block rejects selections. Also the sensor **Active output** (the name of the active output) and the buttons **All off** (when the block has an all-off entry, i.e. a name for it in Loxone Config), **Next output** and **Previous output**. |

## Sensors

| Loxone control | Home Assistant | Status | Notes |
|---|---|---|---|
| `InfoOnlyAnalog` | `sensor` | ✅ Supported | Device class is detected from the unit, see [Sensors](sensors.md). |
| `InfoOnlyDigital` | `binary_sensor` | ✅ Supported | Shows `unknown` until the first value arrives. |
| `InfoOnlyText` | `sensor` | ✅ Supported | Also text memory flags once "Use" is ticked in Loxone Config. |
| `TextState` | `sensor` | ✅ Supported | Read-only. State is limited to 255 characters; the full text is in the `text` attribute. |
| `Meter` | `sensor` | ✅ Supported | A storage meter (home battery, tank) shows its level and, with a maximum set in Loxone Config, the state of charge or fill level in %. The readings of today, this week, this month and this year are sensors too, disabled by default. |
| `SmokeAlarm` | `binary_sensor`, `sensor`, `switch`, `button` | ✅ Supported | Shown as smoke, moisture (water), heat or safety alarm, after what the block monitors. On its device also: the sensors **Alarm level**, **Alarm cause**, **Alarm started**, and (diagnostic) **Next alarm level**, **Next level delay**, **Next level delay total** and **Service mode remaining**; the binary sensors **Acoustic alarm**, **Test alarm** and **Alarm signals off**; the switch **Service mode** (on without end, or off); the buttons **Mute**, **Acknowledge** and **Start test alarm**. |
| `Webpage` | `sensor` | ✅ Supported | Read-only. The state is the URL. |
| `PresenceDetector` | `binary_sensor`, `sensor`, `number`, `button` | ✅ Supported | Shown as motion (Detected / Clear), with the most tracker entries as attribute `max_entries`. Also: **Active since** (when presence started), **Active until** (when it ends), **Locked**, **Locked until** and **Lock reason** (why it is locked), and the **Overrun time** in seconds, which can be changed unless the logic sets it. Also the buttons **Presence on** / **Presence off** for the number **Presence duration** (kept in Home Assistant). |

## Climate and ventilation

| Loxone control | Home Assistant | Status | Notes |
|---|---|---|---|
| `IRoomControllerV2` | `climate`, `switch`, `sensor` | 🟡 Partial | A fixed temperature for a chosen time is available as the `loxone.set_temporary_temperature` service. The comfort, economy offset and protection temperatures are attributes, set with `loxone.set_temperature_setting`. `loxone.set_temperature_setting` also sets the shading temperatures and the comfort tolerance; `loxone.activate_presence_schedule` switches to the presence schedule. The current shading temperatures, comfort tolerance, excess-energy offset and shading output are attributes. |
| `IRoomController` | `climate` | 🟡 Partial | Timer commands are missing. Attributes also show the manual override, the override total, the error, the output stop and the temperatures. |
| `AcControl`, `ACControl` | `climate`, `sensor`, `button`, `select`, `number` | 🟡 Partial | Also named `ACControl`. On its device: sensors **Pause until**, **Pause reason**, **Pause time**, **Override until**, **Default fan speed**, **Silent mode**; buttons **Toggle**, **Cancel pause**, **Stop override**; selects **Default airflow**, **Default fan speed**, **Automatic mode fan speed**; numbers **Silent mode setting** and **Default target temperature**. Actions `loxone.ac_start_pause`, `loxone.ac_set_override` and `loxone.ac_rename`. |
| `ClimateController`, `ClimateControllerUS` | `sensor` | 🟡 Partial | Only the heating/cooling demand is exposed. |
| `Ventilation` | `fan`, `sensor`, `binary_sensor`, `number`, `button` | 🟡 Partial | Speed and the modes of the block as presets (plus Automatic), plus presence, humidity, air-quality, indoor, outdoor and target temperature, speed, ventilation reason and temperature support sensors; the speed limits with and without presence as numbers (as sensors when they are connected to logic in Loxone Config); a button to acknowledge the filter change. Also the sensor **Override until** and the diagnostic sensor **Control info** (ok, error, warning or info, with the message as attributes). |

## Security, audio and intercom

| Loxone control | Home Assistant | Status | Notes |
|---|---|---|---|
| `Alarm` | `alarm_control_panel`, `sensor`, `switch` | ✅ Supported | Arm night works like arm home, arm vacation like arm away; the state then shows as armed home or armed away (see [Known limitations](known-limitations.md)). On its device also: the sensors **Next alarm level**, **Next level at**, **Next level delay total** and **Alarm started**, and the switch **Motion detection**. |
| `AudioZoneV2` | `media_player` | 🟡 Partial | Play, pause, next, previous and volume. Text-to-speech, favorites and presence are missing. |
| `Intercom` | `switch` | 🟡 Partial | Sub-controls appear as switches; the doorbell is not visible. |
| `IntercomV2` (Gen 2) | `binary_sensor`, `switch`, `button`, `sensor`, `text`, `select`, `number` | 🟡 Partial | Experimental. Ringing, bell mute, dismiss, outputs, voice replies and diagnostics. No camera or two-way audio yet. Secured Intercoms and outputs get no entities. Output buttons are untested on hardware. See [Intercom Gen 2](intercom-gen2.md). Also: the text **Voice replies** (separated by `|`), the switch **Live video on bell**, selects for the internal and external frame rate and resolution, and the number **Bell images**. Diagnostics: **Device type**, **Serial number**, **Device name**, **Device UUID** (disabled by default), **IP address**, **Locked** (with who locked it and why), and the **Internal / External video settings** as text (disabled by default). |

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

## Timers, central objects and other blocks

| Loxone control | Home Assistant | Status | Notes |
|---|---|---|---|
| `CentralLightController` | `light` | 🟡 Partial | One light that switches all member controllers, on if any of them is on. The attribute `members` lists the members and their state. |

!!! tip "Unsupported control?"
    You can still send commands to any control with the websocket direct command service. See [Advanced usage](advanced.md).
