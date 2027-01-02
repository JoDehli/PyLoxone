# Implemented control types

Current state of the Loxone control types from the [Loxone Structure File](https://www.loxone.com/wp-content/uploads/datasheets/StructureFile.pdf) in the integration: which file handles them and what is still missing. The user-facing summary is on [Supported devices](../supported-devices.md). All files are in `custom_components/loxone/`.

Status, the same as on the user page: **implemented** (✅) = everyday use works completely, at most minor functions are missing; **partial** (🟡) = works, but something users expect in everyday use is missing; **missing** (❌) = no entity. Known gaps are listed in both cases. The list covers every type in structure file 17.3.

Types marked `controls/…` are registered in the `controls/` package (see [Adding a control type](adding-a-control-type.md)). The File column names the registry module first, then the platform module that holds the entity class.

## Lighting

| Control type | File | Status | Open gaps |
|---|---|---|---|
| `LightControllerV2` | `controls/lights.py` → `light.py`, `switch.py` | partial | Moods as effects, master brightness (a single Dimmer/EIBDimmer circuit acts as master when there is no `masterValue`), on/off from moods and master value. `favoriteMoods` / `additionalMoods` are the attributes `favorite_moods` / `additional_moods`; the mood, circuit and color commands are actions, see `light_actions.py`. The favorite colors can be set but not read. Presence detection is switched with the action `loxone.set_presence_detection` (`presence/on`, `presence/off`) |
| `ColorPickerV2` | `controls/lights.py` → `light.py` (sub-control, classes in `lights/colorpickers.py`) | partial | HSV and color temperature work. Sequences, daylight and favorite colors are set with actions on the light controller (`light_actions.py`), the daylight with its times and color temperatures (`set_daylight_config`). Its attributes `circuits` and `master_color` have `sequence`, and `sequence_index` from `sequenceColorIdx` (0 or higher while a sequence runs, else -1). The favorite colors are not read |
| `Dimmer`, `EIBDimmer` | `controls/dimmers.py` → `light.py` (classes in `lights/dimmer.py`) | implemented | Cosmetic only: no min/max/step attributes |
| `CentralLightController` | `controls/central.py` → `light` | partial | One light entity. On and off send `selectedcontrols/{ids}/on` and `.../reset` for all members; no entity without member ids. No states of its own: on if any member light controller is on (`activeMoods`; in the manual mode the circuits decide, as for the light controller itself). Attribute `members`. `setMoods` not implemented |
| `LightController` | – | missing | |
| `ColorPicker` | – | missing | Only a subcontrol of `LightController` |
| `LightsceneRGB` | – | missing | |

## Blinds, windows and gates

| Control type | File | Status | Open gaps |
|---|---|---|---|
| `Jalousie` | `controls/covers.py` → `cover.py` | implemented | `up/pulse`, `down/pulse`, `up`/`UpOff` and `down`/`DownOff` are used by the action `loxone.step_cover`. Commands `manualPosBlind`, `setAdjustingEndPos`, `endPosAdjustment` not used. States `locked`, `safetyActive` (bit 0 wind alarm, bit 1 open door or window, as in the Loxone app), `autoAllowed`, `infoText` and `deviceState` are read as attributes |
| `Window` | `controls/covers.py` → `cover.py` | implemented | `open/on`, `open/off`, `close/on` and `close/off` are used by the action `loxone.step_cover`. `slightlyOpen/` is exposed as the service `loxone.window_slightly_open`; `lockedReason` and the window type are read as attributes |
| `Gate` | `controls/covers.py` → `cover.py` | implemented | `preventOpen` / `preventClose` are the attributes `prevent_open` / `prevent_close`. `partiallyOpen` (spelled as in the Loxone web interface, `PartiallyOpen` in the structure file) is used by the action `loxone.gate_partially_open`; the command was checked on a Miniserver from a closed gate. Commands `forceOpen`, `forceClose`, `getState` not used |
| `WindowMonitor` | `controls/window_monitor.py` → `binary_sensor.py`, `sensor.py` | implemented | |
| `CentralJalousie`, `CentralWindow`, `CentralGate` | `controls/central.py` → `cover` | partial | One cover entity each, same `selectedcontrols/{ids}/{command}` scheme as `CentralLightController`: `FullUp`/`FullDown`, `fullopen`/`fullclose`, `open`/`close`, and `stop`. For `CentralJalousie` also `shade`, `auto` and `NoAuto` with the existing blind actions. Position and movement come from the members. Not used: `safetyActive` of `CentralJalousie` (in the Loxone app, not in the structure file), and `moveToPosition`, `slightlyOpen`, `toggle`, `protection` and the `open/[on/off]`, `close/[on/off]` commands of `CentralWindow` |

## Switches and inputs

| Control type | File | Status | Open gaps |
|---|---|---|---|
| `Switch` | `controls/basic.py` → `switch.py` | implemented | State `lockedOn` not used |
| `TimedSwitch` | `controls/basic.py` → `switch.py` | implemented | `turn_on` sends `pulse`, but nothing when a comfort switch (`isStairwayLs` false) is already on, because `pulse` would turn it off; the permanent `on` command is missing |
| `Pushbutton` | `controls/basic.py` → `button.py` | implemented | Only `pulse`; `on` / `off` missing |
| `Slider` | `controls/basic.py` → `number.py` | implemented | State `error` not used |
| `ValueSelector` | `controls/basic.py` → `number.py` | implemented | State `increaseOnly` not used |
| `TextInput` | `controls/basic.py` → `sensor.py`, `text.py` | implemented | Limits not used |
| `Radio` | `controls/radio.py` → `select.py` | implemented | `jLocked` is decoded and a locked block rejects selections. Commands `next` / `prev` missing |
| `UpDownDigital`, `LeftRightDigital` | `controls/up_down.py` → `button` | implemented | "UpDownLeftRight digital" in the structure file. Two buttons, `PulseUp` (up or right) and `PulseDown` (down or left). The commands to hold an output, `UpOn` / `UpOff` and `DownOn` / `DownOff`, are not used. Not tested on a Miniserver |
| `UpDownAnalog`, `LeftRightAnalog` | `controls/basic.py` → `number.py` | implemented | "UpDownLeftRight analog" in the structure file. State `error` not used. Not tested on a Miniserver |
| `Sequential` | `controls/sequential.py` → `select` | implemented | One select (`activeSequence`, `triggerSequence/{id}`); the option `off` is id 0. A locked block rejects selections. Not tested on a Miniserver |

## Sensors

| Control type | File | Status | Open gaps |
|---|---|---|---|
| `InfoOnlyAnalog` | `controls/basic.py` → `sensor.py` | implemented | State `error` not used. The JSON sometimes uses the type name `analog` |
| `InfoOnlyDigital` | `controls/basic.py` → `binary_sensor.py` | implemented | `text` / `image` / `color` not used. The JSON sometimes uses the type name `digital`. Reports `unknown` until the first event. The option `inverted_contacts` (uuids) inverts contacts whose 1 means closed; `text.on` is only shown in that list |
| `InfoOnlyText` | `controls/basic.py` → `sensor.py` | implemented | `details.format` ignored; no 255-character cap. `InfoOnlyText` and `TextState` controls without a letter or digit in their name are named after the `SystemScheme` that references them (`controls/scheme_cells.py`) and start disabled |
| `TextState` | `controls/basic.py` → `sensor.py` | implemented | Read-only. State capped at 255 characters, full text in the `text` attribute. `textAndIcon` is treated as plain text and not yet verified against a live event |
| `Meter` | `controls/meters.py` → `sensor.py` | implemented | `totalDay` / `totalWeek` / …, `displayType`, `powerName`, `storageMax` and the `reset` command missing |
| `PresenceDetector` | `controls/basic.py` → `binary_sensor.py` | implemented | `activeSince`, `locked`, `infoText` and `time` are the attributes `active_since`, `locked`, `locked_reason` and `overrun_time`; `activeUntil` and `lockedUntil`, which the spec does not name, are `active_until` and `locked_until`. `presence/{value}`, `deactivate/{value}` and `time/{value}` are the actions `loxone.activate_presence`, `loxone.deactivate_presence` and `loxone.set_presence_overrun_time`; the spec names no unit, they send seconds. The state `entries` of the `Tracker` sub-control is the activity log, which `loxone.get_control_history` returns (`tracker.py`). Command `{value}` is not used |
| `CentralPresence` | – | missing | The structure file lists the type, but no commands |
| `StatusMonitor` | `controls/status_monitor.py` → `sensor` | implemented | Read-only. One sensor: the status with the lowest `prio` that an input has; `numState{id}`, `numDef` and `inputStates` are attributes. `color` is not used. For a status monitor as input, the app shows the text of that one; here it is the status that `inputStates` has. Not tested on a Miniserver |
| `Tracker` | – | missing | Also a subcontrol of other types. Only those of a `PresenceDetector`, an `Alarm` and a `SmokeAlarm` are read, for their activity logs |

## Climate and ventilation

| Control type | File | Status | Open gaps |
|---|---|---|---|
| `IRoomControllerV2` | `controls/hvac.py` → `climate.py`, `switch.py`, `sensor.py` | partial | A single target in an automatic mode sends `setComfortModeTemp` (the offset) by default, or, with the option *Room controller: set temperature as* = manual override, `override/3/{until}/{temp}`; the service `loxone.set_temporary_temperature` sends the same command with a chosen duration. `until` is seconds since 2009-01-01 UTC and is required: without it no override starts. `setecoplus*` commands are undocumented but accepted by the Miniserver. The temperature settings are read-only attributes of the climate entity: `comfort_temperature`, `comfort_temperature_cool`, `absent_min_offset`, `absent_max_offset`, `frost_protect_temperature`, `heat_protect_temperature`. The schedule (subcontrol `IRCV2Daytimer`) is the attribute `schedule`, changed with `loxone.set_schedule` (`set/`), see `irc_schedule.py`; the operating modes and their order with `loxone.set_schedule_modes` (`modeslist/`). The current native target, the temporary comfort and excess energy offsets, the window state and the parsed override entries are exposed as read-only attributes when available. Further commands are actions, see `irc_actions.py`. Missing: `setshadingtemperaturecool` / `setshadingtemperatureheat`, `setComfortTolerance`, `setCoolingBoundary` / `setHeatingBoundary`, `activatePresenceSchedule`, `setFan` / `setAirDir` |
| `IRoomController` | `controls/hvac.py` → `climate.py` | partial | Timer commands, `stop` / `error` / `manualMode` missing; undocumented valve/prepare states to verify |
| `AcControl` | `controls/hvac.py` → `climate.py` | partial | `minTemp` / `maxTemp` ignored, stray `setMode` on power-off; `pauseUntil` / `pauseReason`, timed override and silent mode missing; no real instance tested |
| `ClimateController`, `ClimateControllerUS` | `controls/hvac.py` → `sensor.py`, `climate_controller.py` | partial | Linked-room demand relay. [Stage, status, demand percentages and switch-on threshold](../sensors.md#heating-diagnostics) are exposed on both types when reported. Attributes and actions (`setMode`, `startmodetimer`, `setMinimumTempCooling`, `setMaximumTempHeating`) are in `climate_controller.py`. On firmware 17.3 both blocks report `ClimateControllerUS`; `details.ctype` is 510 for the HVAC Controller and 487 for the Heating and Cooling Controller. Both use the modes 0 off, 1 auto, 2 heating, 3 cooling (recorded in the web interface). Stopping with `startmodetimer/{mode}/0/{modeend}` ignores both modes, although the specification says otherwise: 487 changes to the `modeend` of the start, 510 keeps its mode. When the timer runs out, 487 changes to `modeend` after about 10 seconds; 510 had not changed after 80 seconds, later is not known (measured on 17.3.12.11 without heating demand). On another Miniserver with the same firmware and a heating demand of 100%, 510 changed within a second, and stopping changed it to the `modeend` of the start, like 487; whether the demand is the reason is not known. So the stop action sends `setMode` afterwards. The structure file specification and the web interface disagree on which bit of `connectedParameters` (6 or 7) belongs to which outdoor temperature limit; the specification is used, not checked on a Miniserver. The older states of `ClimateController` (`autoMode`, `heatingTempBoundary`, ...) are not read. Missing: `setServiceMode`, `ventilation`, `useEmergency` and the ventilation and emergency timers |
| `Ventilation` | `controls/fans.py` → `fan.py` | partial | Speed and presets on the fan platform, plus presence (binary sensor) and humidity, air-quality and outdoor-temperature (sensors) as sub-entities, which older versions created on the fan platform. Presets come from `details.modes` and are sent with `setTimer`; the preset `Auto` sends `setTimer/0`. `ventReason`, `overwriteUntil` (Unix time) and `stoppedBy` are the attributes `ventilation_reason`, `timer_until` and `stopped_by`. The structure file calls reason 1 "increased ventilation" and 2 and 3 "reserved"; the names used here (humidity, temperature, air quality) are those of the Loxone app 17.3. The action `loxone.start_ventilation_timer` sends `setTimer` with a chosen interval. Timer profiles, `controlInfo`, `ackFilterChange` and the `setPresence…` / `setAbsence…` commands missing |
| `Heatmixer` | – | missing | |
| `SolarPumpController` | – | missing | |

## Water and wellness

| Control type | File | Status | Open gaps |
|---|---|---|---|
| `PoolController` | – | missing | |
| `Sauna` | – | missing | |
| `Irrigation` | – | missing | |

## Energy

| Control type | File | Status | Open gaps |
|---|---|---|---|
| `Wallbox2` (Wallbox Gen. 2) | `controls/wallbox2.py` → `wallbox2.py` → `switch.py`, `select.py`, `number.py`, `binary_sensor.py` | partial | Commands `allow/on`, `allow/off`, `setmode/<id>`, `manualLimit/<kW>`. `min`/`max` are assumed to be kW and verified only on an 11 kW Wallbox Gen. 2. `actual`, `total`, `session`, `modeUnplug`, `priority`, `pricePerHour`, `pricePerkWh`, `limitedBy`, `temporaryLimitation`, `loadshed` and `stateOfCharge` are attributes of the switch, `modeUnplug/<id>` is the action `loxone.set_wallbox_unplug_mode`. The switch also has the states of the other entities as attributes, and `setmode/<id>` and `manualLimit/<kW>` as the actions `loxone.set_wallbox_mode` and `loxone.set_wallbox_limit`. A value is left out if its input is not in `connectedInputs`, as in the Loxone app. The app also knows what the spec does not: `loadshed` 2 (reduced), `temporaryLimitation` 4 (start delayed), `stateOfCharge`, `vehicle` and `requestedEnergy` of the session, and a `modes` state without brackets. Not tested on a Miniserver: these attributes and the action. Command `updateMode`, learning a vehicle and the past sessions (subcontrol `Tracker`) missing |
| `EFM`, `EnergyFlowMonitor` (Energy Flow Monitor) | `controls/energy_flow_monitor.py` → `energy_flow_monitor.py` | partial | Read-only. One sensor (`Gpwr`); all other values and the node tree are attributes. Miniservers send the type `EFM` and the uuid of a state in `actualEfmState`; the spec documents `EnergyFlowMonitor` and the name of the state. `get/{period}` and `getNodeValue/{period}/{uuids}` are sent over HTTP by the action `loxone.get_energy_flow`; node uuids are separated by a comma as in the Loxone app, the spec documents a semicolon. Missing: statistics over time (StatisticV2), totals of the rest node (the Miniserver leaves it out of the reply). Sensor and action verified on a Miniserver Gen. 2 (firmware 17.3.12.11) with grid, loads and groups; production, export and storage are not verified |
| `LoadManager` | `controls/load_manager.py` → `load_manager.py` (sensor and binary_sensor platforms) | implemented | Read-only; the spec lists no commands. Power names follow `mode` (`currentPower` is "Average power" in Peak and Peak Overload mode, `peakOverloadPower` is "Current power" in Peak Overload mode). `lockedLoads` / `statusLoads` are bitmasks ("First Bit -> First Load"), also verified on firmware 17.3 with twelve loads. `availablePowerPeak`, `reducedLoads` and `isAnalog` are not in the structure file (16.0); their entities are disabled by default. `jLocked` is not exposed |
| `CarCharger` | – | missing | |
| `Wallbox` | – | missing | Not described in structure file 17.3 |
| `WallboxManager` | – | missing | |
| `EnergyManager` | – | missing | |
| `EnergyManager2` | – | missing | |
| `Fronius` | – | missing | |
| `PowerUnit` | – | missing | |
| `PVProductionForecast` | – | missing | |
| `SpotPriceOptimizer` | `controls/spot_price_optimizer.py` → `sensor` | partial | One sensor (`current`); the other states and the details are attributes. `start` and `cancel` are the actions `loxone.start_price_cycle` and `loxone.cancel_price_cycle`; `getForecasts` and `getCheapestForecasts` are `loxone.get_price_forecast` (over HTTP, registered in `__init__.py`). `currentPriceCategory` is not in the structure file, its values 1 to 4 are those of the Loxone app. Not used: `getNextDayCheckTime` and the states `veryLow`, `low`, `high` and `veryHigh`, which are not in the structure file either. Not tested on a Miniserver: the times, the price level, and hours with decimals in `start` |

## Security and access

| Control type | File | Status | Open gaps |
|---|---|---|---|
| `Alarm` | `controls/alarm_media.py` → `alarm_control_panel.py` | partial | Arm home/night → `delayedon/0`, arm away/vacation → `delayedon/1` (Loxone has no separate night or vacation mode, so the state shows as armed home/away). `quit`, `on/{number}` and `dismv/{number}` (1 disables the motion detection, the structure file has it the other way round) are the actions `loxone.alarm_acknowledge`, `loxone.alarm_arm_now` and `loxone.alarm_set_motion_detection`. `level`, `nextLevel`, `startTime` and `disabledMove` are the attributes `alarm_level`, `next_alarm_level`, `alarm_started` and `motion_detection`, the detail `presenceConnected` is `motion_detection_available`. An armed alarm with `level` 0 and `nextLevel` above 0 is `pending`. The state `entries` of the `Tracker` sub-control is the activity log, which `loxone.get_control_history` returns (`tracker.py`); its last two entries since `startTime` are `triggered_by`. Not tested on a Miniserver: `quit`, a triggered alarm and `pending` |
| `SmokeAlarm` | `controls/basic.py` → `binary_sensor.py` | partial | Alarm state from `level`, always with the device class smoke. `level` and `alarmCause` are the attributes `alarm_level` and `alarm_causes`; `nextLevel`, `startTime`, `acousticAlarm`, `testAlarm` and `areAlarmSignalsOff` are `next_alarm_level`, `alarm_started`, `acoustic_alarm`, `test_alarm` and `signals_off`; `timeServiceMode` is `service_mode` and `service_mode_until`. The state `entries` of the `Tracker` sub-control is the activity log (`tracker.py`); its entries since `startTime` are `triggered_by`. `confirm`, `mute`, `servicemode/{number}` and `startDrill` are the actions `loxone.smoke_alarm_acknowledge`, `loxone.smoke_alarm_mute`, `loxone.smoke_alarm_start_service_mode`, `loxone.smoke_alarm_stop_service_mode` and `loxone.smoke_alarm_start_test`, without the visualization password of a secured control. `servicemode/1` (without end) is deliberately not offered. The actions and the attributes other than `alarm_level` and `alarm_causes` are not yet checked on a real Miniserver. States `nextLevelDelay` and `nextLevelDelayTotal` not used |
| `AlarmChain` | – | missing | |
| `AalEmergency` | – | missing | |
| `AalSmartAlarm` | – | missing | |
| `CentralAlarm` | `controls/central.py` → `alarm_control_panel.py` | partial | One alarm panel, same `selectedcontrols/{ids}/{command}` scheme as `CentralLightController`: `delayedon`, `off`, and `on` and `quit` with the existing actions. If the block or a member is secured, the command is sent with the visualization password. The state comes from the members |
| `NfcCodeTouch` | – | missing | |
| `MailBox` | – | missing | |

## Audio and intercom

| Control type | File | Status | Open gaps |
|---|---|---|---|
| `AudioZoneV2` | `controls/alarm_media.py` → `media_player.py` | partial | Transport only (play, pause, next, previous, volume, step; stop maps to pause). Missing: `tts`, favorites, presence/bluetooth, availability from `serverState`. Zones with `volumeModes: 2` get wrong absolute-volume commands. With the entry option `audio_provider` = `external` no player is created; the separate integration `loxone_audio` provides them (`audio_provider.py`) |
| `Intercom` | `controls/intercoms.py` → `switch.py` | partial | V1 sub-controls as switches only. The doorbell (`bell` state) and `answer` are not visible; `lastBellEvents` and `securedDetails` unused |
| `IntercomV2` (Gen 2) | `controls/intercom_v2.py` → `intercom/` → `binary_sensor.py`, `switch.py`, `button`, `sensor` | partial | No camera or two-way audio. Intercoms of a trust member and custom devices are skipped. Secured Intercoms and outputs get no switch or button. The output buttons send `pulse`, the command of their type `Pushbutton`; confirmed on hardware |
| `AudioZone` | – | missing | |
| `CentralAudioZone` | – | missing | Same `selectedcontrols/{ids}/{command}` scheme as `CentralLightController` |

## Timers and schedules

| Control type | File | Status | Open gaps |
|---|---|---|---|
| `Daytimer` | `controls/daytimer.py` → `sensor` | partial | The actions `loxone.daytimer_start_override`, `loxone.daytimer_stop_override`, `loxone.daytimer_activate` (`pulse`) and `loxone.daytimer_set_schedule` (`set/`, see `daytimer_schedule.py`) are registered in `sensor.py`. `entriesAndDefaultValue` is the attribute `schedule`. The commands `default` and `modeslist` are not used. `override` is the remaining time in seconds, sent every second; the sensor shows the end instead (`override_until`). Commands verified on 17.3 with a digital and an analog Daytimer |
| `AlarmClock` | `controls/alarm_clock.py` → `sensor` | partial | One timestamp sensor (`nextEntryTime`); the other states are attributes. The actions `loxone.alarm_clock_snooze`, `loxone.alarm_clock_dismiss`, `loxone.alarm_clock_set_entry` (`entryList/put`, existing entries only) and `loxone.alarm_clock_set_options` are registered in `sensor.py`. `ringingTime` and `snoozeTime` are remaining seconds; the sensor shows the end instead. Missing: `entryList/delete`, `setBeepOn`, `setBrightnessInactive`, `setBrightnessActive` and the states `nextEntryMode`, `deviceState` and `deviceSettings`. Verified on 17.3.12.11: names with special characters after a change, ringing, snoozing, dismissing and both end times. Not verified: ringing until it stops by itself, `confirmation_needed`, wake sound and volume, the other durations, and a Touch Nightlight |
| `PulseAt` | – | missing | |
| `Hourcounter` | `controls/hourcounter.py` → `sensor` | partial | One sensor (`total`); `active`, `overdue`, `maintenanceInterval`, `remaining` and `overdueSince` are attributes. `reset` is the action `loxone.reset_maintenance_counter`. Not used: `resetAll`, `stateUnit` and `lastActivation` (a timestamp in the structure file, but the Loxone app subtracts it from `total`). Not tested on a Miniserver |

## Other devices

| Control type | File | Status | Open gaps |
|---|---|---|---|
| `Remote` | – | missing | |
| `SteakThermo` | – | missing | |
| `TouchDisplayController` | – | missing | |
| `WallDisplayController` | – | missing | |

## App links and views

`Application`, `MsShortcut`, `SystemScheme` and `Webpage` are links and views for the Loxone app and get no entity of their own.

## Sources

Loxone's documents are not part of this repository. Download them from Loxone:

- [Structure File](https://www.loxone.com/wp-content/uploads/datasheets/StructureFile.pdf): format of `LoxAPP3.json` and the control types
- [Communicating with the Miniserver](https://www.loxone.com/wp-content/uploads/datasheets/CommunicatingWithMiniserver.pdf): commands, secured commands, events
- Code: `custom_components/loxone/`
