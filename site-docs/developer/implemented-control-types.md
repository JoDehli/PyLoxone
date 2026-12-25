# Implemented control types

Current state of the Loxone control types from the [Loxone Structure File](https://www.loxone.com/wp-content/uploads/datasheets/StructureFile.pdf) in the integration: which file handles them and what is still missing. The user-facing summary is on [Supported devices](../supported-devices.md). All files are in `custom_components/loxone/`.

Status: **implemented** = covers the Structure File spec, **partial** = works, with the gaps listed, **missing** = no entity.

Types marked `controls/…` are registered in the `controls/` package (see [Adding a control type](adding-a-control-type.md)). The File column names the registry module first, then the platform module that holds the entity class.

## Lighting

| Control type | File | Status | Open gaps |
|---|---|---|---|
| `LightControllerV2` | `controls/lights.py` → `light.py`, `switch.py` | partial | Moods as effects, master brightness (a single Dimmer/EIBDimmer circuit acts as master when there is no `masterValue`), on/off from moods and master value. `favoriteMoods` / `additionalMoods` unused; mood-maintenance commands missing. Presence detection is switched with the action `loxone.set_presence_detection` (`presence/on`, `presence/off`) |
| `Dimmer`, `EIBDimmer` | `controls/dimmers.py` → `light.py` (classes in `lights/dimmer.py`) | implemented | Cosmetic only: no min/max/step attributes |
| `ColorPickerV2` (also `ColorPicker`) | `light.py` (sub-control) | partial | HSV and color temperature work. Sequences and favorites missing; V1 `ColorPicker` unsupported |
| `LightController` | – | missing | |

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

## Sensors

| Control type | File | Status | Open gaps |
|---|---|---|---|
| `InfoOnlyAnalog` | `controls/basic.py` → `sensor.py` | implemented | State `error` not used. The JSON sometimes uses the type name `analog` |
| `InfoOnlyDigital` | `controls/basic.py` → `binary_sensor.py` | implemented | `text` / `image` / `color` not used. The JSON sometimes uses the type name `digital`. Reports `unknown` until the first event |
| `InfoOnlyText` | `controls/basic.py` → `sensor.py` | implemented | `details.format` ignored; no 255-character cap |
| `TextState` | `controls/basic.py` → `sensor.py` | implemented | Read-only. State capped at 255 characters, full text in the `text` attribute. `textAndIcon` is treated as plain text and not yet verified against a live event |
| `Meter` | `controls/meters.py` → `sensor.py` | implemented | `totalDay` / `totalWeek` / …, `displayType`, `powerName`, `storageMax` and the `reset` command missing |
| `PresenceDetector` | `controls/basic.py` → `binary_sensor.py` | implemented | Commands `{value}`, `time/{value}`, `presence/{value}`, `deactivate/{value}` missing |
| `SmokeAlarm` | `controls/basic.py` → `binary_sensor.py` | implemented | Alarm state from `level`. Commands `mute`, `confirm`, `servicemode/{number}`, `startDrill` missing |

## Climate and ventilation

| Control type | File | Status | Open gaps |
|---|---|---|---|
| `IRoomControllerV2` | `controls/hvac.py` → `climate.py`, `switch.py`, `sensor.py` | partial | A single target in an automatic mode sends `setComfortModeTemp` (the offset) by default, or, with the option *Room controller: set temperature as* = manual override, `override/3/{until}/{temp}`; the service `loxone.set_temporary_temperature` sends the same command with a chosen duration. `until` is seconds since 2009-01-01 UTC and is required: without it no override starts. `setecoplus*` commands are undocumented but accepted by the Miniserver. The temperature settings are read-only attributes of the climate entity: `comfort_temperature`, `comfort_temperature_cool`, `absent_min_offset`, `absent_max_offset`, `frost_protect_temperature`, `heat_protect_temperature` |
| `IRoomController` | `controls/hvac.py` → `climate.py` | partial | Timer commands, `stop` / `error` / `manualMode` missing; undocumented valve/prepare states to verify |
| `AcControl` | `controls/hvac.py` → `climate.py` | partial | Direct state access, `minTemp` / `maxTemp` ignored, stray `setMode` on power-off; no real instance tested |
| `ClimateController`, `ClimateControllerUS` | `controls/hvac.py` → `sensor.py` | partial | Only the request/demand relay. The mode numbering differs between the two types |
| `Ventilation` | `controls/fans.py` → `fan.py` | partial | Speed and presets on the fan platform, plus presence (binary sensor) and humidity, air-quality and outdoor-temperature (sensors) as sub-entities, which older versions created on the fan platform. `setMode/2..6` is undocumented and the preset ids are hardcoded |

## Energy

| Control type | File | Status | Open gaps |
|---|---|---|---|
| `Wallbox2` (Wallbox Gen. 2) | `controls/wallbox2.py` → `wallbox2.py` → `switch.py`, `select.py`, `number.py`, `binary_sensor.py`; sensors, `priority` and `modeUnplug` as specs in `controls/wallbox2.py` | implemented | Commands `allow/on`, `allow/off`, `setmode/<id>`, `manualLimit/<kW>`, `modeUnplug/<0-5>`. Sensors: `actual`/`total` (units from `actualFormat`/`totalFormat`, else kW/kWh), `session` (JSON; energy as state, connect/disconnect/start/power/user/price/extAuthority as attributes), `pricePerkWh`/`pricePerHour` (-1337 = no price), `limitedBy` (Wallbox Manager bits), `temporaryLimitation` (enum). Binary sensor `priority`. With `details.manager` the device has `via_device` = the WallboxManager (created first). `min`/`max` are assumed to be kW and verified only on an 11 kW Wallbox Gen. 2. Per configurable mode 1-5 (`details.modes`, followed by the pushed `modes` state): number limit (kW; not when `setByLogic`), number price (when the mode has `price`), text name; each sends `updateMode/<id>/<limit>/<uri-encoded name>/<price>/<icon>` with the other fields' current values, refused while the mode's limit is unknown. Switch attributes `connected_inputs` (`connectedInputs` bits), `ocpp` (plugin name), `icon_id` |
| `Wallbox` | `controls/wallbox2.py` (specs) | implemented | Not in structure file 17.3; seen with `actual`/`total` and `actualFormat`/`totalFormat`. Power and energy sensors. No commands |
| `LoadManager` | `controls/load_manager.py` → `load_manager.py` (sensor and binary_sensor platforms) | implemented | Read-only; the spec lists no commands. Power names follow `mode` (`currentPower` is "Average power" in Peak and Peak Overload mode, `peakOverloadPower` is "Current power" in Peak Overload mode). `lockedLoads` / `statusLoads` are bitmasks ("First Bit -> First Load"), also verified on firmware 17.3 with twelve loads. `availablePowerPeak`, `reducedLoads` and `isAnalog` are not in the structure file (16.0); their entities are disabled by default. `jLocked` is not exposed |
| `WallboxManager` | `controls/wallbox_manager.py` (specs) | implemented | Used and assigned power, eco/maximum power, prices; per root node assigned power (`actualN`) and charging limit reason (`limitedByN`, bits eco/strand/parent strand/Pmax). Units are not given by the spec; powers read as kW. Sensor `wallboxes`: number of `nodeType` Wallbox nodes in the tree, attribute `wallboxes` (title, node uuid, `ctrlUuid`, control name, group path). `getNodeValue/{uuid;uuid...}` polled every 30 s (one request for all nodes via the library's `_request_bare_reply`, while entities exist): per node used power, per child node assigned power and `limitedBy`, per group `fuse` (diagnostic), per wallbox node binary sensors `demand`/`priority`; unavailable when the request fails. No commands |

## Security, audio, intercom

| Control type | File | Status | Open gaps |
|---|---|---|---|
| `Alarm` | `controls/alarm_media.py` → `alarm_control_panel.py` | implemented | Arm home/night → `delayedon/0`, arm away/vacation → `delayedon/1` (Loxone has no separate night or vacation mode, so the state shows as armed home/away) |
| `AudioZoneV2` | `controls/alarm_media.py` → `media_player.py` | partial | Transport only (play, pause, next, previous, volume, step; stop maps to pause). Missing: `tts`, favorites, presence/bluetooth, availability from `serverState`. Zones with `volumeModes: 2` get wrong absolute-volume commands |
| `Intercom` | `controls/intercoms.py` → `switch.py` | partial | V1 sub-controls as switches only. The doorbell (`bell` state) and `answer` are not visible; `securedDetails` unused |
| `IntercomV2` (Gen 2) | `controls/intercom_v2.py` → `intercom/` → `binary_sensor.py`, `switch.py`, `button`, `sensor` | partial | No camera or two-way audio. Intercoms of a trust member and custom devices are skipped. Secured Intercoms and outputs get no entities. The output buttons send `pulse`, which is not documented for Intercom subcontrols, and are untested on hardware |

## Timers, central objects and other blocks

Central objects and other blocks registered in the `controls/` package.

| Control type | File | Status | Open gaps |
|---|---|---|---|
| `CentralLightController` | `controls/central.py` → `light` | partial | One light entity. On and off send `selectedcontrols/{ids}/on` and `.../reset` for all members; no entity without member ids. No states of its own: on if any member light controller is on (`activeMoods`; in the manual mode the circuits decide, as for the light controller itself). Attribute `members`. `setMoods` not implemented |

## Not implemented

`AlarmChain`, `AlarmClock`, `LightController`.

## Sources

Loxone's documents are not part of this repository. Download them from Loxone:

- [Structure File](https://www.loxone.com/wp-content/uploads/datasheets/StructureFile.pdf): format of `LoxAPP3.json` and the control types
- [Communicating with the Miniserver](https://www.loxone.com/wp-content/uploads/datasheets/CommunicatingWithMiniserver.pdf): commands, secured commands, events
- Code: `custom_components/loxone/`
