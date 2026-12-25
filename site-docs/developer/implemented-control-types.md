# Implemented control types

Current state of the Loxone control types from the [Loxone Structure File](https://www.loxone.com/wp-content/uploads/datasheets/StructureFile.pdf) in the integration: which file handles them and what is still missing. The user-facing summary is on [Supported devices](../supported-devices.md). All files are in `custom_components/loxone/`.

Status: **implemented** = covers the Structure File spec, **partial** = works, with the gaps listed, **missing** = no entity.

Types marked `controls/…` are registered in the `controls/` package (see [Adding a control type](adding-a-control-type.md)). The File column names the registry module first, then the platform module that holds the entity class.

## Lighting

| Control type | File | Status | Open gaps |
|---|---|---|---|
| `LightControllerV2` | `controls/lights.py` → `light.py`, `switch.py` | partial | Light circuits (sub-controls `Dimmer`, `EIBDimmer`, `Switch`, `ColorPickerV2`) each get a device with model = the circuit's type, `via_device` = the controller, room/category of the controller (`helpers.light_circuit_device`). Moods as effects, master brightness (a single Dimmer/EIBDimmer circuit acts as master when there is no `masterValue`), on/off from moods and master value. `favoriteMoods` / `additionalMoods` unused; mood-maintenance commands missing. Presence detection is switched with the action `loxone.set_presence_detection` (`presence/on`, `presence/off`) |
| `Dimmer`, `EIBDimmer` | `controls/dimmers.py` → `light.py` (classes in `lights/dimmer.py`) | implemented | Cosmetic only: no min/max/step attributes |
| `ColorPickerV2` (also `ColorPicker`) | `light.py` (sub-control) | partial | HSV and color temperature work. Sequences and favorites missing; the V1 `ColorPicker` is in its own row |
| `LightController` (V1), `ColorPicker` (V1) | `controls/light_controller_v1.py` → `light` | partial | LightController: on (`on`), off (`off`), scenes from `sceneList` as effects (`{sceneNumber}`), state from `activeScene`. Learning/deleting scenes and `plus`/`minus` missing. ColorPicker (V1, sub-control only): own light and device (model `ColorPicker`) below the controller, `hsv(...)` and `lumitech(...)`; favorites missing |
| `LightController` | – | missing | |
| `LightsceneRGB` | `controls/lightscene_rgb.py` → `light` | partial | On/off (`on`, `off`), scenes as effects (`{sceneNumber}`), state from `activeScene`. The colour (`color`) is read-only: the spec has no command to set it. The numbering of `sceneList` is not documented (list numbered from 1, object as `{number: name}`). `{n}/learn` missing |

## Blinds, windows, gates

| Control type | File | Status | Open gaps |
|---|---|---|---|
| `Jalousie` | `controls/covers.py` → `cover.py` | implemented | `up/pulse`, `down/pulse`, `up`/`UpOff` and `down`/`DownOff` are used by the action `loxone.step_cover`. Commands `manualPosBlind`, `setAdjustingEndPos`, `endPosAdjustment` not used |
| `Window` | `controls/covers.py` → `cover.py` | implemented | `open/on`, `open/off`, `close/on` and `close/off` are used by the action `loxone.step_cover`. `slightlyOpen/` is exposed as the service `loxone.window_slightly_open`; `lockedReason` and the window type are read as attributes |
| `Gate` | `controls/covers.py` → `cover.py` | implemented | Commands `forceOpen`, `forceClose`, `PartiallyOpen`, `getState`, `stop` not used |
| `WindowMonitor` | `controls/window_monitor.py` → `binary_sensor.py`, `sensor.py` | implemented | |

## Switches and inputs

| Control type | File | Status | Open gaps |
|---|---|---|---|
| `Switch` | `controls/basic.py` → `switch.py` | implemented | States `lockedOn`, `jLocked` not used |
| `TimedSwitch` | `controls/basic.py` → `switch.py` | implemented | `turn_on` only sends `pulse`; the permanent `on` command is missing |
| `Pushbutton` | `controls/basic.py` → `button.py` | implemented | Only `pulse`; `on` / `off` missing |
| `Slider` | `controls/basic.py` → `number.py` | implemented | States `error`, `jLocked` not used |
| `ValueSelector` | `controls/basic.py` → `number.py` | implemented | States `increaseOnly`, `jLocked` not used |
| `TextInput` | `controls/basic.py` → `sensor.py`, `text.py` | implemented | `jLocked` and limits not used |
| `Radio` | `controls/radio.py` → `select.py` | implemented | `jLocked` is decoded and a locked block rejects selections. Commands `next` / `prev` missing |
| `UpDownDigital`, `LeftRightDigital`, `UpDownAnalog`, `LeftRightAnalog` | `controls/up_down_left_right.py` (specs) | implemented | Digital: buttons `PulseUp` (up/right) and `PulseDown` (down/left); `UpOn`/`UpOff`/`DownOn`/`DownOff` not used. Analog: number (`{value}`, `min`/`max`/`step`/`format` from the details) and invalid-value binary sensor. `UpDownDigital` is in the test structure; the other three type names are inferred |

## Sensors

| Control type | File | Status | Open gaps |
|---|---|---|---|
| `InfoOnlyAnalog` | `controls/basic.py` → `sensor.py` | implemented | Device model `InfoOnlyAnalog`. Follows the state `value` (falls back to `uuidAction`). State `error` not used. The JSON sometimes uses the type name `analog` |
| `InfoOnlyDigital` | `controls/basic.py` → `binary_sensor.py` | implemented | Device model `InfoOnlyDigital`. Follows the state `active` (falls back to `uuidAction`). `text` / `image` / `color` not used. The JSON sometimes uses the type name `digital`. Reports `unknown` until the first event |
| `InfoOnlyText` | `controls/basic.py` → `sensor.py` | implemented | `details.format` ignored; no 255-character cap |
| `TextState` | `controls/basic.py` → `sensor.py` | implemented | Read-only. State capped at 255 characters, full text in the `text` attribute. `textAndIcon` is treated as plain text and not yet verified against a live event |
| `Meter` | `controls/meters.py` → `sensor.py` | implemented | Level (`storage`) is `energy_storage`/`volume_storage` with state class `measurement` (never `total_increasing`). With `storageMax` > 0 an extra sensor `storage / storageMax` in %: device class `battery` ("State of charge") for energy units, otherwise "Fill level". `totalDay` / `totalWeek` / …, `displayType`, `powerName` and the `reset` command missing |
| `PresenceDetector` | `controls/basic.py` → `binary_sensor.py` | implemented | Device class `presence`, device model `PresenceDetector`. `locked`, `infoText`, `activeSince` and `time` unused; commands `{value}`, `time/{value}`, `presence/{value}`, `deactivate/{value}` missing |
| `SmokeAlarm` | `controls/basic.py` → `binary_sensor.py` | implemented | Device model `SmokeAlarm`. Alarm state from `level`. On from the pre-alarm (level 1); attributes `alarm_level` (`none`, `pre_alarm`, `main_alarm`) and `alarm_causes` (from `alarmCause`: `smoke`, `water`, `temperature`, `arc_fault`). Device class from `availableAlarms`: smoke → `smoke`, water → `moisture`, temperature → `heat`, arc fault or several kinds → `safety`; `smoke` without the detail. Commands `mute`, `confirm`, `servicemode/{number}`, `startDrill` missing |
| `Hourcounter` | `controls/hourcounter.py` (specs) | implemented | Total, remaining, overdue since, interval (seconds), last activation (read as seconds since 2009, unverified), active, maintenance due. Buttons `reset`, `resetAll`. `stateUnit` (app display unit) not used |
| `StatusMonitor` | `controls/status_monitor.py` (specs) | implemented | One sensor per configured status (`numState{n}`, `numDef`) named after the status; an inputs sensor with the status of each input (`inputStates`) in the `inputs` attribute. The spec lists no commands |
| `Tracker` | `controls/tracker.py` (specs, also as sub-control) | implemented | Newest entry as state, all entries in the `entries` attribute. As a sub-control (Alarm, AlarmChain, Irrigation, MailBox, PowerUnit) it gets its own device (model `Tracker`) below the parent device |

## Climate and ventilation

| Control type | File | Status | Open gaps |
|---|---|---|---|
| `IRoomControllerV2` | `controls/hvac.py` → `climate.py`, `switch.py`, `sensor.py` | partial | A single target in an automatic mode sends `setComfortModeTemp` (the offset) by default, or, with the option *Room controller: set temperature as* = manual override, `override/3/{until}/{temp}`; the service `loxone.set_temporary_temperature` sends the same command with a chosen duration. `until` is seconds since 2009-01-01 UTC and is required: without it no override starts. `setecoplus*` commands are undocumented but accepted by the Miniserver. The temperature settings are read-only attributes of the climate entity: `comfort_temperature`, `comfort_temperature_cool`, `absent_min_offset`, `absent_max_offset`, `frost_protect_temperature`, `heat_protect_temperature` |
| `IRoomController` | `controls/hvac.py` → `climate.py` | partial | Timer commands, `stop` / `error` / `manualMode` missing; undocumented valve/prepare states to verify |
| `AcControl` | `controls/hvac.py` → `climate.py` | partial | Direct state access, `minTemp` / `maxTemp` ignored, stray `setMode` on power-off; no real instance tested |
| `ClimateController`, `ClimateControllerUS` | `controls/hvac.py` → `sensor.py` | partial | Only the request/demand relay. The mode numbering differs between the two types |
| `Ventilation` | `controls/fans.py` → `fan.py` | partial | Speed and presets on the fan platform, plus presence (binary sensor) and humidity, air-quality and outdoor-temperature (sensors) as sub-entities, which older versions created on the fan platform. Device model and `device_type` `Ventilation`; the presence input has the device class `presence`; the outdoor temperature in the Miniserver's unit (`msInfo.tempUnit`). Presets are the modes of `details.modes` plus "Automatic" (`activeTimerProfile` -2, sent as `setTimer/0`); a mode or speed is a manual timer `setTimer/3600/{speed}/{modeId}/-1`, off is speed 0. Without `details.modes` (older structures) the old hardcoded profiles and `setMode/2..6`, which is not in the structure file, are kept. `temperatureIndoor`, `ventReason`, `controlInfo`, the presence/absence limits, timer profiles and `ackFilterChange` unused |
| `Heatmixer` | `controls/heatmixer.py` (specs) | implemented | Actual and target temperature (unit = Miniserver `tempUnit`). The spec lists no commands |
| `PoolController` | `controls/pool_controller.py` (specs) | partial | Temperatures, water level, custom values, cover position, cycle, valve, modes and error as sensors; switches for eco, pump, heating/cooling approval, drain valve and the digital swimming machine; selects for operating mode, temperature mode and valve position; numbers for target temperature, analog swimming machine and the cycle times (limits from `*Bounds` if they carry `min`/`max`, layout undocumented); buttons for the cycles, cover, skip delay and acknowledge error. `startCycle` with custom times, `reset` and `disable` missing. The schedule is a `PoolDaytimer` sub-control |
| `Sauna` / `SaunaVapor` | `controls/sauna.py` (specs) | implemented | Temperatures, humidity, timer, error; heating, drying, door, presence, problem and water low; switches for the sauna (`on`/`off`) and fan (`fanon`/`fanoff`); numbers `temp/{t}` and `humidity/{h}`; mode select (evaporator); buttons `pulse` (next phase) and `starttimer`. The evaporator type name `SaunaVapor` is not confirmed; both names are registered. `ontemp` not used |
| `SolarPumpController` | `controls/solar_pump_controller.py` (specs) | implemented | Collector temperature, per buffer (up to five) temperature and state, named after `buffers`; overridden by logic, heat overload. The spec lists no commands |
| `Ventilation` | `controls/fans.py` → `fan.py` | partial | Speed and presets on the fan platform, plus presence (binary sensor) and humidity, air-quality and outdoor-temperature (sensors) as sub-entities, which older versions created on the fan platform. Sub-entities (spec entities, unique ID `<uuid>-<key>`): sensors `temperatureIndoor`, `temperatureTarget`, `speed`, `ventReason` (enum), `temperatureSupport` (enum), `humidityMax`, `airQualityMax`, `frostTemp`, `stoppedBy`; numbers `presenceMin`/`presenceMax`/`absenceMin`/`absenceMax` (`set<Name>/{value}`), sensors instead when `has<Name>` says the parameter is connected to logic; button `ackFilterChange`. Detail flags are optional: `hasIndorHumidity` (17.3 spelling) or `hasIndoorHumidity`, and `hasAirQuality`, which 17.3 does not have; without a flag the state decides. `setMode/2..6` is undocumented and the preset ids are hardcoded |

## Energy

| Control type | File | Status | Open gaps |
|---|---|---|---|
| `Wallbox2` (Wallbox Gen. 2) | `controls/wallbox2.py` → `wallbox2.py` → `switch.py`, `select.py`, `number.py`, `binary_sensor.py` | implemented | Commands `allow/on`, `allow/off`, `setmode/<id>`, `manualLimit/<kW>`. `min`/`max` are assumed to be kW and verified only on an 11 kW Wallbox Gen. 2 |
| `LoadManager` | `controls/load_manager.py` → `load_manager.py` (sensor and binary_sensor platforms) | implemented | Read-only; the spec lists no commands. Power names follow `mode` (`currentPower` is "Average power" in Peak and Peak Overload mode, `peakOverloadPower` is "Current power" in Peak Overload mode). `lockedLoads` / `statusLoads` are bitmasks ("First Bit -> First Load"), also verified on firmware 17.3 with twelve loads. `availablePowerPeak`, `reducedLoads` and `isAnalog` are not in the structure file (16.0); their entities are disabled by default. `jLocked` is not exposed |
| `CarCharger` (Wallbox Gen. 1) | `controls/car_charger.py` (specs) | partial | Status, power, session energy, charging time, connected/charging/finished, charge switch (`charge/on`, `charge/off`), limit mode select (`limitMode/{n}`), charging limit number (`limit/{kW}`, range from `minLimit`/`maxLimit`). BMW profiles missing |
| `EnergyFlowMonitor` / `EFM` | `controls/energy_flow_monitor.py` (specs) | partial | Production, grid and storage power (unit from `actualFormat`), import/export price, CO2 factor and one sensor per root node with an `actualEfmState` (`actual0`…), named after the node. Both type names are registered; the JSON type of a real block is not confirmed. Statistics (`getNodeValue`, `get`) not used |
| `EnergyManager` (Gen. 1) | `controls/energy_manager.py` (specs) | implemented | Power (`currentPower`, read as kW; the spec gives no unit) and battery input. Per load: switch (`turnOn/{id}`, `turnOff/{id}`, on = `isPermanentOn`), active binary sensor, trigger button (`trigger/{id}`) when it has a `minOnTime` |
| `EnergyManager2` | `controls/energy_manager2.py` (specs) | partial | Grid, production and storage power, storage SoC (when `HasSsoc`/`HasSpwr`), numbers `setMinSoc`/`setMaxSpwr` (sensors when the parameter is locked by logic), button `manage`. Loads only as an "active loads" sensor with the `loads` attribute: they are not in the structure, so the per-load commands (`{uuid}/activate`, ...) are missing |
| `Fronius` (Energy Monitor) | `controls/fronius.py` (specs) | implemented | Production, consumption, grid and battery power, energy counters (day/month/year/total), battery SoC, earnings, prices, CO2 factor, data source, online. The spec lists no commands. `mode` (available sources) is not used: entities follow the states present |
| `PowerUnit` (Power Supply & Backup) | `controls/power_unit.py` (specs) | implemented | Output power, power per used output (`CP1`…`CP7`, named after `Outputs`), battery, backup supply end; fuse tripped per output and the `deviceInfo` flags. The spec numbers bits from 1; bit n is read as `1 << (n-1)` (unverified). The Tracker sub-control is built by `controls/tracker.py`. No commands |
| `PVProductionForecast` | `controls/pv_production_forecast.py` (specs) | implemented | Forecast for today, tomorrow, the day after and the period (kWh), period length, forecast time, ready, weather/internet error (`errorInfo` bits, order assumed from "xy"). The hourly forecast (`getForecasts`) is a request and not used |
| `SpotPriceOptimizer` | `controls/spot_price_optimizer.py` (specs) | implemented | Output active, current and maximum price (unit from `format`), demand, period, minimum runtime, cycle start/end; buttons `cancel` and `start/{demand}/{period}` with the current parameters (demand 0 when set by logic). Forecast requests not used |
| `WallboxManager` | `controls/wallbox_manager.py` (specs) | implemented | Used and assigned power, eco/maximum power, prices; per root node assigned power (`actualN`) and charging limit reason (`limitedByN`, bits eco/strand/parent strand/Pmax). Units are not given by the spec; powers read as kW. Child nodes (`getNodeValue`) not used. No commands |

## Security, audio, intercom

| Control type | File | Status | Open gaps |
|---|---|---|---|
| `Alarm` | `controls/alarm_media.py` → `alarm_control_panel.py` | implemented | Arm home/night → `delayedon/0`, arm away/vacation → `delayedon/1` (Loxone has no separate night or vacation mode, so the state shows as armed home/away) |
| `AudioZoneV2` | `controls/alarm_media.py` → `media_player.py` | partial | Transport only (play, pause, next, previous, volume, step; stop maps to pause). Missing: `tts`, favorites, presence/bluetooth, availability from `serverState`. Zones with `volumeModes: 2` get wrong absolute-volume commands |
| `Intercom` | `controls/intercoms.py` → `switch.py` | partial | V1 sub-controls (outputs, Pushbutton per the spec; `IntercomSubControl` in structure files) as switches only, each a device with model = its type below the Intercom. The doorbell (`bell` state) and `answer` are not visible; `securedDetails` unused |
| `AudioZoneV2` | `controls/alarm_media.py` → `media_player.py` | partial | Transport only (play, pause, next, previous, volume, step; stop maps to pause). Sub-entities (spec entities): sensors `serverState`, `clientState` (enums), `defaultVolume`, `alarmVolume`, `bellVolume`, `buzzerVolume`, `ttsVolume`, `maxVolume` (no 17.3 command sets them); binary sensors `power`, `isLocked` (lock); switch `bluetooth` (`bluetooth/{1|0}`); buttons `resetbluetoothpairings` (disabled by default) and `presence/on`, `presence/off` (when `details.presence` bit 2 is set). Missing: `tts`, favorites, `presenceFrom`/`presenceTo`, availability from `serverState`. Zones with `volumeModes: 2` get wrong absolute-volume commands |
| `Intercom` | `controls/intercoms.py` → `switch.py` | partial | V1 sub-controls as switches only. The doorbell (`bell` state) and `answer` are not visible; `securedDetails` unused |
| `IntercomV2` (Gen 2) | `controls/intercom_v2.py` → `intercom/` → `binary_sensor.py`, `switch.py`, `button`, `sensor` | partial | No camera or two-way audio. Intercoms of a trust member and custom devices are skipped. Secured Intercoms and outputs get no entities. The output buttons send `pulse`, which is not documented for Intercom subcontrols, and are untested on hardware |
| `AalEmergency` | `controls/aal_emergency.py` (specs) | implemented | Status (enum), alarm (binary sensor), disabled-until and reset input. Buttons `trigger`, `quit`, `disable/0`. Disabling for a time (`disable/{seconds}`) only via a direct command |
| `AalSmartAlarm` | `controls/aal_smart_alarm.py` (specs) | implemented | Alarm level (enum), alarm, cause, reset/leave flags, disabled-until. Buttons `confirm`, `startDrill`, `disable/0`. `disableEndTime` has no unit in the spec; read as seconds since 2009 (unverified) |
| `AlarmChain` | `controls/alarm_chain.py` (specs) | implemented | Alarm, urgent, EMS and acknowledged from the `activeAlarmType` bits; active and next alarm text, next level time, iterations. Button `quit`. The Tracker sub-control is built by `controls/tracker.py` |
| `AudioZone` (V1, Music Server) | `controls/audio_zone_v1.py` → `media_player` | partial | Play, pause, next/previous, on/off, volume set and step (`volstep`), shuffle (toggle), repeat, seek (`progress`), zone favourites as sources (`source/{1-8}`, names from `sourceList`); metadata and position. Music Server standby (`svpower`), AirPlay/Spotify Connect, event volumes and the cover missing |
| `MailBox` (parcel safe) | `controls/mailbox.py` (specs) | implemented | Parcel and mail received, notifications disabled (input) and until; buttons `confirmPacket`, `confirmMail`, `disableNotifications/0`. Disabling for a time only via a direct command. The Tracker sub-control is built by `controls/tracker.py` |
| `NfcCodeTouch` | `controls/nfc_code_touch.py` (specs) | partial | Last access and code change (unix ms), authentication type, online and NFC available (`deviceState` bits). One button per access output (`output/{n}`), not for a secured block (no visualisation password is sent). History, code management and NFC learning missing |
| `AudioZone` (V1, Music Server) | `controls/audio_zone_v1.py` → `media_player` | partial | Play, pause, next/previous, on/off, volume set and step (`volstep`), shuffle (toggle), repeat, seek (`progress`), zone favourites as sources (`source/{1-8}`, names from `sourceList`); metadata and position. Sub-entities (spec entities): sensors `serverState`, `clientState` (UPnP, `clientType` 1), `maxVolume` (no command), `equalizerSettings` (disabled); binary sensor `power`; switches `enableAirPlay` / `enableSpotifyConnect` (`enableairplay/{1|0}`, `enablespotifyconnect/{1|0}`); numbers `defaultVolume`, `alarmVolume`, `bellVolume`, `buzzerVolume`, `ttsVolume`, `mastervolume` (`<name>volume/{n}`); buttons `svpower/on`, `svpower/off`. The cover and setting the equalizer missing |

## Timers, central objects and other blocks

Central objects and other blocks registered in the `controls/` package.

| Control type | File | Status | Open gaps |
|---|---|---|---|
| `CentralLightController` | `controls/central.py` → `light` | partial | One light entity. On and off send `selectedcontrols/{ids}/on` and `.../reset` for all members; no entity without member ids. No states of its own: on if any member light controller is on (`activeMoods`; in the manual mode the circuits decide, as for the light controller itself). Attribute `members`. `setMoods` not implemented |
| `AlarmClock` | `controls/alarm_clock.py` (specs) | partial | Ringing, enabled, confirmation needed, next alarm, entries (list in the `entries` attribute), snooze/ringing countdowns, nightlight state. Buttons `snooze`, `dismiss`; numbers for prepare/ring/snooze duration and wake alarm volume; switch for sloping. Editing entries (`entryList/put`, `delete`), the wake sound and the nightlight settings are missing |
| `CentralAlarm`, `CentralAudioZone`, `CentralGate`, `CentralJalousie`, `CentralWindow` | `controls/central_objects.py` → `button` | partial | One button per documented command, sent as `selectedcontrols/{ids}/{command}` to all members. No states (the spec has none). CentralWindow `moveToPosition`, `open`/`close` on/off, `toggle`, `protection` missing; `CentralPresence` has no documented commands and gets no entity |
| `Daytimer`, `IRCDaytimer`, `IRCV2Daytimer`, `PoolDaytimer` | `controls/daytimer.py` (specs, also as sub-control) | partial | Value (sensor for analog, binary sensor for digital), operating mode, override remaining, reset/needs activation; buttons `pulse` and `stopOverride`. The room/pool controller daytimers are sub-controls: own device (model = their type) below the parent, disabled by default. Editing entries (`set`), `startOverride`, `default` and the mode names (`modeList`) missing; the IRCV2Daytimer custom temperature entries are not decoded |
| `Irrigation` | `controls/irrigation.py` (specs) | partial | Running, rain, expected/maximum precipitation, rain time; buttons `start`, `startForce`, `stop`; zone select (`select/{n}`, names from the `zones` state). Zone durations (`setDuration`, `setDurations`) not exposed. The Tracker sub-control is built by `controls/tracker.py` |
| `PulseAt` | `controls/pulse_at.py` (specs) | partial | Output active, start time (`HH:MM`), one-time pulse date, type; pulse duration number (`setPulseDuration`, a sensor when locked by logic); button `pulse`. `setTime`, `setOneTimePulse`, `setType` missing |
| `Remote` (media controller) | `controls/remote.py` → `remote.py` | implemented | Modes from `modeList` as activities (`mode/{id}`), on (`on`), off (`reset`), state from `mode`. `remote.send_command` sends the key commands; keys with a release command (volume, program, D-pad) get press and release. `favoritePad` and `timeout` not used |
| `Sequential` | `controls/sequential.py` (specs) → `select` | implemented | Active sequence (`activeSequence`), "Off" and the `sequences` from the details; `triggerSequence/{id}` |
| `SteakThermo` (Touch & Grill) | `controls/steak_thermo.py` (specs) | partial | Yellow/green temperatures and targets, alarms, alarm text, timer, device state, battery, power source; switches for touch protection and display always on; numbers for display brightness and timer duration; buttons `quitAlarm`, `startTimer`, `stopTimer`, `setThisActive`. `setSensor` (target and name) and `setActive/{index}` missing |
| `TouchDisplayController` (Touch Pure display) | `controls/touch_display_controller.py` (specs) | partial | Switches for do not disturb, night mode, eco, display, inputs disabled, automatic brightness; numbers for brightness, gain, rest mode brightness, speaker volume and rest delay; rest mode select; background colour sensor. Inputs/parameters driven by logic (`connectedInputs`, `connectedParameters`) get no control. `setBackgroundColor` and `setSettings` missing |
| `WallDisplayController` (Wall Display 10) | `controls/wall_display_controller.py` (specs) | partial | Switches for do not disturb, night, eco, inputs disabled, light mode, header style, adaptive brightness, ambient mode, screensaver; numbers for brightness, screensaver brightness, speaker/alarm/bell volume and ambient reactivation; button `navigateToEntryPoint`; background image sensor. Without `deviceUUID` no controls (commands are rejected); inputs/parameters driven by logic get no control. `navigateTo`, `setBackgroundImage`, `setQuickAccessControls` missing |

## Not implemented

`AlarmClock`, `LightController`.
`AlarmChain`, `LightController`.
`AlarmChain`, `AlarmClock`.

## Sources

Loxone's documents are not part of this repository. Download them from Loxone:

- [Structure File](https://www.loxone.com/wp-content/uploads/datasheets/StructureFile.pdf): format of `LoxAPP3.json` and the control types
- [Communicating with the Miniserver](https://www.loxone.com/wp-content/uploads/datasheets/CommunicatingWithMiniserver.pdf): commands, secured commands, events
- Code: `custom_components/loxone/`
