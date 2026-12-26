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
| `Dimmer`, `EIBDimmer` | `light`, `number`, `sensor` | ✅ Supported | A dimmable light with the attributes `position`, `min`, `max` and `step`. A standalone dimmer also gets the number **Position** (0–100 %) and the diagnostic sensors **Minimum position**, **Maximum position** and **Step** on its device; the Miniserver keeps the position between the minimum and maximum. |
| `ColorPickerV2` | `light` | 🟡 Partial | HSV and color temperature work as a sub-control. Sequences and favorites are missing. The old `ColorPicker` is listed with the V1 lighting controller. Actions `loxone.set_favorite_sequence` and `loxone.set_daylight_type` (direct or indirect). |
| `LightController` (V1), `ColorPicker` (V1) | `light` | 🟡 Partial | The old lighting controller: on, off and its scenes as effects. Its colour pickers are lights of their own. Scenes can not be learned or deleted. |
| `LightController` (V1) | – | ❌ Not supported | |
| `LightsceneRGB` | `light` | 🟡 Partial | RGB lighting controller: on, off and scenes as effects. The current colour is shown as an attribute; it can not be set (Loxone offers no command for it). |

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
| `Pushbutton` | `button` | ✅ Supported | Buttons are stateless, see [Known limitations](known-limitations.md). |
| `Slider` | `number` | ✅ Supported | |
| `ValueSelector` | `number` | ✅ Supported | |
| `TextInput` | `text`, `sensor` | ✅ Supported | |
| `Radio` | `select` | ✅ Supported | A locked radio block rejects selections. |
| `UpDownDigital`, `LeftRightDigital`, `UpDownAnalog`, `LeftRightAnalog` | `button` / `number` | ✅ Supported | Virtual up/down and left/right inputs: two pulse buttons (digital) or a number (analog). |

## Sensors

| Loxone control | Home Assistant | Status | Notes |
|---|---|---|---|
| `InfoOnlyAnalog` | `sensor` | ✅ Supported | Device class is detected from the unit, see [Sensors](sensors.md). |
| `InfoOnlyDigital` | `binary_sensor` | ✅ Supported | Shows `unknown` until the first value arrives. |
| `InfoOnlyText` | `sensor` | ✅ Supported | Also text memory flags once "Use" is ticked in Loxone Config. |
| `TextState` | `sensor` | ✅ Supported | Read-only. State is limited to 255 characters; the full text is in the `text` attribute. |
| `Meter` | `sensor` | ✅ Supported | A storage meter (home battery, tank) shows its level and, with a maximum set in Loxone Config, the state of charge or fill level in %. The readings of today, this week, this month and this year are sensors too, disabled by default. |
| `SmokeAlarm` | `binary_sensor`, `sensor`, `switch`, `button` | ✅ Supported | Shown as smoke, moisture (water), heat or safety alarm, after what the block monitors. On its device also: the sensors **Alarm level**, **Alarm cause**, **Alarm started**, and (diagnostic) **Next alarm level**, **Next level delay**, **Next level delay total** and **Service mode remaining**; the binary sensors **Acoustic alarm**, **Test alarm** and **Alarm signals off**; the switch **Service mode** (on without end, or off); the buttons **Mute**, **Acknowledge** and **Start test alarm**. |
| `Hourcounter` | `sensor`, `binary_sensor`, `button` | ✅ Supported | Maintenance counter: running time, time to maintenance, due flag and reset. Also the diagnostic sensor **Display unit**. |
| `StatusMonitor` | `sensor` | ✅ Supported | Number of inputs per status, and the status of every input as an attribute. |
| `Tracker` | `sensor` | ✅ Supported | The newest log entry; all entries are in the `entries` attribute. Trackers inside other blocks (for example the alarm) get their own device below that block. The charging history of a Wallbox Gen. 2 shows the newest session (energy and time); all sessions are in the `sessions` attribute. |
| `PresenceDetector` | `binary_sensor`, `sensor`, `number`, `button` | ✅ Supported | Shown as motion (Detected / Clear), with the most tracker entries as attribute `max_entries`. Also: **Active since** (when presence started), **Active until** (when it ends), **Locked**, **Locked until** and **Lock reason** (why it is locked), and the **Overrun time** in seconds, which can be changed unless the logic sets it. Also the buttons **Presence on** / **Presence off** for the number **Presence duration** (kept in Home Assistant). |

