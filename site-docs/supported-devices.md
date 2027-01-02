# Supported devices

This page lists every Loxone control type and the Home Assistant entities it becomes, based on Loxone's structure file 17.3. Look for the name of the block in Loxone Config or for the control type; diagnostics and logs use the control type.

| Status | Meaning |
|---|---|
| ✅ Supported | Everyday use works completely; at most minor functions are missing (see Notes) |
| 🟡 Partial | Works, but something you would expect in everyday use is missing (see Notes) |
| ❌ Not supported | No entity is created |

If your control is missing or only partly supported, please open a [feature request](https://github.com/JoDehli/PyLoxone/issues). The open [pull requests](https://github.com/JoDehli/PyLoxone/pulls) show what is being worked on.

!!! tip "Unsupported control?"
    You can still send commands to any control with the websocket direct command service. See [Advanced usage](advanced.md).

## Lighting

| Block in Loxone Config | Control type | Home Assistant | Status | Notes |
|---|---|---|---|---|
| Lighting Controller | `LightControllerV2` | `light`, `switch` | 🟡 Partial | Moods are exposed as light effects. An exact mood name takes precedence over a comma-separated list of moods. Supports master brightness (also for a controller with a single dimmer circuit, where Loxone adds no master). Moods can also be created, renamed, sorted and deleted with actions such as `loxone.create_mood`. Sub-controls (dimmers, color pickers, switches) are created but **disabled by default**. Presence detection can be switched with the `loxone.set_presence_detection` action; the attribute `presence` holds the current bits (value 2: switched on). Missing: reading the favorite colors. |
| Color circuit of a Lighting Controller | `ColorPickerV2` | `light` | 🟡 Partial | HSV and color temperature work as a sub-control. Color sequences, daylight and favorite colors can be set with actions on the light controller (`loxone.set_color_sequence`, `loxone.start_daylight`, `loxone.set_favorite_color`). `loxone.set_daylight_config` sets the times of the daylight for the whole controller and, where the attribute `daylight_config` has `minTemp` and `maxTemp`, its color temperatures. In the attributes `circuits` and `master_color` of the light controller, `sequence_index` is 0 or higher while a color sequence runs. Missing: reading the favorite colors. |
| Dimmer | `Dimmer`, `EIBDimmer` | `light` | ✅ Supported | Brightness follows the dimmer's min/max range, as in the Loxone app (position 7 of 0–10 is 70 %). The same applies to the master brightness of a light controller. |
| Central object for lighting | `CentralLightController` | `light` | 🟡 Partial | One light that switches all member controllers, on if any of them is on. The attribute `members` lists the members and their state. Missing: setting moods for all members. |
| Lighting controller, Hotel lighting controller (older generation) | `LightController` | – | ❌ Not supported | |
| Part of the older lighting controller | `ColorPicker` | – | ❌ Not supported | |
| RGB lighting controller | `LightsceneRGB` | – | ❌ Not supported | |

## Blinds, windows and gates

| Block in Loxone Config | Control type | Home Assistant | Status | Notes |
|---|---|---|---|---|
| Blinds, Automatic blinds, Roof Window Shading | `Jalousie` | `cover` | ✅ Supported | Can also be moved step by step with the `loxone.step_cover` action. Sun automation and shading are available as actions. Automatic blinds show in their attributes whether they are locked (`locked`, `locked_reason`), in the safety shutdown (`safety_active`, `safety_reason`: `wind` or `door_window`), allowed to use the automatic (`automatic_allowed`) and online (`device_online`). Missing: position and slats in one command. |
| Window | `Window` | `cover` | ✅ Supported | Includes the partially open (ventilation) position as the `loxone.window_slightly_open` service. Can also be moved step by step with the `loxone.step_cover` action. |
| Gate | `Gate` | `cover` | ✅ Supported | The attributes `prevent_open` and `prevent_close` show whether opening or closing is blocked in Loxone. The action `loxone.gate_partially_open` moves the gate to its partially open position (Miniserver 14.2.6.12 or newer). |
| Window and Door Monitor | `WindowMonitor` | `binary_sensor`, `sensor` | ✅ Supported | |
| Central objects for blinds, windows and gates | `CentralJalousie`, `CentralWindow`, `CentralGate` | `cover` | 🟡 Partial | One cover that opens, closes and stops all members. It is closed if all members are closed; its position is their average. The attribute `members` lists the members and their position. For blinds, the actions for shading and sun automation work on all members. Members that need a visualization password are not supported. Not tested on a real Miniserver yet. |

## Switches and inputs

| Block in Loxone Config | Control type | Home Assistant | Status | Notes |
|---|---|---|---|---|
| Virtual input (switch), Push button | `Switch` | `switch` | ✅ Supported | |
| Stairwell light switch, Comfort switch | `TimedSwitch` | `switch` | ✅ Supported | Turning on starts the countdown. If it is already on, a stairwell light switch restarts the countdown and a comfort switch stays as it is. Missing: switching on permanently. |
| Virtual input (pushbutton), Push button, Scene | `Pushbutton` | `button` | ✅ Supported | Buttons are stateless, see [Known limitations](known-limitations.md). |
| Virtual input (slider) | `Slider` | `number` | ✅ Supported | |
| Push-button +/- | `ValueSelector` | `number` | ✅ Supported | |
| Virtual text input | `TextInput` | `text`, `sensor` | ✅ Supported | |
| Radio buttons | `Radio` | `select` | ✅ Supported | A locked radio block rejects selections. "All off" is only offered if it has a name in Loxone Config. |
| Virtual input (up-down or left-right buttons), digital | `UpDownDigital`, `LeftRightDigital` | `button` | ✅ Supported | Two buttons, each sends a pulse. To hold an output on, send `UpOn` and `UpOff` (up or right) or `DownOn` and `DownOff` (down or left) with the [websocket command action](advanced.md#websocket-direct-command-service). Not tested on a real Miniserver yet. |
| Virtual input (up-down or left-right buttons), analog | `UpDownAnalog`, `LeftRightAnalog` | `number` | ✅ Supported | Not tested on a real Miniserver yet. |
| Sequential Controller | `Sequential` | `select` | ✅ Supported | The options are the sequences and "Off", which stops the running one. Not tested on a real Miniserver yet. |

## Sensors

| Block in Loxone Config | Control type | Home Assistant | Status | Notes |
|---|---|---|---|---|
| Virtual state (analog) | `InfoOnlyAnalog` | `sensor` | ✅ Supported | Device class is detected from the unit, or set with [your own keywords](sensor-device-classes.md#own-keywords). |
| Virtual state (digital) | `InfoOnlyDigital` | `binary_sensor` | ✅ Supported | Shows `unknown` until the first value arrives. [Door and window contacts](sensors.md#door-and-window-contacts) that send 1 when closed can be inverted. |
| Virtual state (text) | `InfoOnlyText` | `sensor` | ✅ Supported | Also text memory flags once "Use" is ticked in Loxone Config. Texts without a real name (like "-") that belong to a system scheme are called "*scheme name* *position*"; this also applies to `TextState`. They are grouped under the scheme and disabled by default. |
| Status | `TextState` | `sensor` | ✅ Supported | Read-only. State is limited to 255 characters; the full text is in the `text` attribute. |
| Utility meter | `Meter` | `sensor` | ✅ Supported | Current value, total, returned total and storage level, as far as the meter has them. Missing: Loxone's own values per day, week, month and year, and resetting the meter. |
| Presence detector | `PresenceDetector` | `binary_sensor` | ✅ Supported | The attributes show since and until when presence is active, whether the detector is locked, why and until when, and the overrun time in seconds. Can be [turned on or off for a time](advanced.md#presence-on-or-off-for-a-time). |
| Central object for presence | `CentralPresence` | – | ❌ Not supported | |
| Status Monitor | `StatusMonitor` | `sensor` | ✅ Supported | The sensor shows the most important current status, with the number of inputs per status and all inputs [as attributes](sensors.md#status-monitor). Not tested on a real Miniserver yet. |
| Tracker | `Tracker` | – | ❌ Not supported | |

## Climate and ventilation

| Block in Loxone Config | Control type | Home Assistant | Status | Notes |
|---|---|---|---|---|
| Intelligent room controller V2 | `IRoomControllerV2` | `climate`, `switch`, `sensor` | 🟡 Partial | A fixed temperature for a chosen time is available as the `loxone.set_temporary_temperature` service. The comfort, economy offset and protection temperatures are read-only attributes, and so are the [effective target, temporary offsets, window state and active overrides](sensors.md#room-controller-diagnostics). Temperatures, operating mode and the [schedule](setup.md#heating-and-cooling-schedule) can be changed with actions. Missing: shading temperatures, comfort tolerance, outdoor temperature limits, and fan and airflow of a connected AC unit. |
| Intelligent room controller (older generation) | `IRoomController` | `climate` | 🟡 Partial | Missing: timer, error and stop state. |
| AC Control | `AcControl` | `climate` | 🟡 Partial | Mode, target temperature, fan speed and airflow direction. Not tested on a real unit. Missing: pause and its reason, timed override, silent mode and the temperature limits of the unit. |
| ClimateController, HVAC Controller | `ClimateController`, `ClimateControllerUS` | `sensor` | 🟡 Partial | Linked-room demand counts. [Stage, status, demand percentages and switch-on threshold](sensors.md#heating-diagnostics) are exposed on both types when reported, and so are operating mode, outdoor temperature limits and linked room controllers. The actions `loxone.set_climate_controller_mode` and `loxone.set_outdoor_temperature_limits` change them, and the mode can be [changed for a limited time](sensors.md#heating-diagnostics). Service mode, emergency heating and the other timers are read-only. |
| Ventilation | `Ventilation` | `fan`, `binary_sensor`, `sensor` | 🟡 Partial | Speed and presets. The presets are the modes of the Loxone block; speed and preset apply for one hour, or for a [time of your choice](advanced.md#ventilation). The additional preset `Auto` returns to automatic mode. When the fan is stopped and the mode is known, a plain `fan.turn_on` sets 30% for one hour in that mode. Also provides presence, humidity, air-quality and outdoor-temperature sensors. Attributes show the reason for the ventilation (such as an open window or frost protection), the end of the timer and what stopped it; these and the action are not tested on a real Miniserver yet. Missing: timer profiles, minimum and maximum intensity, and the filter change message. |
| Mixing Valve Controller | `Heatmixer` | – | ❌ Not supported | |
| Thermal Solar Controller | `SolarPumpController` | – | ❌ Not supported | |

## Water and wellness

| Block in Loxone Config | Control type | Home Assistant | Status | Notes |
|---|---|---|---|---|
| Pool Controller | `PoolController` | – | ❌ Not supported | |
| Sauna controller | `Sauna` | – | ❌ Not supported | |
| Irrigation | `Irrigation` | – | ❌ Not supported | |

## Energy

| Block in Loxone Config | Control type | Home Assistant | Status | Notes |
|---|---|---|---|---|
| Wallbox Gen. 2 | `Wallbox2` | `switch`, `select`, `number`, `binary_sensor` | 🟡 Partial | Charging allow switch, charging mode, manual charging limit in kW, and connected / charging / load shedding / phase switching sensors. The kW range was verified on an 11 kW Wallbox Gen. 2 only. Attributes of the switch show the charging power, the meter reading, the charging session, prices and limits, and [actions](advanced.md#wallbox) set the mode, the limit and the mode after unplugging; both are not tested on a real Miniserver yet. Missing: the list of past charging sessions, changing the modes, and learning a vehicle. |
| Energy Flow Monitor | `EFM`, `EnergyFlowMonitor` | `sensor` | 🟡 Partial | Read-only. Grid power: positive while drawing from the grid, negative while exporting. Attributes: grid, production and storage power (storage positive while discharging) in the unit `power_unit`, prices, CO2 factor and `nodes`, the meters and groups with the live value of each top-level node. The attributes are not recorded in the history. The action [`loxone.get_energy_flow`](advanced.md#values-of-an-energy-flow-monitor) returns the values inside groups, the storage level and the totals per day, week, month and year. |
| Load Manager | `LoadManager` | `sensor`, `binary_sensor` | ✅ Supported | Read-only. Current (or average, in the peak modes), available, maximum and maximum technical power in kW, named after the configured mode like in the Loxone app, the number of locked loads (with their names as an attribute), maximum power exceeded, and per load: locked and active (loads with a status input). Undocumented states (available peak power, reduced analog loads) are disabled by default. |
| Wallbox Gen. 1 | `CarCharger` | – | ❌ Not supported | |
| Wallbox | `Wallbox` | – | ❌ Not supported | |
| Wallbox Manager | `WallboxManager` | – | ❌ Not supported | |
| Energy Manager | `EnergyManager` | – | ❌ Not supported | |
| Energy Manager Gen. 2 | `EnergyManager2` | – | ❌ Not supported | |
| Energy Monitor | `Fronius` | – | ❌ Not supported | |
| Power Supply & Backup | `PowerUnit` | – | ❌ Not supported | |
| PV Production Forecast | `PVProductionForecast` | – | ❌ Not supported | |
| Spot Price Optimizer | `SpotPriceOptimizer` | `sensor` | 🟡 Partial | The sensor shows the current price, with the price level and the automation as attributes. [Actions](sensors.md#spot-price-optimizer) start and stop the automation and return the prices to come. Not tested on a real Miniserver yet. |

## Security and access

| Block in Loxone Config | Control type | Home Assistant | Status | Notes |
|---|---|---|---|---|
| Burglar alarm | `Alarm` | `alarm_control_panel` | 🟡 Partial | Arm night works like arm home, arm vacation like arm away; the state then shows as armed home or armed away (see [Known limitations](known-limitations.md)). The normal arm buttons use the delay set in Loxone. [Actions](advanced.md#burglar-alarm) acknowledge an alarm, arm without delay and switch motion detection on its own. Attributes show the alarm levels, when the alarm started and what triggered it. Not tested on a real Miniserver yet: acknowledging, a triggered alarm and the state `pending`. |
| Fire/water alarm | `SmokeAlarm` | `binary_sensor` | 🟡 Partial | On while an alarm is active, always shown as smoke. The `alarm_level` attribute is `none`, `pre_alarm` or `main_alarm`; `alarm_causes` lists what triggered the alarm: `smoke`, `water`, `temperature`, `arc_fault`. Further attributes show the next alarm level, when the alarm started and what triggered it, the acoustic alarm, the test alarm, whether the alarm signals are off, and the service mode. Can be [acknowledged, muted, tested and put into service mode](advanced.md#fire-and-water-alarm); these actions and the further attributes are not yet checked on a real Miniserver. |
| Alarm Sequence | `AlarmChain` | – | ❌ Not supported | |
| Emergency Alarm | `AalEmergency` | – | ❌ Not supported | |
| AAL Smart Alarm | `AalSmartAlarm` | – | ❌ Not supported | |
| Central object for burglar alarms | `CentralAlarm` | `alarm_control_panel` | 🟡 Partial | One alarm panel that arms (away) and disarms all members, see [Burglar alarm](advanced.md#burglar-alarm). The attribute `members` lists the members and their state. Missing: arming without motion detection, which the central object does not offer. Not tested on a real Miniserver yet. |
| NFC Code Touch | `NfcCodeTouch` | – | ❌ Not supported | |
| Paketsafe | `MailBox` | – | ❌ Not supported | |

## Audio and intercom

| Block in Loxone Config | Control type | Home Assistant | Status | Notes |
|---|---|---|---|---|
| Music Server Zone Gen. 2 | `AudioZoneV2` | `media_player` | 🟡 Partial | Play, pause, next, previous and volume. Text-to-speech, favorites and presence are missing. The players can be left to a separate integration with the option [Audio players](setup.md#audio-players). |
| Door Controller | `Intercom` | `switch` | 🟡 Partial | Sub-controls appear as switches. Missing: the doorbell, answering, the camera and the last visitors. |
| Intercom (Gen. 2) | `IntercomV2` | `binary_sensor`, `switch`, `button`, `sensor` | 🟡 Partial | Experimental. Ringing, bell mute, dismiss, outputs, voice replies and diagnostics. No camera or two-way audio. Secured Intercoms and outputs get no switch or button. See [Intercom Gen 2](intercom-gen2.md). |
| Music Server Zone | `AudioZone` | – | ❌ Not supported | |
| Central object for audio zones | `CentralAudioZone` | – | ❌ Not supported | |

## Timers and schedules

| Block in Loxone Config | Control type | Home Assistant | Status | Notes |
|---|---|---|---|---|
| Schedule | `Daytimer` | `sensor` | 🟡 Partial | The sensor shows the output, with the mode and the end of a running override as attributes. [Actions](sensors.md#schedule-daytimer) override the output, confirm an entry that needs activation or change the schedule. Operating modes cannot be added or removed. |
| Alarm clock | `AlarmClock` | `sensor` | 🟡 Partial | The sensor shows the next alarm, with all alarms and settings as attributes. [Actions](sensors.md#alarm-clock) snooze, dismiss, change an alarm or the settings. Missing: adding and deleting alarms, and the display and buzzer of a Touch Nightlight. Not tested: wake sound and volume, and a Touch Nightlight. |
| Pulse At | `PulseAt` | – | ❌ Not supported | |
| Maintenance counter | `Hourcounter` | `sensor` | 🟡 Partial | The sensor shows the total operating time, with the maintenance as attributes. An [action](sensors.md#maintenance-counter) marks the maintenance as done. Missing: resetting the total operating time and the last activation. Not tested on a real Miniserver yet. |

## Other devices

| Block in Loxone Config | Control type | Home Assistant | Status | Notes |
|---|---|---|---|---|
| Media controller | `Remote` | – | ❌ Not supported | |
| Touch & Grill | `SteakThermo` | – | ❌ Not supported | |
| Touch Pure Display Controller | `TouchDisplayController` | – | ❌ Not supported | |
| Wall Display 10 | `WallDisplayController` | – | ❌ Not supported | |

`Application`, `MsShortcut`, `SystemScheme` and `Webpage` are links and views for the Loxone app. They get no entity of their own.

## Functions across all controls

| Function | Home Assistant | Status | Notes |
|---|---|---|---|
| Message Center / System Status | `sensor`, repairs | ✅ Supported | See [Message Center and repairs](message-center.md) and the [blueprints](blueprints.md). |
| Miniserver firmware | `update` | ✅ Supported | Notification only, no install; disabled by default. See [Miniserver firmware update](setup.md#miniserver-firmware-update). |
| Notes and activity log of a control | actions | ✅ Supported | See [Activity log](advanced.md#activity-log-of-a-control) and [Note of a control](advanced.md#note-of-a-control). |
| Rooms | areas | 🟡 Partial | Rooms can be taken over as areas. Room groups are not used. |
| Notifications | `sensor` | 🟡 Partial | One sensor with the unprocessed data of the last notification. |
| Lock state of a control | attributes | ✅ Supported | `locked` and `locked_reason` on the main entity of every control that can be locked. The Miniserver ignores commands to a locked control without an error, so check `locked` in an automation. Locking and unlocking is not supported. |
| Changes in Loxone Config or the Loxone app | – | ✅ Supported | New, renamed and moved controls are taken over automatically. Devices of removed controls are listed as a repair issue. See [Changes in Loxone](advanced.md#changes-in-loxone). |
| Locking and unlocking controls | – | ❌ Not supported | Loxone requires a user with admin rights for this. |
| Weather, now and forecast | – | ❌ Not supported | Needs Loxone's weather service. |
| Statistics stored on the Miniserver | – | ❌ Not supported | Home Assistant records its own statistics from the sensors. |