## Climate and ventilation

| Loxone control | Home Assistant | Status | Notes |
|---|---|---|---|
| `IRoomControllerV2` | `climate`, `switch`, `sensor` | 🟡 Partial | A fixed temperature for a chosen time is available as the `loxone.set_temporary_temperature` service. The comfort, economy offset and protection temperatures are attributes, set with `loxone.set_temperature_setting`. `loxone.set_temperature_setting` also sets the shading temperatures and the comfort tolerance; `loxone.activate_presence_schedule` switches to the presence schedule. The current shading temperatures, comfort tolerance, excess-energy offset and shading output are attributes. |
| `IRoomController` | `climate` | 🟡 Partial | Timer commands are missing. Attributes also show the manual override, the override total, the error, the output stop and the temperatures. |
| `AcControl`, `ACControl` | `climate`, `sensor`, `button`, `select`, `number` | 🟡 Partial | Also named `ACControl`. On its device: sensors **Pause until**, **Pause reason**, **Pause time**, **Override until**, **Default fan speed**, **Silent mode**; buttons **Toggle**, **Cancel pause**, **Stop override**; selects **Default airflow**, **Default fan speed**, **Automatic mode fan speed**; numbers **Silent mode setting** and **Default target temperature**. Actions `loxone.ac_start_pause`, `loxone.ac_set_override` and `loxone.ac_rename`. |
| `ClimateController`, `ClimateControllerUS` | `sensor`, `binary_sensor`, `select`, `number`, `switch`, `button`, `datetime` | ✅ Supported | The heating/cooling demand of the room controllers (main sensor). **ClimateController**: current mode, automatic mode (select), outdoor and average outdoor temperature, heating and cooling boundary (numbers), overwrite reason and info, standby reason, excess heat and cool, service mode (select), ventilation (switch), next maintenance and **Reset maintenance**. **ClimateControllerUS**: mode (select), current status, humidity, outdoor temperature, heating and cooling demand, threshold, the fan, mode and emergency timers (date and time pickers to start them, with a stop button each; the mode timer keeps the current mode until the picked time, then switches to the mode of **Mode after timer**), minimum temperature for cooling and maximum for heating (numbers), fan and emergency heat (switches), excess heat and cool. A setting that the logic in Loxone Config controls is a sensor instead of a control. The US controller also gets the sensors **Stage**, **Outdoor temperature data**, **Outdoor temperature used**, **Heating threshold** / **Cooling threshold**, and the select **Service mode**. |
| `Ventilation` | `fan`, `sensor`, `binary_sensor`, `number`, `button` | 🟡 Partial | Speed and the modes of the block as presets (plus Automatic), plus presence, humidity, air-quality, indoor, outdoor and target temperature, speed, ventilation reason and temperature support sensors; the speed limits with and without presence as numbers (as sensors when they are connected to logic in Loxone Config); a button to acknowledge the filter change. Also the sensor **Override until** and the diagnostic sensor **Control info** (ok, error, warning or info, with the message as attributes). |
| `Heatmixer` | `sensor` | ✅ Supported | Mixing valve: actual and target temperature. |
| `PoolController` | `sensor`, `binary_sensor`, `switch`, `select`, `number`, `button` | 🟡 Partial | Water temperature and level, modes, cycles, valve, pump, eco, cover and cycle times. Starting a cycle with custom times is not available (set the cycle time, then start it). Also the buttons **Reset**, **Child lock on** and **Child lock off**. |
| `Sauna` / `SaunaVapor` | `switch`, `sensor`, `binary_sensor`, `number`, `select`, `button` | ✅ Supported | Sauna on/off, fan, temperatures, humidity and mode (with evaporator), timer and the next-phase button. Also the button **On at target temperature**. |
| `SolarPumpController` | `sensor`, `binary_sensor` | ✅ Supported | Thermal solar: collector and buffer temperatures and states. |

## Security, audio and intercom

| Loxone control | Home Assistant | Status | Notes |
|---|---|---|---|
| `Alarm` | `alarm_control_panel`, `sensor`, `switch` | ✅ Supported | Arm night works like arm home, arm vacation like arm away; the state then shows as armed home or armed away (see [Known limitations](known-limitations.md)). On its device also: the sensors **Next alarm level**, **Next level at**, **Next level delay total** and **Alarm started**, and the switch **Motion detection**. |
| `AudioZoneV2` | `media_player`, `sensor`, `binary_sensor`, `switch`, `button`, `number` | 🟡 Partial | A speaker like other media players: play, pause, stop, next, previous, volume (step size from the zone) and turn on. It is off only while the client's power is off; otherwise its controls are shown, also before the Music Server reports a play state. `media_player.play_media` plays a zone favourite (media type `favorite`, the favourite's number as id) or speaks a text (media type `tts`, the text as id; also an announcement with a text). Attributes `group_name`, `player_group`, `group_members` (the media players of the group, this zone first), `group_member_uuids`, `valid_outputs` and `disabled_features` (Spotify, AirPlay, Bluetooth, WLAN, equalizer switched off in Loxone Config; Loxone has no command to switch them for this zone type, only Bluetooth). On the zone's device also the buttons **Play**, **Pause**, **Next**, **Previous**, **Volume up**, **Volume down** and the number **Volume** (not for zones with external volume pulses), because Home Assistant shows a media player there as a state only. Sensors **Play state** (stopped, paused, playing) and **Current volume**, and of the zone's settings: **Speaker configuration**, **Disabled features** and, in a group, **Group** (the group name, with the group's zones). The zones of a group are connected devices of the group's first zone (also when a central audio zone holds every zone: that one then holds the first zone of each group). Also on the zone's device: the Audioserver and client state, the default, alarm, bell, buzzer, TTS and maximum volume (read-only), power and the reset input, a Bluetooth switch, and buttons to reset the Bluetooth pairings and to switch presence on or off (when the block uses presence). The track title, artist and cover are not sent by the Miniserver (only the Audioserver has them, on its own connection), so they are not shown; favourites have no names there either. Also the diagnostic sensors **Presence simulation from** / **to**. |
| `Intercom` | `switch` | 🟡 Partial | Sub-controls appear as switches, each its own device below the Intercom; the doorbell is not visible. |
| `IntercomV2` (Gen 2) | `binary_sensor`, `switch`, `button`, `sensor`, `text`, `select`, `number` | 🟡 Partial | Experimental. Ringing, bell mute, dismiss, outputs, voice replies and diagnostics. No camera or two-way audio yet. Secured Intercoms and outputs get no entities. Output buttons are untested on hardware. See [Intercom Gen 2](intercom-gen2.md). Also: the text **Voice replies** (separated by `|`), the switch **Live video on bell**, selects for the internal and external frame rate and resolution, and the number **Bell images**. |
| `AalEmergency` | `sensor`, `binary_sensor`, `button` | ✅ Supported | Emergency button: status, alarm, trigger, quit and re-enable. |
| `AalSmartAlarm` | `sensor`, `binary_sensor`, `button` | ✅ Supported | Alarm level and cause, confirm, test alarm and re-enable. |
| `AlarmChain` | `binary_sensor`, `sensor`, `button` | ✅ Supported | Alarm sequence: alarm state, texts, next escalation and acknowledge. |
| `AudioZone` (V1, Music Server) | `media_player`, `sensor`, `binary_sensor`, `switch`, `number`, `button` | 🟡 Partial | Playback, volume, shuffle, repeat, seek and the zone favourites as sources. On the zone's device: AirPlay and Spotify Connect switches; default, alarm, bell, buzzer, TTS and group volume; the Music Server and client state, maximum volume and equalizer settings; buttons to wake the Music Server or send it to standby. No cover art. |
| `MailBox` (parcel safe) | `binary_sensor`, `sensor`, `button` | ✅ Supported | Parcel and mail received, confirm buttons and re-enabling notifications. |
| `NfcCodeTouch` | `sensor`, `binary_sensor`, `button` | 🟡 Partial | Last access, online state and one button per access output (not for blocks protected by the visualisation password). Codes can not be managed. |

## Other

| Loxone control | Home Assistant | Status | Notes |
|---|---|---|---|
| Message Center / System Status | `sensor`, repairs | ✅ Supported | See [Message Center and repairs](message-center.md) and the [blueprints](blueprints.md). |
| Miniserver firmware | `update` | ✅ Supported | Notification only, no install; disabled by default. See [Miniserver firmware update](setup.md#miniserver-firmware-update). |
| Operating mode schedule (actions) | actions | ✅ Supported | Read, create, update and delete entries; needs a user with administrative rights. See [Operating mode schedule](advanced.md#operating-mode-schedule). |
| Operating mode schedule (calendar) | `calendar` | 🟡 Partial | Read-only; needs a user with administrative rights. See [Operating mode calendar](advanced.md#operating-mode-calendar). |
| Heating and cooling period | `binary_sensor` | ✅ Supported | Two sensors on the Miniserver device, on while today is in the period. See [Heating and cooling period](advanced.md#heating-and-cooling-period). |
| `AlarmChain` | – | ❌ Not supported | |

## Energy

| Loxone control | Home Assistant | Status | Notes |
|---|---|---|---|
| `Wallbox2` (Wallbox Gen. 2) | `switch`, `select`, `number`, `binary_sensor`, `sensor`, `text` | ✅ Supported | Charging allow switch, charging mode, mode after unplugging, manual charging limit in kW, the limit, price and name of each charging mode 1-5 (editable; a limit set by logic is not), and connected / charging / load shedding / phase switching / priority sensors. Charging power and energy, the current session (energy, with connect/start times, user and price as attributes), prices, why charging is limited and temporary limitations. A wallbox managed by a Wallbox Manager appears as a connected device of the manager. The kW range was verified on an 11 kW Wallbox Gen. 2 only. |
| `Wallbox` | `sensor` | ✅ Supported | Charging power and energy. |
| `LoadManager` (Load Manager) | `sensor`, `binary_sensor` | ✅ Supported | Read-only. Current (or average, in the peak modes), available, maximum and maximum technical power in kW, named after the configured mode like in the Loxone app, the number of locked loads (with their names as an attribute), maximum power exceeded, and per load: locked and active (loads with a status input). Undocumented states (available peak power, reduced analog loads) are disabled by default. |
| `CarCharger` (Wallbox Gen. 1) | `sensor`, `binary_sensor`, `switch`, `select`, `number` | ✅ Supported | Charging state, power and energy, start/stop, limit mode and limit, load management, the charger type, and the profile of a BMW Wallbox. Without a wired limit input the limit mode Automatic is not offered. |
| `EnergyFlowMonitor` / `EFM` | `sensor` | 🟡 Partial | Live production, grid and storage power, prices, CO2 factor and the live value of each top-level node (these were missing on real Miniservers before). Day/month/year totals are not available. |
| `EnergyManager` (Gen. 1) | `sensor`, `switch`, `binary_sensor`, `button` | ✅ Supported | Power input and one switch per load (permanent on/off), with its active state. |
| `EnergyManager2` | `sensor`, `number`, `button` | 🟡 Partial | Grid, production and storage values, minimum charge and maximum storage power. The loads are listed in an attribute and can not be switched. Actions on **Active loads**: `loxone.set_energy_manager_load` (activate, deactivate until midnight, automatic) and `loxone.set_energy_manager_load_order`. |
| `Fronius` (Energy Monitor) | `sensor`, `binary_sensor` | ✅ Supported | Production, consumption, grid and battery power and energy, earnings and online state. |
| `PowerUnit` (Power Supply & Backup) | `sensor`, `binary_sensor` | ✅ Supported | Output power per fuse, battery, backup mode and fault flags. |
| `PVProductionForecast`, `PvProductionForecast` | `sensor`, `binary_sensor` | ✅ Supported | Predicted PV production for today, tomorrow and the day after. |
| `SpotPriceOptimizer` | `binary_sensor`, `sensor`, `button` | ✅ Supported | Output state, current price, cycle times, start and cancel. Also the diagnostic sensor **Forecast time**. |
| `WallboxManager` | `sensor` | ✅ Supported | Used and assigned charging power, prices, and per group the assigned power and why charging is limited. Its wallboxes are listed (sensor **Wallboxes**) and shown as connected devices on the manager's device page. Every group and wallbox in the manager gets its used power, every child its assigned power and limit reason, groups their fuse power, wallboxes demand and priority demand (asked from the Miniserver every 30 seconds). |

## Timers, central objects and other blocks

| Loxone control | Home Assistant | Status | Notes |
|---|---|---|---|
| `CentralLightController` | `light` | 🟡 Partial | One light that switches all member controllers, on if any of them is on. The attribute `members` lists the members and their state. The member light controllers are connected devices of the central light controller. |
| `AlarmClock` | `binary_sensor`, `sensor`, `button`, `number`, `switch`, `select`, `calendar` | 🟡 Partial | Ringing state, next alarm (with the entry's name, time, operating modes and the mode it rings for), **Next alarm name**, **Current alarm**, snooze and dismiss, durations, wake volume and the wake alarm sound by name. The sensor **Entries** shows the alarms by time ("Work 06:30, Weekend 09:00", "off" for one switched off) and lists them in detail, with their operating modes by name; add, change and delete them with the actions in [Alarm clock entries](advanced.md#alarm-clock-entries). With the option "Show schedules and alarm clocks as calendars" a calendar **Schedule** shows the alarms as events, see [Schedule calendars](advanced.md#schedule-calendars). The nightlight settings are not supported. With a Touch Nightlight also the switch **Nightlight buzzer** and the numbers **Display brightness inactive** / **active**. |
| `CentralAlarm`, `CentralAudioZone`, `CentralGate`, `CentralJalousie`, `CentralWindow` | `button` | 🟡 Partial | One button per central command (for example all blinds up), acting on all members; the attribute `members` names them. The members (e.g. every Jalousie of a CentralJalousie) are connected devices of the central object, also for a `CentralPresence`, which has no entities. A member that is part of another device (a sub-control) stays there, and a member of several central objects sits below the first. Central objects report no state. |
| `Daytimer`, `IRCDaytimer`, `IRCV2Daytimer`, `PoolDaytimer` | `sensor` / `binary_sensor`, `button`, `calendar` | 🟡 Partial | The current schedule value and mode. The schedules inside room and pool controllers appear as their own device below that controller; their current value is shown (for a room controller: the temperature mode or the custom target temperature, e.g. "22.5 °C (heating)"), the other entities are **disabled by default**. The sensor **Operating mode** shows the current operating mode by its name (e.g. `Monday`, `Holiday`), with the number as attribute `mode_id`. A sensor **Schedule** shows what the schedule gives now by name (e.g. `Comfort temperature`, outside the entries the default value), and per operating mode the times and values (attribute `schedule`, e.g. `Monday: 06:00-22:00 Comfort temperature`; the number of entries in `entry_count`). With the option "Show schedules and alarm clocks as calendars" a calendar **Schedule** shows the entries as events per day, titled with the schedule's name, see [Schedule calendars](advanced.md#schedule-calendars). Schedules can not be edited. |
| `Irrigation` | `binary_sensor`, `sensor`, `button`, `select`, `number` | 🟡 Partial | Running and rain state, precipitation, start/stop and the running zone. Zone durations can not be changed. Also the numbers **Zone 1 duration** ... **Zone 8 duration** (unavailable for zones that do not exist or that the logic sets). |
| `PulseAt` | `binary_sensor`, `sensor`, `number`, `button`, `time`, `datetime` | 🟡 Partial | Output state, start time, pulse duration and a manual pulse. The start time can not be changed. Also the time **Start time**, the date and time **One-time pulse**, the button **Pulse daily** and the number **Type**. |
| `Remote` (media controller) | `remote` | ✅ Supported | Modes are remote activities; any key (play, volume, D-pad, numbers, colour keys) can be sent with `remote.send_command`. The attribute `timeout_ms` shows the timeout. |
| `Sequential` | `select` | ✅ Supported | Start or stop a sequence. |
| `SteakThermo` (Touch & Grill) | `sensor`, `binary_sensor`, `switch`, `number`, `button`, `text`, `select` | 🟡 Partial | Grill temperatures and targets, alarms, timer and display settings. Sensor targets can not be changed from Home Assistant. Also: the numbers **Yellow target** / **Green target** and texts **Yellow name** / **Green name** (set together), binary sensors **Yellow connected** / **Green connected**, the select **Active control**, the diagnostic sensor **Temperatures** (disabled by default), and the diagnostic sensors **Sensor alarms** and **Timer alarm at**. |
| `TouchDisplayController` (Touch Pure display) | `switch`, `number`, `select`, `sensor`, `text` | 🟡 Partial | Do not disturb, night and eco mode, display on/off, brightness, volume and rest mode. Settings driven by logic are not offered. The background colour can not be changed. Also the text **Background colour** (`#RRGGBB`). |
| `WallDisplayController` (Wall Display 10) | `switch`, `number`, `button`, `sensor` | 🟡 Partial | Do not disturb, night and eco mode, brightness, volumes, light mode and the start screen button. Settings driven by logic are not offered. |

!!! tip "Unsupported control?"
    You can still send commands to any control with the websocket direct command service. See [Advanced usage](advanced.md).
