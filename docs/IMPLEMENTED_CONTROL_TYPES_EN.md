# Loxone Structure File – Control Types & Integration into Home Assistant

Sources:
- `LoxoneStructureFile.pdf` (LoxAPP3.json structure)
- `custom_components/loxone/` (implementation)
- `docs/1700_Structure-File.txt` (text of the V17.0 Structure File, used for the spec quotes)
- `docs/CommunicatingWithMiniserver.txt` (V16.0; commands, secured commands, event tables)

> **Synced with `master` at `178bf82` (2026-11-11, version 0.10.3).** Commit hashes in this document are on `master` unless a branch is named. The `TextState`, `InfoOnlyText` and `LightControllerV2` plain-turn-on entries were updated at `5564b0e` (2026-11-15, version 0.11.0); the rest of the document was not re-synced then.

## Implemented Control Types (excerpt)

| Loxone Control-Type (Structure File) | HA platform / file | Status |
|---|---|---|
| `Alarm` | `alarm_control_panel.py` | implemented |
| `AlarmChain` | – | not implemented |
| `AlarmClock` | – | not implemented |
| `AudioZoneV2` | `media_player.py` | partial (transport subset: play/pause/next/prev/volume/step + stop→pause workaround; analysis + code examples done; **gaps: `tts`, favourites, presence/bluetooth, availability from serverState, `volumeModes: 2` zones would get wrong absolute-volume commands**; no real instance) |
| `ClimateController`, `ClimateControllerUS` | `sensor.py` (request/demand) | partial (demand relay implemented; analysis + code examples done; CC/US mode-numbering trap and type-branch precondition documented; no real instance) |
| `ColorPickerV2` (also `ColorPicker`) | `light.py` as subcontrol | partial (hsv/temp send + state parse; analysis + code examples done; **Bugs 1–3 fixed** in `7cc7c77` / `5867889`: `TWMin`/`TWMax` from details, no `temp(...,None)`, no silent no-op turn_on; **still open:** sequences + favorites completely missing**; V1 ColorPicker unsupported; no TunableWhite instance) |
| `Dimmer`, `EIBDimmer` | `light.py` | implemented (analysis done: essentially fully spec-covered; only cosmetic gaps – dead `step`/`_position`, no min/max/step attributes; code examples done) |
| `Gate` | `cover.py` | implemented |
| `InfoOnlyAnalog` | `sensor.py` | implemented (JSON sometimes uses type `analog` – see finding in the detail section) |
| `InfoOnlyDigital` | `binary_sensor.py` | implemented (JSON sometimes uses type `digital` – see finding in the detail section; reports `unknown` until the first event since `127f42a`) |
| `InfoOnlyText` / `TextState` | `sensor.py` | implemented in `5564b0e` (#529): `InfoOnlyText` → `LoxoneTextSensor` (state `text`; also text memory flags once "Use" is ticked in Loxone Config); `TextState` → read-only `LoxoneTextStateSensor` (state capped at 255 characters with the full text in the `text` attribute; `iconAndColor` as the attributes `loxone_icon` / `color`). Guarded by `tests/test_text_state.py`. **Open:** `textAndIcon` is treated as plain text – not yet verified against a live event; `InfoOnlyText` ignores `details.format` and has no 255-character cap | |
| `IRoomController` | `climate.py` | partial (spec-true after branch commits `e61e12e`, `e1aa4b7` – diffs verified in the doc section; remaining: timer commands, `stop`/`error`/`manualMode`, undocumented valve/prepare states to verify) |
| `IRoomControllerV2` | `climate.py`, `switch.py`, `sensor.py` | partial (analysis + code examples done; `setOperationMode` typo **fixed** in `cf51951`; `current_humidity` + `co2`/`co2_target` **done** in `d7f5906`; `setComfortModeTemp` sends the **offset** since `178bf82` (#545); `setecoplus*` commands are **undocumented but accepted by the Miniserver** (live check 2026-11-13) and kept; building-protection comparison and duplicate `_demand` assignment fixed on branch `fix/climate-building-protect-demand`) |
| `Intercom`, `IntercomV2` | `switch.py` (Intercom) | partial (V1 subcontrols as switches only; analysis + code examples done; **the actual doorbell (`bell` state) and `answer` are invisible**, securedDetails unused; IntercomV2 unimplemented; no real instance) |
| `Jalousie` | `cover.py` | implemented |
| `LightController` | – | not implemented |
| `LightControllerV2` | `light.py`, `switch.py` | partial (moods-as-effects, master brightness, on/off from moods + master value; **fixed** in `e43301f`: manual mode in `is_on`, `states[...]` hardening (its removal of `changeTo/99` was reverted in `1b30a52`, #539: plain turn-on sends `changeTo/99` again); `466ea0e`: `OFF_MOOD_IDS`; `b16204a` (#536): manual mood without a master dimmer follows the circuit subcontrols; `favoriteMoods`/`additionalMoods` unused; mood-maintenance commands missing) |
| `LightsceneRGB` | `light.py` (`lights/lightscene_rgb.py`) | partial, **PR #570 only (not yet on `master`)**: on/off, scenes as effects ("All on" = `on`); colour only as attributes (the Miniserver rejects `hsv(...)` as a command); scale of the `red`/`green`/`blue` states not in the spec – to verify |
| `Meter` | `sensor.py` | implemented (sub-sensors; **fixed** in `6441290`: `totalFormatNeg`, guarded by `tests/test_meter_sensors.py`) |
| `PresenceDetector` | `binary_sensor.py` | implemented |
| `Pushbutton` | `button.py` | implemented |
| `Radio` | `select.py` | implemented (`d614882`: `jLocked` decoded as JSON, locked block rejects selections, optionless blocks skipped; `next`/`prev` open) |
| `Slider` | `number.py` | implemented |
| `SmokeAlarm` | `binary_sensor.py` | implemented (`6f90986`: alarm state from `level`, not `areAlarmSignalsOff`; commands open) |
| `Switch` | `switch.py` | implemented |
| `TimedSwitch` | `switch.py` | implemented |
| `TextInput` | `sensor.py`, `text.py` | implemented |
| `ValueSelector` | `number.py` | implemented |
| `Ventilation` | `fan.py` | partial (presence/humidity/air-quality sub-sensors + speed/presets; analysis + code examples done; **Bug: `setMode/2..6` is undocumented**, hardcoded preset ids; no real instance) |
| `AcControl` | `climate.py` (AcControl) | partial (analysis + code examples done; bugs found: direct state access, `minTemp`/`maxTemp` ignored, stray `setMode` on power-off; no real instance) |
| `Window` | `cover.py` | implemented |
| `WindowMonitor` | `window_monitor.py` → `binary_sensor.py`, `sensor.py` | implemented (#524: `ba943f6`, `346e872`, `579b789`, `28ad74c` – see the "WindowMonitor" section at the end) |

## Open Items – To-do Overview (status: not yet implemented)

> This overview is the entry point for later sessions: it lists which types still have gaps. The detail-analysis sections below contain the Structure File ↔ code comparison for each type. Code examples for the missing commands are added step by step (one at a time).

### A) Types with missing **commands** (code examples planned)

| Type | Missing commands | Planned with code |
|---|---|---|
| **Jalousie** | `up`/`UpOff`, `down`/`DownOff`, `manualPosBlind/{pos}/{lamelle}`, `setAdjustingEndPos/{0/1}`, `endPosAdjustment/{bitmask}` | analysis + code examples done – see the "Jalousie" section below |
| **Gate** | `forceOpen`, `forceClose`, `PartiallyOpen`, `getState` (+ `stop`) | analysis + code examples done – see the "Gate" section below |
| **Window** | `open/on`, `open/off`, `close/on`, `close/off`, `slightlyOpen`, `stop` | analysis + code examples done – see the "Window" section below |
| **Pushbutton** | `on`, `off` (only `pulse` implemented) | planned – code examples in the "Pushbutton" section below |
| **TimedSwitch** | `on` (permanently active) – `turn_on` only sends `pulse` | planned – code examples in the "TimedSwitch" section below |
| **Radio** | `next`, `prev` | analysis + code examples done – see the "Radio" section below |
| **PresenceDetector** | `{value}`, `time/{value}`, `presence/{value}`, `deactivate/{value}` | analysis + code examples done – see the "PresenceDetector" section below |
| **SmokeAlarm** | `mute`, `confirm`, `servicemode/{number}`, `startDrill` | analysis + code examples done – see the "SmokeAlarm" section below |

### B) Types with only missing **states/details** (no open commands)

| Type | Missing states/details | Planned with code |
|---|---|---|
| **Switch** | `lockedOn`, `jLocked` | planned – code examples in the "Switch" section below |
| **Slider & ValueSelector** | `error`, `jLocked` (Slider) · `increaseOnly`, `jLocked` (ValueSelector) | planned – shared analysis + code examples in the "Slider & ValueSelector" section below |
| **TextInput** | `jLocked`, limits | partially: event handler now reads the `text` state (commit `6911e14`); `jLocked` and limits planned – see the "TextInput" section below (no real example in config) |
| **InfoOnlyAnalog** | `error` (+ type name `analog` vs. `InfoOnlyAnalog`) | planned – code examples in the "InfoOnlyAnalog" section below |
| **InfoOnlyDigital** | `text`/`image`/`color` (+ type name `digital` vs. `InfoOnlyDigital`) | planned – code examples in the "InfoOnlyDigital" section below |
| **Meter** | `totalDay`/`totalWeek`/…, `displayType`, `powerName`, `storageMax`, command `reset` | planned – code examples in the "Meter" section below (**fixed** in `6441290`: `totalNeg` falls back to `totalFormat`).** |
| **Radio** | `jLocked` | done – decoded with `helpers.parse_control_lock` and enforced in `select.py` (`d614882`; attribute `locked`); `next`/`prev`: analysis + code examples done – see the "Radio" section below |

### C) Implemented types **without** detail analysis (not examined at all yet)

**Section C is complete** – every remaining group was moved into its own section after the analysis (in order: `Alarm`, `IRoomController`, `IRoomControllerV2`, `AcControl`, `ClimateController`/`US`, `Ventilation`, `ColorPickerV2`, `AudioZoneV2`, `Dimmer`, `Intercom`, `LightControllerV2`). | Planned: the next step is the **implementation phase** – turn the code examples into repo code (quick wins first: Meter `totalFormatNeg`, `stop_cover` heuristics, `setOperationMode` typo, direct `states[...]` accesses).

Fixes already on this branch for types in this group (from the commit history, not yet reviewed in detail):

| Type | Commit | Change |
|---|---|---|
| `IRoomController` | `e61e12e` | uses the legacy IRoomController modes and commands from the spec |
| `IRoomControllerV2` | `e1aa4b7` → `178bf82` | `e1aa4b7` sent the absolute temperature with `setComfortModeTemp`; that was wrong (the Miniserver reads the argument as `comfortTemperatureOffset`) and is corrected in `178bf82` (#545) |
| `IRoomControllerV2` | `d7f5906` | `current_humidity` from `humidityActual`, `co2`/`co2_target` attributes (#534) |
| `Radio` | `d614882` | `jLocked` JSON decoding, lock enforcement, optionless blocks skipped |
| `SmokeAlarm` | `6f90986` | alarm state from `level` |
| `InfoOnlyDigital` & co. | `127f42a` | `unknown` until the first event, no `state` override |
| `LightControllerV2` | `466ea0e`, `b16204a` | `OFF_MOOD_IDS`; manual mood follows the circuits (#536) |
| `ColorPickerV2` | `7cc7c77`, `5867889` | complete commands, `TWMin`/`TWMax`, plain turn-on brightness |
| `WindowMonitor` | `ba943f6`, `346e872`, `579b789`, `28ad74c` | new: contacts and counters (#524) |
| `ClimateController` / `AcControl` | `c406497`, `e9f0c71` | no TypeError for economy range while states are missing; AC controls report °F when formatted in °F |
| `IRoomControllerV2` (sensor) | `c0b1a33` | override reasons labelled from the spec |
| `Alarm` | `d13ef23` | accepts text codes for secured alarms again (analysis + code examples done – see the "Alarm" section below) |

> The table is based on commit messages only and still needs a review of the diffs.

---

## Implementation Plan (next phase)

The analysis phase (groups A, B, C) is **complete** – every plan marker above refers to the detail sections below. Suggested phases for turning the code examples into real code. Rule for every step: small commit, run the existing tests (`tests/`), verify against the instance where one exists.

**Phase 0 – Safety net (before any code change)**
- Bring the test coverage for the touched platforms up to a baseline: at minimum event-handler + command-encode tests per class (pattern of `tests/test_climate_commands.py`).
- Decide the code style question once: prefer `.get()`-access for `states[...]` everywhere (no direct indexing) – this half of the bugs is one systematic change.

**Phase 1 – Real-bug fixes, all verifiable on this installation (quick wins, zero new user surface)**
1. ~~`sensor.py` Meter: `totalNeg` uses `totalFormat` instead of `totalFormatNeg`~~ **done** in `6441290` (`.get(format_key, totalFormat)` fallback + `tests/test_meter_sensors.py`).
2. ~~`cover.py`: `stop_cover` heuristics (Gate/Window)~~ **done** in `a802e1b` – Gate sends `stop` unconditionally (spec: unversioned); Window sends `stop` when a `targetPosition` state exists (MS ≥ 11.3), heuristic only as a pre-11.3 fallback; guarded by `tests/test_cover_stop.py`.
3. ~~`climate.py` IRCv2: the `setOperationMode` typo at line ~755 (`stopOverride` fallback in `set_preset_mode`)~~ **done** in `cf51951` – now `setOperatingMode/0`; guarded by `tests/test_climate_commands.py` (RED before the fix).
4. ~~Direct `states[...]` indexing~~ **done** in `64ad11d` / `700e27a` – all event handlers/attribute builders in `binary_sensor`, `button`, `number`, `text`, `select`, `switch`, `sensor` (TextSensor), `lightcontroller`, `cover` (Gate/Window/Jalousie; `targetPosition` optional since 11.3!) now route through `.get()`/guarded uuids; guarded "if key in states" patterns kept. Guarded by `tests/test_safe_states.py`. Kept already-safe sites (`lights/switch.py`, `sensor.py` sub-sensor loops).
5. ~~`lightcontroller.py`: no longer send `changeTo/99` blindly / resolve `[778]`~~ **done** in `e43301f` – `changeTo/99` removed: plain turn-on from off → `changeTo/{first mood id}` from the mood list (fallback `plus`, spec: next mood); while on, plain turn-on is a documented no-op. `is_on`: see the manual-mode finding below (replaces the exact-match `[778]` check). Plus the own-uuid debug guard and dead-code removal. Guarded by `tests/test_light_commands.py` (RED before: `[]`/`[0]` kept the controller "on"; plain turn-on sent nothing). **Superseded for the turn-on command by `1b30a52` (#539):** `changeTo/{first mood id}` left controllers dark in the field, so plain turn-on from off sends `changeTo/99` again, as every release from 2023 up to 0.10.1 did. 99 is not in the structure file, but Loxone's Lighting Controller documentation lists it as the predefined "All on" mood (0 = Off, 98 = Buzzer, 99 = All on; the block's "On" input activates 99). Verified live: the controllers answer with code 200 and then report `activeMoods` `[777]` ("Viel Licht"), the same as the on/off button of the Loxone app. The `is_on` logic and the no-op while on are unchanged.
6. ~~`colorpickers.py`: `temp(...,None)` guard (TunableWhite) + silent no-op in the brightness-only turn_on of the `RGBColorPicker`~~ **done** in `7cc7c77` (hardened in `5867889`): `TWMin`/`TWMax` from details, complete `temp(...)` in TunableWhite, `setBrightness` fallback in RGB. Sequence support (finding 4) stays in Phase 2/3.

**Phase 2 – Small feature additions with real instances (testable)**
0. Secured controls via cover (`isSecured`) – **not on `master`**: implemented on the local branch `feat/secured-controls-password` (`389114a`, unmerged, 44 commits behind `master`; `visu_password.py` does not exist on `master`, where only `alarm_control_panel.py` uses `SECUREDSENDDOMAIN`). Design on that branch (see "Gate"/"Secured Commands"): companion masked text helper "Visu Password for …" per secured control (`visu_password.py`, created by the `text` platform at setup), cover router `_send_cover_command` (secured → `SECUREDSENDDOMAIN` with the code from the helper; missing password → no send + warning instead of `Code: 500`). Password **RAM-only** (`hass.data`), re-enter after restart. Alarm is excluded (HA-native code prompt). `tests/test_secured_covers.py`.
- Switch/TimedSwitch/Pushbutton/Slider/ValueSelector/TextInput: `jLocked`/`lockedOn`/`error` as attributes + block of corresponding actions (each with a code-example and services).
- Meter: time-period counters (`totalDay`… as sub-sensors), `reset` service, `storageMax` attribute.
- Window/Gate: `stop` availability if this is supported by the spec (see sections).
- Radio: `next`/`prev` services.
- IRCv2/AcControl/ClimateController: attributes (override/pause reasons, min/max), corrected `current_humidity` in AcControl. ~~IRCv2 `current_humidity`/CO₂~~ **done** in `d7f5906`; ~~`setComfortModeTemp` offsets~~ **done** in `178bf82`.

**Phase 3 – Larger features per complete sections (with spec + examples in the sections)**
- ~~TextState in `text.py` (analogous to the TextInput pattern).~~ **done** in `5564b0e` (#529) – as a read-only sensor in `sensor.py`, not in `text.py`.
- LightControllerV2: favorites-sorted `effect_list`, `additionalMoods`, mood maintenance services (`learn`/`delete`/`setmoodname`), `circuitNames`/`daylightConfig` attributes.
- AudioZoneV2: `tts`, availability from `serverState`/`clientState`/`validOutputs`, attributes; only afterwards `volumeModes: 2` handling (needs real zone to verify).
- PresenceDetector/SmokeAlarm/Alarm/Ventilation: remaining commands/services per section.

**Phase 4 – Only with test instance ("verify empirically")**
- Intercom (do not bell until then) / IntercomV2, Ventilation command set (`setTimer`, `ventReason`), ClimateControllerCC/US features, AcControl min/max per states, sequence/`daylight` in ColorPickerV2, IRCv2 `connectedInputs` bit check.

**Ordering rationale:** Phase 1 removes real bugs without new user surface; Phase 2 uses each section's code examples where an instance to verify exists; Phases 3/4 need the sections as a construction manual and/or a real device.

Filter for "not before" markers: all blockquotes marked `> Verify` in the sections are preconditions for the corresponding step.

---

## Many Structure File types are (currently) not implemented as HA entities

E.g. (from the TOC of the Structure File):
`AalEmergency`, `AalSmartAlarm`, `AlarmChain`, `AlarmClock`, `Application`, `AudioZone`, `CarCharger`,
`Central Objects`, `Daytimer`, `EnergyManager`, `EnergyManager2`, `EnergyFlowMonitor`, `Fronius`,
`Heatmixer`, `Hourcounter`, `Irrigation`, `LoadManager`, `MailBox`, `MsShortcut`, `PoolController`,
`PVProductionForecast`, `PulseAt`, `Remote`, `Sauna`, `Sequential`, `SolarPumpController`,
`SpotPriceOptimizer`, `StatusMonitor`, `SteakThermo`, `SystemScheme`, `TimedSwitch` (implemented),
`Tracker`, `UpDownLeftRight digital/analog`, `Webpage`, `PowerUnit`, `Wallbox2`,
`WallboxManager`, `NFC Code Touch`, `MailBox`, etc.

> Note: The list above is based on the TOC of the Structure File PDF and on the `get_all(...)` calls in the code.

## Jalousie – Detail Analysis (Structure File vs. implementation)

Source structure: `LoxoneStructureFile.pdf` (section *Jalousie*, pages 86–89),  
Implementation: `custom_components/loxone/cover.py` (`LoxoneJalousie`), real states from `config_entry-loxone.json`.

### Implemented
**HA cover functions:**
- `open_cover` → command `FullUp` ✅
- `close_cover` → command `FullDown` ✅
- `stop_cover` → command `stop` ✅
- `set_cover_position` → command `manualPosition/{mapped}` ✅
- `open_cover_tilt` / `close_cover_tilt` / `set_cover_tilt_position` → `manualLamelle/{mapped}` ✅
- `enable_sun_automation` → `auto` ✅
- `disable_sun_automation` → `NoAuto` ✅
- `quick_shade` → `shade` ✅

**States / attributes from the Structure File:**
- `up` → movement upwards (`_is_opening`) ✅
- `down` → movement downwards (`_is_closing`) ✅
- `position` → converted position (`_position`, Loxone 0=upper/1=lower ↔ HA 0=closed/100=open via `map_range`) ✅
- `shadePosition` → converted louvre position (`_tilt_position`) ✅
- `autoActive` / `infoText` → used for the automatic state and text, with fallback to `autoState` / `autoInfoText` (commit `7cfea6e`) ✅
- `isAutomatic` / `animation` from details are used ✅
- `targetPosition` is read for automatic blinds (`states.get("targetPosition")`) ✅

**HA properties:**
- `current_cover_position`, `current_cover_tilt_position`, `is_closed`, `is_opening`, `is_closing`, `target_position`, `device_class`, `extra_state_attributes` ✅
- `supported_features`: positioning, tilt only for device type *Blind* (`device_class == BLIND`) ✅

### Not implemented / only partially implemented
**Details (not evaluated):**
- `type` – subtype: `348` = AutoJalousie, `502` = Roof Shade (present in the real config on automatic blinds; interesting for device info / icons)
- `availableModes`, `hasEndposition`, `mode`, `learningStep` – documented as "ConfigMode, not documented" – leave unimplemented

**States (not evaluated):**
- `safetyActive` – safety shutdown active (automatic blinds only)
- `autoAllowed` – automatic allowed (automatic blinds only)
- `locked` – output QI in Loxone Config; **overrules `safetyActive`** (even moving to the safety position is then forbidden)
- `jLocked` – object lock, not in the PDF state list, present in the real config (`details.jLockable: true`)
- `deviceState` – 0 = no device, 1 = offline, 2 = online (since 11.3)
- `targetPositionLamelle` – slats target position (0 = horizontal, 1 = vertical)
- `adjustingEndPos` – bitmask while end-position adjustment is active (see command `endPosAdjustment`)

**Commands not implemented:**
- `up` / `UpOff` – start/stop upward movement (joystick behaviour, no target position)
- `down` / `DownOff` – start/stop downward movement
- `manualPosBlind/{targetPosition}/{targetLamellePosition}` – position **and** louvres in one command
- `setAdjustingEndPos/{0/1}` – end-position adjustment mode (expert permission!)
- `endPosAdjustment/{outputBitmask}` – drive the outputs in adjust mode

**Command semantics to keep in mind (spec page 88 f.):**
- `setAdjustingEndPos/1` must be **resent every 5000 ms**, otherwise the mode disables itself after 15 s of silence
- In adjust mode, `endPosAdjustment/{bitmask}` must be **resent every 200 ms**; outputs turn off after 600 ms without repetition (safety precaution)
- Bitmask: `0x00` both off, `0x01` down on, `0x02` up on, `0x03` both on

**Defensive issues in the code:**
- `event_handler` (line 411 ff.) uses **direct access** `self.states["position"]`, `self.states["up"]`, ... in the condition → `KeyError` risk on instances with a reduced state set (the real simple instance `Buero Tuere` only has `up/down/position/shadePosition` – fine there, but e.g. without `up` any crash is possible)

**Other real-config facts (10 instances):**
- Simple blinds: `details.jLockable: false`, *no* automatic states, `animation: 1` (shutters)
- Automatic blinds: `jLockable: true`, all automatic states incl. `autoInfoText`/`autoState` **and** `autoActive`/`infoText`, `type: 348`, `controlHistory`/`hasHistory`
- The fallback chain from commit `7cfea6e` (`autoActive`→`autoState`, `infoText`→`autoInfoText`) therefore matches the real layout.

### Code examples (guidance for later sessions – do NOT copy into the repo code directory)

> All UUIDs below are generated example UUIDs, **not** taken from the real config.

**Example instance (fictional, automatic blind, modelled on the real config):**
```json
{
  "name": "Example Auto Blind",
  "type": "Jalousie",
  "uuidAction": "a01b2c3d-4e5f-4a6b-9c8d-0123456789ab",
  "details": {
    "jLockable": true, "controlHistory": true, "hasHistory": 20,
    "isAutomatic": true, "animation": 0, "type": 348
  },
  "states": {
    "jLocked":              "f1e2d3c4-b5a6-4978-8a9b-0c1d2e3f4a5b",
    "up":                   "11223344-5566-4a77-889a-bbccddeeff00",
    "down":                 "22334455-6677-4b88-99ab-ccddeeff0011",
    "position":             "33445566-7788-4c99-0abd-deeff0011223",
    "shadePosition":        "44556677-8899-4daa-aabe-eff001122334",
    "safetyActive":         "55667788-99aa-4ebb-bb0f-eff0011223344",
    "autoAllowed":          "66778899-aabb-4fcc-cc10-ff00112233445",
    "autoActive":           "778899aa-bbcc-4ddd-d121-0011223344556",
    "locked":               "8899aabb-ccdd-4eee-e232-1122334455667",
    "infoText":             "fa09b074-0024-8144-8fbc-000000000001",
    "autoInfoText":         "fa09b074-0024-8145-8fbc-000000000002",
    "autoState":            "fa09b074-0024-8146-8fbc-000000000003",
    "deviceState":          "fa09b074-0024-8147-8fbc-000000000004",
    "targetPosition":       "fa09b074-0024-8148-8fbc-000000000005",
    "targetPositionLamelle": "fa09b074-0024-8149-8fbc-000000000006",
    "adjustingEndPos":      "fa09b074-0024-814a-8fbc-000000000007"
  }
}
```

#### 1. Init the lock/safety flags in `__init__`

```python
def __init__(self, **kwargs):
    super().__init__(**kwargs)
    # ... existing code ...

    # NEW: locks and device states, defensively per instance
    self._j_locked = False        # state jLocked (object lock)
    self._locked = False          # state locked (QI input - overrules safetyActive)
    self._safety_active = False   # state safetyActive
    self._auto_allowed = None     # state autoAllowed
    self._device_state = None     # state deviceState (0/1/2, since 11.3)
    self._target_tilt_loxone = None   # state targetPositionLamelle
    self._adjusting_end_pos = 0   # state adjustingEndPos bitmask (active adjust mode)
    # detail subtype: 348 = AutoJalousie, 502 = Roof Shade
    self._sub_type = kwargs.get("details", {}).get("type")
```

#### 2. `event_handler`: defensive state access + new states

Restructure the big `if` into guarded single lookups so a missing state never raises:

```python
async def event_handler(self, e):
    updated = False

    for key, attr in (("position", "_position_loxone"),
                      ("shadePosition", "_tilt_position_loxone")):
        uuid = self.states.get(key)
        if uuid and uuid in e.data:
            setattr(self, attr, float(e.data[uuid]) * 100.0)
            updated = True

    if self._position_loxone is not None:      # keep existing conversion
        loxone = self._position_loxone
        self._position = map_range(loxone, 0, 100, 100, 0)
        self._closed = self._position == 0
        self._tilt_position = map_range(self._tilt_position_loxone, 0, 100, 100, 0)

    for key, attr in (("up", "_is_opening"), ("down", "_is_closing")):
        uuid = self.states.get(key)
        if uuid and uuid in e.data:
            setattr(self, attr, e.data[uuid])
            updated = True

    if self._is_automatic:
        uuid = self.states.get("targetPosition")
        if uuid and uuid in e.data:
            self._target_position = map_range(float(e.data[uuid]) * 100.0, 0, 100, 100, 0)
            updated = True
        uuid = self.states.get("targetPositionLamelle")
        if uuid and uuid in e.data:
            self._target_tilt_loxone = e.data[uuid]
            updated = True

    # NEW: locks and safety (automatic + jLockable instance)
    for key, attr in (("jLocked", "_j_locked"),
                      ("locked", "_locked"),
                      ("safetyActive", "_safety_active"),
                      ("autoAllowed", "_auto_allowed"),
                      ("deviceState", "_device_state"),
                      ("adjustingEndPos", "_adjusting_end_pos")):
        uuid = self.states.get(key)
        if uuid and uuid in e.data:
            value = e.data[uuid]
            if attr in ("_j_locked", "_locked", "_safety_active"):
                value = bool(value)
            setattr(self, attr, value)
            updated = True

    # existing auto text/state handling (autoActive/infoText with fallback) unchanged

    if updated:
        self.schedule_update_ha_state()
```

#### 3. Block manual commands while locked

```python
@property
def _is_blocked(self) -> bool:
    """Manual commands are ignored by the Miniserver in these cases."""
    # locked (QI) overrules safetyActive - even the safety position is forbidden
    return bool(self._j_locked) or bool(self._locked)

def open_cover(self, **kwargs) -> None:
    if self._is_blocked:
        _LOGGER.debug("Jalousie %s is locked, ignoring open_cover", self.name)
        return
    # ... existing FullUp ...
```

Analogously in `close_cover`, `set_cover_position`, tilt functions, `enable_sun_automation` (automatic probably started the block anyway – `autoAllowed` false means no `auto` command makes sense).

#### 4. Manual movement commands as entity services

`up`/`down` (continuous movement until `UpOff`/`DownOff`) are the analogue of the Window jog mode – useful for "move up until further notice" without a target position:

**(a) `cover.py` – registration (like other platforms):**

```python
platform.async_register_entity_service(
    "blind_move_up",       # -> cover.blind_move_up
    {vol.Optional("start", default=True): cv.boolean},
    "async_blind_move_up",
)
platform.async_register_entity_service(
    "blind_move_down",     # -> cover.blind_move_down
    {vol.Optional("start", default=True): cv.boolean},
    "async_blind_move_down",
)
platform.async_register_entity_service(
    "manual_pos_blind",    # -> cover.manual_pos_blind
    {vol.Required("position"): vol.All(vol.Coerce(int), vol.Range(min=0, max=100)),
     vol.Required("position_lamelle"): vol.All(vol.Coerce(int), vol.Range(min=0, max=100))},
    "async_manual_pos_blind",
)
```

**(b) methods in class `LoxoneJalousie`:**

```python
async def async_blind_move_up(self, start) -> None:
    """Continuous movement up ('up' / 'UpOff')."""
    if self._is_blocked:
        return
    value = "up" if start else "UpOff"
    self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value=value))
    self.async_schedule_update_ha_state()

async def async_blind_move_down(self, start) -> None:
    """Continuous movement down ('down' / 'DownOff')."""
    if self._is_blocked:
        return
    value = "down" if start else "DownOff"
    self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value=value))
    self.async_schedule_update_ha_state()

async def async_manual_pos_blind(self, position, position_lamelle) -> None:
    """Loxone command 'manualPosBlind/{pos}/{lamelle}': position AND slats in one go."""
    if self._is_blocked:
        return
    self.hass.bus.async_fire(
        SENDDOMAIN,
        dict(uuid=self.uuidAction,
             value=f"manualPosBlind/{int(position)}/{int(position_lamelle)}"),
    )
    self.async_schedule_update_ha_state()
```

**(c) `custom_components/loxone/services.yaml` – entries:**

```yaml
blind_move_up:
  description: >
    Starts (start: true) or stops (start: false) continuous upward movement of the
    Loxone blind (Loxone commands 'up' / 'UpOff') without a target position.
  target:
    entity:
      integration: loxone
      domain: cover
  fields:
    start:
      description: true = start moving up, false = stop moving up.
      example: true

blind_move_down:
  description: >
    Starts or stops continuous downward movement of the Loxone blind
    (Loxone commands 'down' / 'DownOff') without a target position.
  target:
    entity:
      integration: loxone
      domain: cover
  fields:
    start:
      description: true = start moving down, false = stop moving down.

manual_pos_blind:
  description: >
    Moves a Loxone blind to a position and sets the slats at the same time
    (Loxone command 'manualPosBlind/{pos}/{lamelle}').
  target:
    entity:
      integration: loxone
      domain: cover
  fields:
    position:
      description: "Blind position: 0 = fully open, 100 = fully closed."
      example: 50
    position_lamelle:
      description: "Slats position: 0 = horizontal, 100 = vertical."
      example: 0
```

**(d) translations `{de,en}.json` under `"services"`:**

```json
"blind_move_up": {
  "name": "Jalousie Dauerlauf auf",
  "description": "Startet/stoppt die Dauerfahrt aufwärts (Kommandos 'up' / 'UpOff')."
},
"blind_move_down": {
  "name": "Jalousie Dauerlauf ab",
  "description": "Startet/stoppt die Dauerfahrt abwärts (Kommandos 'down' / 'DownOff')."
},
"manual_pos_blind": {
  "name": "Position und Lamellen setzen",
  "description": "Setzt Position und Lamellen gleichzeitig (Kommando 'manualPosBlind/{pos}/{lamelle}')."
}
```

With the analogous English entries.

#### 5. Expert mode: end-position adjustment

**Safety warning:** `setAdjustingEndPos` requires **expert mode permission** on the Miniserver, and both commands rely on keep-alive repetition (5 s / 200 ms intervals). Suggested implementation: a cancellable background task for the 200 ms repeats.

```python
# in __init__:
self._endpos_repeat_task = None

async def async_set_adjusting_end_pos(self, on: bool) -> None:
    """Loxone command 'setAdjustingEndPos/{0|1}': enter/leave adjustment mode.

    The mode must be kept alive; the Miniserver disables it after 15 s without
    a command - we resending it every 5 s while the mode is active.
    """
    value = 1 if on else 0
    self.hass.bus.async_fire(
        SENDDOMAIN, dict(uuid=self.uuidAction, value=f"setAdjustingEndPos/{value}")
    )
    if on:
        # keep-alive task (started once per entry into adjust mode)
        async def _keepalive():
            await asyncio.sleep(5)
            await self.async_set_adjusting_end_pos(True)   # resend every 5 s
        self._adjust_keepalive_task = self.hass.async_create_task(_keepalive())
    else:
        if getattr(self, "_adjust_keepalive_task", None):
            self._adjust_keepalive_task.cancel()
            self._adjust_keepalive_task = None
        self._endpos_repeat_task = None   # stop output repeats too

async def async_end_pos_adjustment(self, bitmask: int) -> None:
    """Drive the outputs in adjust mode ('endPosAdjustment/{0..3}').

    bitmask: 0 = both off, 1 = down, 2 = up, 3 = both.
    Per spec, active outputs switch off after 600 ms unless the command is
    repeated every 200 ms - therefore we repeat until the mode ends.
    """
    if not self._adjusting_end_pos:
        _LOGGER.warning("End position adjustment not active on %s - "
                        "send setAdjustingEndPos/1 first", self.name)
        return

    async def _repeat():
        while self._adjusting_end_pos:
            self.hass.bus.async_fire(
                SENDDOMAIN,
                dict(uuid=self.uuidAction, value=f"endPosAdjustment/{int(bitmask)}"),
            )
            await asyncio.sleep(0.2)   # spec: repeat every 200 ms

    if self._endpos_repeat_task:
        self._endpos_repeat_task.cancel()
    self._endpos_repeat_task = self.hass.async_create_task(_repeat())
```

Both exposed as services (`blind_set_adjusting_end_pos`, `blind_end_pos_adjustment`) in the same three-building-block pattern as in example 4 – services.yaml + translations analog. **Deliberately not wired to any UI.**

> Known gap in this sketch: `adjustingEndPos` events provide the true mode state; the keep-alive should rather be driven by that state (e.g. an `async_track_state_change`-style guard) than by the initial request. Verify empirically which events arrive when.

#### 6. Expose the new states as attributes

```python
# in extra_state_attributes:
"j_locked": self._j_locked,
"locked": self._locked,             # QI - overrules safetyActive
"safety_active": self._safety_active,
"auto_allowed": self._auto_allowed,
"device_state": self._device_state, # 0 no device / 1 offline / 2 online
"target_tilt_position": self._target_tilt_loxone,
"adjusting_end_pos": self._adjusting_end_pos,
"sub_type": self._sub_type,         # 348 = AutoJalousie, 502 = Roof Shade
```

Optional icon/status hints:

```python
@property
def icon(self):
    if self._locked:
        return "mdi:lock-alert"          # fully blocked by QI
    if self._safety_active:
        return "mdi:shield-alert"        # safety shutdown (e.g. wind)
    return self._attr_icon
```

### Conclusion
The Jalousie is **functionally implemented** in the cover platform (open, close, stop, position, louvres, automatic, shade), but **many state details** (`safetyActive`, `locked`, `autoAllowed`, `deviceState`, `targetPositionLamelle`, `adjustingEndPos`), **manual movement commands** (`up`/`down` with Off, `manualPosBlind`) and the **expert-mode end-position adjustment** (`setAdjustingEndPos`, `endPosAdjustment` with 5 s / 200 ms keep-alive semantics) are missing.


## Gate – Detail Analysis (Structure File vs. implementation)

Source structure: `LoxoneStructureFile.pdf` (section *Gate*, page 67 f.),  
Implementation: `custom_components/loxone/cover.py` (`LoxoneGate`, line ~102).

### Implemented
**HA cover functions:**
- `open_cover` → command `open` ✅
- `close_cover` → command `close` ✅
- `stop_cover` → sends `stop` (**fixed** in `a802e1b`: previously `open`/`close` heuristic; see the "Gate" section)

**States / attributes:**
- `position` → `_position` ✅ (spec: 0 = closed, 1 = open; × 100 in the code)
- `active` → movement direction (`_is_opening` for 1, `_is_closing` for -1) ✅

**Details/properties:**
- `animation` → `device_class`: 0 = `GARAGE`, 1–3 = `GATE`, 4–5 = `DOOR` ✅

### Not implemented / only partially implemented
**States (not evaluated) – all present in the real instance:**
- `preventOpen` – 1 = gate must not be opened (e.g. safety: person/object below)
- `preventClose` – 1 = gate must not be closed
- `jLocked` – object lock (`details.jLockable: true` in the real config; not in the PDF state list)

**Commands (not implemented):**
- ~~`stop`~~ – **exists in the spec without a version note**; **fixed** in `a802e1b`: `stop_cover` now sends it unconditionally (previously: opposite end position heuristic). Same wrong-behaviour pattern as the old Window `stop_cover` (Window fixed in the same change: explicit `stop` when a `targetPosition` state exists = MS ≥ 11.3, heuristic only as pre-11.3 fallback)
- `forceOpen` – stops a moving gate, then opens (since **V12.1**)
- `forceClose` – stops a moving gate, then closes (since **V12.1**)
- `PartiallyOpen` – moves the gate to the configured partially open position (since **14.2**)
- `getState` – fetches the current state `[direction, position]` (since **16.2**); relevant for an initial pull after reconnect (the integration is purely event-driven – positions before the first event are unknown)

**Defensive issues in the code:**
- ~~`__init__` uses **direct access** `kwargs["states"]["position"]` / `["active"]`~~ **fixed** in `700e27a` (`.get()`)
- `event_handler` likewise: `self.states["position"]` direct access in the condition
- `open_cover`/`close_cover` are **not blocked** while `preventOpen`/`preventClose`/`jLocked` is active (the Miniserver ignores such commands, UX-wise fail-fast is better)
- Extra details in the real config (`controlHistory`, `hasHistory`) not in the spec, not implemented (same as Jalousie/Window)

### Occurrences in the real structure (`config_entry-loxone.json`)
- 1 instance: `Tor fuer Test`, `details: {jLockable: true, controlHistory: true, hasHistory: 20, animation: 0}` (garage door), `isSecured: true`
- States: `jLocked`, `position`, `active`, `preventOpen`, `preventClose`

### Code examples (guidance for later sessions – do NOT copy into the repo code directory)

> All UUIDs below are generated example UUIDs, **not** taken from the real config.

**Example instance (fictional, modelled on the real one):**
```json
{
  "name": "Example Gate",
  "type": "Gate",
  "uuidAction": "6d5a3c81-0f24-4b97-a12e-83f609cd7b15",
  "details": { "jLockable": true, "controlHistory": true, "hasHistory": 20, "animation": 0 },
  "states": {
    "jLocked":     "920715e6-3c84-4a06-b5d8-71f9024ea630",
    "position":    "a318c257-6db9-4e50-91cf-24e807b3c142",
    "active":      "b429d368-7eca-4f61-02d6-35f918c4d253",
    "preventOpen":  "c53ae479-8fdb-4072-13e7-400a29d5e364",
    "preventClose": "d64bf58a-0fec-4183-24f8-51b30ae6d475"
  }
}
```

#### 1. Init lock/prevention flags in `__init__` (+ defensive state UUIDs)

```python
def __init__(self, **kwargs):
    super().__init__(**kwargs)
    self.hass = kwargs["hass"]
    states = kwargs.get("states", {}) or {}

    # NEW: defensive - direct access kwargs["states"]["position"] raised KeyError
    self._position_uuid = states.get("position")
    self._state_uuid = states.get("active")

    self._position = None
    self._is_opening = False
    self._is_closing = False

    # NEW: locks / prevent flags
    self._j_locked = False      # state jLocked (details.jLockable)
    self._prevent_open = False  # state preventOpen
    self._prevent_close = False # state preventClose

    self.type = "Gate"
    self._attr_device_info = get_or_create_device(
        self.unique_id, self.name, self.type, self.room
    )
```

#### 2. `event_handler`: defensive access + prevent/jLocked states

```python
async def event_handler(self, event):
    updated = False

    position_uuid = self.states.get("position")
    if position_uuid and position_uuid in event.data:
        self._position = float(event.data[position_uuid]) * 100.0
        self._closed = self._position == 0
        updated = True

    if self._state_uuid and self._state_uuid in event.data:
        direction = event.data[self._state_uuid]
        self._is_closing = direction == -1
        self._is_opening = direction == 1
        updated = True

    # NEW: prevent flags + jLocked
    j_locked_uuid = self.states.get("jLocked")
    if j_locked_uuid and j_locked_uuid in event.data:
        self._j_locked = bool(event.data[j_locked_uuid])
        updated = True
    for key, attr in (("preventOpen", "_prevent_open"),
                      ("preventClose", "_prevent_close")):
        uuid = self.states.get(key)
        if uuid and uuid in event.data:
            setattr(self, attr, bool(event.data[uuid]))
            updated = True

    if updated:
        self.schedule_update_ha_state()
```

#### 3. Guards + explicit `stop`

```python
@property
def _open_blocked(self) -> bool:
    return self._j_locked or self._prevent_open

@property
def _close_blocked(self) -> bool:
    return self._j_locked or self._prevent_close

def open_cover(self, **kwargs):
    if self._open_blocked:
        _LOGGER.debug("Gate %s: opening prevented, ignoring open_cover", self.name)
        return
    if self._position == 100.0:
        return
    self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="open"))
    self.schedule_update_ha_state()

def close_cover(self, **kwargs):
    if self._close_blocked:
        _LOGGER.debug("Gate %s: closing prevented, ignoring close_cover", self.name)
        return
    if self._position == 0:
        return
    self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="close"))
    self.schedule_update_ha_state()

def stop_cover(self, **kwargs):
    """Stop the cover.

    NEW: 'stop' is in the spec without a version note and stops a moving
    gate in place. The previous heuristic sent 'open'/'close' and drove the
    gate to the opposite end position.
    """
    if self._j_locked:
        return
    if self.is_opening or self.is_closing:
        self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="stop"))
```

#### 4. `forceOpen` / `forceClose` / `PartiallyOpen` / `getState` as entity services

The force commands deliberately **bypass** the prevent flags (they are the manual override). `PartiallyOpen` (since 14.2) is a cover action without HA counterpart. Same three-building-block pattern as elsewhere.

**(a) `cover.py` – registration:**

```python
platform.async_register_entity_service(
    "gate_force_open",       # -> cover.gate_force_open
    {},
    "async_gate_force_open",
)
platform.async_register_entity_service(
    "gate_force_close",      # -> cover.gate_force_close
    {},
    "async_gate_force_close",
)
platform.async_register_entity_service(
    "gate_partially_open",   # -> cover.gate_partially_open
    {},
    "async_gate_partially_open",
)
platform.async_register_entity_service(
    "gate_get_state",        # -> cover.gate_get_state
    {},
    "async_gate_get_state",
)
```

**(b) methods in class `LoxoneGate`:**

```python
async def async_gate_force_open(self) -> None:
    """Loxone command 'forceOpen': stop + open (since 12.1)."""
    self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="forceOpen"))

async def async_gate_force_close(self) -> None:
    """Loxone command 'forceClose': stop + close (since 12.1)."""
    self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="forceClose"))

async def async_gate_partially_open(self) -> None:
    """Loxone command 'PartiallyOpen': partially open position (since 14.2)."""
    self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="PartiallyOpen"))

async def async_gate_get_state(self) -> None:
    """Loxone command 'getState': request [direction, position] (since 16.2)."""
    self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="getState"))
```

**(c) `custom_components/loxone/services.yaml` – entries:**

```yaml
gate_force_open:
  description: >
    Stops a moving Loxone gate and then opens it (Loxone command 'forceOpen',
    since Miniserver 12.1). Overrides the prevent flags.
  target:
    entity:
      integration: loxone
      domain: cover

gate_force_close:
  description: >
    Stops a moving Loxone gate and then closes it (Loxone command 'forceClose',
    since Miniserver 12.1). Overrides the prevent flags.
  target:
    entity:
      integration: loxone
      domain: cover

gate_partially_open:
  description: >
    Moves the Loxone gate to its configured partially open position
    (Loxone command 'PartiallyOpen', since Miniserver 14.2).
  target:
    entity:
      integration: loxone
      domain: cover

gate_get_state:
  description: >
    Requests the current gate state from the Miniserver (Loxone command
    'getState', since Miniserver 16.2). Useful after a reconnect to fill
    the position before the first event arrives.
  target:
    entity:
      integration: loxone
      domain: cover
```

**(d) translations `{de,en}.json` under `"services"`:**

```json
"gate_force_open": {
  "name": "Tor öffnen erzwingen",
  "description": "Stoppt ein fahrendes Tor und öffnet es (Kommando 'forceOpen')."
},
"gate_force_close": {
  "name": "Tor schließen erzwingen",
  "description": "Stoppt ein fahrendes Tor und schließt es (Kommando 'forceClose')."
},
"gate_partially_open": {
  "name": "Tor teilöffnen",
  "description": "Fährt das Tor in die konfigurierte Teilöffnungsposition (Kommando 'PartiallyOpen')."
},
"gate_get_state": {
  "name": "Torstatus abfragen",
  "description": "Fordert die Richtung und Position des Tores an (Kommando 'getState')."
}
```

With the analogous English entries.

#### 5. Expose the new states as attributes

```python
# in extra_state_attributes:
"j_locked": self._j_locked,
"prevent_open": self._prevent_open,
"prevent_close": self._prevent_close,
```

Optional icon/status hint for a blocked gate (the prevent flags usually mean a safety condition):

```python
@property
def icon(self):
    if self._prevent_open or self._prevent_close:
        return "mdi:alert-octagon"     # movement prevented by safety input
    return self._attr_icon
```

#### 6. (Optional) call `getState` after a reconnect

The integration is purely event-driven; after a WS reconnect the gate position stays unknown until the first event. A hook in the connection-recovered path can request the state once per entity (since 16.2 only):

``` python
# sketch - invoke from the miniserver where a new WS connection is established:
for gate in gate_entities:
    gate.hass.bus.async_fire(
        SENDDOMAIN, dict(uuid=gate.uuidAction, value="getState")
    )
```

Without the event reply there is nothing to parse — `getState` only makes sense if the respective state events (`position`, `active`) arrive in response (verify empirically).

### Notes
- The prevent semantics are asymmetric: `preventOpen` blocks `open`, `preventClose` blocks `close` — each flag applies to its own direction only. `forceOpen`/`forceClose` are the explicit "override" commands.
- Version gates: `forceOpen`/`forceClose` 12.1, `PartiallyOpen` 14.2, `getState` 16.2 — the Miniserver silently ignores unknown commands on older versions (nothing documented); document the requirements in the service descriptions (done above).
- `stop` has **no** version note in the spec — assume always available (verify, in doubt via the `getState`-style trick: compare version of the Miniserver in the config).
- The animation detail is purely visual on the Loxone side (garage/gate/folding/curve) but maps cleanly onto the HA device classes — keep this mapping.
- **Secured controls (`isSecured: true`) — only on branch `feat/secured-controls-password` (`389114a`), not on `master`:** the spec side is `Secured Commands` in `CommunicatingWithMiniserver` (`getvisusalt/{user}` → `{hashAlg}` of `{visuPw}:{salt}` → HMAC with `{key}` → `jdev/sps/ios/{hash}/{uuid}/{command}`; Code 500 = wrong password; `jdev/sps/checkuservisupwd/{hash}` checks a password without triggering anything – unused so far, would let the helper validate on entry). On `master` the secured Gate still sends plain commands. Branch design: every cover command (open/close/stop/position/tilt/automation) is routed through `Secured Commands` (`jdev/sps/ios/{hash}/…`) when the control is secured; the visualization password comes from the automatically created masked companion text entity "Visu Password for …" (`visu_password.py`, created by the `text` platform for each secured control). Without a stored password nothing is sent (warn log) — the former behaviour produced Miniserver `Code: 500` and died silently. Password is RAM only (`hass.data`), re-enter after restart. The `Alarm` control is excluded — its HA alarm card prompts for the code natively and has always used the secured path.

## Window – Detail Analysis (Structure File vs. implementation)

Source structure: `LoxoneStructureFile.pdf` (section *Window*, pages 140 f.),  
Implementation: `custom_components/loxone/cover.py` (`LoxoneWindow`, line ~225).

### Implemented
**HA cover functions:**
- `open_cover` → command `fullopen` ✅
- `close_cover` → command `fullclose` ✅
- `stop_cover` → sends the explicit `stop` when a `targetPosition` state exists (MS ≥ 11.3); **fixed** in `a802e1b` (previously `fullopen`/`fullclose` heuristic, still kept as pre-11.3 fallback)
- `set_cover_position` → `moveToPosition/{position}` ✅

**States / attributes:**
- `position` → `_position` (×100, 0 closed / 100 open) ✅
- `direction` → `_direction`, controls `is_opening` (1) / `is_closing` (-1) ✅
- `targetPosition` → `_target_position` (as extra attribute, since MS 11.3) ✅

**Properties:**
- `current_cover_position`, `target_position`, `is_closed`, `is_opening`, `is_closing`, `device_class` (`WINDOW`) ✅

### Not implemented / only partially implemented
**States:**
- `lockedReason` – name of the input connected with "WP"; the block is blocked by logic → **real instance has it**
- `jLocked` – object lock, not in the PDF state list but present in the real config (`details.jLockable: true`)

**Details:**
- `type` – window type for visualisation, 0…5 (Tilt Top / Tilt Bottom / Tilt Left / Tilt Right / Sliding Left / Sliding Right, since V15.3). Note: the PDF lists it under **States**, but in the real config it is a **detail** (`details.type: 0`) – treat it as detail defensively.
- `controlHistory` / `hasHistory` – in the real config (history recording), not in the spec, not implemented

**Commands:**
- `open/on`, `open/off` – start/stop opening in **jog mode**
- `close/on`, `close/off` – start/stop closing in **jog mode**
- `slightlyOpen/` – move to the partially open position (spec shows a trailing slash; exact argument unclear → verify empirically, try `slightlyOpen` without value first)
- ~~`stop`~~ – stop movement (**explicit command, since MS 11.3**) – **implemented** in `a802e1b`. Before that, `stop_cover` only simulated it by sending `fullopen`/`fullclose` depending on the direction – this drives the window to the end position instead of stopping it in between. This is wrong whenever the window ran to `moveToPosition/{x}` with x between 0 and 100: the heuristic command would continue to fullopen/fullclose.

**Defensive issues in the code:**
- `event_handler` uses **direct access** `self.states["position"]` etc. in the condition → `KeyError` on instances missing a state
- `event_handler` multiplies `position`/`targetPosition` by 100 **whenever the event arrives**, before validating the value – a non-numeric value would crash
- No guard against `lockedReason`/`jLocked` when sending movement commands

### Occurrences in the real structure (`config_entry-loxone.json`)
- 1 instance: `Fenster fuer TEST`
- `details: {jLockable: true, controlHistory: true, hasHistory: 20, type: 0}`
- States: `jLocked`, `position`, `direction`, `lockedReason`, `targetPosition`
- `targetPosition` is present (MS ≥ 11.3) and really used by the code

### Code examples (guidance for later sessions – do NOT copy into the repo code directory)

> All UUIDs below are generated example UUIDs, **not** taken from the real config.

**Example instance (fictional, modelled on the real one):**
```json
{
  "name": "Example Window",
  "type": "Window",
  "uuidAction": "85f2c610-4d7e-4b39-a081-93e605fb2c47",
  "details": { "jLockable": true, "controlHistory": true, "hasHistory": 20, "type": 0 },
  "states": {
    "jLocked":       "b39105da-7e24-4c08-96f5-18c4097bd6e2",
    "position":      "c2f6a913-08b5-44d7-9e60-53a71f08bd94",
    "direction":     "d85740be-196c-48e2-a743-0fb96c25e817",
    "lockedReason":  "e6048bf1-2a53-4b90-8417-97d05ce3a426",
    "targetPosition": "f197ce38-4b60-4d15-9a72-28cf0e5b6139"
  }
}
```

#### 1. Init lock/debug flags in `__init__`

```python
def __init__(self, **kwargs):
    super().__init__(**kwargs)
    self.hass = kwargs["hass"]
    self._position = None
    self._target_position = None
    self._closed = True
    self._direction = 0

    # NEW:
    self._locked_reason = None   # state lockedReason: name of the "WP" input
    self._j_locked = False       # state jLocked (details.jLockable)
    # detail type: 0=TiltTop 1=TiltBottom 2=TiltLeft 3=TiltRight 4=SlidingLeft 5=SlidingRight
    details = kwargs.get("details", {}) or {}
    self._window_type = details.get("type")

    self.type = "Window"
    self._attr_device_info = get_or_create_device(
        self.unique_id, self.name, self.type, self.room
    )
```

#### 2. `event_handler`: defensive access + locked states

```python
async def event_handler(self, e):
    updated = False
    position_uuid = self.states.get("position")
    if position_uuid and position_uuid in e.data:
        # NEW: guard against non-numeric values before multiplying
        try:
            self._position = float(e.data[position_uuid]) * 100.0
            self._closed = self._position == 0
            updated = True
        except (TypeError, ValueError):
            _LOGGER.warning("Window %s: invalid position %r", self.name,
                            e.data[position_uuid])

    direction_uuid = self.states.get("direction")
    if direction_uuid and direction_uuid in e.data:
        self._direction = e.data[direction_uuid]
        updated = True

    target_uuid = self.states.get("targetPosition")
    if target_uuid and target_uuid in e.data:
        try:
            self._target_position = float(e.data[target_uuid]) * 100.0
            updated = True
        except (TypeError, ValueError):
            pass

    # NEW: locks
    reason_uuid = self.states.get("lockedReason")
    if reason_uuid and reason_uuid in e.data:
        # lockedReason is a text: empty string = not blocked
        reason = e.data[reason_uuid]
        self._locked_reason = reason or None
        updated = True
    j_locked_uuid = self.states.get("jLocked")
    if j_locked_uuid and j_locked_uuid in e.data:
        self._j_locked = bool(e.data[j_locked_uuid])
        updated = True

    if updated:
        self.schedule_update_ha_state()
```

#### 3. Lock guard + explicit `stop` command

```python
@property
def _is_locked(self) -> bool:
    """Blocked either by jLocked (user lock) or lockedReason (logic, input WP)."""
    return bool(self._j_locked) or bool(self._locked_reason)

def open_cover(self, **kwargs: Any) -> None:
    if self._is_locked:
        _LOGGER.debug("Window %s is locked, ignoring open_cover", self.name)
        return
    self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="fullopen"))

def close_cover(self, **kwargs: Any) -> None:
    if self._is_locked:
        _LOGGER.debug("Window %s is locked, ignoring close_cover", self.name)
        return
    self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="fullclose"))

def stop_cover(self, **kwargs):
    """Stop the cover movement.

    NEW: prefer the explicit 'stop' command (since Miniserver 11.3) - the
    previous heuristic sent fullopen/fullclose, which *completes* the
    movement to the end position instead of stopping in between.
    Keep the heuristic as fallback for older Miniservers.
    """
    if self._target_position is not None:
        # targetPosition exists -> MS >= 11.3 -> 'stop' is available
        self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="stop"))
        return
    # Fallback (MS < 11.3, no targetPosition state): old heuristic
    if self.is_closing:
        self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="fullopen"))
    elif self.is_opening:
        self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="fullclose"))
```

> Note: the real instance has `states.targetPosition` → `stop` is available on that Miniserver, so the heuristic path is only a fallback for old installs. Whether the Miniserver updates `targetPosition` on **every** Windows instance (even ones not using target positions) is not documented – verify the state really arrives; if not, consider a detail/config fallback.

#### 4. Jog-mode commands + `slightlyOpen` as entity services

Jog mode (`open/on` + `open/off`) keeps the window moving only while "on" is held – ButtonEntity/cover UI does not model this, so expose them as **services**. `slightlyOpen` is a normal cover action.

**(a) `cover.py` – registration in `async_setup_entry()` (like other platforms):**

```python
platform.async_register_entity_service(
    "window_open_jog",     # -> cover.window_open_jog
    {vol.Optional("start", default=True): cv.boolean},
    "async_window_open_jog",
)
platform.async_register_entity_service(
    "window_close_jog",    # -> cover.window_close_jog
    {vol.Optional("start", default=True): cv.boolean},
    "async_window_close_jog",
)
platform.async_register_entity_service(
    "window_slightly_open",  # -> cover.window_slightly_open
    {},
    "async_window_slightly_open",
)
```

**(b) methods in class `LoxoneWindow`:**

```python
async def async_window_open_jog(self, start) -> None:
    """Jog mode open: 'open/on' start, 'open/off' stop."""
    if self._is_locked:
        return
    value = "open/on" if start else "open/off"
    self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value=value))
    self.async_schedule_update_ha_state()

async def async_window_close_jog(self, start) -> None:
    """Jog mode close: 'close/on' start, 'close/off' stop."""
    if self._is_locked:
        return
    value = "close/on" if start else "close/off"
    self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value=value))
    self.async_schedule_update_ha_state()

async def async_window_slightly_open(self) -> None:
    """Loxone command 'slightlyOpen': move to partially open position."""
    if self._is_locked:
        _LOGGER.debug("Window %s is locked, ignoring slightlyOpen", self.name)
        return
    # Spec shows 'slightlyOpen/' - trailing value unclear; send without value
    # first and verify the targetPosition/position event afterwards.
    self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="slightlyOpen"))
    self.async_schedule_update_ha_state()
```

**(c) `custom_components/loxone/services.yaml` – entries:**

```yaml
window_open_jog:
  description: >
    Jog mode: starts (start: true) or stops (start: false) opening the
    Loxone window (Loxone commands 'open/on' and 'open/off').
  target:
    entity:
      integration: loxone
      domain: cover
  fields:
    start:
      description: true = start moving, false = stop moving.
      example: true

window_close_jog:
  description: >
    Jog mode: starts (start: true) or stops (start: false) closing the
    Loxone window (Loxone commands 'close/on' and 'close/off').
  target:
    entity:
      integration: loxone
      domain: cover
  fields:
    start:
      description: true = start moving, false = stop moving.
      example: true

window_slightly_open:
  description: >
    Moves the Loxone window to the partially open position
    (Loxone command 'slightlyOpen').
  target:
    entity:
      integration: loxone
      domain: cover
```

**(d) `custom_components/loxone/translations/de.json` below `"services"`:**

```json
"window_open_jog": {
  "name": "Fenster joggen (öffnen)",
  "description": "Tastenmodus: öffnet (start: true) oder stoppt (start: false) das Fenster ('open/on' / 'open/off')."
},
"window_close_jog": {
  "name": "Fenster joggen (schließen)",
  "description": "Tastenmodus: schließt (start: true) oder stoppt (start: false) das Fenster ('close/on' / 'close/off')."
},
"window_slightly_open": {
  "name": "Kippen",
  "description": "Bewegt das Fenster in die Kipp-/Teilöffnungsposition (Kommando 'slightlyOpen')."
}
```

With the analogous English entries in `translations/en.json` (and `cs.json` if maintained).

#### 5. Expose lock/window-type state

```python
# in extra_state_attributes:
"locked_reason": self._locked_reason,
"j_locked": self._j_locked,
"window_type": self._window_type,   # 0..5, see details.type
```

And optionally a readable name in the attribute set from example 1:

```python
WINDOW_TYPE_NAMES = {
    0: "Tilt Top", 1: "Tilt Bottom", 2: "Tilt Left",
    3: "Tilt Right", 4: "Sliding Left", 5: "Sliding Right",
}
# attribute:
"window_type_name": WINDOW_TYPE_NAMES.get(self._window_type),
```

### Notes
- The window has **no percentage-controlled tilt** (unlike Jalousie) – `slightlyOpen` is the only fine-position command besides `moveToPosition`.
- `lockedReason` is the *name of the input wired to "WP"* – it is a text, not a bit; treat "empty/absent" as unlocked. With a lockedReason active, **all** movement commands are ignored by the Miniserver.
- The `details.type` (window geometry) is only a visualisation hint – useful as an attribute or for a custom card (e.g. which corner opens); it has no effect on the commands.
- `controlHistory`/`hasHistory` hint at history recording on the Miniserver side; the integration cannot query the history through the documented WebSocket interface (not in the spec) – leave unimplemented.
- Bug context for `stop_cover`: the old heuristic drives the window to an end position. If users rely on "stop", prefer the explicit `stop` command (example 3) – but verify `targetPosition` actually updates on events, otherwise the fallback never kicks in for older MS.

---

## Switch – Detail Analysis

Source: `LoxoneStructureFile.pdf` (section *Switch*), implementation: `custom_components/loxone/switch.py` (`LoxoneSwitch`).

### Implemented
- `turn_on` → command `On`
- `turn_off` → command `Off`
- State `active` → `_attr_is_on` ✅
- Extra attributes `uuid`, `state_uuid`, `room`, `category`, `device_type`, `platform` ✅

### Not implemented / only partially implemented
- State `lockedOn` (logic locks the switch, cannot be deactivated) not evaluated
- State `jLocked` (blind/object lock, only with `details.jLockable: true`) not evaluated
- No distinction between virtual input and pushbutton block (both treated as `Switch`)
- `turn_off` is not blocked, although `lockedOn` rules out deactivation by logic

### Occurrences in the real structure (`config_entry-loxone.json`)
- Top-level switches with `details.jLockable: true` have **all three** states: `active`, `jLocked`, `lockedOn`
- Subcontrols from `LightControllerV2` (type `Switch`) have **only** `active` → the code must work defensively with `states.get(...)`
- `lockedOn` is optional (not present on every instance)

### Code examples (guidance for later sessions – do NOT copy into the repo code directory)

> All UUIDs below are generated example UUIDs, **not** taken from the real config.

**Example instance (fictional):**
```json
{
  "name": "Example Switch",
  "type": "Switch",
  "uuidAction": "0bfd9d00-ed8c-4305-b175-f5ca4f073d43",
  "details": { "jLockable": true },
  "states": {
    "active":   "a5c0126e-962d-437b-aa4d-f20a6f2007f1",
    "lockedOn": "731d01b0-2dc2-4f7c-98b8-e8fc7e9979d0",
    "jLocked":  "fe8bae9c-71bd-46ee-a105-0d8771edd1be"
  }
}
```

#### 1. Evaluate `lockedOn` and `jLocked` in `event_handler`

Analogous to the existing pattern in `select.py` (`LoxoneSelect.event_handler`, line 162 ff.):

```python
async def event_handler(self, event):
    if self.uuidAction in event.data or self.states["active"] in event.data:
        if not self._attr_available:
            self.async_schedule_update_ha_state()
        if self.states["active"] in event.data:
            self._attr_is_on = event.data[self.states["active"]]
            if not self._attr_available:
                self._attr_available = True
            self.async_schedule_update_ha_state()

    # NEW: lockedOn (logic locks the switch, e.g. "always on")
    locked_on_uuid = self.states.get("lockedOn")
    if locked_on_uuid and locked_on_uuid in event.data:
        self._locked_on = bool(event.data[locked_on_uuid])
        self.async_schedule_update_ha_state()

    # NEW: jLocked (object/blind lock, only on jLockable instances)
    j_locked_uuid = self.states.get("jLocked")
    if j_locked_uuid and j_locked_uuid in event.data:
        self._j_locked = bool(event.data[j_locked_uuid])
        self.async_schedule_update_ha_state()
```

#### 2. Initialization in `__init__`

```python
def __init__(self, **kwargs):
    super().__init__(**kwargs)
    # ... existing code ...
    self.type = "Switch"
    self._locked_on = False   # NEW: state lockedOn
    self._j_locked = False    # NEW: state jLocked
    self._attr_device_info = get_or_create_device(
        self.unique_id, self.name, self.type, self.room
    )
```

#### 3. Expose states as attributes

```python
@property
def extra_state_attributes(self):
    """Return device specific state attributes."""
    return {
        "uuid": self.uuidAction,
        "state_uuid": self.states.get("active", None),
        "room": self.room,
        "category": self.cat,
        "device_type": self.type,
        "platform": "loxone",
        # NEW:
        "locked_on": self._locked_on,
        "j_locked": self._j_locked,
    }
```

#### 4. Block `turn_off` when `lockedOn`

According to the Structure File, `lockedOn` means: *"active when switch cant be deactivated because of a constant on by logic"* – an `off` command would have no effect:

```python
def turn_off(self, **kwargs):
    """Turn the device off."""
    if self._locked_on:
        # Permanently switched on by logic - deactivation not possible.
        _LOGGER.debug("Switch %s is locked on by logic, ignoring turn_off", self.name)
        return
    if self._attr_is_on:
        self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="Off"))
        self._attr_is_on = False
        self.schedule_update_ha_state()
```

#### 5. (Optional) Mark a locked entity as non-switchable in HA

```python
@property
def assumed_state(self) -> bool:
    """Make the lock visible in the UI (the switch then does not react to commands)."""
    return self._j_locked
```

Or harder - read-only:

```python
@property
def available(self) -> bool:
    # Entity stays visible, but is treated as "not controllable" when locked
    return self._attr_available and self._connection_available()
```

> Note: According to the Structure File, `jLocked` events only occur on instances with `details.jLockable: true`. Subcontrols of `LightControllerV2` have neither `jLocked` nor `lockedOn` - therefore always check with `self.states.get(...)` and `in event.data` (see example 1).

---

## TimedSwitch – Detail Analysis

Source: `LoxoneStructureFile.pdf` (section *TimedSwitch*), implementation: `switch.py` (`LoxoneTimedSwitch`).

### Implemented
- `turn_on` → `pulse` (trigger switch behaviour) ✅
- `turn_off` → `off` ✅
- State `deactivationDelay` → `_delay_remain` (remaining time) ✅
- State `deactivationDelayTotal` → `_delay_time_total` ✅
- Attributes `delay` / `delay_time_total` are exposed ✅
- Evaluation of `deactivationDelay == 0.0` → `is_on = False`, otherwise `True` (also covers `-1` = permanently on) ✅

### Not implemented / only partially implemented
- Detail `isStairwayLs` (stairway vs. comfort switch) not evaluated – **according to the Structure File, `pulse` behaves completely differently depending on the type**
- Command `on` (permanently active, `deactivationDelay = -1`) is never sent
- State `jLocked` not evaluated (`turn_on`/`turn_off` not blocked)
- **Possible bug:** `turn_on` always sends `pulse`; with `isStairwayLs = false` (comfort switch), `pulse` instead **switches off** an active countdown → HA could interpret "turn on" as "turn off"

### Occurrences in the real structure (`config_entry-loxone.json`)
- 1 instance: `Treppenlichtschalter`, `details.jLockable: true` + `isStairwayLs: true`
- States: `jLocked`, `deactivationDelay`, `deactivationDelayTotal` – **no** `active` (the state comes solely from `deactivationDelay`)
- `deactivationDelay` semantics: `0` = off, `-1` = permanently on, `> 0` = countdown running

### Code examples (guidance for later sessions – do NOT copy into the repo code directory)

> All UUIDs below are generated example UUIDs, **not** taken from the real config.

**Example instance (fictional, comfort switch):**
```json
{
  "name": "Example TimedSwitch",
  "type": "TimedSwitch",
  "uuidAction": "7560ec6e-bfbc-4dbb-935b-f8555d2c213c",
  "details": { "jLockable": true, "isStairwayLs": false },
  "states": {
    "jLocked":              "d89e2156-ef8a-436a-8604-6fefcd9e1bf3",
    "deactivationDelay":    "788f5816-0fd7-485d-a7c9-500252d411c4",
    "deactivationDelayTotal": "ab55c2f8-69e3-407a-a59b-5f2161ff24b4"
  }
}
```

#### 1. Initialize `isStairwayLs` and `jLocked` in `__init__`

```python
def __init__(self, **kwargs):
    super().__init__(**kwargs)
    self._attr_state = STATE_UNKNOWN
    self._attr_is_on = STATE_UNKNOWN
    self._icon = None
    self._delay_remain = 0.0
    self._delay_time_total = 0.0

    # ... existing deactivationDelay/Total assignments ...

    # NEW: type of switch according to the Structure File
    #   true  = stairway switch (pulse starts/restarts the countdown)
    #   false = comfort/multi-function switch (pulse may switch off)
    self._is_stairway_ls = bool(self.details.get("isStairwayLs", False))

    # NEW: object lock (only present on jLockable instances)
    self._j_locked = False

    self.type = "TimeSwitch"
    self._attr_device_info = get_or_create_device(
        self.unique_id, self.name, self.type, self.room
    )
```

#### 2. Evaluate `jLocked` in `event_handler`

```python
async def event_handler(self, e):
    """Handle timed-switch events and update state attributes."""
    data = e.data
    should_update = False

    # ... existing code for _deactivation_delay / _deactivation_delay_total ...

    # NEW: jLocked (object lock)
    j_locked_uuid = self.states.get("jLocked")
    if j_locked_uuid and j_locked_uuid in data:
        self._j_locked = bool(data[j_locked_uuid])
        should_update = True

    if should_update:
        if not self._attr_available:
            self._attr_available = True
        self.async_schedule_update_ha_state()
```

#### 3. Send commands appropriate to the type (`on`/`off` instead of a blanket `pulse`)

According to the Structure File:
- **`on`** → permanently active (`deactivationDelay` becomes `-1`)
- **`off`** → off (`deactivationDelay` becomes `0`)
- **`pulse`** → stairway: start/restart the countdown (no effect when permanently on); comfort: **switches off** an active state

```python
def turn_on(self, **kwargs):
    """Turn the timed switch on."""
    if self._j_locked:
        _LOGGER.debug("TimedSwitch %s is locked, ignoring turn_on", self.name)
        return

    if self._is_stairway_ls:
        # Stairway switch: like a physical button - start the countdown.
        # (When permanently on (-1), pulse has no effect per the spec.)
        self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="pulse"))
    else:
        # Comfort switch: HA "on" should really switch ON,
        # not accidentally stop the countdown via pulse.
        self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="on"))

    self._attr_is_on = True
    self.schedule_update_ha_state()

def turn_off(self, **kwargs):
    """Turn the device off."""
    if self._j_locked:
        _LOGGER.debug("TimedSwitch %s is locked, ignoring turn_off", self.name)
        return
    self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="off"))
    self._attr_is_on = False
    self.schedule_update_ha_state()
```

#### 4. Add `pulse` as a service (button behaviour usable in HA)

For automations that need the real button behaviour (e.g. "like a physical button").  
**Important:** Every new service needs **three** building blocks – exactly like `enable_sun_automation`/`quick_shade` in the repo:

1. Registration in `switch.py` (`async_register_entity_service`)
2. Entry in `custom_components/loxone/services.yaml` (description + `target`)
3. Translations in `custom_components/loxone/translations/{de,en,cs}.json` below `"services"` (name + description) – otherwise the service appears in the UI without description/translation

**(a) `switch.py` – registration in `async_setup_entry()` (after `async_add_entities(entities)`):**

```python
from homeassistant.helpers import entity_platform

platform = entity_platform.async_get_current_platform()  # like in cover.py
platform.async_register_entity_service(
    "timed_switch_pulse",   # -> service switch.timed_switch_pulse
    {},
    "async_timed_switch_pulse",
)
```

**(b) `custom_components/loxone/services.yaml` – add entry:**

```yaml
timed_switch_pulse:
  description: >
    Sends the Loxone 'pulse' command to a TimedSwitch.
    According to the Structure File it behaves differently depending on the type:
    stairway switch (isStairwayLs) starts/restarts the countdown,
    comfort switch switches off an active state.
  target:
    entity:
      domain: switch
```

**(c) `custom_components/loxone/translations/de.json` – add below `"services"`:**

```json
"timed_switch_pulse": {
  "name": "TimedSwitch Puls senden",
  "description": "Sendet das Loxone-Kommando 'pulse' an einen TimedSwitch (Tasterverhalten)."
}
```

**(d) `custom_components/loxone/translations/en.json` – analogously:**

```json
"timed_switch_pulse": {
  "name": "Send TimedSwitch pulse",
  "description": "Sends the Loxone 'pulse' command to a timed switch (physical button behaviour)."
}
```

> Add the same to `cs.json` (Czech) if it is to be maintained. In all files the JSON structure sits below the existing `"services"` block (next to `reload`, `refresh_token`, `enable_sun_automation`, …).

**(e) Method in class `LoxoneTimedSwitch`:**

```python
async def async_timed_switch_pulse(self) -> None:
    """Physical button behaviour: pulse according to Structure File semantics."""
    if self._j_locked:
        return
    self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="pulse"))
    self.async_schedule_update_ha_state()
```

#### 5. Extend attributes with lock/type

```python
@property
def extra_state_attributes(self):
    state_dict = {
        **self._attr_extra_state_attributes,
        "device_type": self.type,
        # NEW:
        "j_locked": self._j_locked,
        "is_stairway_ls": self._is_stairway_ls,
    }
    if self._attr_is_on == False:
        state_dict.update({"delay_time_total": str(self._delay_time_total)})
    else:
        state_dict.update(
            {
                "delay": str(self._delay_remain),   # -1 = permanently on
                "delay_time_total": str(self._delay_time_total),
            }
        )
    return state_dict
```

> Note: `delay = -1` means "permanently on" and should not be displayed as a countdown in the UI/automations (e.g. interpret it as the attribute `permanently_on: true`).

---

## Pushbutton – Detail Analysis

Source: `LoxoneStructureFile.pdf` (section *Pushbutton*), implementation: `custom_components/loxone/button.py` (`LoxoneButton`).

### Implemented
- `press` → command `pulse` ✅
- State `active` (1.0 = pressed) → `_attr_state` and timestamp as state ✅
- Extra attributes `state_uuid`, `new_state`, `state_value` ✅

### Not implemented / only partially implemented
- Commands `on` / `off` (hold/release the button) – only `pulse` is used
- State `jLocked` (object lock) not evaluated
- State `lockedOn` (logic locks the button) not evaluated
- Detail `type` (511 = scene, 71 = virtual button, missing = pushbutton block) not evaluated
- `press` is not blocked, although `jLocked` rules out operation

### Occurrences in the real structure (`config_entry-loxone.json`)
- **All 7** pushbutton instances have `details.jLockable: true` and states `active` + `jLocked`
- **One** instance additionally has `lockedOn` (e.g. permanently switched on by logic)
- No instance uses `details.type` → all are classic pushbutton blocks
- **HA limitation:** `ButtonEntity` only knows momentary `press()` – for holding (`on`/`off`) you need custom services or a companion switch entity

### Code examples (guidance for later sessions – do NOT copy into the repo code directory)

> All UUIDs below are generated example UUIDs, **not** taken from the real config.

**Example instance (fictional):**
```json
{
  "name": "Example button",
  "type": "Pushbutton",
  "uuidAction": "ff885a89-45c2-457b-a2b7-7c360432fa81",
  "details": { "jLockable": true, "type": 71 },
  "states": {
    "active":   "e20222bd-4ec1-4bbe-b739-090dbc62619f",
    "jLocked":  "8c40dace-ac86-4419-a87c-cb4b05b006fa",
    "lockedOn": "8ba9d0c1-0c7e-46db-9270-141c0106a1a0"
  }
}
```

#### 1. Evaluate `jLocked` and `lockedOn` in `event_handler`

Same pattern as with Switch (there `select.py`/`switch.py`), except that `button.py` already works with `"active" in self.states`:

```python
async def event_handler(self, event):
    request_update = False
    if "active" in self.states:
        if self.states["active"] in event.data:
            active = event.data[self.states["active"]]
            new_state = True if active == 1.0 else False
            if new_state != self._attr_state:
                self._attr_state = new_state
                self._state_value = active
                self.__set_state(dt_util.utcnow().isoformat())
                request_update = True

    # NEW: jLocked (object lock, present on all jLockable buttons)
    j_locked_uuid = self.states.get("jLocked")
    if j_locked_uuid and j_locked_uuid in event.data:
        self._j_locked = bool(event.data[j_locked_uuid])
        request_update = True

    # NEW: lockedOn (logic locks the button, optional)
    locked_on_uuid = self.states.get("lockedOn")
    if locked_on_uuid and locked_on_uuid in event.data:
        self._locked_on = bool(event.data[locked_on_uuid])
        request_update = True

    if request_update:
        self.async_schedule_update_ha_state()
```

#### 2. Initialization in `__init__` (+ evaluation of `details.type`)

```python
def __init__(self, **kwargs):
    super().__init__(**kwargs)
    self._attr_icon = None
    self._attr_unique_id = self.uuidAction
    self._attr_state = None
    self._state_value = None
    # NEW:
    self._j_locked = False
    self._locked_on = False

    # NEW: detail type: 511 = scene, 71 = virtual button, missing = block
    self._lox_type = self.details.get("type") if isinstance(getattr(self, "details", None), dict) else None
    if self._lox_type == 511:
        self._attr_icon = "mdi:playlist-play"      # scene
        self.type = "Scene"
    elif self._lox_type == 71:
        self._attr_icon = "mdi:gesture-tap"        # virtual button
```

#### 3. Block `press` when locked + expose attributes

```python
def press(self, **kwargs):
    """Press the button."""
    if self._j_locked:
        # Object is locked - a button press to the Miniserver would have no effect.
        _LOGGER.debug("Pushbutton %s is locked, ignoring press", self.name)
        return
    self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="pulse"))
    self.schedule_update_ha_state()

@property
def extra_state_attributes(self):
    """Return device specific state attributes."""
    return {
        **self._attr_extra_state_attributes,
        "state_uuid": self.states.get("active"),
        "new_state": self._attr_state,
        "state_value": self._state_value,
        "device_type": self.type,
        # NEW:
        "j_locked": self._j_locked,
        "locked_on": self._locked_on,
    }
```

#### 4. Commands `on` / `off` (hold) as custom services

`ButtonEntity` natively only has `press()`. The Loxone commands `on` (hold the button down) and `off` (release) are registered as platform-specific services.  
**Important:** Every new service needs **three** building blocks (see `enable_sun_automation` in the repo): (a) registration in `button.py`, (b) `services.yaml`, (c) `translations/{de,en,cs}.json`.

**(a) `button.py` – registration in `async_setup_entry()` (after `async_add_entities(entities)`):**

```python
from homeassistant.helpers import entity_platform

platform = entity_platform.async_get_current_platform()  # like in cover.py
platform.async_register_entity_service(
    "pushbutton_on",   # -> service button.pushbutton_on
    {},
    "async_pushbutton_on",
)
platform.async_register_entity_service(
    "pushbutton_off",  # -> service button.pushbutton_off
    {},
    "async_pushbutton_off",
)
```

**(b) `custom_components/loxone/services.yaml` – add entries:**

```yaml
pushbutton_on:
  description: >
    Sends the Loxone 'on' command to a Pushbutton
    (button held down - stays active until 'pushbutton_off').
  target:
    entity:
      domain: button

pushbutton_off:
  description: >
    Sends the Loxone 'off' command to a Pushbutton
    (button released - deactivates the input previously held via 'on').
  target:
    entity:
      domain: button
```

**(c) `custom_components/loxone/translations/de.json` – add below `"services"`:**

```json
"pushbutton_on": {
  "name": "Pushbutton Ein (halten)",
  "description": "Sendet das Loxone-Kommando 'on' an einen Pushbutton – Taste bleibt gedrückt."
},
"pushbutton_off": {
  "name": "Pushbutton Aus (loslassen)",
  "description": "Sendet das Loxone-Kommando 'off' an einen Pushbutton – Taste loslassen."
}
```

**(d) `custom_components/loxone/translations/en.json` – analogously:**

```json
"pushbutton_on": {
  "name": "Pushbutton on (hold)",
  "description": "Sends the Loxone 'on' command to a pushbutton – button stays pressed."
},
"pushbutton_off": {
  "name": "Pushbutton off (release)",
  "description": "Sends the Loxone 'off' command to a pushbutton – releases the button."
}
```

> Add the same to `cs.json` (Czech) if it is to be maintained. All entries go below the existing `"services"` block in `translations/*.json`.

**(e) Methods in class `LoxoneButton`:**

```python
async def async_pushbutton_on(self) -> None:
    """Hold the button down (Loxone command 'on')."""
    if self._j_locked:
        return
    self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="on"))
    self.async_schedule_update_ha_state()

async def async_pushbutton_off(self) -> None:
    """Release the button (Loxone command 'off')."""
    if self._j_locked:
        return
    self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="off"))
    self.async_schedule_update_ha_state()
```

**Alternative (without custom services):** create a companion switch entity for the same `uuidAction` (`LoxoneSwitch` subclass with `value="on"`/`value="off"`); the HA switch UI can natively represent holding.

#### 5. (Optional) Make `lockedOn`/lock visible as an icon status

```python
@property
def icon(self):
    if self._j_locked:
        return "mdi:lock"          # locked button
    return self._attr_icon
```

> Note: `pulse` is the correct short-tap command and remains the `press()` behaviour. Only add `on`/`off` if holding is needed – `on` without a following `off` leaves the input permanently active.

---

## Radio – Detail Analysis

Source: `LoxoneStructureFile.pdf` (section *Radio*, pages 111 f.), implementation: `custom_components/loxone/select.py` (`LoxoneSelect`).

### Implemented
- Setup: `get_all(loxconfig, ["Radio"])` → `LoxoneSelect` ✅
- `async_select_option` → sends the output ID (`{number}`) or `reset` for the "All Off" entry ✅
- State `activeOutput` → current option (`_num_to_option` lookup) ✅
- Details `outputs` and `allOff` → option list with deduplication (`_dedupe_label`, dupes get a numeric suffix) ✅
- State `jLocked` → attribute `locked` ✅ (present on **all** real instances, since `details.jLockable: true`). Since `d614882` the value is decoded with `helpers.parse_control_lock` – per spec ("Locking and Unlocking Controls", since 11.3.2.11) it is a JSON text `{"locked": 0|1|2, "reason": …}` (0 not locked, 1 by visu, 2 by logic; empty string = not locked). The earlier `bool(text)` read every non-empty value as locked.
- Locked block: `async_select_option` raises `HomeAssistantError` instead of sending a command the Miniserver ignores ✅ (`d614882`)
- Radio controls without `outputs` are skipped with a log (HA rejects a zero-option select); a setup error no longer aborts the platform ✅ (`d614882`)

### Not implemented / only partially implemented
**Commands:**
- `next` – select the next output; **respects the `Sk0` block parameter** (available since MS 13.3.1.10)
- `prev` – select the previous output; also `Sk0`-aware

**Lock handling:**
- ~~`async_select_option` is not blocked while locked~~ **done** in `d614882`. Still open: the lock `reason` is parsed but not exposed as an attribute; `lockcontrol`/`unlockcontrol` (admin only) are not offered. `parse_control_lock` is the helper to reuse for `jLocked` on Switch, Slider, ValueSelector, TextInput, Gate, Window, Jalousie, IRCv2.

**Spec limits not enforced / edge cases:**
- `0 cannot be selected directly, only via 'reset'` – correctly handled through `_all_off_num`, but only because `allOff` was in details; a Radio **without** `allOff` detail has no "off" option at all (per spec: empty string = "not an option")
- `event_handler` uses **direct access** `self.states["activeOutput"]` → `KeyError` if the state is missing (defensive `states.get(...)` advisable; all real instances have it)
- An `activeOutput` ID that is not in `_num_to_option` (shouldn't happen, but e.g. new output naming) silently sets `current_option = None`

### Note on `Sk0` (cycle/stop parameter)
`next`/`prev` respect the `Sk0` parameter of the Radio block in Loxone Config (wrap-around vs. stop behaviour). **`Sk0` is not part of the Structure File JSON** (`details` only carry `jLockable`, `allOff`, `outputs`) – the integration cannot know how the block behaves and must not simulate its own wrap-around. **Always send the literal command `next`/`prev`** and let the Miniserver decide; do not compute "the next option" client-side.

### Occurrences in the real structure (`config_entry-loxone.json`)
- 3 instances (all named `Radiotasten`/`Radiotasten 16 Eingänge`, room/cra identical)
- All with `details.jLockable: true`, `allOff: "Alles aus"`, `outputs` as dicts with string keys (`"1"`…"4"), states `jLocked` + `activeOutput`
- Output counts 3–4 (the "16 Eingänge" block also only names 3 outputs – sparse IDs per spec are normal)

### Code examples (guidance for later sessions – do NOT copy into the repo code directory)

> All UUIDs below are generated example UUIDs, **not** taken from the real config.

**Example instance (fictional):**
```json
{
  "name": "Example Radio",
  "type": "Radio",
  "uuidAction": "4e8b21f7-6d09-45a3-9b72-1c5f08ae3764",
  "details": {
    "jLockable": true,
    "allOff": "All off",
    "outputs": { "1": "Morning", "2": "Evening", "5": "Away" }
  },
  "states": {
    "jLocked":      "a53d9062-e741-4b8f-8c26-90b3f52d64ae",
    "activeOutput": "b71c5824-3f90-4d61-9e05-628fa142c750"
  }
}
```

#### 1. Initialize the lock flag in `__init__` (already exists) – keep

```python
def __init__(self, **kwargs):
    super().__init__(**kwargs)
    self._icon = None
    self._locked = None          # state jLocked (present on all jLockable instances)
    # ... existing option-map code ...
```

#### 2. Send `next`/`prev` as custom entity services

Like the other command extensions, the three-building-block pattern applies (registration + `services.yaml` + translations). A select entity has no natural "next/prev" UI action, so these fit best as entity services.

**(a) `select.py` – registration in `async_setup_entry()` (after `async_add_entities(entities)`):**

```python
from homeassistant.helpers import entity_platform

platform = entity_platform.async_get_current_platform()  # like in cover.py
platform.async_register_entity_service(
    "radio_next",   # -> select.radio_next
    {},
    "async_radio_next",
)
platform.async_register_entity_service(
    "radio_prev",   # -> select.radio_prev
    {},
    "async_radio_prev",
)
```

**(b) methods in class `LoxoneSelect`:**

```python
async def async_radio_next(self) -> None:
    """Loxone command 'next': select the next output (Miniserver >= 13.3.1.10)."""
    if self._locked:
        _LOGGER.debug("Radio %s is locked, ignoring next", self.name)
        return
    # Send the literal command - the Sk0 cycle behaviour of the block
    # cannot be simulated client-side.
    self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="next"))
    self.async_schedule_update_ha_state()

async def async_radio_prev(self) -> None:
    """Loxone command 'prev': select the previous output (Miniserver >= 13.3.1.10)."""
    if self._locked:
        _LOGGER.debug("Radio %s is locked, ignoring prev", self.name)
        return
    self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="prev"))
    self.async_schedule_update_ha_state()
```

**(c) `custom_components/loxone/services.yaml` – entries:**

```yaml
radio_next:
  description: >
    Selects the next output of a Loxone Radio block (Loxone command 'next').
    Respects the block's cycle behaviour (Sk0 parameter) - the Miniserver decides.
    Requires Miniserver 13.3.1.10 or newer.
  target:
    entity:
      integration: loxone
      domain: select

radio_prev:
  description: >
    Selects the previous output of a Loxone Radio block (Loxone command 'prev').
    Respects the block's cycle behaviour (Sk0 parameter).
    Requires Miniserver 13.3.1.10 or newer.
  target:
    entity:
      integration: loxone
      domain: select
```

**(d) `custom_components/loxone/translations/de.json` below `"services"`:**

```json
"radio_next": {
  "name": "Nächste Auswahl",
  "description": "Wählt den nächsten Ausgang eines Loxone-Radiotasten-Blocks (Kommando 'next')."
},
"radio_prev": {
  "name": "Vorherige Auswahl",
  "description": "Wählt den vorherigen Ausgang eines Loxone-Radiotasten-Blocks (Kommando 'prev')."
}
```

With the analogous English entries in `translations/en.json` (and `cs.json` if maintained).

#### 3. Block `async_select_option` when locked (defensive)

The state still reports updates while locked, but the Miniserver ignores the command – fail fast instead:

```python
async def async_select_option(self, option: str) -> None:
    """Change the selected option."""
    if self._locked:
        _LOGGER.debug("Radio %s is locked, ignoring select '%s'", self.name, option)
        return
    # ... existing code unchanged ...
```

#### 4. Read `activeOutput` defensively in `event_handler`

```python
async def event_handler(self, e):
    active_uuid = self.states.get("activeOutput")
    if active_uuid and active_uuid in e.data:
        value = e.data[active_uuid]
        try:
            number = int(float(value))
        except (TypeError, ValueError):
            number = None
        self._attr_current_option = self._num_to_option.get(number)
        self.async_schedule_update_ha_state()

    # jLocked (unchanged):
    if "jLocked" in self.states and self.states["jLocked"] in e.data:
        self._locked = bool(e.data[self.states["jLocked"]])
        self.async_schedule_update_ha_state()
```

#### 5. (Optional) Homogeneous option order for `next`

Do **not** emulate `next` in HA by stepping through `self._options` – see the `Sk0` note above. If a UI really wants a local "step through the list", do it by selecting IDs: read the current output number from `_option_to_num[self._attr_current_option]` and `async_select_option(...)` the neighbouring one. But the Loxone `next` command is preferable because it alone respects `Sk0`.

### Notes
- `next`/`prev` exist only since **13.3.1.10** – the Miniserver silently ignores the command on older versions (no error event documented). Not much we can do in the integration beyond documenting the version requirement in the service description.
- Option labels with duplicate names get ` (2)` suffixes from `_dedupe_label` – the pure `outputs` mapping is preserved in `_num_to_option`/`_option_to_num`, future features that need the real ID should use those maps, never the label.
- The all-off entry is registered under number `0`; per spec `0` is never sent directly (only `reset`) – this is exactly what `async_select_option` does. Do not change.

---

## Slider & ValueSelector – Detail Analysis (shared class `LoxoneNumber`)

Source: `LoxoneStructureFile.pdf` (sections *Slider* and *ValueSelector*), implementation: `custom_components/loxone/number.py` – **one** class `LoxoneNumber` serves both types.

> **Important for later sessions:** Slider and ValueSelector are handled by the same class `LoxoneNumber` (`get_all(loxconfig, ["Slider", "ValueSelector"])`). The differences run through `self.type` branches in `__init__` (line 63 ff.) and `event_handler` (line 114 ff.). **All code examples in this section apply to the same class** – when implementing, do not add them twice (e.g. add the `jLocked` handling only once, since both types benefit from it).

### Implemented
- `async_set_native_value` → sends the value (`{number}`/`{value}`) ✅
- `min`/`max`/`step`/`format` → native range, step, unit ✅
  - Slider: static from `details`
  - ValueSelector: placeholder in `__init__`, dynamic from **states** via `event_handler`
- State `value` → `native_value` ✅

### Differences ValueSelector ↔ Slider
| Feature | ValueSelector | Slider |
|---|---|---|
| `min`/`max`/`step` | as **states** (dynamic, can change) | in `details` (static) |
| Command | `{value}` | `{number}` (same syntax) |
| `increaseOnly` (only "+") | detail present | – |
| `error` state | – | yes (invalid value) |
| Covered Config Items | Push-button +/− / + | Virtual Input (slider) |
| HA class | same `LoxoneNumber` | same `LoxoneNumber` |

### Not implemented / only partially implemented
**Slider:**
- State `error` (invalid value) not evaluated
- `jLocked` not evaluated (`async_set_native_value` not blocked)

**ValueSelector:**
- Detail `increaseOnly` (button only has a "+" input) not evaluated
- `jLocked` not evaluated (`async_set_native_value` not blocked)

**Shared:**
- No `increaseOnly` guard in `async_set_native_value` (ValueSelector)
- No range check before sending (HA checks on the UI side, services can send values outside the range)

### Occurrences in the real structure (`config_entry-loxone.json`)
**Slider** (1 instance):
- `Setzen Test`: `details.jLockable: false` → **no** `jLocked` state present
- States: `value` + `error` (the `error` state really exists and is ignored)
- Range `min: -100.0`, `max: 100.0`, `step: 10.0`, format `%.1f` (negative range!)

**ValueSelector** (1 instance):
- `2 Auswahltasten`: `details.jLockable: true` → the `jLocked` state **is** present
- `increaseOnly: false` (both buttons +/−), `format: %.0f`
- States: `jLocked`, `min`, `max`, `step`, `value`

**Consequence for the code:** `jLocked` is often absent on sliders but usually present on ValueSelectors → **always** work with `states.get(...)`, never with `states["jLocked"]`.

### Code examples (guidance for later sessions – do NOT copy into the repo code directory)

> All UUIDs below are generated example UUIDs, **not** taken from the real config.

**Example instance Slider (fictional, with jLockable):**
```json
{
  "name": "Example Slider",
  "type": "Slider",
  "uuidAction": "105bbc64-9fb8-4c36-9edc-fa06ce921ba9",
  "details": { "jLockable": true, "format": "%.1f", "min": -100.0, "max": 100.0, "step": 10.0 },
  "states": {
    "value":   "d317b0b6-587a-4aab-8653-476fbb8eba67",
    "error":   "8969d92b-5821-43ba-930e-11f2b7566bb9",
    "jLocked": "a8665c42-0e19-4f63-bb60-6a7eb655b93e"
  }
}
```

**Example instance ValueSelector (fictional, increaseOnly):**
```json
{
  "name": "Example ValueSelector",
  "type": "ValueSelector",
  "uuidAction": "9a766efa-0392-457d-9a8f-35f773d5cb5c",
  "details": { "jLockable": true, "increaseOnly": true, "format": "%.0f" },
  "states": {
    "jLocked": "94cff67f-84cc-4f2e-9f2a-d7196d9a710b",
    "min":     "04519b9f-2825-48e2-9233-8ed5da4f033b",
    "max":     "d25ef95c-f863-4cdf-b790-8140bb2548d3",
    "step":    "40e749a6-b842-4999-8b9c-f7c8b91acd46",
    "value":   "94cff67f-84cc-4f2e-9f2a-d7196d9a710c"
  }
}
```

#### 1. Initialization in `__init__` (shared flags)

```python
def __init__(self, **kwargs):
    super().__init__(**kwargs)
    self._state = STATE_UNKNOWN
    self._icon = None
    self._assumed = False
    # ... existing code (details/placeholder) ...

    # NEW:
    self._error = None        # state error (Slider; ValueSelector: only if present)
    self._j_locked = False    # state jLocked (only on jLockable instances)
    # increaseOnly: only a "+" input - values can only be increased (ValueSelector only)
    self._increase_only = bool(kwargs.get("details", {}).get("increaseOnly", False))

    self.type = kwargs.get("type", "Slider")
    self._attr_device_info = get_or_create_device(
        self.unique_id, self.name, self.type, self.room
    )
```

#### 2. Evaluate `error` and `jLocked` in `event_handler` (once, for both)

```python
async def event_handler(self, e):
    if self.type == "ValueSelector":
        for key, attr in (("min", "_native_min_value"), ("max", "_native_max_value"),
                          ("step", "_native_step")):
            uuid = self.states.get(key)
            if uuid in e.data:
                setattr(self, attr, e.data[uuid])
                self.schedule_update_ha_state()

    # ... existing value branch (after assigning self._state) ...
    #   if self._error:
    #       self._error = None    # NEW: reset the error as soon as a value arrives

    # NEW: error (invalid/rejected value, e.g. outside the range)
    error_uuid = self.states.get("error")
    if error_uuid and error_uuid in e.data:
        self._error = e.data[error_uuid]
        self.schedule_update_ha_state()

    # NEW: jLocked (object lock - often absent on sliders, check defensively)
    j_locked_uuid = self.states.get("jLocked")
    if j_locked_uuid and j_locked_uuid in e.data:
        self._j_locked = bool(e.data[j_locked_uuid])
        self.schedule_update_ha_state()
```

#### 3. `async_set_native_value` with lock, `increaseOnly` guard and range check

```python
async def async_set_native_value(self, value: float):
    """Set new value."""
    if self._j_locked:
        _LOGGER.debug("%s %s is locked, ignoring set value %s",
                      self.type, self.name, value)
        return

    # increaseOnly (ValueSelector only): block a decrease
    if self._increase_only and self._state != STATE_UNKNOWN:
        if value < self._state:
            _LOGGER.debug(
                "ValueSelector %s is increaseOnly, ignoring decrease to %s",
                self.name, value)
            return

    # Range check before sending (HA checks on the UI side,
    # but services can send values outside the range)
    if not (self._native_min_value <= value <= self._native_max_value):
        _LOGGER.warning(
            "%s %s: value %s outside [%s, %s]",
            self.type, self.name, value,
            self._native_min_value, self._native_max_value)
        return

    self.hass.bus.async_fire(
        SENDDOMAIN, dict(uuid=self.uuidAction, value="{}".format(value))
    )
    self.async_schedule_update_ha_state()
```

#### 4. Expose states as attributes

```python
@property
def extra_state_attributes(self):
    """Return device specific state attributes."""
    return {
        **self._attr_extra_state_attributes,
        "state_uuid": self.states.get("value"),
        "device_type": self.type,
        "platform": "loxone",
        # NEW:
        "error": self._error,
        "increase_only": self._increase_only,
        "j_locked": self._j_locked,
    }
```

#### 5. (Optional) Make the error status visible

According to the spec, the `error` state signals an *invalid value* – useful as an icon warning:

```python
@property
def icon(self):
    if self._error:
        return "mdi:alert-circle"   # invalid value reported
    return self._attr_icon
```

### Notes
- Sliders can have negative ranges (`min: -100.0`) – never assume `0..100`; the `increaseOnly` guard checks `self._state != STATE_UNKNOWN` (the initial value is not a real value).
- For ValueSelector, `min`/`max`/`step` can arrive **continuously** via events (unlike the slider) – HA automations should use the `native_min_value`/`native_max_value` properties and not assume 0..100.
- The `error` state is set by the Miniserver when a value was not accepted (e.g. outside `min`/`max`) – it is reset as soon as a new `value` event arrives (see example 2).

### Recommendation for later sessions: optional class split

**Status quo:** One class `LoxoneNumber` with two `self.type` branches (`__init__`, `event_handler`).

**Does that make sense?** Yes, as soon as the `increaseOnly` and `error` logic is implemented – then the differences grow and the shared code becomes confusing. The pattern already exists in the repo: `cover.py` (`LoxoneGate`/`LoxoneWindow`/`LoxoneJalousie`) and `switch.py` (`LoxoneSwitch`/`LoxoneTimedSwitch`).

**Proposal (shared base + thin subclasses instead of a copy-paste split):**

```
LoxoneNumberBase(LoxoneEntity, NumberEntity)   # everything shared (~80 %)
├── LoxoneSlider        # details-based min/max/step, error, jLocked
└── LoxoneValueSelector # states-based min/max/step, increaseOnly, error, jLocked
```

**Setup change minimal** (`async_setup_entry`):

```python
for number_entity in get_all(loxconfig, ["Slider", "ValueSelector"]):
    number_entity = add_room_and_cat_to_value_values(loxconfig, number_entity)
    cls = LoxoneValueSelector if number_entity["type"] == "ValueSelector" else LoxoneSlider
    entities.append(cls(**number_entity))
```

**Important when splitting (pitfalls):**
1. `unique_id` comes from `LoxoneEntity` and is always `uuidAction` (`__init__.py` line 907) – **leave unchanged**, otherwise HA registry entries are lost (entities are recreated).
2. Keep the `device_info` identifier via `get_or_create_device(self.unique_id, ...)` – do not change.
3. Check before the split: implement `increaseOnly`/`error` first, then split – not the other way round (otherwise duplicate logic).

**Recommendation:** First implement and test the feature additions (these examples) in the existing `LoxoneNumber`; only do the split if more type-specific logic is added afterwards (e.g. dimmer-like ramps for sliders).

---

## InfoOnlyAnalog – Detail Analysis

Source: `LoxoneStructureFile.pdf` (section *InfoOnlyAnalog* – "Virtual state"), implementation: `custom_components/loxone/sensor.py` (setup loop line 223 + class `LoxoneSensor`).

### Implemented
- Setup: `get_all(loxconfig, "InfoOnlyAnalog")` → `type: "analog"` → `LoxoneSensor` ✅
- State `value` → `native_value` (event handler listens on `uuidAction`) ✅
- Detail `format` → unit (`native_unit_of_measurement`) + display precision (`suggested_display_precision`) ✅
- Room/category/device assignment via `add_room_and_cat_to_value_values` + `get_or_create_device` ✅
- Read-only by design: the spec knows **no** commands ✅

### Important finding: JSON type name differs from the PDF section
- In `config_entry-loxone.json` (Miniserver **17.1.7**) there is **not a single** control of type `InfoOnlyAnalog`
- Instead **10** controls of type **`analog`** whose structure matches the InfoOnlyAnalog spec exactly (`details.format`, `states.value`)
- `get_all` compares type names **exactly** (`helpers.py` line 125–135) → the setup loop finds **nothing** on this Miniserver
- The same observation for another type: the presence control is called `presence` in the JSON, but `PresenceDetector` in the spec (the states match exactly) – so the JSON partly uses deviating short names compared to the PDF section names
- **To verify before implementing:** do virtual states currently appear as HA entities at all? If not → extend the type list (example 1)

### Not implemented / only partially implemented
- `error` state not evaluated (not listed in the spec, but present in the real config on **all 10** `analog` controls – hence the item in the to-do list)
- `details.jLockable` / state `jLocked` not evaluated (with read-only and no command, only interesting as an attribute)
- `format` access is not defensive: `LoxoneSensor.__init__` (line 448) uses `self.details["format"]` → `KeyError` if the detail is missing
- `InfoOnlyText` (spec section: `details.format` + state `text`) – **covered since `5564b0e` (#529)**: setup loop in `sensor.py` → `LoxoneTextSensor` (reads state `text`; `details.format` is not applied)

### Occurrences in the real structure (`config_entry-loxone.json`)
- **No** `InfoOnlyAnalog` entry, **10** `analog` entries (e.g. `Aktuell` – room Außenbereich, cat Klima)
- Structure consistently: `details: {jLockable: false, format}`, `states: {value, error}`
- **For all 10:** `uuidAction` **is identical to** `states.value` – virtual states broadcast on the action UUID. The code that listens on `uuidAction` therefore still works **correctly** (not a bug, but a Loxone convention)
- Typical formats: `%.1f °C`
- **Important for the code:** `jLocked` is missing (because `jLockable: false`) → never `states["jLocked"]`, always `states.get(...)`

### Code examples (guidance for later sessions – do NOT copy into the repo code directory)

> All UUIDs below are generated example UUIDs, **not** taken from the real config.

**Example instance (fictional, modelled on `Aktuell`):**
```json
{
  "name": "Example Virtual State",
  "type": "InfoOnlyAnalog",
  "uuidAction": "18496e6f-912f-45ce-9ccd-78e7cbd8a45d",
  "details": { "jLockable": false, "format": "%.1f °C" },
  "states": {
    "value":    "859e6722-bf5d-42fd-96c5-512f36bb4e25",
    "error":    "d6743763-4976-41e4-9db8-35c943df63fc",
    "jLocked":  "50f429b7-69b4-42af-a9ed-498c611df43b"
  }
}
```

#### 1. Setup loop: cover the JSON type names (double matching)

`get_all` accepts lists (check `type in name`), so no separate helper is needed – plus a guard that a virtual state really is present:

```python
for sensor in get_all(loxconfig, ["InfoOnlyAnalog", "analog"]):
    # Guard: the spec-defined state must exist,
    # otherwise e.g. a real I/O point - skip it
    if "value" not in sensor.get("states", {}):
        continue
    sensor = add_room_and_cat_to_value_values(loxconfig, sensor)
    sensor.update({"type": "analog"})
    entities.append(LoxoneSensor(**sensor))
```

> Beforehand, check whether the `analog` controls on the respective Miniserver really are virtual states (compare the entity list against `controls`). On MS 17.1 everything points to that.

#### 2. `event_handler` defensively: `uuidAction` OR `states["value"]`

```python
async def event_handler(self, e):
    # Virtual states: in real configs uuidAction == states["value"],
    # defensively check both UUIDs (works in either case)
    uuids = {self.uuidAction, self.states.get("value")}
    uuids.discard(None)
    for uuid in uuids:
        if uuid in e.data:
            self._attr_native_value = e.data[uuid]
            self.async_schedule_update_ha_state()
            break
```

#### 3. Evaluate the `error` state (real config!) + icon warning

```python
# in __init__:
self._error = None

# at the end of event_handler:
error_uuid = self.states.get("error")
if error_uuid and error_uuid in e.data:
    self._error = e.data[error_uuid]
    self.async_schedule_update_ha_state()

# optional, so the error becomes visible:
@property
def icon(self):
    if self._error:
        return "mdi:alert-circle"
    return self._attr_icon
```

And as an attribute:
```python
@property
def extra_state_attributes(self):
    return {
        **self._attr_extra_state_attributes,
        "device_type": self.type + "_sensor",
        # NEW:
        "error": self._error,
    }
```

#### 4. Read `format` defensively (KeyError protection)

```python
fmt = self.details.get("format", "") if isinstance(self.details, dict) else ""
self._attr_native_unit_of_measurement = clean_unit(fmt)
precision = self._parse_digits_after_decimal(fmt)
if precision:
    self._attr_suggested_display_precision = precision
```

#### 5. (Optional) Make `device_type` ↔ group assignment consistent

Something noticed while reading (check before implementing, does not have to be part of the feature):

```python
# sensor.py (LoxoneSensor) currently returns:
self.type = "Sensor analog"                       # line 477
"device_type": self.type + "_sensor"              # -> "Sensor analog_sensor"

# but __init__.py (line 567) checks for:
if device_type in ["analog_sensor", "Meter"]:      # -> no match
```

Solution – choose **one** variant:
```python
# Variant A: normalize the attribute (sensor.py, line 512)
"device_type": "analog_sensor"

# Variant B: extend the group check (__init__.py, line 567)
if device_type in ["analog_sensor", "Sensor analog_sensor", "Meter"]:
```
> Variant A changes the `device_type` value → adjust existing HA templates/automations that access it.

### Notes
- Virtual states are strictly read-only – deliberately **no** command example here (spec: no commands).
- `uuidAction == state UUID` is the real-config case; the seemingly "wrong" `uuidAction` access in the code is therefore correct – just extend it defensively (example 2).
- First verify that `analog` == virtual state, **then** extend the matching (example 1) – otherwise real I/O points may end up in HA as sensors.

---

## InfoOnlyDigital – Detail Analysis

Source: `LoxoneStructureFile.pdf` (section *InfoOnlyDigital* – "Virtual state"), implementation: `custom_components/loxone/binary_sensor.py` (setup loop line 68 + class `LoxoneDigitalSensor`).

### Implemented
- Setup: `get_all(loxconfig, "InfoOnlyDigital")` → `type: "digital"` → `LoxoneDigitalSensor` ✅
- State `active` → `is_on` (value `1.0` → on, otherwise off; `None`/`unknown` until the first event since `127f42a`, which also removed the `state` property overrides – `BinarySensorEntity.state` is final) ✅
- `_state_uuid` assignment: if `active` in `states` → `uuidAction` (matches the real config) ✅
- `device_class` map: `digital` is **not** listed (only `presence`/`smoke`) → `device_class = None` – functionally fine for virtual states ✅
- Read-only by design: the spec knows **no** commands ✅

### Important finding: JSON type name differs from the PDF section
- In `config_entry-loxone.json` (MS **17.1.7**) there is **no** control of type `InfoOnlyDigital`
- Instead **4** controls of type **`digital`** whose `details` match the InfoOnlyDigital spec exactly (`text.{on,off}`, `color.{on,off}`, state `active`)
- `get_all` compares exactly → the setup loop currently finds **nothing** (same situation as with InfoOnlyAnalog, see section above)
- Here as well: `uuidAction` is **identical to** `states.active` → the `uuidAction` access in the code works

### Not implemented / only partially implemented
- `details.text` (`on`/`off` texts) not evaluated – could serve as a state label/attribute
- `details.color` (`on`/`off` text colours, e.g. `#8DFF70`) not evaluated – useful for frontend cards/templates
- `details.image` (`on`/`off` image UUIDs, `onColor`/`offColor` since **13.1**) not evaluated
- `details.jLockable`/`jLocked` not evaluated
- `if/if/elif` chain in `LoxoneDigitalSensor.__init__` (line 117–122): the `elif "active"` hangs off the `presence` `if`, not the `smoke` `if` – currently harmless (the spec knows no `active` state for SmokeAlarm), but fragile

### Occurrences in the real structure (`config_entry-loxone.json`)
- **No** `InfoOnlyDigital` entry, **4** `digital` entries: `DigiEingangTest`, `Internetverbindung`, `Triggier Licht`, `Onlinestatus Loxone Extension`
- Structure consistently: `details: {jLockable: false, text: {off, on}, color: {off, on}}`, `states: {active}`
- **No** `image` detail present (only `text`+`color`) → build the code for `image` defensively with `.get()`
- **For all 4:** `uuidAction` **is identical to** `states.active`
- Example texts/colours (structure, no UUIDs): `text.on: "Ein"`, `text.off: "Aus"`, `color.on: "#8DFF70"`, `color.off: "#FF0054"`

### Code examples (guidance for later sessions – do NOT copy into the repo code directory)

> All UUIDs below are generated example UUIDs, **not** taken from the real config.

**Example instance (fictional, modelled on `DigiEingangTest`):**
```json
{
  "name": "Example Virtual State Digital",
  "type": "InfoOnlyDigital",
  "uuidAction": "c19b78e4-8bf7-4ee6-9b5e-0698f82624ac",
  "details": {
    "jLockable": false,
    "text":  { "on": "Ein", "off": "Aus" },
    "color": { "on": "#8DFF70", "off": "#FF0054" },
    "image": {
      "on":      "35a5ba85-fde7-4d0d-9b69-3c2c17b9c516",
      "onColor": "#8DFF70",
      "off":     "d2c5be98-54ae-41e2-af44-cb017d572512",
      "offColor": "#FF0054"
    }
  },
  "states": {
    "active":  "17e80adf-e72e-4fb3-a6fe-bbb316a2b68f"
  }
}
```

#### 1. Setup loop: cover the JSON type names (double matching)

```python
for sensor in get_all(loxconfig, ["InfoOnlyDigital", "digital"]):
    # Guard: the spec-defined state must exist (no foreign I/O point)
    if "active" not in sensor.get("states", {}):
        continue
    sensor = add_room_and_cat_to_value_values(loxconfig, sensor)
    sensor.update({"type": "digital"})
    entities.append(LoxoneDigitalSensor(**sensor))
```

#### 2. Assign `_state_uuid` defensively (+ make the chain cleaner)

```python
if self.type == "smoke":
    # since 6f90986: the alarm level, not areAlarmSignalsOff
    self._state_uuid = self.states.get("level") or self.uuidAction
elif self.type == "presence":
    self._state_uuid = self.states["active"]
elif "active" in self.states:
    # Virtual state: real config -> uuidAction == states["active"],
    # prefer the documented state, fall back to uuidAction
    self._state_uuid = self.states["active"]
else:
    self._state_uuid = self.uuidAction
```

> In the existing code the chain hangs off the `presence` `if` (not `smoke`). With a clean `if/elif/else` order, a future `active` state on SmokeAlarm can no longer overwrite the smoke-specific UUID.

#### 3. `text` on/off as attributes (state labels for the frontend)

```python
# in __init__:
details = kwargs.get("details") or {}
text = details.get("text") or {}
self._text_on = text.get("on")
self._text_off = text.get("off")

# in extra_state_attributes:
@property
def extra_state_attributes(self):
    attrs = {
        **self._attr_extra_state_attributes,
        "state_uuid": self._state_uuid,
        "device_type": self.type,
        # NEW: label matching the current state + both raw values
        "state_text": self._text_on if self.is_on else self._text_off,
        "text_on": self._text_on,
        "text_off": self._text_off,
    }
    return attrs
```
> The HA state itself stays `on`/`off` (binary sensor requirement); the texts are only display helpers in cards/templates.

#### 4. `color` and `image` as attributes (incl. `onColor`/`offColor` since 13.1)

```python
# in __init__:
color = details.get("color") or {}
image = details.get("image") or {}
self._color_on = color.get("on")
self._color_off = color.get("off")
self._image_on = image.get("on")
self._image_off = image.get("off")
self._image_on_color = image.get("onColor")
self._image_off_color = image.get("offColor")

# in extra_state_attributes:
"color": self._color_on if self.is_on else self._color_off,
"color_on": self._color_on,
"color_off": self._color_off,
"image_on": self._image_on,
"image_off": self._image_off,
"image_on_color": self._image_on_color,
"image_off_color": self._image_off_color,
```

> `image` values are **Loxone image UUIDs**, not HA icons → provide them as raw data and use them in custom cards. The image endpoint of the Miniserver is **not** documented in the spec – check empirically before an icon mapping, do not guess.

#### 5. (Optional) Icon per state, if no `image` detail exists

```python
@property
def icon(self):
    if self._image_on or self._image_off:
        return None            # custom images present -> use the attribute
    return "mdi:toggle-switch"  # placeholder icon for the virtual state
```

### Notes
- No write/command example (spec: no commands) – `jLocked` has no effect here, it is only conceivable as an attribute.
- The `device_type` attribute is `"digital"`, but the group check in `__init__.py` (line 569) expects `"digital_sensor"` → **the "Loxone Digital Sensors" group currently stays empty** (please verify in the running system before implementing); analogous case to InfoOnlyAnalog example 5.
- `LOXONE_DEVICE_CLASS_MAP` only knows `presence`/`smoke` – leave `device_class = None` for virtual states (no matching HA class).
- Before extending the matching (example 1), verify that `digital` really only covers virtual states.

---

## Meter – Detail Analysis

Source: `LoxoneStructureFile.pdf` (section *Meter*), implementation: `sensor.py` (`LoxoneMeterSensor` + setup loop line 232 ff.).

### Implemented
- Creates sub-sensors for `actual`, `total`, `totalNeg`, `storage` (depending on presence in the `states` block) ✅
- Formats `actualFormat`, `totalFormat`, `storageFormat` → unit per sub-sensor ✅
- Shared `DeviceInfo` per meter (`create_device_info_from_sensor`) ✅
- `model` from `details.type` (e.g. `legacy` → "Legacy Meter") ✅

### Not implemented / only partially implemented
**States (not covered):**
- `totalDay`, `totalWeek`, `totalMonth`, `totalYear` (counter readings today/week/month/year)
- `totalNegDay`, `totalNegWeek`, `totalNegMonth`, `totalNegYear` (only for bidirectional types)

**Commands:**
- `reset` (sets all values to 0) – **not implemented**

**Details:**
- `totalFormatNeg` (format for `totalNeg`) – **not evaluated** (see bug below)
- `displayType` (representation: tank/battery/…), `powerName`, `storageMax` (corresponds to 100 % fill level) not evaluated
- `statisticV2` support (since MS 13.01) not checked

### Bug finding in the code
**Status: fixed** (`6441290`): the setup loop now uses `totalFormatNeg` with a `.get(..., totalFormat)` fallback, guarded by `tests/test_meter_sensors.py` (5 tests; the bug test failed RED before the fix).
The setup loop (line 237 ff.) assigned the format **`totalFormat`** to `totalNeg`:
```python
("totalNeg", "Total Neg", "totalFormat"),   # this is how it is in the code
```
According to the Structure File, `totalFormatNeg` belongs there (its own detail, only for bidirectional types). So for a bidirectional meter with a different sign format, the **wrong** format is used.

### Occurrences in the real structure (`config_entry-loxone.json`)
- 1 instance: `Verbrauchszähler`, `details.type: "legacy"` (old meter object)
- Formats: `actualFormat: %.3fkW`, `totalFormat: %.1fkWh`
- States: **only** `actual` + `total` (no `totalNeg`/`storage`/periods) → exactly 2 sub-sensors are created

### Code examples (guidance for later sessions – do NOT copy into the repo code directory)

> All UUIDs below are generated example UUIDs, **not** taken from the real config.

**Example instance (fictional, bidirectional with all states):**
```json
{
  "name": "Example Meter",
  "type": "Meter",
  "uuidAction": "33b79dd7-3045-4d67-83bb-12261264c782",
  "details": {
    "jLockable": false,
    "actualFormat": "%.3fkW",
    "totalFormat": "%.1fkWh",
    "totalFormatNeg": "%.1fkWh",
    "type": "bidirectional",
    "displayType": 0,
    "powerName": "Leistung",
    "storageMax": 1000.0
  },
  "states": {
    "actual":      "4db2a92a-3ab7-4199-8b49-af16b2526c71",
    "total":       "97d59563-d0b0-432f-9b0d-1539097de51f",
    "totalNeg":    "d4e8959b-b016-43c0-88a7-3910e36393f8",
    "totalDay":    "a9f3942a-662b-4e58-8a4c-8bcb033b5d1b",
    "totalWeek":   "cddc9b91-511d-415f-ad78-1855b3bacbdf",
    "totalMonth":  "4db2a92a-3ab7-4199-8b49-af16b2526c72",
    "totalYear":   "4db2a92a-3ab7-4199-8b49-af16b2526c73"
  }
}
```

#### 1. Fix the bug: `totalNeg` with `totalFormatNeg`

In the setup loop (line 237 ff.), correct the format key – `totalNeg` should use `totalFormatNeg`, with a fallback to `totalFormat` (if `totalFormatNeg` is missing, e.g. unidirectional):

```python
for state_key, name_suffix, format_key in [
    ("actual", "Actual", "actualFormat"),
    ("total", "Total", "totalFormat"),
    ("totalNeg", "Total Neg", "totalFormatNeg"),   # NEW: was "totalFormat"
    ("storage", "Level", "storageFormat"),
]:
    if state_key in sensor["states"]:
        # NEW: fallback if totalFormatNeg is not in details
        fmt = sensor["details"].get(format_key) or sensor["details"].get("totalFormat", "")
        subsensor = {
            "device_info": device_info,
            "parent_id": sensor["uuidAction"],
            "uuidAction": sensor["states"][state_key],
            "type": "analog",
            "room": sensor.get("room", ""),
            "cat": sensor.get("cat", ""),
            "name": f"{sensor['name']} {name_suffix}",
            "details": {"format": fmt},
            "async_add_devices": async_add_entities,
            "config_entry": config_entry,
        }
        entities.append(LoxoneMeterSensor(**subsensor))
```

#### 2. Add period states (totalDay/Week/Month/Year)

The loop only covers `actual`/`total`/`totalNeg`/`storage`. The period counters are added as additional sub-sensors – the format is `totalFormat` in each case:

```python
# NEW: period counters (only if present in the states block)
for state_key, name_suffix in [
    ("totalDay", "Today"),
    ("totalWeek", "This Week"),
    ("totalMonth", "This Month"),
    ("totalYear", "This Year"),
]:
    if state_key in sensor["states"]:
        subsensor = {
            "device_info": device_info,
            "parent_id": sensor["uuidAction"],
            "uuidAction": sensor["states"][state_key],
            "type": "analog",
            "room": sensor.get("room", ""),
            "cat": sensor.get("cat", ""),
            "name": f"{sensor['name']} {name_suffix}",
            "details": {"format": sensor["details"].get("totalFormat", "")},
            "async_add_devices": async_add_entities,
            "config_entry": config_entry,
        }
        entities.append(LoxoneMeterSensor(**subsensor))
```

#### 3. Command `reset` as an entity service

`reset` sets all values to 0 – as a platform-specific service (spec: "Resets all values to 0"). Three building blocks are needed (registration + `services.yaml` + `translations`):

**(a) `sensor.py` – registration in `async_setup_entry()` after `async_add_entities(entities)`:**

```python
from homeassistant.helpers import entity_platform

platform = entity_platform.async_get_current_platform()  # like in cover.py
platform.async_register_entity_service(
    "meter_reset",   # -> service sensor.meter_reset
    {},
    "async_meter_reset",
)
```

**(b) `custom_components/loxone/services.yaml`:**

```yaml
meter_reset:
  description: >
    Resets all values of a Loxone meter (Loxone command 'reset').
    This affects the connected counter readings (e.g. total, totalDay, ...).
  target:
    entity:
      integration: loxone
```

**(c) `custom_components/loxone/translations/de.json` below `"services"`:**

```json
"meter_reset": {
  "name": "Zähler zurücksetzen",
  "description": "Setzt alle Werte eines Loxone Meters zurück (Loxone-Command 'reset')."
}
```

**(d) `custom_components/loxone/translations/en.json` analogously:**

```json
"meter_reset": {
  "name": "Reset meter",
  "description": "Resets all values of a Loxone meter (Loxone command 'reset')."
}
```

**(e) Method in `LoxoneMeterSensor`** (only makes sense on the parent meter – the sub-sensors do not share `uuidAction` with the parent):

```python
async def async_meter_reset(self) -> None:
    """Loxone command 'reset': sets all counter values to 0."""
    # IMPORTANT: for a sub-sensor, self.uuidAction is the state UUID,
    # not the action UUID of the meter! Reset must point to the PARENT.
    parent_uuid = getattr(self, "_parent_id", None) or self.uuidAction
    self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=parent_uuid, value="reset"))
    self.async_schedule_update_ha_state()
```

> **Pitfall:** In the setup loop, `"uuidAction": sensor["states"][state_key]` – so the sub-sensor gets the **state** UUID as its `uuidAction`. A `reset`, however, must go to the **action** UUID of the parent meter. Therefore also carry `"parent_id": sensor["uuidAction"]` in the sub-sensor constructor (see examples 1/2 – `parent_id` is already included there) and store it as `self._parent_id` in `LoxoneMeterSensor.__init__`.

#### 4. `storageMax` as an attribute (fill level in percent)

With `type: storage`, `storageMax` corresponds to 100 % fill level – as an attribute on the `Level` sub-sensor:

```python
# In LoxoneMeterSensor.__init__ (or in the setup loop as extra kwargs)
self._storage_max = kwargs.get("storage_max")   # from details.storageMax

@property
def extra_state_attributes(self):
    attrs = {
        **self._attr_extra_state_attributes,
        "device_type": self.type,
    }
    if self._storage_max:
        attrs["storage_max"] = self._storage_max
        # calculate the fill level in %, if the value is numeric
        try:
            attrs["storage_percent"] = round(
                float(self._state) / float(self._storage_max) * 100, 1
            )
        except (TypeError, ValueError, ZeroDivisionError):
            pass
    return attrs
```

### Notes
- **No write/counter reset without the parent UUID** – see the pitfall in example 3.
- `displayType` (0 = regular) is only a UI hint of the app – without effect for HA, unless you want to choose a custom icon.
- `statisticV2` (since MS 13.01): before implementing long-term statistics, check whether `loxconfig` provides the field `statisticV2` or `statistic`.
- The `model` name in `DeviceInfo` only uses `details.type` – for types without `details` it stays "Meter".

---

## TextInput – Detail Analysis

Source: `LoxoneStructureFile.pdf` (section *TextInput*), implementation: **two** platforms:
- `custom_components/loxone/text.py` (`LoxoneText`, `TextEntity`) – the editable version
- `custom_components/loxone/sensor.py` (`LoxoneTextSensor`, `SensorEntity`) – read-only version (in parallel!)

### Implemented
- State `text` → sensor value (`LoxoneTextSensor`) or `native_value` (`LoxoneText`) ✅
- Command `{text}` → set value (`async_set_value` in both classes) ✅
- `LoxoneText` has `device_info`, `icon`, `assumed_state` ✅

### Differences between the two implementations
| Feature | `LoxoneTextSensor` (sensor.py) | `LoxoneText` (text.py) |
|---|---|---|
| HA platform | `sensor` (read-only UI) | `text` (editable) |
| `event_handler` checks | `states["text"]` | `uuidAction` (!) |
| `async_set_value` | yes | yes |
| `extra_state_attributes` | `device_type` | `state_uuid`, `device_type` |

> **Notable:** `LoxoneText.event_handler` checks `self.uuidAction`, not `states["text"]` – that only works because the Miniserver sometimes sends TextInput events on the action UUID. Inconsistent with `LoxoneTextSensor`.

### Not implemented / only partially implemented
- **Limits:** `TextEntity` supports `native_min`/`native_max` (text length) – not set
- `jLocked` not evaluated (`async_set_value` not blocked) – **Caution:** `jLocked` is **not** documented in the TextInput spec, but occurs with `details.jLockable: true` (see the Switch pattern)
- `format`/length limit is not read from the config
- Double entity (sensor + text) for the same block – potential redundancy

### Occurrences in the real structure (`config_entry-loxone.json`)
- **No** TextInput instance present (neither `text.py` nor `sensor.py` is populated)
- For limits/`jLocked` there is therefore **no real example** – the examples below are derived purely from the spec + code
- `TextState` (its own type, e.g. `Lamellen Pos`) is **not** TextInput and is not covered by `text.py` – only `get_all(loxconfig, ["TextInput"])`. Since `5564b0e` (#529) it is a read-only sensor in `sensor.py` (`LoxoneTextStateSensor`)

### Code examples (guidance for later sessions – do NOT copy into the repo code directory)

> All UUIDs below are generated example UUIDs, **not** taken from the real config (since no real instance exists).

**Example instance (fictional):**
```json
{
  "name": "Example TextInput",
  "type": "TextInput",
  "uuidAction": "19c7ebd8-93fa-45f1-a4d7-025ad5789fda",
  "details": { "jLockable": true, "format": "%s" },
  "states": {
    "text":    "d52dbd92-5bc3-4678-8d90-54f415ae3eac",
    "jLocked": "9e59c482-4e09-41b6-8c01-dc5a978927b2"
  }
}
```

#### 1. Initialization in `__init__` (both classes)

```python
def __init__(self, **kwargs):
    super().__init__(**kwargs)
    self._state = STATE_UNKNOWN
    # NEW:
    self._j_locked = False
    # NEW (LoxoneText only): text length from the config, otherwise HA default
    # TextEntity native_min/native_max = allowed character length
    self._attr_native_min = kwargs.get("details", {}).get("minLength")
    self._attr_native_max = kwargs.get("details", {}).get("maxLength")

    self.type = "TextInput"
    self._attr_device_info = get_or_create_device(
        self.unique_id, self.name, self.type, self.room
    )
```

#### 2. Add `jLocked` in `event_handler` (defensively)

```python
async def event_handler(self, e):
    if self.states["text"] in e.data:
        self._state = str(e.data[self.states["text"]])
        self.async_schedule_update_ha_state()

    # NEW: jLocked (only present on jLockable instances)
    j_locked_uuid = self.states.get("jLocked")
    if j_locked_uuid and j_locked_uuid in e.data:
        self._j_locked = bool(e.data[j_locked_uuid])
        self.async_schedule_update_ha_state()
```

#### 3. Block `async_set_value` when locked + length check

```python
async def async_set_value(self, value: str):
    """Set new value."""
    if self._j_locked:
        _LOGGER.debug("TextInput %s is locked, ignoring set value", self.name)
        return
    # Optional: check the length limit (if native_min/max is set)
    if self._attr_native_max and len(value) > self._attr_native_max:
        _LOGGER.warning(
            "TextInput %s: value too long (%s > %s)",
            self.name, len(value), self._attr_native_max
        )
        return
    self.hass.bus.async_fire(
        SENDDOMAIN, dict(uuid=self.uuidAction, value=f"{value}")
    )
    self.async_schedule_update_ha_state()
```

#### 4. Expose attributes

```python
@property
def extra_state_attributes(self):
    """Return device specific state attributes."""
    return {
        **self._attr_extra_state_attributes,
        "device_type": self.type,
        # NEW:
        "j_locked": self._j_locked,
    }
```

#### 5. (Optional) Make `LoxoneText`'s `event_handler` consistent

`LoxoneText` currently checks `uuidAction` instead of `states["text"]` – for consistency with `LoxoneTextSensor`:

```python
async def event_handler(self, e):
    # NEW: check the text state first (consistent with LoxoneTextSensor),
    # fall back to uuidAction (backward-compatible)
    text_uuid = self.states.get("text", self.uuidAction)
    if text_uuid in e.data:
        data = e.data[text_uuid]
        # ... existing data preparation ...
        self.schedule_update_ha_state()
```

> Note: Since `TextInput` defines **no** limits in the spec (`minLength`/`maxLength` are **not** in the Structure File PDF), `_attr_native_min`/`native_max` should only be set if the Miniserver actually provides these fields – otherwise the HA default applies (unlimited). The `jLocked` guard is defensive: if the state is missing, nothing happens (via `states.get()`).

---

## PresenceDetector – Detail Analysis

Source: `LoxoneStructureFile.pdf` (section *PresenceDetector*, page 113), implementation: `custom_components/loxone/binary_sensor.py` (`LoxoneDigitalSensor`, setup loop line 73 ff., `type="presence"`).

### Implemented
- Setup: `get_all(loxconfig, "PresenceDetector")` → `type: "presence"` → `LoxoneDigitalSensor` ✅
- State `active` → `is_on` (1.0 → on, otherwise off) ✅
- `device_class` map: `presence` → `BinarySensorDeviceClass.PRESENCE` ✅
- State UUID assignment: `elif "active" in self.states` branch (line 121) picks `states["active"]`... **careful:** the chain is `if smoke / if presence / elif active` – for presence the second `if` matches, so `_state_uuid = states["active"]` is correct on this type ✅

### Not implemented / only partially implemented
**States (not evaluated):**
- `activeSince` – timestamp (seconds since 2009) when presence was detected
- `time` – current overrun time (TH, remaining time the detector stays on)
- `locked` – detector is locked (deactivated)
- `infoText` – reason why the detector is locked (e.g. from `deactivate`)
- `jLocked` – object lock (present on jLockable instances; not in the PDF state list but in the real config)
- `lockedUntil` / `activeUntil` – **not in the spec**, but present in the real config: end of a locked (`deactivate/{value}`) resp. forced-active (`presence/{value}`) period
- `events` – **not in the spec**, present in the real config (tracker event feed)

**Commands (not implemented):**
- `{value}` – value for the virtual input (between min and max, min/max not provided by the spec)
- `time/{value}` – set the overrun time
- `presence/{value}` – force presence on for the given duration
- `deactivate/{value}` – turn presence off for the given duration

**Details (not evaluated):**
- `parameterConnections` – bitmask of parameters controlled by logic; **Bit0 = "time" is locked** (a sent `time/{value}` would then be ignored)

**Subcontrols:**
- `trackerSubcontrol` (type `Tracker`, state `entries`, detail `maxEntries`) not exposed – could later show the last detected presence events as attributes

**Binary sensor limitation:** `BinarySensorEntity` is read-only. The four commands need **custom entity services** (like `enable_sun_automation`/`quick_shade` in `cover.py`) or a companion control entity.

### Occurrences in the real structure (`config_entry-loxone.json`)
- 1 instance: `Präsenz`
- `details: {jLockable: true, parameterConnections: 0}` → the `jLocked` state **is** present
- States present: `jLocked`, `active`, `locked`, `time`, `activeSince`, `infoText`, `events`, `lockedUntil`, `activeUntil`
- Subcontrol `…/sensors`: type `Tracker`, `details.maxEntries: 50`, `states.entries`
- **Note on the type name:** on this Miniserver the type is `PresenceDetector` (exactly as in the PDF). Do not assume the shorter `presence` variant mentioned for other types – keep matching `PresenceDetector` and check the real config before extending.

### Code examples (guidance for later sessions – do NOT copy into the repo code directory)

> All UUIDs below are generated example UUIDs, **not** taken from the real config.

**Example instance (fictional):**
```json
{
  "name": "Example Presence Detector",
  "type": "PresenceDetector",
  "uuidAction": "3f2a7c10-5d64-4e9b-8c31-9a0e6f4b2d77",
  "details": { "jLockable": true, "parameterConnections": 0 },
  "states": {
    "jLocked":     "6b41c8e2-90af-4f7d-a53c-1e2b8d6f7a04",
    "active":      "a71d92c6-34f8-49c2-b0e5-5c8f1d3a6e29",
    "locked":      "c25e7f83-1a6d-4b39-9e74-d0f2b5c8a611",
    "infoText":    "e94b3d05-7c28-4f61-a85b-2d9e6f0c4317",
    "time":        "f08a6c14-2b57-4d9e-b361-8a4e7c2d5b93",
    "activeSince": "14d5b927-68f3-4a07-8c92-3f6e1b0a7d54",
    "lockedUntil": "28e1c6f9-4b02-4d73-8a5f-6c93e0b1f826",
    "activeUntil": "3b92d07a-5f16-4e84-9c3b-71ae2f8d6095"
  }
}
```

#### 1. Loxone timestamps: seconds since 2009

`activeSince`, `lockedUntil` and `activeUntil` are **seconds since 2009-01-01 00:00** (Loxone epoch), not Unix epoch. Convert for display:

```python
from datetime import datetime, timedelta

LOXONE_EPOCH = datetime(2009, 1, 1)

def _loxone_timestamp_to_str(value):
    """Convert a Loxone timestamp (seconds since 2009) to ISO 8601, if possible."""
    try:
        return (LOXONE_EPOCH + timedelta(seconds=float(value))).isoformat()
    except (TypeError, ValueError):
        return value
```

#### 2. Initialization in `__init__`

```python
def __init__(self, **kwargs):
    super().__init__(**kwargs)
    # ... existing code ...

    # NEW (presence only, defensively - smoke has none of these states):
    self._active_since = None      # state activeSince (raw seconds since 2009)
    self._overrun_time = None      # state time (current overrun time)
    self._locked = False           # state locked (deactivated)
    self._info_text = None         # state infoText (reason for the lock)
    self._j_locked = False         # state jLocked (only on jLockable instances)
    self._locked_until = None      # state lockedUntil (not in spec)
    self._active_until = None      # state activeUntil (not in spec)
```

#### 3. Evaluate the states in `event_handler`

Only evaluate the presence-specific states when `self.type == "presence"` – the class is shared with SmokeAlarm, and the states either side does not have must not crash:

```python
async def event_handler(self, e):
    if self._state_uuid in e.data:
        self._state = e.data[self._state_uuid]
        self._state = self._on_state if self._state == 1.0 else self._off_state
        if not self._attr_available:
            self._attr_available = True

    # NEW: presence-specific states (defensively, PresenceDetector only)
    if self.type == "presence":
        for key, attr in (("locked", "_locked"),
                          ("jLocked", "_j_locked")):
            uuid = self.states.get(key)
            if uuid and uuid in e.data:
                setattr(self, attr, bool(e.data[uuid]))
        for key, attr in (("infoText", "_info_text"),
                          ("time", "_overrun_time"),
                          ("lockedUntil", "_locked_until"),
                          ("activeUntil", "_active_until")):
            uuid = self.states.get(key)
            if uuid and uuid in e.data:
                setattr(self, attr, e.data[uuid])

        uuid = self.states.get("activeSince")
        if uuid and uuid in e.data:
            self._active_since = e.data[uuid]

    self.async_schedule_update_ha_state()
```

#### 4. Commands as custom entity services

`BinarySensorEntity` is read-only, so the Loxone commands are exposed as **platform-specific services** – the same three-building-block pattern used for `enable_sun_automation`/`quick_shade`:

**(a) `binary_sensor.py` – registration in `async_setup_entry()` (after `async_add_entities(entities)`):**

```python
from homeassistant.helpers import entity_platform
import voluptuous as vol

platform = entity_platform.async_get_current_platform()  # like in cover.py
platform.async_register_entity_service(
    "presence_force_on",          # -> binary_sensor.presence_force_on
    {vol.Required("duration"): cv.positive_int},   # duration in seconds
    "async_presence_force_on",
)
platform.async_register_entity_service(
    "presence_deactivate",        # -> binary_sensor.presence_deactivate
    {vol.Required("duration"): cv.positive_int},   # duration in minutes
    "async_presence_deactivate",
)
platform.async_register_entity_service(
    "presence_set_overrun_time",  # -> binary_sensor.presence_set_overrun_time
    {vol.Required("value"): cv.positive_int},
    "async_presence_set_overrun_time",
)
```

**(b) methods in `LoxoneDigitalSensor` (presence branch):**

```python
async def async_presence_force_on(self, duration) -> None:
    """Loxone command 'presence/{value}': force presence on for a duration."""
    self.hass.bus.async_fire(
        SENDDOMAIN, dict(uuid=self.uuidAction, value=f"presence/{int(duration)}")
    )
    self.async_schedule_update_ha_state()

async def async_presence_deactivate(self, duration) -> None:
    """Loxone command 'deactivate/{value}': lock the detector for a duration."""
    self.hass.bus.async_fire(
        SENDDOMAIN, dict(uuid=self.uuidAction, value=f"deactivate/{int(duration)}")
    )
    self.async_schedule_update_ha_state()

async def async_presence_set_overrun_time(self, value) -> None:
    """Loxone command 'time/{value}': set the overrun time (TH)."""
    if self._j_locked:
        _LOGGER.debug("PresenceDetector %s is locked, ignoring set time", self.name)
        return
    self.hass.bus.async_fire(
        SENDDOMAIN, dict(uuid=self.uuidAction, value=f"time/{int(value)}")
    )
    self.async_schedule_update_ha_state()
```

> **Guard the commands against `jLocked`/`locked`:** when `states.locked` is true, the detector is deactivated and `presence/…` has no effect; when `locked`/`jLocked` is true, `time/…` is ignored (with `parameterConnections` Bit0 the logic owns "time" anyway). Suggested rule: block all three services while `self._locked or self._j_locked`.

**(c) `custom_components/loxone/services.yaml` – entries:**

```yaml
presence_force_on:
  description: >
    Forces the Loxone presence detector on for a duration
    (Loxone command 'presence/{value}', value in minutes).
  target:
    entity:
      integration: loxone
      domain: binary_sensor
  fields:
    duration:
      description: Duration in minutes for which presence is forced on.
      example: 30

presence_deactivate:
  description: >
    Locks (deactivates) the Loxone presence detector for a duration
    (Loxone command 'deactivate/{value}', value in minutes).
  target:
    entity:
      integration: loxone
      domain: binary_sensor
  fields:
    duration:
      description: Duration in minutes for which the detector is deactivated.

presence_set_overrun_time:
  description: >
    Sets the overrun time of the Loxone presence detector
    (Loxone command 'time/{value}').
  target:
    entity:
      integration: loxone
      domain: binary_sensor
  fields:
    value:
      description: New overrun time.
```

**(d) `custom_components/loxone/translations/de.json` below `"services"`:**

```json
"presence_force_on": {
  "name": "Präsenz erzwingen",
  "description": "Erzwingt Präsenz für eine Dauer (Loxone-Kommando 'presence/{value}')."
},
"presence_deactivate": {
  "name": "Präsenzmelder deaktivieren",
  "description": "Sperrt den Präsenzmelder für eine Dauer (Loxone-Kommando 'deactivate/{value}')."
},
"presence_set_overrun_time": {
  "name": "Nachlaufzeit setzen",
  "description": "Setzt die Nachlaufzeit (TH) des Präsenzmelders (Loxone-Kommando 'time/{value}')."
}
```

With the analogous English entries in `translations/en.json` (and `cs.json` if maintained).

#### 5. Expose the new states as attributes

```python
# in extra_state_attributes (only when self.type == "presence"):
"locked": self._locked,
"j_locked": self._j_locked,
"info_text": self._info_text,
"overrun_time": self._overrun_time,
"active_since": _loxone_timestamp_to_str(self._active_since),
"locked_until": _loxone_timestamp_to_str(self._locked_until),
"active_until": _loxone_timestamp_to_str(self._active_until),
```

**Optional:** track the end of a forced/locked duration in UI terms – while `activeUntil` lies in the future, the sensor may report `on` although `active` is already `0`:

```python
@property
def is_on(self) -> bool | None:
    if self.type != "presence":
        return self._state == self._on_state
    if self._state == self._on_state:
        return True
    return False   # (optional extension: also True while activeUntil is in the future)
```

> Verify empirically before implementing whether the Miniserver extends a forced presence period (`presence/{value}`) by flipping `active` to 1 throughout or only by filling `activeUntil` – the spec does not describe the interplay of `active` and `activeUntil`.

#### 6. (Optional) Tracker subcontrol as attributes

The subcontrol `…/sensors` (type `Tracker`, state `entries`, detail `maxEntries: 50`) holds the last detected presence events. A minimal read-only variant – resolve the `entries` state in `event_handler` and expose it as an attribute list:

```python
# __init__
self._tracker_entries = []

# event_handler (presence branch)
entries_uuid = self.states.get("trackerSubcontrol_entries")
if entries_uuid and entries_uuid in e.data:
    self._tracker_entries = e.data[entries_uuid]

# extra_state_attributes
"tracker_entries": self._tracker_entries,
```

> Note: `subControls` is not part of `self.states` in this integration – the entry UUID of the subcontrol must be extracted in the setup loop (e.g. `sensor.get("subControls", {}).get("…/sensors", {}).get("states", {}).get("entries")` and stored on the entity via a helper key). The exact event format of `entries` is not covered by the spec – verify empirically before implementing.

### Notes
- The chain in `LoxoneDigitalSensor.__init__` (line 117 ff.) is fragile: the `elif "active"` hangs off the `presence` `if`, not the `smoke` `if`. Currently harmless (SmokeAlarm has no `active` state), but if states change, `states["active"]` could raise a `KeyError` on a SmokeAlarm instance. Same finding as in the InfoOnlyDigital section.
- SmokeAlarm shares this class – when implementing the presence states, always guard with `if self.type == "presence"` and `self.states.get(...)`.
- `parameterConnections` (detail) marks logic-controlled parameters; per spec only Bit0 ("time") is defined so far. If Bit0 is set, a `time/{value}` command should be blocked/surpressed in the UI as well – the real instance currently has `parameterConnections: 0` (nothing locked).

---

## SmokeAlarm – Detail Analysis

Source: `LoxoneStructureFile.pdf` (section *SmokeAlarm*, pages 120 f.), implementation: `custom_components/loxone/binary_sensor.py` (`LoxoneDigitalSensor`, setup loop line 78 ff., `type="smoke"`).

### Implemented
- Setup: `get_all(loxconfig, "SmokeAlarm")` → `type: "smoke"` → `LoxoneDigitalSensor` ✅
- State `level` → `_state_uuid` → `is_on` (any level > 0 counts as alarm, including Pre Alarm; a missing state falls back to `uuidAction`) ✅
- `device_class` map: `smoke` → `BinarySensorDeviceClass.SMOKE` ✅
- `areAlarmSignalsOff` is deliberately **not** read as the alarm state: it only indicates whether the alarm signals (beeper) are muted or confirmed — a different signal than the alarm level (PS-04).

### Not implemented / only partially implemented
**States (not evaluated):**
- `nextLevel` – ID of the next alarm level: `1` = Silent, `2` = Acoustic, `3` = Optical, `4` = Internal, `5` = External, `6` = Remote
- `nextLevelDelay` / `nextLevelDelayTotal` – remaining/total seconds until the next level escalates (parameters D1–D6 in Loxone Config; `nextLevelDelay` increments every second)
- `acousticAlarm` – `1` only if something is connected to the "Qh" output **and** the main alarm is active
- `testAlarm` – `0`/`1` drill alarm active
- `alarmCause` – bitmask of causes: `0x01` smoke, `0x02` water, `0x04` temperature, `0x08` arc fault (may combine)
- `startTime` – timestamp when the alarm started (likely Loxone epoch, seconds since 2009 – cf. PresenceDetector)
- `timeServiceMode` – remaining seconds of service mode; `99999` = infinite
- `sensors` – **DEPRECATED** (handled by a subcontrol), pipe-separated sensor list; do not implement

**Commands (not implemented):**
- `mute` – mute the siren
- `confirm` – acknowledge the alarm (also disables the alarm signals → `areAlarmSignalsOff`)
- `servicemode/{number}` – `0` = off, `1` = infinite (`timeServiceMode` → 99999), `>1` = duration in seconds
- `startDrill` – start a test alarm (since MS 10.3)

**Details (not evaluated):**
- `hasAcousticAlarm` – whether an acoustic alarm (Qh) is configured at all
- `availableAlarms` – bitmask of monitored alarm types: `0x01` smoke, `0x02` water, `0x04` temperature, `0x08` arc fault (since MS 9.3)

**Subcontrol note:** per PDF, the old `sensors` state is handled by a subcontrol – its exact layout is not specified in the spec.

### Occurrences in the real structure (`config_entry-loxone.json`)
- **No** SmokeAlarm instance present – the code examples below are derived **purely from the spec + code**, no real-instance verification possible (unlike PresenceDetector).
- Consequence: never assume values from a real config in code; stay defensive (`states.get(...)`, `details.get(...)`), because all of the above states are optional in practice.
- `_state_uuid` assignment in `__init__` reads `self.states.get("level") or self.uuidAction` — a missing state can no longer crash the setup. Keep the `.get()` pattern for all SmokeAlarm states, since there is no real instance to verify against.

### Code examples (guidance for later sessions – do NOT copy into the repo code directory)

> All UUIDs below are generated example UUIDs, **not** taken from the real config (no real instance exists).

**Example instance (fictional, modelled on the spec):**
```json
{
  "name": "Example Fire Alarm",
  "type": "SmokeAlarm",
  "uuidAction": "7c1d4e09-2b68-4f73-9ac2-0d85e6f31b74",
  "details": {
    "jLockable": false,
    "hasAcousticAlarm": true,
    "availableAlarms": 3
  },
  "states": {
    "nextLevel":           "93e581f2-4c07-4dab-8b16-52fa7e0c9d63",
    "nextLevelDelay":      "b47d2093-e1f6-45c8-a093-6f7b1d24a8c5",
    "nextLevelDelayTotal": "028f6b7e-9ad4-4e21-8f60-b3c45e789162",
    "level":               "1e7c35ab-60f9-4b84-9d27-04e8f1c693d7",
    "acousticAlarm":       "88264a01-3df5-4960-b942-f5c36e7182ab",
    "testAlarm":           "6b3f9d84-c571-4e0a-8f19-7e4da0b5c923",
    "alarmCause":          "94520fb6-18d3-4c67-9b8e-24fa6c0d517e",
    "startTime":           "d10847ce-fe59-4b62-8d30-7f2b09364ac4",
    "timeServiceMode":     "3ff51b60-a924-40d7-8ce1-e690ba417582",
    "areAlarmSignalsOff":  "58d6914b-70ef-45a3-92c8-1b3e4f6a07d5"
  }
}
```

#### 1. Initialize smoke attributes in `__init__` (state uuid already reads `level` since `6f90986`)

```python
def __init__(self, **kwargs):
    super().__init__(**kwargs)
    # ... existing code ...

    # NEW (smoke only, defensively): spec states are all optional in practice
    self._level = None              # 1 = Pre Alarm, 2 = Main Alarm
    self._next_level = None         # 1=Silent 2=Acoustic 3=Optical 4=Int 5=Ext 6=Remote
    self._next_level_delay = None   # remaining seconds to next level
    self._next_level_delay_total = None
    self._acoustic_alarm = False    # Qh output active
    self._test_alarm = False        # drill alarm running
    self._alarm_cause = 0           # bitmask: 0x01 smoke 0x02 water 0x04 temp 0x08 arc
    self._start_time = None         # raw timestamp (Loxone epoch, seconds since 2009)
    self._time_service_mode = None  # remaining seconds, 99999 = infinite
    self._has_acoustic_alarm = kwargs.get("details", {}).get("hasAcousticAlarm")
    self._available_alarms = kwargs.get("details", {}).get("availableAlarms")

    if self.type == "smoke":
        # as on master since 6f90986: the alarm level decides is_on;
        # areAlarmSignalsOff (since 10.3) only says the signals are muted/confirmed
        self._state_uuid = self.states.get("level") or self.uuidAction
        self._signals_off_uuid = self.states.get("areAlarmSignalsOff")  # attribute only
```

#### 2. Evaluate the states in `event_handler` (guarded to `smoke`)

Same pattern as with the presence states in this section – the class is shared, so everything is behind `if self.type == "smoke"`:

```python
async def event_handler(self, e):
    if self._state_uuid in e.data:
        self._state = e.data[self._state_uuid]
        self._state = self._on_state if self._state == 1.0 else self._off_state
        if not self._attr_available:
            self._attr_available = True

    # NEW: smoke-specific states (defensively, SmokeAlarm only)
    if self.type == "smoke":
        for key, attr in (("level", "_level"),
                          ("nextLevel", "_next_level"),
                          ("nextLevelDelay", "_next_level_delay"),
                          ("nextLevelDelayTotal", "_next_level_delay_total"),
                          ("alarmCause", "_alarm_cause"),
                          ("startTime", "_start_time"),
                          ("timeServiceMode", "_time_service_mode")):
            uuid = self.states.get(key)
            if uuid and uuid in e.data:
                setattr(self, attr, e.data[uuid])

        for key, attr in (("acousticAlarm", "_acoustic_alarm"),
                          ("testAlarm", "_test_alarm")):
            uuid = self.states.get(key)
            if uuid and uuid in e.data:
                setattr(self, attr, bool(e.data[uuid]))

    self.async_schedule_update_ha_state()
```

#### 3. Alarm level / cause labels (for attributes and UI text)

```python
ALARM_LEVELS = {1: "Pre Alarm", 2: "Main Alarm"}
NEXT_LEVELS = {1: "Silent", 2: "Acoustic", 3: "Optical",
               4: "Internal", 5: "External", 6: "Remote"}
ALARM_CAUSES = {0x01: "smoke", 0x02: "water",
                0x04: "temperature", 0x08: "arc fault"}

def _bitmap_to_names(mask, names):
    return [name for bit, name in sorted(names.items()) if mask & bit]

def _seconds_to_str(value):
    """ milliserver time: 99999 = infinite service mode """
    if value == 99999:
        return "infinite"
    from datetime import timedelta
    try:
        return str(timedelta(seconds=int(value)))
    except (TypeError, ValueError):
        return value
```

#### 4. Commands as custom entity services

Same three-building-block pattern as PresenceDetector (registration + `services.yaml` + translations).

**(a) `binary_sensor.py` – registration in `async_setup_entry()` (after `async_add_entities(entities)`):**

```python
platform.async_register_entity_service(
    "smoke_alarm_mute",        # -> binary_sensor.smoke_alarm_mute
    {},
    "async_smoke_alarm_mute",
)
platform.async_register_entity_service(
    "smoke_alarm_confirm",     # -> binary_sensor.smoke_alarm_confirm
    {},
    "async_smoke_alarm_confirm",
)
platform.async_register_entity_service(
    "smoke_alarm_service_mode",# -> binary_sensor.smoke_alarm_service_mode
    {vol.Optional("mode", default=0): vol.In([0, 1]),
     vol.Optional("duration"): cv.positive_int},
    "async_smoke_alarm_service_mode",
)
platform.async_register_entity_service(
    "smoke_alarm_start_drill", # -> binary_sensor.smoke_alarm_start_drill
    {},
    "async_smoke_alarm_start_drill",
)
```

**(b) methods in `LoxoneDigitalSensor` (smoke branch):**

```python
async def async_smoke_alarm_mute(self) -> None:
    """Loxone command 'mute': mute the siren."""
    self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="mute"))

async def async_smoke_alarm_confirm(self) -> None:
    """Loxone command 'confirm': acknowledge the alarm."""
    self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="confirm"))

async def async_smoke_alarm_service_mode(self, mode, duration=None) -> None:
    """Loxone command 'servicemode/{number}': 0 off, 1 infinite, >1 seconds."""
    if mode == 0:
        value = "servicemode/0"
    elif mode == 1:
        value = "servicemode/1"
    else:
        value = f"servicemode/{int(duration)}"   # >= 2: duration in seconds
    self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value=value))

async def async_smoke_alarm_start_drill(self) -> None:
    """Loxone command 'startDrill': start a test alarm (since 10.3)."""
    self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="startDrill"))
```

**(c) `custom_components/loxone/services.yaml` – entries:**

```yaml
smoke_alarm_mute:
  description: Mutes the siren of the Loxone fire/water alarm (Loxone command 'mute').
  target:
    entity:
      integration: loxone
      domain: binary_sensor

smoke_alarm_confirm:
  description: >
    Acknowledges the Loxone alarm. This switches off the alarm signals
    (the sensor state areAlarmSignalsOff then shows 1 = on).
  target:
    entity:
      integration: loxone
      domain: binary_sensor

smoke_alarm_service_mode:
  description: >
    Puts the Loxone alarm into service mode (Loxone command 'servicemode/{number}'):
    mode off (0), infinite (1) or duration in seconds (positive numbers).
  target:
    entity:
      integration: loxone
      domain: binary_sensor
  fields:
    mode:
      description: "0 = off, 1 = infinite. For a duration set mode to 1 and give duration."
      example: 1
    duration:
      description: ></br>Optional: service mode duration; positive integers > 1 are seconds.

smoke_alarm_start_drill:
  description: Starts a test alarm (drill) on the Loxone alarm (Loxone command 'startDrill', since 10.3).
  target:
    entity:
      integration: loxone
      domain: binary_sensor
```

**(d) `custom_components/loxone/translations/de.json` below `"services"`:**

```json
"smoke_alarm_mute": {
  "name": "Alarm stummschalten",
  "description": "Stummschaltet die Sirene des Loxone Feueralarms (Kommando 'mute')."
},
"smoke_alarm_confirm": {
  "name": "Alarm quittieren",
  "description": "Quittiert den Alarm - die Alarmsignale werden abgeschaltet."
},
"smoke_alarm_service_mode": {
  "name": "Servicemodus",
  "description": "Setzt den Servicemodus ('servicemode/{number}'): 0 aus, 1 unendlich, >1 Sekunden."
},
"smoke_alarm_start_drill": {
  "name": "Übungsalarm starten",
  "description": "Startet einen Übungsalarm (Kommando 'startDrill', ab 10.3)."
}
```

With the analogous English entries in `translations/en.json` (and `cs.json` if maintained).

**(e) Safety consideration for `startDrill` / `servicemode`:** both affect a *safety-relevant* device. Recommend restricting them:
- Only expose the services (no direct UI wiring), and
- treat `servicemode` as a state in automations: while `timeServiceMode` > 0 the alarm is **degraded** – expose that as an attribute (or additional `binary_sensor` with ` troubleshooting` device class) so integrations can warn.

#### 5. Expose the new states as attributes

```python
# in extra_state_attributes (only when self.type == "smoke"):
"level": self._level,
"level_name": ALARM_LEVELS.get(self._level),
"next_level": self._next_level,
"next_level_name": NEXT_LEVELS.get(self._next_level),
"next_level_delay": self._next_level_delay,
"next_level_delay_total": self._next_level_delay_total,
"acoustic_alarm": self._acoustic_alarm,
"test_alarm": self._test_alarm,
"alarm_cause": self._alarm_cause,
"alarm_cause_names": _bitmap_to_names(self._alarm_cause or 0, ALARM_CAUSES),
"start_time": _loxone_timestamp_to_str(self._start_time),  # see PresenceDetector example 1
"service_mode_time": _seconds_to_str(self._time_service_mode),
"has_acoustic_alarm": self._has_acoustic_alarm,
"available_alarms": self._available_alarms,
"available_alarms_names": _bitmap_to_names(self._available_alarms or 0, ALARM_CAUSES),
```

#### 6. (Optional) Escalation warning

The core value of the new states is the **escalation countdown** while nobody is present:

```python
@property
def icon(self):
    if self._test_alarm:
        return "mdi:fire-alert"          # drill in progress
    if self._level == 1:
        return "mdi:home-alert"          # pre alarm - before escalation
    if self._level == 2:
        return "mdi:fire-alert"          # main alarm
    return self._attr_icon
```

> An alarm beyond level 1 (`level == 2` or `nextLevelDelay > 0`) is a useful trigger for HA notifications even before `areAlarmSignalsOff` flips – suggested as a follow-up template, not as an entity change.

### Notes
- `sensors` (state) is explicitly **DEPRECATED** in the spec – ignore it; the successor is the subcontrol (not further specified).
- `acousticAlarm` can only be `1` if the "Qh" output is wired in Loxone Config **and** the main alarm is active. `hasAcousticAlarm` in details tells whether Qh is configured at all – use it to suppress misleading `acoustic_alarm: false` display.
- `availableAlarms` and `alarmCause` use the **same** bitmask (0x01 smoke, 0x02 water, 0x04 temperature, 0x08 arc fault) – one shared mapping table is enough.
- No real instance exists in `config_entry-loxone.json` – before implementing, **verify against a real alarm** (or a staged Miniserver): especially the exact event format of `nextLevelDelay` (per-second increments could generate 60+ events per minute) and whether `startTime` is really seconds since 2009.
- Same fragile `if smoke / if presence / elif active` chain as described in the PresenceDetector section – clean it up while touching this area.

---

## Alarm – Detail Analysis

Source: `LoxoneStructureFile.pdf` (section *Alarm*, pages 26–28), implementation: `custom_components/loxone/alarm_control_panel.py` (`LoxoneAlarm`).

### Implemented
- Setup: `get_all(loxconfig, "Alarm")` → `LoxoneAlarm` ✅
- `async_alarm_disarm` → command `off` (secured: `SECUREDSENDDOMAIN` with the *text* code – commit `d13ef23` restored text-code acceptance) ✅
- `async_alarm_arm_home` → `delayedon/0` (delayed arm **without** movement) ✅
- `async_alarm_arm_away` → `delayedon/1` (delayed arm **with** movement) ✅
- States evaluated: `armed`, `level`, `disabledMove`, `armedAt`, `nextLevelAt`, `armedDelay`, `armedDelayTotal` ✅
- `alarm_state` mapping: `level >= 1` → `TRIGGERED`; `armedDelay or armedAt` → `ARMING`; `armed + disabledMove` → `ARMED_HOME`; `armed` → `ARMED_AWAY`; else `DISARMED` ✅
- `_state_uuid(...)` helper already makes every state lookup defensive ✅
- Secured handling: `code_arm_required` + `CodeFormat.TEXT` for `isSecured: true`, no code otherwise ✅

### Not implemented / only partially implemented
**States (not evaluated):**
- `nextLevel` / `nextLevelDelayTotal` – escalation info: which level escalates next and the total delay (parameters D1–D6)
- `nextLevelDelay` – **DEPRECATED since 13.0** (use `nextLevelAt`) – do not implement
- `startTime` – timestamp when the alarm triggered (used only for the event history display)
- `jLocked` – object lock (`details.jLockable: true`, present in the real config)
- `sensors` – **DEPRECATED** (handled by the `Tracker` subcontrol) – do not implement
- `events` – not in the spec, present in the real config (event/tracker feed)

**Commands (not implemented):**
- `on` – arm immediately (no delay)
- `on/{0|1}` – arm immediately, 0 = without movement, 1 = with movement (since 7.4.4.14)
- `delayedon` (bare, without `/number`) – arm with the configured delay parameter "Da" – probably deliberately not used; the code hardcodes `/0` and `/1`
- `quit` – acknowledge/quit the alarm (the counterpart of "off" while *triggered*: stops siren/alarm actions without disarming)
- `dismv/{0|1}` – temporarily disable/enable movement detection **while armed**

**Details (not evaluated):**
- `presenceConnected` – whether a presence detector is connected to "DisMv" (relevant for the `dismv` feature: without presence, "arm with movement" makes no sense)
- `alert` – per spec "Not used" – skip

### Semantics finding worth documenting (verify empirically)
`armedAt` is a **Unix timestamp when the alarm is armed** (initial `0`) and stays set while armed, unlike `armedDelay` (deprecated, counts down). The current `alarm_state` chain checks `ARMING` **before** the armed states:

```python
if self._level >= 1.0:                  return TRIGGERED
if self._armed_delay or self._armed_at: return ARMING
if self._state and self._disabled_move: return ARMED_HOME
...
```

If `armedAt` keeps a nonzero value **after** the arming delay has elapsed (which the spec wording suggests – it is the arming *timestamp*, not a countdown), every armed state would be masked as `ARMING` forever. Two candidate fixes, depending on what the Miniserver really sends:

```python
# Variant A - armedAt is only > 0 while arming (verify!):
# no change needed; just document the interplay.

# Variant B - armedAt persists: ARMING only while the countdown is in the future
import time
if self._armed_delay or (self._armed_at and self._armed_at > time.time()):
    return AlarmControlPanelState.ARMING
```

> Verify against the real system (arm with delay and watch `armedAt`/`armedDelay` events) before touching the property.

### Occurrences in the real structure (`config_entry-loxone.json`)
- 1 instance: `Alarmanlage`, `isSecured: true`
- `details: {jLockable: true, alert: true, presenceConnected: true}`
- States: `jLocked`, `armed`, `nextLevel`, `nextLevelDelay`, `nextLevelDelayTotal`, `level`, `startTime`, `armedAt`, `nextLevelAt`, `armedDelay`, `armedDelayTotal`, `sensors`, `disabledMove`, `events`
- Subcontrol `…/sensors`: type `Tracker`, `maxEntries: 40` (successor of the deprecated `sensors` state)

### Code examples (guidance for later sessions – do NOT copy into the repo code directory)

> All UUIDs below are generated example UUIDs, **not** taken from the real config.

**Example instance (fictional, modelled on the real config):**
```json
{
  "name": "Example Alarm",
  "type": "Alarm",
  "uuidAction": "c4e20817-5a19-4f93-8b26-90de41763f82",
  "isSecured": true,
  "details": { "jLockable": true, "alert": true, "presenceConnected": true },
  "states": {
    "jLocked":             "d5f31928-6b2a-4004-9c37-a1ef52874093",
    "armed":               "e6042a39-7c3b-4515-8d48-b2f063985104",
    "nextLevel":           "f7153b40-8d4c-4626-9e59-c30174096215",
    "nextLevelDelayTotal": "8a07a10b-23c8-4b81-2d84-b9c8d1023d4b",
    "level":               "9b18b21c-34d9-4c92-3e95-c0d9e2134e5c",
    "startTime":           "08264c51-9e5d-4737-8f6a-d41285107326",
    "armedAt":             "aa29c32d-45ea-4da3-4f06-d1eaf3245f6d",
    "nextLevelAt":         "bb3ad43e-56fb-4eb4-5017-e2fb0435607e",
    "armedDelay":          "cc4be54f-670c-4fc5-6128-f30c1546718f",
    "armedDelayTotal":     "dd5cf650-781d-40d6-7239-041d26578290",
    "sensors":             "2a486e73-b07f-4959-918c-f634ab2e76481",
    "disabledMove":        "3b597f84-c180-4a6a-829d-0745bc3f87a92"
  }
}
```

#### 1. Evaluate `jLocked` + `nextLevel`/`startTime` in `event_handler`

```python
async def event_handler(self, e):
    request_update = False
    # ... existing _state_uuid-based lookups unchanged ...

    # NEW: object lock
    if (u := _state_uuid(self.states, "jLocked")) and u in e.data:
        self._j_locked = bool(e.data[u])
        request_update = True

    # NEW: escalation + trigger time
    if (u := _state_uuid(self.states, "nextLevel")) and u in e.data:
        self._next_level = e.data[u]
        request_update = True
    if (u := _state_uuid(self.states, "startTime")) and u in e.data:
        self._start_time = e.data[u]   # unix timestamp when the alarm triggered
        request_update = True
```

with the analogous `__init__` defaults:

```python
self._j_locked = False
self._next_level = None
self._start_time = None
```

#### 2. Commands `quit` and `dismv` as panel methods

The HA alarm panel has no UI action for "quit an ongoing alarm without disarming" and none for "disable movement while armed" – expose both as **entity services** (three-building-block pattern):

**(a) `alarm_control_panel.py` – registration after `async_add_entities(entities, True)`:**

```python
from homeassistant.helpers import entity_platform
import voluptuous as vol

platform = entity_platform.async_get_current_platform()
platform.async_register_entity_service(
    "alarm_quit",      # -> alarm_control_panel.alarm_quit
    {},
    "async_alarm_quit",
)
platform.async_register_entity_service(
    "alarm_dismv",     # -> alarm_control_panel.alarm_dismv
    {vol.Required("enable"): cv.boolean},
    "async_alarm_dismv",
)
```

**(b) methods in class `LoxoneAlarm`:**

```python
async def async_alarm_quit(self) -> None:
    """Loxone command 'quit': acknowledge the alarm without disarming."""
    if self.isSecured:
        # NOTE: no code parameter is documented for 'quit'; if the Miniserver
        # rejects it on a secured alarm, resend via SECUREDSENDDOMAIN with code.
        self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="quit"))
    else:
        self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="quit"))

async def async_alarm_dismv(self, enable) -> None:
    """Loxone command 'dismv/{0|1}': disable/enable movement while armed."""
    if self._j_locked:
        _LOGGER.debug("Alarm %s is locked, ignoring dismv", self.name)
        return
    value = f"dismv/{1 if enable else 0}"
    self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value=value))
```

**(c) `custom_components/loxone/services.yaml`:**

```yaml
alarm_quit:
  description: >
    Acknowledges a triggered Loxone alarm (command 'quit') WITHOUT disarming:
    stops siren and alarm actions, the alarm stays armed.
  target:
    entity:
      integration: loxone
      domain: alarm_control_panel

alarm_dismv:
  description: >
    Disables or re-enables movement detection of an armed Loxone alarm
    (command 'dismv/{0|1}'). Requires a presence detector on 'DisMv'
    (detail presenceConnected).
  target:
    entity:
      integration: loxone
      domain: alarm_control_panel
  fields:
    enable:
      description: "true = enable movement detection, false = disable."
      example: false
```

**(d) translations `{de,en}.json` under `"services"`:**

```json
"alarm_quit": {
  "name": "Alarm quittieren",
  "description": "Bestätigt einen ausgelösten Alarm ('quit') - Anlage bleibt scharf."
},
"alarm_dismv": {
  "name": "Bewegungserkennung umschalten",
  "description": "Deaktiviert/aktiviert die Bewegungserkennung ('dismv/{0|1}') während scharf."
}
```

With the analogous English entries.

#### 3. Immediate arming `on/{0|1}` as arm variants

`armed with movement` maps to `ARMED_AWAY`, `without movement` to `ARMED_HOME` (consistent with the `disabledMove` → `ARMED_HOME` reading already in the code). The immediate variants bypass the configured "Da" delay:

```python
async def async_alarm_arm_home_immediate(self) -> None:
    """Loxone command 'on/0': arm immediately without movement."""
    self._send(value="on/0")   # helper unifying secured/unsecured dispatch (see note)

async def async_alarm_arm_away_immediate(self) -> None:
    """Loxone command 'on/1': arm immediately with movement."""
    self._send(value="on/1")

def _send(self, value: str, code: str | None = None) -> None:
    """Dispatch through the secured channel when the alarm is secured."""
    if self.isSecured:
        self.hass.bus.async_fire(
            SECUREDSENDDOMAIN, dict(uuid=self.uuidAction, value=value, code=code)
        )
    else:
        self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value=value))
```

> The `_send` helper is also a refactoring suggestion: `async_alarm_disarm`/`arm_home`/`arm_away` all repeat the secured/unsecured dispatch block. With the helper they collapse to one-liners.
> Register `on/0`/`on/1` as services (`alarm_arm_home_now`, `alarm_arm_away_now`) in the same pattern as example 2.

#### 4. Attributes for escalation and lock

```python
@property
def extra_state_attributes(self):
    return {
        **self._attr_extra_state_attributes,
        "device_type": self.type,
        "level": self._level,
        "armed_at": self._armed_at,
        "next_level_at": self._next_level_at,
        "armed_delay": self._armed_delay,
        "armed_delay_total_delay": self._armed_delay_total_delay,
        # NEW:
        "j_locked": self._j_locked,
        "next_level": self._next_level,        # 1..6, see NEXT_LEVELS mapping (SmokeAlarm section)
        "start_time": self._start_time,        # unix timestamp when triggered
        "presence_connected": self.details.get("presenceConnected"),
        "movement_enabled": None if not self._state else not bool(self._disabled_move),
    }
```

> `ALARM_LEVELS`/`NEXT_LEVELS` naming (1 = Silent, 2 = Acoustic, 3 = Optical, 4 = Internal, 5 = External, 6 = Remote) is identical to the SmokeAlarm spec tables – define the mapping once in `const.py` and import it in both platforms.

#### 5. (Optional) "secured" UX: expose the Tracker subcontrol

Same as the PresenceDetector section: the subcontrol `…/sensors` (type `Tracker`, `maxEntries: 40`) holds the arm/alarm event history (which sensor triggered when). Not implemented; the `entries` event format must be verified empirically first.

### Notes
- `quit` vs `off`: `off` disarms (can be done at any time), `quit` only stops an *ongoing* alarm while the system stays armed. Mixing them up in automations silently disarms the panel – the UI wording in the services should make this difference explicit.
- `dismv` only makes sense while armed (spec: "movement disabled"); `presenceConnected` tells whether the feature exists for this block at all. Read the detail once in `__init__` and skip advertising the service semantics in documentation otherwise.
- `nextLevelDelay`/`nextLevelDelayTotal` (armed|escalation countdown versions D1–D6): the deprecated pair should not be implemented; use `nextLevelAt`/`nextLevelDelayTotal` only if a real use exists.
- `sensors` (state) is DEPRECATED (subcontrol successor) – ignore, same as SmokeAlarm.
- `nextLevelAt` is a **Unix timestamp** (spec explicitly says so, unlike most Loxone timestamps which are seconds-since-2009). Don't mix the two conversions in one helper.

---

## TextState – Detail Analysis

Source: `LoxoneStructureFile.pdf` (section *TextState*, page 132), implementation: `sensor.py` → `LoxoneTextStateSensor`, since `5564b0e` (#529; ported from Alexander Geeraerts' fork commit `alxzndr/PyLoxone@dfa1156`).

### Implemented
- Setup loop `get_all(loxconfig, "TextState")` in `sensor.py` → `LoxoneTextStateSensor(LoxoneTextSensor)`, read-only.
- Text: listens on `states.textAndIcon` (fallback `uuidAction`), value taken as `str(...)`.
- State capped at Home Assistant's 255 characters (last character `…`); the full text is then in the `text` attribute.
- `iconAndColor` parsed defensively by `text_state_icon_and_color()`: attributes `loxone_icon` and `color`; a missing or malformed payload leaves them out. The icon is deliberately **not** mapped to the `icon` attribute (Loxone SVG path, not an `mdi:` name).
- Further attributes: `device_type` (`TextState`), `state_uuid`. Own device with model `TextState`.
- `async_set_value` only logs a warning (the block takes no commands).
- Tests: `tests/test_text_state.py` (on `tests/fixtures/LoxAPP3.json`, control "Heating Status").

### Open
- The shape of the `textAndIcon` event is undocumented and was **not** verified against a live Miniserver; plain text is assumed. If it turns out to be an object, the sensor would show its string form.

### Spec facts
- **No commands** – TextState is strictly read-only (a pure status display block).
- **No details** documented in the spec.
- States:
  - `textAndIcon` – a TextEvent with text **and icon** (format not documented – verify empirically; could be plain text or an object)
  - `iconAndColor` – text state with JSON `{"icon": "Icons/xxxx-xxx-xx.svg", "color": "#45864A"}` (since **13.1**)

### Relationship to neighbouring types
- `TextInput` (page 132) is the *writable* variant: state `text`, command `{text}` – covered by `text.py`/`sensor.py`.
- `InfoOnlyText` (page 133 f.) is the virtual-state variant with `details.format` etc. – covered since `5564b0e` (#529) by `LoxoneTextSensor` in `sensor.py` (`details.format` not applied).
- `TextState` is the *status-only* block; in the real structure it is used e.g. for the lamelle position of an automatic blind (`Lamellen Pos`).

### Occurrences in the real structure (`config_entry-loxone.json`)
- 1 instance: `Lamellen Pos`
- States: `textAndIcon` (== `uuidAction`, same virtual-state convention as InfoOnlyAnalog/-Digital), `iconAndColor`
- No `details` block

### Code examples (guidance for later sessions – do NOT copy into the repo code directory)

> **Historical:** these examples predate the implementation in `5564b0e`. The shipped code differs (attributes `loxone_icon` / `color` / `text` instead of `icon_path` / `icon_color` / `raw_text_and_icon`, no `_extract_text`, 255-character cap) – `sensor.py` is authoritative.

> All UUIDs below are generated example UUIDs, **not** taken from the real config.

**Example instance (fictional):**
```json
{
  "name": "Example Text State",
  "type": "TextState",
  "uuidAction": "e37d205f-8a19-4c62-b507-93f20846c71d",
  "states": {
    "textAndIcon":  "e37d205f-8a19-4c62-b507-93f20846c71d",
    "iconAndColor": "e37d205f-8a19-4c5c-b6b8-93f2084677a0"
  }
}
```

#### 1. Setup loop in `sensor.py` (read-only platform choice)

TextState is purely informational → a **sensor** fits; the existing `LoxoneTextSensor` expects `states["text"]`, so subclass it:

sensor.py, new setup loop:
```python
for sensor in get_all(loxconfig, "TextState"):
    sensor = add_room_and_cat_to_value_values(loxconfig, sensor)
    entities.append(LoxoneTextStateSensor(**sensor))
```

#### 2. New class `LoxoneTextStateSensor`

```python
class LoxoneTextStateSensor(LoxoneTextSensor):
    """Status display block: text (+ icon) and icon/color metadata."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._icon_and_color = None
        self._raw_text_and_icon = None

        self.type = "TextState"

    async def event_handler(self, e):
        # Real config: uuidAction == states.textAndIcon (domain convention);
        # defensively check both.
        candidates = {self.uuidAction, self.states.get("textAndIcon")}
        candidates.discard(None)
        for uuid in candidates:
            if uuid in e.data:
                self._raw_text_and_icon = e.data[uuid]
                self._state = self._extract_text(self._raw_text_and_icon)
                self.async_schedule_update_ha_state()
                break

        # JSON metadata: {"icon": "Icons/….svg", "color": "#45864A"} (since 13.1)
        icon_uuid = self.states.get("iconAndColor")
        if icon_uuid and icon_uuid in e.data:
            try:
                self._icon_and_color = json.loads(e.data[icon_uuid])
            except (TypeError, ValueError):
                self._icon_and_color = None
            self.async_schedule_update_ha_state()

    @staticmethod
    def _extract_text(raw):
        """Reduce textAndIcon to the text part. Format undocumented - verify!

        If the event turns out to be plain text, this stays str(raw).
        If it is an object (e.g. {"text": …, "icon": …}), extract the text.
        """
        if isinstance(raw, dict):
            if "text" in raw:
                return str(raw["text"])
            return json.dumps(raw)
        return str(raw)
```

**(Optional) entity icon from the metadata:**

```python
@property
def icon(self):
    # Loxone ships its own SVG icon paths - they are not HA icons.
    # Only fall back to device_class; expose the raw path as attribute instead.
    return super().icon
```

#### 3. Expose the raw data as attributes

```python
@property
def extra_state_attributes(self):
    attrs = {
        **self._attr_extra_state_attributes,
        "device_type": self.type,
        # NEW:
        "raw_text_and_icon": self._raw_text_and_icon,
        "icon_color": (self._icon_and_color or {}).get("color"),
    }
    icon_path = (self._icon_and_color or {}).get("icon")
    if icon_path:
        attrs["icon_path"] = icon_path   # "Icons/….svg" (Miniserver-internal path)
    return attrs
```

> Do **not** map `icon_path` directly to an HA icon: the path ("Icons/….svg") points at the Miniserver's icon database, which is not served through the documented WebSocket interface. If custom cards want the exact Loxone icon, they'd need an HTTP fetch first (verify externally, do not guess).

### Notes
- `textAndIcon` is undocumented regarding shape – **verify against a real event** (payload of the WS frame) before choosing `_extract_text`; the real usage (`Lamellen Pos`) usually reports texts like "0 %" or lamelle positions, so plain text is a good first guess.
- Because `uuidAction == textAndIcon`, an implementation could get away with only listening on `uuidAction` – but the defensive double-check stays cheap and future-proof (see the virtual-state pattern in InfoOnlyAnalog/InfoOnlyDigital).
- No commands: deliberately **no** service example; DO NOT attach this to `text.py` (`LoxoneText`) – that entity is editable and would offer a set-value action that the Miniserver ignores for TextState.

---

## IRoomControllerV2 – Detail Analysis

Source: `LoxoneStructureFile.pdf` (section *Intelligent Room Controller v2*, pages 72–78), implementation: `custom_components/loxone/climate.py` (`LoxoneRoomControllerV2`, line ~373); sensor.py contributes override-reason labels (commit `c0b1a33`). Branch commits `e61e12e`/`e1aa4b7` touched the **legacy** `IRoomController` (V1) class – see its own section once analysed.

### Implemented
- Setup: `get_all(loxconfig, "IRoomControllerV2")` → `LoxoneRoomControllerV2` ✅
- `event_handler` is generic: every arriving state UUID is stored (`_state_attr_values`), `operatingMode`/`activeMode` are parsed into enums ✅
- `hvac_mode` incl. AUTO from operating modes, `target_temperature(_low/_high)` per active mode (Comfort/Eco/Building protection), `hvac_action` (heating/cooling via demand from the ClimateController event, PREHEATING via `prepareState`, OFF via `openWindow`) ✅
- Presets from `details.timerModes` + a "Schedule" pseudo-mode → `override/{modeId}` ✅
- `set_preset_mode` "Schedule" → `stopOverride` when overridden ✅
- `set_operating_mode` → `setOperatingMode/{n}` (+ `stopOverride` first when overridden) ✅
- `set_temperature`: manual → `setManualTemperature`; dual heat/cool within comfort/eco → `setComfortTemperature[Cool]`/`setAbsentMin/MaxTemperature`; single target → `setComfortModeTemp/{offset}` ✅ – **the argument is the new `comfortTemperatureOffset`, not an absolute temperature** (`178bf82`, #544/#545; `e1aa4b7` had sent the absolute value, so 24.5 °C on a 24 °C comfort temperature became 48.5 °C). `_comfort_offset_for()` sends `current offset + requested − tempTarget`; verified on a Miniserver (comfort 17 °C: `/1.5` → 18.5 °C, `/0` → 17 °C). The spec wording ("How to calculate the temp: comfortTemperatur + comfortTemperatureOffset ± step(0.5)") reads like an absolute value and is misleading here – trust the live check.
- `current_humidity` from `humidityActual`, attributes `co2` / `co2_target` (ppm) ✅ (`d7f5906`, #534; zero, invalid and out-of-range values are dropped so rooms without a sensor do not show 0 % / 0 ppm)
- `temperature_unit` from `details.format` (°C/°F) ✅
- Heat/cool availability from `details.possibleCapabilities` bits 1/2 (range feature) and the `capabilities` state (`hvac_modes`) ✅
- `singleComfortTemperature` detail read (fixes the range feature) ✅
- ActiveMode `FIXED` (14) / `FIXED_DYNAMIC` (≥112: raw − 112, dynamic part /2560) handled incl. special `override/...` encoding ✅

### Bug findings in the code

1. **`setOperationMode/0` typo** (line ~755, `stopOverride` fallback in `set_preset_mode`): **fixed** in `cf51951` – now `setOperatingMode/0` per spec, guarded by a test that failed RED before.

2. **Undocumented commands `setecoplusmintemperature`/`setecoplusmaxtemperature` – kept, they work.** Live check on 2026-11-13 (room controller V2, values sent back unchanged): both commands return **Code 200**, a made-up command returns Code 500. So the Miniserver knows them although the Structure File (V17.0) does not list them; the earlier conclusion "the Miniserver will ignore them" was **wrong**. Not yet checked: that a *changed* value really moves `frostProtectTemperature`/`heatProtectTemperature`. The code keeps both commands in `_send_building_protect_temperature()` with an explicit "undocumented but working" comment (branch `fix/climate-building-protect-demand`). Original finding, superseded (lines ~553/~578, BUILDING_PROTECT branches of `set_temperature`): not in the spec's command list at all (the correct Eco commands `setAbsentMin/MaxTemperature` are already used in the neighbouring ECONOMY branches). The Miniserver will ignore them. Note there is **no spec command** to change `frostProtectTemperature`/`heatProtectTemperature` for the V2 controller (the V1 "settemp" mechanism is not carried over) → suggested fix: **do not send anything in the BUILDING_PROTECT branch, log a warning** (example 4).

3. ~~**Copy-paste comparison in the BUILDING_PROTECT branch**~~ **fixed** on branch `fix/climate-building-protect-demand` (tests in `tests/test_climate_commands.py`): the new value is compared with `frostProtectTemperature` / `heatProtectTemperature`. It was worse than noted: with only `target_temp_low` set, `comfort_cool` was never assigned and the branch raised `UnboundLocalError`. Original finding (line ~575): `if new_temp != comfort_cool:` compares against the comfort temperature although the branch is about building protection – together with bug 2 the branch never fire conceptually.

4. ~~**Duplicate/fragile demand assignment**~~ **fixed** on branch `fix/climate-building-protect-demand` (tests in `tests/test_climate_commands.py`): the second assignment is removed, a demand event without `value` gives 0. Original finding (lines ~438–439): `self._demand = event.data.get("value", 0)` immediately followed by `self._demand = event.data["value"]` – the second line raises `KeyError` if `value` is missing; delete the duplicate.

### Not implemented / only partially implemented

**States (stored but never exposed):**
- ~~`humidityActual`, `co2`, `co2Target`~~ **done** in `d7f5906`
- `overrideEntries` – array of active overrides (start/end as **seconds since 2009**, reason 0–20, level, severity, source, isTimer); `overrideReason` is reduced to a bool (`is_overridden`) – the *labelled reasons* only exist in the sensor platform path (commit `c0b1a33`)
- `comfortTemperatureOffset` – temporary comfort adoption; read internally for `setComfortModeTemp` since `178bf82`, still not exposed as an attribute (useful: shows that "temporary change" is active; resets when the next scheduled comfort window ends)
- `excessEnergyTempOffset` (since 11.02), `temperatureBoundaryInfo` (0/1/2), `actualOutdoorTemp`/`averageOutdoorTemp` (−1000 = no data!)
- `shadingHeatTemp`/`shadingCoolTemp`/`shadingOut` – the whole shading feature
- `jLocked` – object lock (`details.jLockable: true` in the real config)
- `currHeatTempIx`/`currCoolTempIx`, `error`, `useOutdoor`, `airDeviceState` – real-config extras partly **not in the spec** (`useOutdoor`, `airDeviceState`)

**Commands (not implemented):**
- ~~`override/{modeId}/[{until}]/[{temp}]`~~ **done** in `f98c720` (PR #585): with the integration option `irc_setpoint_mode = manual_override`, a temperature command sends `override/3/{until}/{temp}`; `until` is seconds since 2009 and computed from UTC; duration from option `irc_override_hours` (default 4). The bare `override/{modeId}` form is still used for presets.
- `setComfortTolerance/{tolerance}` (0.5–3.0, since 15.1) – `comfortTolerance` state exists in the real config
- `setshadingtemperaturecool/{temp}` / `setshadingtemperatureheat/{temp}` (since 12.1) – shading command side
- `setCoolingBoundary/{temp}` / `setHeatingBoundary/{temp}` – "only heating/cooling allowed" boundary
- `activatePresenceSchedule` (since 12.0)
- `setFan/{mode}` / `setAirDir/{mode}` (since 16.2.x.x) – fan/airflow to the AC unit (states `fan`/`ventMode` exist in the real config)
- `increasetemperature/{amount}` / `decreasetemperature/{amount}` (default 0.5) – would map naturally to an entity service

**Details (not evaluated):**
- `connectedInputs` (bitmap) – which temperature settings are **locked by logic** (Bit1–14); should suppress the corresponding setter
- `sources`, `linkedAcControls`, `linkedFancoils` (16.3) – informational; `linkedFancoils.fanspeedSteps` would bound `setFan`

### Occurrences in the real structure (`config_entry-loxone.json`)
- 1 instance: `Intelligente Raumregelung`, `jLockable: true`
- `details`: `format %.1f°`, `timerModes` [Eco(0), Comfort(1), Building protection(2)], `connectedInputs: 0`, `possibleCapabilities: 3` (heat+cool), `singleComfortTemperature: false`, `sources: []`, `linkedAcControls: []`
- States: all spec states present incl. `co2`, `humidityActual`, `fan`, `ventMode`, `co2Target`, `openWindow` – plus **extras not in the spec**: `useOutdoor`, `airDeviceState`
- Subcontrol `IRCV2Daytimer` "Heating and Cooling" (`analog: true`) – documented on pages 58 f., not exposed as an entity

### Code examples (guidance for later sessions – do NOT copy into the repo code directory)

> All UUIDs below are generated example UUIDs, **not** taken from the real config.

**Example instance (fictional, modelled on the real config):**
```json
{
  "name": "Example Room Controller",
  "type": "IRoomControllerV2",
  "uuidAction": "5f4e8a12-90b7-4c36-8e15-2d7a95601c83",
  "details": {
    "jLockable": true,
    "format": "%.1f°",
    "timerModes": [
      {"name": "Eco", "id": 0},
      {"name": "Comfort", "id": 1},
      {"name": "Building protection", "id": 2}
    ],
    "connectedInputs": 0,
    "possibleCapabilities": 3,
    "singleComfortTemperature": false,
    "sources": [],
    "linkedAcControls": []
  },
  "states": {
    "jLocked": "6a5f9b23-a1c8-4d47-9f26-3e8ba0672d94",
    "tempActual": "7b60ac34-b2d9-4e58-a037-4f9cb1783e05",
    "tempTarget": "8c71bd45-c3ea-4f69-b148-50adc28940f6",
    "humidityActual": "9d82ce56-d4fb-407a-c259-61bed39051a7",
    "co2": "0e93df67-e50c-418b-d36a-72cfe4a162b8",
    "comfortTemperature": "1fa40e78-f61d-429c-e47b-83daf5b273c9",
    "comfortTemperatureCool": "20b51f89-072e-43ad-f58c-94eb06c384da",
    "openWindow": "31c6209a-183f-44be-069d-a5fc17d495eb",
    "overrideEntries": "42d731ab-2940-45cf-170e-b60d28e5a6fc",
    "operatingMode": "53e842bc-3a51-46d0-281f-c71e39f6b70d",
    "activeMode": "64f953cd-4b62-47e1-3920-d82f4a07c81e"
  }
}
```

#### 1. Quick win: `current_humidity` + CO₂ attribute — **implemented in `d7f5906`** (with range checks via `_positive_value`)

```python
@property
def current_humidity(self) -> float | None:
    """Indoor humidity (state humidityActual, since Miniserver 15.1)."""
    return self.get_state_value("humidityActual")

# in extra_state_attributes (or only when a value exists):
"co2": self.get_state_value("co2"),                 # ppm, since 15.1
"co2_target": self.get_state_value("co2Target"),
```

#### 2. Fix the `setOperationMode` typo

```python
# set_preset_mode, branch "Schedule" without override:
elif mode_id == "stop":
    # was: "setOperationMode/0"  <- typo, command does not exist in the spec
    self.hass.bus.fire(
        SENDDOMAIN, dict(uuid=self.uuidAction, value="setOperatingMode/0")
    )
```

#### 3. Fix the BUILDING_PROTECT branch (no valid command exists) — **superseded, do not apply**

> The live check on 2026-11-13 showed that the Miniserver accepts `setecoplusmintemperature`/`setecoplusmaxtemperature` (Code 200). The commands stay; see bug finding 2. The example below is kept only as history.

```python
elif active == ActiveMode.BUILDING_PROTECT:
    # was: setecoplus{min,max}temperature/{x}  <- undocumented commands
    _LOGGER.debug(
        "Room controller %s: no spec command to change building protection "
        "bounds (%.1f) - ignoring", self.name, kwargs["target_temp_low"]
    )
    # Variant B (if a Miniserver accepts it): verify empirically whether
    # 'setHeatingBoundary'/'setCoolingBoundary' actually change the building
    # protection behaviour; only then wire them here.
```

#### 4. `jLocked` + `connectedInputs`: suppress locked setters

```python
# __init__:
details = kwargs.get("details", {}) or {}
self._j_locked = False
# bitmap: which settings logic has locked (Bits 1-14 per spec)
self._connected_inputs = int(details.get("connectedInputs", 0))
RAW_CONNECTED_INPUT_BITS = {
    0: "comfort heating", 1: "comfort cooling", 2: "comfort heat+cool",
    3: "comfort tolerance", 4: "absent min", 5: "absent max",
    6: "absent deviation", 7: "shading heat", 8: "shading cool",
    9: "frost protect", 10: "heat protect", 11: "mode input",
    12: "co2 level", 13: "indoor humidity",
}
# NOTE: the spec numbers bits 1..14; decide one indexing convention
# (0-based vs 1-based) after checking how real configs encode it.

def _setting_locked(self, bit: int) -> bool:
    return bool(self._connected_inputs & (1 << bit))

# example usage in set_temperature, before sending setComfortTemperature:
if self._setting_locked(0):   # Bit 1: comfort heating locked
    _LOGGER.debug("Comfort heating is locked by logic on %s", self.name)
    return
```

#### 5. Override with duration/temperature (full spec form)

```python
async def async_set_preset_with_timer(self, mode_id: int, until: float | None = None,
                                      temp: float | None = None) -> None:
    """Loxone 'override/{modeId}/[{until}]/[{temp}]'.

    until = seconds since 2009 (Loxone epoch!) when the timer ends;
    temp  = manual target temperature (only for mode 3 / manual).
    """
    value = f"override/{int(mode_id)}"
    if until:
        value += f"/{int(until)}"
    if temp:
        value += f"/{temp}"
    self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value=value))
```

A matching service (`room_override`) with the three-part pattern (`services.yaml` + translations). The override entry is visible in `overrideEntries` (see attributes below).

#### 6. `increasetemperature`/`decreasetemperature` as services

```python
platform.async_register_entity_service(
    "room_adjust_temperature",  # -> climate.room_adjust_temperature
    {vol.Required("amount", default=0.5): vol.Coerce(float)},
    "async_room_adjust_temperature",
)

async def async_room_adjust_temperature(self, amount) -> None:
    """Loxone 'increasetemperature/{amount}' - positive raises, negative lowers."""
    sign = "increasetemperature" if amount >= 0 else "decreasetemperature"
    self.hass.bus.fire(
        SENDDOMAIN,
        dict(uuid=self.uuidAction, value=f"{sign}/{abs(amount)}"),
    )
```

#### 7. Attributes: overrides, outdoor data, shading

```python
OVERRIDE_REASONS = {0: "None", 1: "Someone is present", 2: "Window open",
    3: "Comfort override", 4: "Eco override", 5: "Eco+ override",
    6: "Prepare Heat Up", 7: "Prepare Cool Down", 8: "Overriden by source",
    9: "Cooling forbidden", 10: "Heating forbidden", 11: "Manual",
    12: "No cooling available", 13: "No heating available", 14: "Low request",
    15: "Pause timer", 16: "Different mode", 17: "Load shedding",
    18: "Locked", 19: "Device offline", 20: "Different mode than central"}

def _entries_labels(self, ):
    entries = self.get_state_value("overrideEntries", [])
    return [{"reason": OVERRIDE_REASONS.get(e.get("reason"), e.get("reason")),
             "start": e.get("start"), "end": e.get("end"),
             "is_timer": e.get("isTimer")} for e in entries or []]

# in extra_state_attributes:
"override_entries": self._entries_labels(),
"comfort_offset": self.get_state_value("comfortTemperatureOffset"),
"outdoor_temp": self.get_state_value("actualOutdoorTemp"),   # -1000 = n/a
"avg_outdoor_temp": self.get_state_value("averageOutdoorTemp"),  # -1000 = n/a
"boundary_info": self.get_state_value("temperatureBoundaryInfo"),
"shading_out": self.get_state_value("shadingOut"),
"fan_mode": self.get_state_value("fan"),
"vent_mode": self.get_state_value("ventMode"),
"j_locked": self._j_locked,

# and the openWindow/paused state already feeds PRESET_PAUSED_WINDOW:
"window_open": self.get_state_value("openWindow"),
```

`jLocked` in `event_handler` like all other platforms (`states.get("jLocked")` → bool).

### Notes
- **Timestamp conversions from outside the IRC section:** `overrideEntries.start`/`end` and the override `until` argument are **seconds since 2009**; do not mix them with the `nextLevelAt`-style Unix timestamps from the Alarm section.
- `-1000` in `actualOutdoorTemp`/`averageOutdoorTemp` means "no data" – guard templates/automations against that value.
- Temperature limits are hardcoded (`min_temp` 5 / `max_temp` 40 in `__init__`); the spec does not provide per-instance limits – but `frostProtectTemperature`/`heatProtectTemperature` (building protection) and ± Tolerance would be reasonable bounds for the *comfort presets* if one wants to narrow them later.
- Daytimer subcontrol (pages 58 f.): neither read nor written today – schedule editing is a separate, larger scope.
- The `@TODO-combined mode can also be set here` comment in the spec's `activeMode` table is apparently resolved by the FIXED/FIXED_DYNAMIC encoding (`14` static; `≥112`: temp + 112 + deviation·2560) implemented in `ActiveState.from_raw` – keep a comment referring to the missing documentation ("combined mode") or add one next to `ActiveState.from_raw`.

---

## AcControl – Detail Analysis

Source: `LoxoneStructureFile.pdf` (section *ACControl*, pages 150–153), implementation: `custom_components/loxone/climate.py` (`LoxoneAcControl`, line ~765).

### Implemented
- Setup: `get_all(loxconfig, "AcControl")` → `LoxoneAcControl` ✅
- Generic `event_handler`: every state UUID is stored ✅
- Properties from states: `temperature` → `current_temperature`, `targetTemperature` → `target_temperature` ✅
- `hvac_mode` from `status` + `mode` (2=HEAT, 3=COOL, 4=DRY, 5=FAN_ONLY, else AUTO, off when `status` falsy) ✅
- `set_hvac_mode` → `on`/`off` + `setMode/{n}` ✅
- `set_temperature` → `setTarget/{temp}` ✅
- Fan/swing from the JSON arrays `fanspeeds`/`airflows` → `setFan/{id}` / `setAirDir/{id}` ✅
- `temperature_unit` from `details.format` (fixed by commit `e9f0c71`,was a truthiness bug with "°F") ✅

### Bug findings in the code

1. **`get_state_value` uses direct access** `self._stateAttribUuids[name]` (line ~802): every query for a state the structure file does not have (e.g. `fanspeeds` on an old AC) raises `KeyError`. Symptoms appear wherever the property is touched (`hvac_mode` reads `status`/`mode` every render). Fix pattern:

```python
def get_state_value(self, name):
    uuid = self._stateAttribUuids.get(name)
    if uuid is None:
        return None
    return self._stateAttribValues.get(uuid)
```
   (The V2 class already stores states by UUID defensively – port that pattern here.)

2. **`minTemp`/`maxTemp` are ignored** (spec since 15.3): the entity uses HA's default temperature limits. AC units often have much narrower dead-bands than 7..35 (default), so the UI allows impossible values.

3. **`set_hvac_mode(OFF)` sends `off` *and* `setMode/1`** – the mode write is pointless for a powered-off unit and, on some ACs, resets the operating mode the device uses when next powered on (per spec, `defaultFan`-style defaults exist for that reason). Only the power command should be sent for OFF.

### Not implemented / only partially implemented

**Details (not evaluated):**
- `modes` / `airflow` / `fanspeed` (JSON arrays) – which modes the block actually uses; `hvac_modes`/`fan_modes`/`swing_modes` could be narrowed to these instead of the fixed lists
- `connectedInputs` (Bit1–13) – **which inputs are wired/locked** (toggle, On, Off, ϑt, ϑc, Mode, Fan, ADir, door/window, Pause Timer, Load Shedding, Reset, Silent Mode): a wired door/window contact or pause timer makes the corresponding manual override more/less sensible; at minimum relevant for `hvac_modes`
- `connectedParameters.externalControlled` / `externalControlled` / `UuidExternal` / `UuidClimate` (since 15.1) – if an IRC controls the AC, manual changes only make sense as *IRC overrides*; the entity could expose that state or hide `set_temperature`
- `type` (configured AC type) – attributes only

**States (not evaluated):**
- `pauseUntil` (UTC **Unix** seconds; −1 = sleep input constant on), `pauseReason` (bitmask – see mapping table below), `pauseTime` – the pause subsystem
- `silentMode`, `override` (JSON status of the override timer, incl. `until` as **Unix** timestamp), `settings` (JSON mirror of `GetSettings`)
- `defaultFan` (since 15.1) – fanspeed used when powered off
- `operatingmodes` (JSON array of configured mode names) – could label the HA HVAC modes
- `minTemp`/`maxTemp` (see bug 2)
- Note: `pauseUntil`/`override.until` are **Unix seconds** – different from the seconds-since-2009 elsewhere (cf. Alarm `nextLevelAt`); keep the conversions separate.

**Commands (not implemented):**
- `toggle`
- `setoverride/{duration}/{mode}/{fanspeed}/{airflow}/{targettemp}` / `setoverride/0` (since 15.1; 0-args preserve current settings per position)
- `startpause/{duration}` / `cancelpause`
- `setdefaultairflow/{ID}`, `setdefaultfanspeed/{ID}`, `setdefaulttargettemp/{temp}`, `setsilentmode/{ID}`, `SetAutomaticModeFanSpeed/{ID}` (settings writes, since 15.1)
- `GetSettings` (JSON query)
- `setmodename`/`setairflowname`/`setfanspeedname/{ID}/{name}` – app-local renaming; recommend **not** implementing (naming belongs to Loxone Config)

### Occurrences in the real structure (`config_entry-loxone.json`)
- **No** `AcControl` instance present – the code examples are purely spec-based (like Alarm/SmokeAlarm/TextInput)
- Real-config cross-reference from neighbouring blocks: the real IRC has `linkedAcControls: []` (empty), so none is hidden behind the V2 today

### Code examples (guidance for later sessions – do NOT copy into the repo code directory)

> All UUIDs below are generated example UUIDs, **not** taken from the real config (no real instance exists).

**Example instance (fictional, modelled on the spec, 15.3 features included):**
```json
{
  "name": "Example AC",
  "type": "AcControl",
  "uuidAction": "b80aa114-c25c-44a0-8b62-77f3b2009e01",
  "details": {
    "format": "%.1f°C",
    "type": 4,
    "modes": [1,2,3,4,5],
    "airflow": [1,2,3],
    "fanspeed": [1,2,3,4],
    "connectedInputs": 512,
    "connectedParameters": {},
    "externalControlled": false
  },
  "states": {
    "status": "c91bb225-d36d-45b1-9c73-8804c311af02",
    "mode": "da2cc336-e47e-4602-0d84-9915d422b013",
    "fan": "eb3dd447-f58f-4713-1e95-0026e533c124",
    "ventMode": "fc4ee558-06a0-4824-2fa6-1137f644d235",
    "operatingmodes": "0d5ff669-17b1-5935-30b7-22480755e346",
    "fanspeeds": "1e60077a-28c2-6046-41c8-33591866f457",
    "airflows": "2f71188b-39d3-7157-52d9-446a29770a68",
    "pauseUntil": "30822a9c-40e4-8268-63ea-557b3a881b79",
    "pauseReason": "41933bad-51f5-9379-74fb-668c4b992c2a",
    "temperature": "52a44cef-6307-a48a-95ec-779e5dab4e8d",
    "targetTemperature": "63b55df0-7418-b59b-06fd-880f6ebc5f9e",
    "override": "74c66e01-8529-c6ac-170e-99107fcd6a09",
    "minTemp": "85d77f12-963a-d7bd-281f-0a21808e7b1a",
    "maxTemp": "96e88023-a74b-e8ce-3920-1b32919f8c2b"
  }
}
```

#### 1. Defensive `get_state_value` + temperature limits (bugs 1–2)

```python
def get_state_value(self, name, default=None):
    """Store-by-UUID lookup, tolerant of missing states (old ACs)."""
    uuid = self._stateAttribUuids.get(name)
    if uuid is None:
        return default
    return self._stateAttribValues.get(uuid, default)

# __init__ (after the state UUIDs are known):
# Min/Max come as states (since 15.3); fall back to HA defaults when absent.
# Re-evaluated dynamically because the states may arrive only later:
@property
def min_temp(self) -> float:
    return self.get_state_value("minTemp", super().min_temp or 7.0)

@property
def max_temp(self) -> float:
    return self.get_state_value("maxTemp", super().max_temp or 35.0)
```

#### 2. `set_hvac_mode`: no stray mode write when powering off

```python
def set_hvac_mode(self, hvac_mode):
    self.hass.bus.fire(
        SENDDOMAIN,
        dict(uuid=self.uuidAction,
             value="off" if hvac_mode == HVACMode.OFF else "on"),
    )
    if hvac_mode != HVACMode.OFF:
        mode = {HVACMode.HEAT: 2, HVACMode.COOL: 3, HVACMode.DRY: 4,
                HVACMode.FAN_ONLY: 5}.get(hvac_mode, 1)
        self.hass.bus.fire(
            SENDDOMAIN, dict(uuid=self.uuidAction, value=f"setMode/{mode}")
        )
```

#### 3. Narrow the mode/fan/swing lists by `details.modes`/`airflow`/`fanspeed`

```python
@property
def hvac_modes(self) -> list[HVACMode]:
    allowed = {int(m) for m in (self.details.get("modes") or [])} or {1,2,3,4,5}
    modes = [HVACMode.OFF]
    if 2 in allowed: modes.append(HVACMode.HEAT)
    if 3 in allowed: modes.append(HVACMode.COOL)
    if 4 in allowed: modes.append(HVACMode.DRY)
    if 5 in allowed: modes.append(HVACMode.FAN_ONLY)
    if {2,3,4,5} & allowed: modes.append(HVACMode.AUTO)
    return modes
```

#### 4. Pause subsystem: `pauseReason` mapping + attributes

```python
PAUSE_REASONS = {
    0x01: "pause timer", 0x02: "door/window open", 0x04: "load shedding",
    0x08: "silent mode",       # since 15.2
    0x10: "heating prohibited", 0x20: "cooling prohibited",  # since 15.1
    0x40: "AC climate controller in different mode",
    0x80: "IRC in different mode",                          # since 15.6
}

def _pause_reason_names(self):
    mask = self.get_state_value("pauseReason", 0) or 0
    return [name for bit, name in PAUSE_REASONS.items() if mask & bit]

# extra_state_attributes:
"paused": bool(self.get_state_value("pauseReason", 0)),
"pause_reasons": self._pause_reason_names(),
"pause_until": self.get_state_value("pauseUntil"),   # UTC Unix seconds, -1 = constant
```

> **Pause vs OFF:** `status` remains the "desired" value while paused (`pauseReason` is only set when the desired state is active) – so when a pause is active, `hvac_mode` displaying `OFF` is the *cause*, not the desired state. Suggested UX: keep the data in attributes and (optional, verify against real HW) expose an `hvac_action: OFF`.

#### 5. Pause commands as entity services

**(a) `climate.py` – registration after the setup loops:**

```python
platform.async_register_entity_service(
    "ac_start_pause",      # -> climate.ac_start_pause
    {vol.Required("duration"): cv.positive_int},   # seconds
    "async_ac_start_pause",
)
platform.async_register_entity_service(
    "ac_cancel_pause",     # -> climate.ac_cancel_pause
    {},
    "async_ac_cancel_pause",
)
platform.async_register_entity_service(
    "ac_override",         # -> climate.ac_override
    {vol.Required("duration"): cv.positive_int,
     vol.Optional("mode"): vol.All(vol.Coerce(int), vol.Range(min=1, max=5)),
     vol.Optional("fanspeed"): vol.All(vol.Coerce(int), vol.Range(min=1, max=6)),
     vol.Optional("airflow"): vol.All(vol.Coerce(int), vol.Range(min=1, max=7)),
     vol.Optional("target_temp"): vol.Coerce(float)},
    "async_ac_override",
)
```

**(b) methods:**

```python
async def async_ac_start_pause(self, duration) -> None:
    """Loxone 'startpause/{seconds}'."""
    self.hass.bus.async_fire(
        SENDDOMAIN, dict(uuid=self.uuidAction, value=f"startpause/{int(duration)}")
    )

async def async_ac_cancel_pause(self) -> None:
    """Loxone 'cancelpause'."""
    self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="cancelpause"))

async def async_ac_override(self, duration, mode=None, fanspeed=None,
                            airflow=None, target_temp=None) -> None:
    """Loxone 'setoverride/{dur}/{mode}/{fan}/{air}/{temp}' (since 15.1).

    0 preserves the current setting per position.
    """
    values = [
        int(duration), mode or 0, fanspeed or 0,
        airflow or 0, (f"{target_temp:g}" if target_temp else 0),
    ]
    self.hass.bus.async_fire(
        SENDDOMAIN,
        dict(uuid=self.uuidAction, value="setoverride/" + "/".join(str(v) for v in values)),
    )
```

**(c) services.yaml translations analog to the previous sections; describe the 0 = "keep current" semantics in the field help.** Note the override JSON state can track the running override (incl. `until` = **Unix** timestamp).

#### 6. Suppress setters by `connectedInputs` / `externalControlled`

```python
CI_BITS = {0:"toggle",1:"on",2:"off",3:"temp_in",4:"temp_c",5:"mode",6:"fan",
           7:"air_dir",8:"door_window",9:"pause_timer",10:"load_shedding",
           11:"reset_default",12:"silent_mode"}

# example: mode locked by wired input (connectedInputs Bit 6):
def _input_locked(self, bit: int) -> bool:
    return bool(int(self.details.get("connectedInputs", 0)) & (1 << bit))

# in set_hvac_mode / set_fan_mode / set_swing_mode:
if self._input_locked(5):   # mode input
    _LOGGER.debug("AC %s: mode input wired, set_hvac_mode may be overridden", ...)
```

and for IRC control:
```python
# externallyControlled (detail / connectedParameters Bit 2, since 15.1):
if self.details.get("externalControlled"):
    # The connected IRC dictates the mode; manual changes act as override.
    # At minimum expose it as an attribute:
    "externally_controlled": True,
    "controlling_irc": self.details.get("UuidExternal"),
```

### Notes
- This class is the *second* of three climate blocks; `ClimateController` (page ~150 area, the "outdoor unit" block) and `IRoomController` V1 remain unanalysed in section C.
- The `hvac_modes` narrowing (example 3) also matches the fixed lists today – the bigger win is in `connectedInputs`-aware behaviour (example 6).
- `target_temperature_step` is hardcoded 0.5 – the spec does not provide per-block steps; leave.
- As with Alarm, verify against a real AC (or a test Miniserver) whether `minTemp`/`maxTemp` really populate on your 17.x (both introduced in 15.3 as states, not details).

---

## ClimateController – Detail Analysis

Source: `LoxoneStructureFile.pdf` (sections *ClimateController*, pages 45–47, and *ClimateControllerUS*, pages 48–51), implementation: `custom_components/loxone/sensor.py` (`LoxoneClimateController`, line ~606) – **as a sensor** that relays demand to the IRCv2 climate entities (commits `c406497`/`e9f0c71` fixed the neighbouring climate classes; `c0b1a33` labelled *IRCv2* override reasons).

### Implemented
- Setup: `get_all(loxconfig, "ClimateController")` **and** `"ClimateControllerUS"` → one `LoxoneClimateController` sensor each ✅
- State `controls` (JSON array) parsed; per entry `CLIMATE_EVENT` fired to the linked IRCv2 with its `demand` (`1` heating / `-1` cooling / `0` none) – this is the data path the V2's `hvac_action` uses ✅
- Summary `native_value`: "Heating (n)" / "Cooling (n)" / "Idle" from counted demands ✅
- Attributes: `heat_demand`, `cool_demand` ✅
- Tolerant JSON handling (`try/except`, direct numeric states stored by UUID) ✅

### Big picture / architectural finding
The implementation uses **only** the `controls` state. Everything else – service mode, ventilation, maintenance, outdoor data, US-specific statuses – is invisible. That is a legitimate first step (the demand relay is what makes IRCv2 `hvac_action` work), but the block can do far more with its own commands.

**Type-distinction warning:** both config types are merged into `type: "climate_controller"`. The two variants differ substantially – `_stateAttribUuids`/details keys must be **branched on the original `ctrl_type`** before adding features (see the US notes below). Also note the mode-numbering trap: **`autoMode` (CC): `-1`=Off, `0`=Heat+Cool, `1`=Heating, `2`=Cooling**, but **US `setMode`: `0`=Off, `1`=Heat+Cool, `2`=Heating, `3`=Cooling** – the same words, shifted by one; never merge the two mappings.

### Not implemented / only partially implemented

**States (for ClimateController, not evaluated):**
- `currentMode` (0–6, incl. Heat/Cool Boost 3/4, Service mode 5, External Heater 6)
- `autoMode` (−1..2), `currentAutomatic` (0/1), `serviceMode` (0–4)
- `overwriteReason` (0 = Automatic, 1 = Boost, 2 = External Heater, 3 = Stop, 4 = Custom Info) + `infoText` (name of the control on the active overwrite input)
- `standbyReason` (0–3: no request / below threshold / prevented by outdoor temp)
- `temperatureBoundaryInfo` (0–2), `heatingTempBoundary`/`coolingTempBoundary`
- `actualOutdoorTemp`/`averageOutdoorTemp` (−1000 = no data – cf. IRCv2)
- `excessEnergy` (Bit0 = EH active, Bit1 = EC active)
- `ventilation` (output state), `nextMaintenance` (**Unix** timestamp)

**Commands (CC, not implemented):** `resetMaintenance`, `setServiceMode/{active}`, `ventilation/{active}`, `autoMode/{mode}`, `setHeatingBoundary/{temp}`, `setCoolingBoundary/{temp}`

**Details (CC, not evaluated):**
- `capabilities` (single value 0–3: none/heating/cooling/both)
- `connectedParameters` **bitmask of logic-locked parameters** – Bit0 = Mode (`autoMode/`), Bit13/14 = heating/cooling boundary → the matching commands should be suppressed
- `connectedInputs` (Bit0 outdoor temp … Bit8 manual heating) – which inputs are wired

**ClimateControllerUS – distinct surface (not implemented):**
- Details: `capabilities` as bitmask with extra stages, `type` (furnace/heapump), `ctype`, `connectedOutputs` (Heat Stage 1/2, Compressor, Emergency …), differently numbered `connectedInputs`/`connectedParameters`
- Commands: `ventilation/{active}`, `startVentilationTimer/{secondsSince2009Until}` (0 = stop, −1 = always on), `setMode/{0–3}`, `startmodetimer/{mode}/{until}/{modeend}` (until: seconds since 2009, 0 = stop, −1 = endless), `useEmergency/{0|1}`, `startEmergencyTimer/{secondsSince2009Until}`, `setMinimumTempCooling/{temp}`, `setMaximumTempHeating/{temp}`, `setServiceMode/{active}`
- States: `mode`, `controls`, `currentStatus` (14-bit bitmask of active stages/switching delays), `fan`/`fanTimerUntil`, `modeTimerUntil`, `emergencyTimerUntil`, `emergencyOverride`, `humidity`, `actualOutdoorTemp`, `minimumTempCooling`/`maximumTempHeating`, `protectionTemp` (only ctype 510)

### Occurrences in the real structure (`config_entry-loxone.json`)
- **No** `ClimateController`/`ClimateControllerUS` instance present – spec-based, like AcControl (the corresponding IRCv2 exists, but it is *not* connected to a central block: demand events only roll in when a controller adds it)

### Code examples (guidance for later sessions – do NOT copy into the repo code directory)

> All UUIDs below are generated example UUIDs, **not** taken from the real config.

**Example instance (fictional, classic ClimateController):**
```json
{
  "name": "Example Climate Controller",
  "type": "ClimateController",
  "uuidAction": "07aa2e91-3f48-42b5-96c7-8831f5d20b64",
  "details": {
    "capabilities": 3,
    "connectedParameters": 0,
    "connectedInputs": 0
  },
  "states": {
    "controls":               "18bb3fa2-4059-4366-a7d8-994206e31c75",
    "currentMode":            "29cc40b3-516a-44d7-b8e9-0a5317f42d86",
    "autoMode":               "30dd51c4-627b-45e8-c9fa-1b6428053e97",
    "serviceMode":            "41ee62d5-738c-46f9-0a0b-2c7539164f08",
    "overwriteReason":        "520973e6-849d-470a-1b1c-3d864a3e7509",
    "infoText":               "631084f7-95ae-481b-2c2d-4e975b40a610",
    "standbyReason":          "74219500-06bf-492c-3d3e-5f086c51b721",
    "heatingTempBoundary":    "85320611-1f70-4a3d-4e4f-60197d62c832",
    "coolingTempBoundary":    "96431712-2081-4b4e-5f50-7128e073d943",
    "actualOutdoorTemp":      "07542813-3192-4c5f-6061-823ae184eb54",
    "excessEnergy":           "18653924-42a3-5d60-7172-934bf295fc65",
    "ventilation":            "29764a35-53b4-0e71-8283-045c0306aead9",
    "nextMaintenance":        "30875b46-64c5-1f82-9394-156d1417a0de"
  }
}
```

#### 1. Store the original type (architecture precondition)

```python
# in the setup loop:
ctrl_kwargs = {**ctrl, "type": "climate_controller", "hass": hass,
               "lox_type": ctrl_type}   # NEW: keep 'ClimateController' or '...US'

# in __init__:
self._lox_type = kwargs.get("lox_type", "ClimateController")
```

#### 2. Labels + attributes (shared helpers)

```python
CC_CURRENT_MODES = {0: "No requirement", 1: "Heating", 2: "Cooling",
                    3: "Heating boost", 4: "Cooling boost",
                    5: "Service mode", 6: "External heater"}
CC_OVERWRITE_REASONS = {0: "Automatic", 1: "Boost", 2: "External heater",
                        3: "Stop", 4: "Custom info"}
CC_STANDBY_REASONS = {0: "not in standby", 1: "no request from room controllers",
                      2: "demand below threshold",
                      3: "mode prevented by outdoor temperature"}
CC_SERVICE_MODES = {0: "Off", 1: "Standby (heat+cool off)", 2: "Heating on",
                    3: "Cooling on", 4: "Fan on"}
CC_EXCESS_ENERGY = {0x01: "excess heat active", 0x02: "excess cool active"}
CC_AUTOMODES = {-1: "Off", 0: "Heating and cooling", 1: "Heating", 2: "Cooling"}

# extra_state_attributes (read via the existing by-UUID dict):
"current_mode": CC_CURRENT_MODES.get(self._stateAttribValues.get(uuid('currentMode'))),
"overwrite_reason": CC_OVERWRITE_REASONS.get(...),
"overwrite_info_text": ...,                   # state infoText
"standby_reason": CC_STANDBY_REASONS.get(...),
"auto_mode": CC_AUTOMODES.get(self._stateAttribValues.get(uuid('autoMode'))),
"service_mode": CC_SERVICE_MODES.get(...),
"heat_boundary": ..., "cool_boundary": ...,
"outdoor_temp": ..., "avg_outdoor_temp": ...,   # -1000 = no data
"excess_energy": self._bitmap_names(CC_EXCESS_ENERGY),
"ventilation_on": bool(...),                    # state ventilation
"next_maintenance": ...,                        # Unix timestamp (spec!)
```

#### 3. Commands as entity services (CC)

**(a) `sensor.py` – registration after the setup loops:**

```python
platform.async_register_entity_service(
    "climate_cc_set_service_mode",   # -> sensor.climate_cc_set_service_mode
    {vol.Required("mode"): vol.All(vol.Coerce(int), vol.Range(min=0, max=4))},
    "async_climate_cc_set_service_mode",
)
platform.async_register_entity_service(
    "climate_cc_set_auto_mode",      # -> sensor.climate_cc_set_auto_mode
    {vol.Required("mode"): vol.All(vol.Coerce(int), vol.Range(min=-1, max=2))},
    "async_climate_cc_set_auto_mode",
)
platform.async_register_entity_service(
    "climate_cc_set_ventilation",    # -> sensor.climate_cc_set_ventilation
    {vol.Required("active"): cv.boolean},
    "async_climate_cc_set_ventilation",
)
platform.async_register_entity_service(
    "climate_cc_reset_maintenance",  # -> sensor.climate_cc_reset_maintenance
    {},
    "async_climate_cc_reset_maintenance",
)
```

**(b) methods incl. the `connectedParameters` guard:**

```python
CC_PARAM_MODE_BIT = 0x01          # Bit 0: autoMode locked
CC_PARAM_HEAT_BOUNDARY_BIT = 1 << 13
CC_PARAM_COOL_BOUNDARY_BIT = 1 << 14

def _param_locked(self, bit):
    return bool(int(self.details.get("connectedParameters", 0)) & bit)

async def async_climate_cc_set_auto_mode(self, mode) -> None:
    """Loxone 'autoMode/{-1..2}' - suppressed when logic owns the mode (Bit 0)."""
    if self._param_locked(CC_PARAM_MODE_BIT):
        _LOGGER.debug("ClimateController %s: autoMode locked by logic", self.name)
        return
    self.hass.bus.async_fire(
        SENDDOMAIN, dict(uuid=self.uuidAction, value=f"autoMode/{int(mode)}"))

async def async_climate_cc_set_ventilation(self, active) -> None:
    self.hass.bus.async_fire(
        SENDDOMAIN, dict(uuid=self.uuidAction,
                         value=f"ventilation/{1 if active else 0}"))

async def async_climate_cc_set_service_mode(self, mode) -> None:
    self.hass.bus.async_fire(
        SENDDOMAIN, dict(uuid=self.uuidAction, value=f"setServiceMode/{int(mode)}"))

async def async_climate_cc_reset_maintenance(self) -> None:
    self.hass.bus.async_fire(
        SENDDOMAIN, dict(uuid=self.uuidAction, value="resetMaintenance"))
```

#### 4. US variant: branch by `_lox_type` + the numbering trap

```python
if self._lox_type == "ClimateControllerUS":
    # setMode numbering: 0=Off, 1=Heat+Cool, 2=Heating, 3=Cooling  (!! shifted by 1 vs. CC)
    US_MODE_TO_NUM = {HVACMode_OFF: 0}   # map explicitly, never reuse CC's CC_AUTOMODES

async def async_climate_us_set_mode(self, mode_num) -> None:
    """US 'setMode/{0..3}'."""
    self.hass.bus.async_fire(
        SENDDOMAIN, dict(uuid=self.uuidAction, value=f"setMode/{int(mode_num)}"))

# `currentStatus` bitmask (14 bits: heat/cool stages 1-2, emergency, mode switching
# delays, "need heat but too hot outside", ... ) -> label table like PAUSE_REASONS
# and expose as list attribute.
```

#### 5. (Optional) a `maintenance` companion instead of `attributes`

Instead of a raw Unix timestamp attribute, a small binary `LoxoneKeepAliveSensor`-style companion (`next maintenance`) with `SensorDeviceClass.TIMESTAMP` would fit the existing sensor.py pattern:

```python
class LoxoneMaintenanceSensor(LoxoneRoomControllerTemperatureSensor):  # pattern ref
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    @property
    def native_value(self):
        raw = self._raw_value
        # spec: 'nextMaintenance' is a Unix timestamp
        if raw and raw > 0:
            return datetime.fromtimestamp(raw)  # dt_util.localise best practice
        return None
```

(Sketch only – in the real class, hook the event path of `LoxoneClimateController` or a separate loop entry like the IRCV2 sub-sensors at sensor.py line 278 ff.)

### Notes
- The demand relay itself is worth keeping as-is (simple, works); the services/labels are additive.
- The CC and US variants share the *word* "setServiceMode" but the US variant additionally has timer/ emergency commands; do not unify under one service without the type branch (example 4).
- `nextMaintenance` (Unix), `start*Timer/{secondsSince2009}` (Loxone epoch) – three different time domains across this doc section; keep the helpers separate.
- If a real ClimateController appears in the structure, start by dumping one `controls` event to validate the demand relay before extending – the current parse relies on numeric `demand` fields and silent JSON tolerance.

---

## IRoomController (V1) – Detail Analysis

Source: `LoxoneStructureFile.pdf` (section *Intelligent Room Controller*, pages 79–80), implementation: `custom_components/loxone/climate.py` (`LoxoneRoomController`, line ~183). **Branch commits `e61e12e` + `e1aa4b7` (verified against the diffs) re-aligned this class with the spec** – the findings below are the *remaining* gaps.

### Implemented (incl. the two branch fixes)
- Setup: `get_all(loxconfig, "IRoomController")` → `LoxoneRoomControllerV1`-style legacy entity ✅
- **`e61e12e`** (verified): spec-true mode handling – state/`mode` command 0 = automatic, 1/2 = "currently heating/cooling" (not selectable), 3/4 = automatic heating/cooling, 5/6 = manual; **`service/1` ("heating and cooling off") shown as `OFF`** since the V1 controller has no off mode ✅
- `set_hvac_mode` → `mode/{0|3|4}` (+ `service/0` first when leaving service-off) ✅
- `hvac_modes` respects `details.restrictedToMode` (1 = cooling only, 2 = heating only) ✅
- **`e1aa4b7`** (adjacent V2 class): sent the absolute temperature with `setComfortModeTemp` – **superseded by `178bf82`**, the command takes the comfort *offset* (see the IRoomControllerV2 section)
- `set_temperature` → `settemp/{temperatureId}/{value}` with the **cooling index** (`currCoolTempIx`) in cooling modes 2/4/6, otherwise the heating index ✅
- `event_handler` handles **list-valued states** (`temperatures` is an array of UUIDs) via `_all_uuids` flattening ✅
- `temperature_unit` from `details.format` ✅ (see Soft finding below: `format` is not documented for V1)

### Not implemented / only partially implemented

**States (not evaluated):**
- `error` – could be target/actual divergence, heat-protection overshoot, empty-house undershoot
- `manualMode` (0–4: off / comfort overriding / economy overriding / timer via app / movement-presence) – only the raw value would show
- `stop` (since 9.0) – **while set, all controller outputs stay off** → belongs in `hvac_action: OFF`
- `override`/`overrideTotal` – exposed as raw attributes (already) but no timer semantics
- `openWindow` – exposed as attribute, but does **not** influence `hvac_mode`/action

**Commands (not implemented):**
- `starttimer` – "starts the timer with a temperature id and remaining seconds" (the V1 analog of the V2 `override` mechanism)
- `stoptimer`
- Selectable manual modes `mode/5`/`mode/6` (manual heating/cooling) – currently only AUTO/HEAT/COOL are offered (mapped to 0/3/4)

**Details (not evaluated):**
- `temperatures` – list of temperature modes with `id` (0 = Economy … 7 = Manual) and `isAbsolute` – the semantic layer above `settemp`
- `heatPeriodStart`/`heatPeriodEnd`, `coolPeriodStart`/`coolPeriodEnd` – heating/cooling periods (undefined when the global period is used)

### Soft finding: states/details the code uses that the spec does not document
`hvac_action` reads **`valveHeat`**, **`valveCool`** and **`isPreparing`** – none of them appear in the V1 spec's state list. Three possibilities (verify against a real V1 structure/`event dump`):
1. they exist in real JSON but the PDF list is incomplete (then we should document them here);
2. the correct fields are different (e.g. the V2-style `prepareState`);
3. the real V1 structure contains them – since 9.0 changes were folded into V1 silently.
As long as they're missing, `hvac_action` degrades to `IDLE` (defensiveness: OK), but action = idle is *wrong* if a V1 reports valves differently.
> Also note: `details.format` (used for `temperature_unit`) is likewise not in the V1 detail list – ask a real V1 structure with format detail.

### Occurrences in the real structure (`config_entry-loxone.json`)
- **No** `IRoomController` (V1) instance present – spec-based analysis; unit tests exist (`e61e12e`/`e1aa4b7` added `tests/test_climate_commands.py`)

### Code examples (guidance for later sessions – do NOT copy into the repo code directory)

> All UUIDs below are generated example UUIDs, **not** taken from the real config (no real instance exists).

**Example instance (fictional, modelled on the spec + the code's expectations):**
```json
{
  "name": "Example Legacy Room Controller",
  "type": "IRoomController",
  "uuidAction": "9c2d21a7-04bd-4e69-9c81-5ea36279b0f1",
  "details": {
    "restrictedToMode": 0,
    "heatPeriodStart": {"month": 10, "day": 1},
    "heatPeriodEnd": {"month": 4, "day": 30},
    "temperatures": [
      {"id": 0, "isAbsolute": false},
      {"id": 1, "isAbsolute": false},
      {"id": 7, "isAbsolute": true}
    ]
  },
  "states": {
    "tempTarget":    "bd3e32b8-15de-4f7a-8d92-6fb47380b4e12",
    "tempActual":    "ce4f43c9-26ef-408b-9ea3-70c58491c102",
    "error":         "df5054da-3700-419c-afb4-81d69502906c",
    "mode":          "20617168-4811-42ad-b0c5-92e7a613a17d",
    "serviceMode":   "31728279-5922-43be-c1d6-a3f8b724b28e",
    "currHeatTempIx": "42839388-6a33-44df-2ce7-b409c835c39f",
    "currCoolTempIx": "53940499-7b44-45e0-3df8-c51ad94604da",
    "override":      "64a5150a-8c55-461f-4e09-db2bea05762b",
    "overrideTotal": "75b6261b-9a66-4720-531d-ec3cfb164f93",
    "manualMode":    "86c7372c-0b77-4831-524e-e0d4d03270a4",
    "openWindow":    "97d8483d-1c88-4942-4a5f-f1e5e1438115",
    "stop":          "28e9594e-2d99-4a53-9b60-0296f2544922"
  }
}
```

#### 1. `stop` and `error` in the state properties (defensive)

```python
@property
def hvac_action(self) -> HVACAction | None:
    # NEW: 'stop' (since 9.0) - "while this state is on, all outputs remain off"
    if self.get_state_value("stop"):
        return HVACAction.OFF
    # ... existing valve/prepare logic unchanged (verify the state names, see finding) ...

# extra_state_attributes (extend the existing dict):
"error": self.get_state_value("error"),
"manual_mode": self.get_state_value("manualMode"),     # 0..4, labels below
"override_total": self.get_state_value("overrideTotal"),

MANUAL_MODES = {0: "off", 1: "comfort overriding", 2: "economy overriding",
                3: "timer overriding (app)", 4: "movement/presence"}
```

#### 2. Timer commands as entity services (the V1 override mechanism)

**(a) registration (same pattern as the other climate services):**

```python
platform.async_register_entity_service(
    "irc_start_timer",    # -> climate.irc_start_timer
    {vol.Required("temperature_id"): vol.All(vol.Coerce(int), vol.Range(min=0, max=7)),
     vol.Required("seconds"): vol.All(vol.Coerce(int), vol.Range(min=1))},
    "async_irc_start_timer",
)
platform.async_register_entity_service(
    "irc_stop_timer",     # -> climate.irc_stop_timer
    {},
    "async_irc_stop_timer",
)
```

**(b) methods:**

```python
async def async_irc_start_timer(self, temperature_id, seconds) -> None:
    """Loxone 'starttimer': run a temperature mode for N seconds.

    temperature_id indexes details.temperatures (0 = Economy ... 7 = Manual).
    """
    self.hass.bus.async_fire(
        SENDDOMAIN,
        dict(uuid=self.uuidAction, value=f"starttimer/{int(temperature_id)}/{int(seconds)}"),
    )

async def async_irc_stop_timer(self) -> None:
    """Loxone 'stoptimer'."""
    self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="stoptimer"))
```

**(c) services.yaml + translations analog to the previous sections** (*fields*: `temperature_id` with the label table from details.temperatures in the description; `seconds`).

#### 3. Expose the temperature mode config

```python
TEMPERATURE_MODES = {0: "Economy", 1: "Comfort Heating", 2: "Comfort Cooling",
                     3: "Empty House", 4: "Heat Protection", 5: "Increased Heat",
                     6: "Party", 7: "Manual"}

def _temperatures_info(self):
    for t in self.details.get("temperatures", []) or []:
        yield {"id": t.get("id"), "is_absolute": t.get("isAbsolute"),
               "name": TEMPERATURE_MODES.get(t.get("id"), f"Mode {t.get('id')}")}

# extra_state_attributes:
"temperature_modes": list(self._temperatures_info()),
"heat_period": {"start": ..., "end": ...},   # details.heatPeriodStart/End (if present)
"cool_period": {"start": ..., "end": ...},
```

#### 4. (Optional) offer manual modes 5/6

`mode/5`/`mode/6` set manual heating/cooling; today they are unreachable in the UI. Two honest options:
- leave them out (consistent with `configured` comment) – **recommended**: manual mode is normally accompanied by an explicit `settemp`, and there is no strong V1-equivalent of the V2 'MANUAL' active state;
- or expose them via the `hvac_modes` list when introspecting them seems safe after a real system test.

### Notes
- The **V1/V2 pairing** table mode/mode command is intentionally NOT shared with the V2 class (`IRC_MODE_TO_HVAC` vs `OperatingMode`); keep both – a shared table would reintroduce exactly the bug `e61e12e` fixed.
- The list-valued `temperatures` state combined with a `details.temperatures` id table means: current active temperature mode = `details.temperatures[currHeatTempIx]` etc.; the code already does the right thing with `settemp`.
- The V1 section in the PDF is sparse; several referenced behaviours (valve states, `isPreparing`, heating period, timer response format) have to be verified against a real V1 before they can be trusted.
- The name mangling in `__init__` (`{room} Climate`) is unique to the V1 – for V2 the plain name is kept. If one prefers uniform naming, migrate the V1 detail, not the reverse.

---

## Ventilation – Detail Analysis

Source: `LoxoneStructureFile.pdf` (section *Ventilation*, pages 136–140), implementation: `custom_components/loxone/fan.py` (`LoxoneVentilation` + sub-sensors in `async_setup_entry`).

### Implemented
- Setup: `get_all(loxconfig, "Ventilation")` → fan entity + **companion sub-sensors**: presence (binary), indoor humidity, indoor air quality, outdoor temperature – each guarded by the matching `hasPresence`/`hasIndoorHumidity`/`hasAirQuality` detail and the state entry ✅
- Presets Low/Medium/High/Auto/Away (ids 2–6) → setter sends `setMode/{id}` (**undocumented – see Bug 1**) ✅
- `set_percentage` → `setTimer/{3600}/{pct}/{currentModeId}/-1` (speed via a one-hour manual timer, manual profile index −1) ✅
- `async_turn_off` → "Auto" preset + 0 % ✅
- `fan_speed_percentage` clamps/normalises NaN/unknown ✅; `_state_uuid` helper already defensive ✅
- 0–100 speed contract (`_attr_speed_count = 100`) ✅

### Bug findings in the code

1. **`setMode/{id}` is not a documented command.** The spec's Ventilation command list contains only `setTimer/{interval}/{speed}/{modeId}/{timerProfileIdx}`, `setTimer/0`, `setAbsenceMin/Max`, `setPresenceMin/Max`, `ackFilterChange`. The current preset setter sends `setMode/2..6` – either the Miniserver tolerates an undocumented alias (verify!) or the settings never reach the device. The **spec-correct profile change** is a `setTimer` with the profile's interval and the mode id (and a speed, if the profile allows changing it). Also note the semantic double role: the *4th* `setTimer` argument is a **timer profile index** (−1 = manual), the *3rd* is the `details.modes` id – the current code passes the *mode* id where the profile belongs when a speed is set.

2. **Preset ids are hardcoded** (2–6) instead of read from `details.modes` ([{name, id}]) and `details.timerProfiles`. Per spec the mode ids can differ per block ("Heat exchanger" id 2, "Exhaust" id 1 …) – the fixed mapping only works for a specific unit generation.

3. Cosmetic: `VENTELATION_INT_TO_STR` (typo) – rename to `VENTILATION_INT_TO_STR` when touching the file.

### Not implemented / only partially implemented

**States (not evaluated):**
- `ventReason` (0 = Basic ventilation, 1 = Increased ventilation, 2/3 = reserved, 4 = Stop (block input "St"), 5 = Window opened ("Iw"), 6 = Turbo ("Tb"), 7 = Manual (overwritten via timer), 8 = Exhaust ("Ex"), 9 = Fall-asleep mode ("Sl"), 10 = Frost protection (intake temperature < TF; available since Miniserver 10.2))
- `temperatureSupport` (−1 cooling / 0 none / 1 heating), `activeTimerProfile` (−1 manual, −2 none, −3 someone is changing settings), `stoppedBy` (name of the connected logic while stop "St" is active)
- `overwriteUntil` – **Unix timestamp**, 0 = no timer
- `controlInfo` – TextEvent interpretable as JSON `{level: 0 ok / 1 error / 2 warning / 3 info, title, desc, link, action: {name, cmd}}` – the device's own warning/problem display incl. a suggested command (e.g. `cancelAlarm`)
- `presenceMin`/`presenceMax`/`absenceMin`/`absenceMax` (% limits, spec sets them as *states*, the commands below modify them), `frostTemp`, `humidityMax`, `airQualityMax`, `temperatureIndoor`, `temperatureTarget`
- Note: sub-sensor details — the spec documents the detail as `hasIndorHumidity` *(sic! spec typo)*; the code reads `hasIndoorHumidity`. Also `hasAirQuality` is **not in the spec's detail list at all** – both are fine as long as real JSON uses the code's spelling; verify once against a real structure.

**Commands (not implemented):**
- `setTimer/0` – stops a running timer, back to automatic (the current turn-off instead fakes it with "Auto" + 0 %)
- `setTimer/{interval}/{speed}/{modeId}/{timerProfileIdx}` with `timerProfileIdx >= 0` – the profile-based timer feature (profiles come from `details.timerProfiles`: name, useCase, interval, speed {value, enabled}, modes[], defaultMode)
- `setAbsenceMin/{value}` / `setAbsenceMax/{value}` / `setPresenceMin/{value}` / `setPresenceMax/{value}`
- `ackFilterChange` – acknowledges the filter-change message
- `controlInfo.action.cmd` execution (generic: the device tells the app which command resolves the current message)

**Details (not evaluated beyond the sub-sensor guards):**
- `timerProfiles` (names/use cases/intervals – see above), `type` (0 = Generic, 1 = Leaf)

### Occurrences in the real structure (`config_entry-loxone.json`)
- **No** `Ventilation` instance present – spec-based analysis

### Code examples (guidance for later sessions – do NOT copy into the repo code directory)

> All UUIDs below are generated example UUIDs, **not** taken from the real config (no real instance exists).

**Example instance (fictional, modelled on the spec):**
```json
{
  "name": "Example Ventilation",
  "type": "Ventilation",
  "uuidAction": "14fd8892-52cb-4d0a-8771-90c35e12a8b4",
  "details": {
    "hasPresence": false, "hasAbsenceMin": false, "hasAbsenceMax": false,
    "hasPresenceMin": false, "hasPresenceMax": false,
    "hasHumidityMax": false, "hasIndoorHumidity": true, "hasAirQuality": true,
    "type": 0,
    "modes": [
      {"name": "Heat exchanger", "id": 2},
      {"name": "Exhaust", "id": 1},
      {"name": "Automatic", "id": 5},
      {"name": "Away", "id": 6}
    ],
    "timerProfiles": [
      { "name": "Resting", "useCase": "", "interval": 3600,
        "speed": {"value": 100, "enabled": true},
        "modes": [2, 5], "defaultMode": 5 }
    ]
  },
  "states": {
    "ventReason":           "be018396-63dc-4e1b-9882-a1d46f23b900",
    "temperatureSupport":   "cf1295a7-74ed-4f2c-a093-b2e5701c034a1",
    "activeTimerProfile":   "d023a6b8-85fe-4003-daa4-c3f68ac2d410",
    "stoppedBy":            "e134b7c9-960f-4114-a60b-5d4076d4e5211",
    "overwriteUntil":       "f245c8da-0712-5225-971c-6e518aba5c8e",
    "controlInfo":          "0356d9eb-1823-6336-982d-7f629bcc6d9f",
    "speed":                "1467e0fc-2934-7447-b93e-8073aca37871"
  }
}
```

#### 1. Spec-correct commands: profile timer and stop

```python
def ventilation_profile_timer_command(interval: int, percentage: int,
                                      mode_id: int, profile_idx: int) -> str:
    """'setTimer/{interval}/{speed}/{modeId}/{timerProfileIdx}' (-1 = manual)."""
    return f"setTimer/{int(interval)}/{int(percentage)}/{int(mode_id)}/{int(profile_idx)}"

STOP_TIMER_COMMAND = "setTimer/0"   # stops the timer, back to automatic
```

Suggested replacement in `async_turn_off`: fire `STOP_TIMER_COMMAND` once (spec behaviour) instead of "Auto" preset + `set_percentage(0)`.

> **Verify first** whether the Miniserver really accepts `setMode/{2..6}` (Bug 1) – if yes, keep it as an alias path for older units; if no, switch the preset setter fully to the profile-timer command.

#### 2. Presets from `details.modes` / `timerProfiles` (Bug 2)

```python
# __init__:
details = kwargs.get("details", {}) or {}
self._modes = {int(m["id"]): m["name"] for m in details.get("modes", []) or []}
self._timer_profiles = list(details.get("timerProfiles", []) or [])
# fallback keeps today's behaviour where the app-mode ids 2..6 are known:
self._fallback_presets = VENTILATION_INT_TO_STR

@property
def preset_modes(self) -> list[str]:
    names = [p["name"] for p in self._timer_profiles]
    # mode names only when the unit defines modes independent of profiles
    names += [n for n in self._modes.values() if n not in names]
    return names + list(self._fallback_presets.values()) if not names else names

def set_preset_mode(self, preset_mode: str) -> None:
    # 1) a timer profile by name -> profile timer with that profile's params
    for idx, profile in enumerate(self._timer_profiles):
        if profile["name"] == preset_mode:
            mode_id = profile.get("defaultMode")
            speed = (profile.get("speed") or {})
            if speed.get("enabled"):
                percentage = int(speed.get("value", 100))
            else:
                percentage = self.percentage or 0
            self.hass.bus.fire(
                SENDDOMAIN,
                dict(uuid=self.uuidAction,
                     value=ventilation_profile_timer_command(
                         profile.get("interval", 3600),
                         percentage, int(mode_id), idx)),
            )
            return
    # 2) a details.modes name -> keep interval, manual profile index
    for mode_id, name in self._modes.items():
        if name == preset_mode:
            self.hass.bus.fire(
                SENDDOMAIN,
                dict(uuid=self.uuidAction,
                     value=ventilation_profile_timer_command(
                         3600, self.percentage or 0, int(mode_id), -1)),
            )
            return
    # 3) legacy fallback (Low/Medium/High/Auto/Away)
    super/fallback logic as today
```

#### 3. Status/attributes: `ventReason`, timer profile, `controlInfo`

```python
VENT_REASONS = {0: "Basic ventilation", 1: "Increased ventilation",
                4: "Stop", 5: "Window opened", 6: "Turbo", 7: "Manual",
                8: "Exhaust", 9: "Fall-asleep mode", 10: "Frost protection"}
TEMP_SUPPORT = {-1: "Cooling", 0: "None", 1: "Heating"}
TIMER_PROFILE = {-1: "Manual", -2: "No timer active", -3: "Someone is changing settings"}

# extra_state_attributes:
"vent_reason": VENT_REASONS.get(self.get_state_value("ventReason")),
"temperature_support": TEMP_SUPPORT.get(self.get_state_value("temperatureSupport")),
"active_timer_profile": TIMER_PROFILE.get(self.get_state_value("activeTimerProfile"),
                                          self.get_state_value("activeTimerProfile")),
"stopped_by": self.get_state_value("stoppedBy"),
"overwrite_until": self.get_state_value("overwriteUntil"),  # Unix timestamp, 0 = none
# controlInfo as structured data (level/title/desc + offered action):
_control = self._parse_control_info()
"control_level": _control.get("level"),       # 0 ok / 1 error / 2 warning / 3 info
"control_title": _control.get("title") or VENT_REASONS.get(_control.get("level")),  # spec: level is the fallback title
"control_desc": _control.get("desc"),
"control_action": (_control.get("action") or {}).get("name"),
```

plus the min/max limits already stored by UUID:

```python
"presence_min": self.get_state_value("presenceMin"),
"presence_max": self.get_state_value("presenceMax"),
"absence_min": self.get_state_value("absenceMin"),
"absence_max": self.get_state_value("absenceMax"),
"frost_temp": self.get_state_value("frostTemp"),
"humidity_max": self.get_state_value("humidityMax"),
"air_quality_max": self.get_state_value("airQualityMax"),
"temperature_target": self.get_state_value("temperatureTarget"),
```

#### 4. Presence/absence limits + filter acknowledgement as services

**(a) registration:**

```python
platform.async_register_entity_service(
    "ventilation_set_limits",    # -> fan.ventilation_set_limits
    {vol.Optional("presence_min"): vol.Coerce(float),
     vol.Optional("presence_max"): vol.Coerce(float),
     vol.Optional("absence_min"): vol.Coerce(float),
     vol.Optional("absence_max"): vol.Coerce(float)},
    "async_ventilation_set_limits",
)
platform.async_register_entity_service(
    "ventilation_ack_filter",    # -> fan.ventilation_ack_filter
    {},
    "async_ventilation_ack_filter",
)
platform.async_register_entity_service(
    "ventilation_stop_timer",    # -> fan.ventilation_stop_timer
    {},
    "async_ventilation_stop_timer",
)
```

**(b) methods:**

```python
async def async_ventilation_set_limits(self, presence_min=None, presence_max=None,
                                       absence_min=None, absence_max=None) -> None:
    """setAbsenceMin/Max and setPresenceMin/Max - the spec's percent limits."""
    for key, value, cmd in (("presenceMin", presence_min, "setPresenceMin"),
                            ("presenceMax", presence_max, "setPresenceMax"),
                            ("absenceMin", absence_min, "setAbsenceMin"),
                            ("absenceMax", absence_max, "setAbsenceMax")):
        if value is None:
            continue
        self.hass.bus.async_fire(
            SENDDOMAIN, dict(uuid=self.uuidAction, value=f"{cmd}/{value:g}"))

async def async_ventilation_ack_filter(self) -> None:
    """Loxone 'ackFilterChange' - acknowledges the filter change message."""
    self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="ackFilterChange"))

async def async_ventilation_stop_timer(self) -> None:
    """Loxone 'setTimer/0' - stop any timer, back to automatic."""
    self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="setTimer/0"))
```

#### 5. `controlInfo` action execution (the device's own suggestion)

```python
async def async_ventilation_acknowledge(self) -> None:
    """Execute the action offered by controlInfo (e.g. cmd 'cancelAlarm')."""
    control = self._parse_control_info()
    cmd = (control or {}).get("action", {}).get("cmd")
    if not cmd:
        _LOGGER.debug("No actionable controlInfo on %s", self.name)
        return
    self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value=cmd))
```

> The `cmd` string comes from the Miniserver – before firing, whitelist it (e.g. `cancelAlarm`, `ackFilterChange`): anything else would be an arbitrary command send to the action UUID.

### Notes
- Both timer-family arguments and the `overwriteUntil` state are **Unix timestamps/values**, while the ClimateController-family `start*Timer` commands use seconds-since-2009 – three time conventions in one integration; keep per-section helpers.
- The current `set_percentage` design (one-hour manual timer via setTimer) remains the most sensible HA mapping for a speed change; the example 1/2 command only replaces the *mode change* path.
- `controlInfo`/TextEvent JSON parsing is the same pattern as the TextState section (`iconAndColor`) – share a small `_parse_loxone_json_state` helper if both are touched together.

---

## ColorPickerV2 – Detail Analysis

Source: `LoxoneStructureFile.pdf` (section *ColorPickerV2*, pages 54–55 – **only exists as subcontrol of LightControllerV2**; plus page 56 for the classic *ColorPicker*), implementation: `custom_components/loxone/lights/colorpickers.py` (`LumiTech`, `RGBColorPicker`, `TunableWhiteLight`), setup in `custom_components/loxone/light.py`(lines ~132–152, branching on `details.pickerType`).

### Occurrences in the real structure (`config_entry-loxone.json` / `LoxApp3.json`)
- **18** `ColorPickerV2` subcontrols: 11 × `pickerType: Rgb`, 7 × `pickerType: Lumitech`, **0 × TunableWhite** – the `TunableWhiteLight` class is **never exercised** on this installation, treat it as spec-based
- All 18 have `TWMin: 2700` / `TWMax: 6500` and a `sequence` state
- `sequenceColorIdx` does **not** appear in the real structure at all (probably only present when meaningful) – verify empirically
- No `LightController` (V1) / classic `ColorPicker` exists → the V1 variant is entirely spec-based (see below)

### Implemented
- Setup: subcontrols of `LightControllerV2` collected into `color_pickers`, then entity class per `details.pickerType` → `LumiTech` / `RGBColorPicker` / `TunableWhiteLight`, error logs for unknown types ✅
- Device grouping: as subcontrol the entity attaches to the parent `LightControllerV2` device (`lightcontroller_id` lock); standalone → own device of type `ColorPickerV2` ✅ (but see Bug 5 on the `LumiTech` naming)
- Send side: `hsv(h,s,v)` and `temp(brightness,kelvin)` with 0–255 ↔ 0–100 brightness conversion (`hass_to_lox`), colour temperature as Kelvin ✅
- Receive side: event parsing of the `color` state incl. `color_mode` switching (HS ↔ COLOR_TEMP), `_parse_color` as the safe replacement of the former `eval` (via `parse_lox_color`) ✅
- Off: `setBrightness/0` ✅ (spec: V2 command) ✅

### Bug findings in the code

1. ~~**`TWMin`/`TWMax` are ignored; min is hardcoded `2000`**~~ **fixed** in `7cc7c77` (range hardened in `5867889`): `_color_temp_range()` reads `details.TWMin`/`TWMax`, spec defaults 2700/6500. Tests: `tests/test_colorpicker_commands.py`. – below the spec default of 2700 and below what the real structure says. Consequence: HA clamps a Kelvin value from 2000 that the lamp may never accept. Fix: read `details.TWMin`/`details.TWMax` (available since 15.0) per instance, fall back to the spec defaults 2700/6500.

2. ~~**`TunableWhiteLight` fallback paths are broken:**~~ **fixed** in `7cc7c77` / `5867889`: brightness-only and Kelvin turn_on always send a complete `temp(...)` (no Kelvin yet → range minimum); plain turn_on sends `setBrightness/100` instead of `On`. Tests: `tests/test_colorpicker_commands.py`. Original finding: `async_turn_on` without special kwargs sends `"On"` – **`on` not a documented V2 command** (that is V1, page 56); in V2 it would be `setBrightness/…` or `temp(...)`. Worse: `turn_on` with *only* `ATTR_BRIGHTNESS` sends `temp({brightness}, None)` on the first press since `_attr_color_temp_kelvin` is still `None` → the Miniserver receives `temp(50.2,None)`. Fix: remember/store the last colour temperature (or the spec default 4483 K) and only send complete strings.

3. ~~**`RGBColorPicker` silently sends *nothing* on brightness-only turn_on with unknown `color_mode`:**~~ **fixed** in `7cc7c77`: unknown colour mode → `setBrightness/{value}`. Original finding: the `elif ATTR_BRIGHTNESS in kwargs:` branch only sends `hsv(...)` (HS) or `temp(...)` (COLOR_TEMP) – with `ColorMode.UNKNOWN` (no state seen yet) neither inner if nor elif applies and there is no else → the Miniserver receives nothing, HA still shows a brightness change. Fix: fall back to `setBrightness/{value}` (example 4).

4. **The `sequence` state is captured but never used** (`_sequence_uuid` in `RGBColorPicker.__init__`, never read in `event_handler`) – sequences (see below) are completely missing, incl. the states `sequence`/`sequenceColorIdx` and the three sequence commands.

5. Cosmetic/inconsistent: `LumiTech` (standalone) uses the device type `"LumiTech"`, `RGBColorPicker`/`TunableWhiteLight` `"ColorPickerV2"` – improve uniformly; dead attribute `__color_mode_reported = True` is never used again.

### Not implemented / only partially implemented

**Sequence support (V2, pages 54–55) – completely missing:**
- State `sequence`: JSON `{colors: ["hsv(...)", ...], interval: 60..3600 (s per colour change), type: 0 rgb | 2 daylight (since 13.0), mode: 4 direct | 5 indirect (only daylight, since 13.0)}`
- State `sequenceColorIdx`: −1 = inactive, otherwise index into the current sequence colors
- Commands:
  - `setSequence/{duration_seconds}/{color_1..color_n}/{startIdx}` (max. 6 colors, `/`-separated; `startIdx` −1 = start position leave unchanged)
  - `setFavSequence/{sequenceIdx}/{duration_seconds}/{colors}` (`sequenceIdx` = index of the Sequence array in **GlobalStates** – not the subcontrol!)
  - `setBrightness/{value}` – *brightness of the sequencer* (currently only used for "off")
  - `daylight({brightness})` (since 13.0), `daylighttype({4|5})` (since 15.1; direct/indirect)

**Favorites:**
- Command `setFav/{favColorIdx}/{color}` – create/update, empty color = delete. No HA surface of any kind so far; the V1 favorites (state `favorites`, `setfav/{1-4}`, indices 1–4!) have nothing in common with the V2 indices (array index) – if ever both are handled, handle separately.

**Classic ColorPicker (V1, page 56) – not supported at all in `light.py`:** subcontrol type `ColorPicker` falls into the "Not supported type found" branch. States: `color` (`hsv`/`lumitech(...)`), `favorites`; commands: `on`, `off`, `hsv(...)`, `lumitech(brightness,kelvin)`, `setfav/{1..4}/{color}`. No instance exists, so implementation is only worth it with test options.

### Code examples (guidance for later sessions – do NOT copy into the repo code directory)

> All UUIDs below are generated example UUIDs, **not** taken from the real config.

**Example subcontrol entries (fictional, modelled on the real 18):**
```json
{
  "name": "Example RGB Picker",
  "type": "ColorPickerV2",
  "uuidAction": "3a41ea6d-9077-4a2b-a8c5-71d0b4e6f152",
  "details": {"pickerType": "Rgb", "TWMin": 2700, "TWMax": 6500},
  "states": {
    "color":            "4b52fb7e-a188-4b3c-09d6-82e1c5f7a263",
    "sequence":         "5c63ac8f-b299-4c4d-1ae7-93f2d6a8b374",
    "sequenceColorIdx": "6d74bd90-c3aa-4d5e-2bf8-a4a3e7b9c485"
  }
}
```
```json
{
  "name": "Example Lumitech Picker",
  "type": "ColorPickerV2",
  "uuidAction": "7e85ce01-d4bb-4e6f-3c09-b5b4f8cada96",
  "details": {"pickerType": "Lumitech", "TWMin": 2700, "TWMax": 6500},
  "states": {
    "color":    "8f96df12-e5cc-4f7a-4d1a-c6c5a9dbeb07",
    "sequence": "90a7e023-f6dd-408b-5e2b-d7d6baefc118"
  }
}
```

#### 1. `TWMin`/`TWMax` from details (Bug 1)

```python
# shared base (all three classes):
def _init_color_temp_range(self, kwargs):
    details = kwargs.get("details", {}) or {}
    self._attr_min_color_temp_kelvin = int(details.get("TWMin", 2700))  # spec default
    self._attr_max_color_temp_kelvin = int(details.get("TWMax", 6500))  # spec default
```
> The real structure uses 2700/6500 everywhere – but per *instance*, not hardcoded, in case a lamp reports differently.

#### 2. Sequence support on `RGBColorPicker`

```python
# __init__ (existing _sequence_uuid finally used):
self._sequence_idx_uuid = kwargs.get("states", {}).get("sequenceColorIdx", None)
self._sequence = None          # parsed sequence dict
self._sequence_color_idx = -1

def _parse_sequence(self, raw):
    """sequence state JSON: colors[], interval (60..3600), type (0 rgb/2 daylight),
    mode (4 direct/5 indirect, daylight only)."""
    try:
        seq = json.loads(raw)
    except (TypeError, ValueError):
        return None
    return seq if isinstance(seq, dict) and seq.get("colors") else None

# event_handler: additionally
if self._sequence_uuid in e.data:
    self._sequence = self._parse_sequence(e.data[self._sequence_uuid])
    request_update = True
if self._sequence_idx_uuid and self._sequence_idx_uuid in e.data:
    self._sequence_color_idx = int(e.data[self._sequence_idx_uuid])
    request_update = True

# extra_state_attributes:
"sequence_colors": self._sequence.get("colors") if self._sequence else None,
"sequence_interval": self._sequence.get("interval") if self._sequence else None,
"sequence_type": {0: "rgb", 2: "daylight"}.get(
    (self._sequence or {}).get("type")),
"sequence_mode": {4: "direct", 5: "indirect"}.get(
    (self._sequence or {}).get("mode")),
"sequence_color_idx": self._sequence_color_idx if self._sequence_color_idx >= 0 else None,
# sequence active when sequence is set AND color idx != -1
```

##### Sequence/command services (entity services on the light platform)

```python
platform.async_register_entity_service(
    "set_color_sequence",   # -> light.set_color_sequence
    {vol.Required("duration"): vol.All(vol.Coerce(int), vol.Range(min=60, max=86400)),
     vol.Required("colors"): vol.All(cv.ensure_list, vol.Length(min=1, max=6)),
     vol.Optional("start_index"): vol.Coerce(int)},
    "async_set_color_sequence",
)

async def async_set_color_sequence(self, duration, colors, start_index=-1) -> None:
    """'setSequence/{duration}/{colors...}/{startIdx}' - startIdx -1 keeps the position."""
    # colors are separated by '/', hsv values themselves use ',' inside the parentheses
    cmd = "/".join(colors)
    self.hass.bus.async_fire(
        SENDDOMAIN,
        dict(uuid=self.uuidAction, value=f"setSequence/{int(duration)}/{cmd}/{int(start_index)}"),
    )

platform.async_register_entity_service(
    "set_daylight_type",   # -> light.set_daylight_type (since 15.1)
    {vol.Required("type"): vol.In([4, 5])},
    "async_set_daylight_type",
)
async def async_set_daylight_type(self, type_) -> None:
    """'daylighttype/{4|5}' - 4 direct, 5 indirect (Miniserver >= 15.1)."""
    self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value=f"daylighttype({int(type_)})"))
```
> Note from the spec: colors are **separated by `/`** within the command (the `,` only appears inside the `hsv(...)` values), and at most **6 colors** are allowed – e.g. `setSequence/300/hsv(0,100,100)/hsv(120,100,100)/-1`.

#### 3. `setFav` as service (V2)

```python
platform.async_register_entity_service(
    "set_favorite_color",   # -> light.set_favorite_color
    {vol.Required("index"): vol.All(vol.Coerce(int), vol.Range(min=0)),
     vol.Optional("color"): cv.string},   # without color = delete entry
    "async_set_favorite_color",
)

async def async_set_favorite_color(self, index, color=None) -> None:
    """'setFav/{idx}/{color}' - empty color removes the entry."""
    self.hass.bus.async_fire(
        SENDDOMAIN,
        dict(uuid=self.uuidAction, value=f"setFav/{int(index)}/{color or ''}"))
```

#### 4. Fallback fixes (Bugs 2 & 3)

```python
# TunableWhiteLight:
async def async_turn_on(self, **kwargs):
    if ATTR_COLOR_TEMP_KELVIN in kwargs:
        self._attr_color_temp_kelvin = kwargs[ATTR_COLOR_TEMP_KELVIN]
    if ATTR_BRIGHTNESS or ATTR_COLOR_TEMP_KELVIN in kwargs:
        # fallback if no state was received yet instead of None:
        _kelvin = self._attr_color_temp_kelvin or self._attr_min_color_temp_kelvin
        self.hass.bus.async_fire(
            SENDDOMAIN,
            dict(uuid=self.uuidAction,
                 value=f"temp({hass_to_lox(self._attr_brightness or 255):g},{_kelvin})"))
        return
    self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="setBrightness/100"))
    # instead of 'On' - the V2 spec has no on/off command

# RGBColorPicker (end of the elif chain):
elif ATTR_BRIGHTNESS in kwargs:
    if self._attr_color_mode == ColorMode.HS:
        ...  # as today
    elif self._attr_color_mode == ColorMode.COLOR_TEMP:
        ...  # as today
    else:
        # UNKNOWN: no color context -> pure brightness
        self.hass.bus.async_fire(
            SENDDOMAIN,
            dict(uuid=self.uuidAction,
                 value=f"setBrightness/{hass_to_lox(self._attr_brightness):g}"))
```

### Notes
- Real **Lumitech** colours arrive in the state as `temp(...)` too (per spec: `temp(100,4483)` = brightness/Kelvin, whereas V1 uses `lumitech(...)`) – the current `temp()` command is therefore correct for both `Rgb` and `Lumitech`; only the V1 string naming differs.
- `daylight`/`daylighttype` and the daylight sequence (type 2) are relevant for Lumitech/Leaf-style luminaires; the JSON-in-state parsing pairs with the Ventilation section's `controlInfo` note.
- The parent section `LightControllerV2` is still unresolved (section C) – the Subcontrol interface (naming `{controller}-{picker}`, devices, `min`/`max` master commands) belongs into that section, not here.
- The bound services under `light.` platform must be added in `services.yaml` + translations under "services" (3-layer pattern as established).

---

## Dimmer – Detail Analysis

Source: `LoxoneStructureFile.pdf` (section *Dimmer*, page 59), implementation: `custom_components/loxone/lights/dimmer.py` (`LoxoneDimmer`, `EIBDimmer`), setup in `custom_components/loxone/light.py` (subcontrols of `LightControllerV2` **plus** standalone `get_all(loxconfig, ["Dimmer", "EIBDimmer"])`).

### Occurrences in the real structure (`config_entry-loxone.json` / `LoxApp3.json`)
- **27** entries: 26 × `type: Dimmer` + 1 × `type: EIBDimmer` (mixture of `LightControllerV2` subcontrols and standalone blocks – both paths share the same entity classes)

### Spec facts (compact – the whole section is one page)
- **States:** `position` (current dimmer position), `min`/`max` – note: these are **live states**, not static details ("current min/max value"), `step`
- **Commands:** `on` (last known position), `off` (position 0), `{pos}` – raw position number as the command value; the Miniserver clamps to min/max itself
- **Details:** none documented for `Dimmer`. **`EIBDimmer` is not documented in the Structure File PDF at all** – it implicitly behaves like `Dimmer` (same states/commands); treat as "verify once against an EIB structure".

### Implemented
- Setup: both standalone and subcontrol path, `EIBDimmer` subclass with different device type + icon ✅
- `turn_on` with brightness → `{pos}` via `round(hass_to_lox(brightness))` (0–255 → 0–100) ✅ = the spec's raw position command
- `turn_on` without kwargs → `on` (last known position, spec) ✅; `turn_off` → `off` ✅
- Event handler: `position` mapped **through the live `min`/`max`** (`lox2hass_mapped`), plain conversion when min/max are still unknown ✅ – correctly handles the dynamic state semantics
- Deferral: entity stays `_attr_available = False` until min/max are known or an on/off is observed ✅
- Device grouping identical to the ColorPickerV2 pattern (subcontrol → parent `LightControllerV2` device) ✅

### Gaps / smaller findings

1. **`step` is captured but dead:** `self._step`/`self._step_uuid` receive values and nothing uses them. HA lights have no step contract; useful as an `extra_state_attributes` entry at most.
2. **No min/max/step visibility:** the (dynamic!) `min`/`max` values are only used internally – exposing them as attributes makes dimming behaviour explainable ("position 10 is the real floor").
- Leftover: `self._position = 0.0` is written once in `__init__` and never used again.

### Not implemented
- Essentially nothing spec-relevant is missing for `Dimmer` beyond the items above; this is the **best-covered** light subcontrol.

### Code examples (guidance for later sessions – do NOT copy into the repo code directory)

> All UUIDs below are generated example UUIDs, **not** taken from the real config.

**Example subcontrol entries (fictional, modelled on the real 27):**
```json
{
  "name": "Example Dimmer",
  "type": "Dimmer",
  "uuidAction": "21d73ecb-f825-416e-8b5a-90c6e3a71d64",
  "states": {
    "position": "32e84fdc-0936-427f-9c6b-a1d7f4b82e75",
    "min":      "43f960ed-1a47-4380-ad7c-b2e8a5c93f86",
    "max":      "540a71fe-2b58-4491-be8d-c3f9b6da4097",
    "step":     "651b820f-3c69-45a2-cf9e-d40ac7eb51a8"
  }
}
```

#### 1. Attributes for the live range

```python
# extra_state_attributes (already initialised in __init__, extend):
"min": self._min,      # live state - changes dynamically, unlike details
"max": self._max,
"step": self._step,
# optional dedupe: drop them while STATE_UNKNOWN to keep the state card clean
```

#### 2. Cleanup

```python
# remove: self._position = 0.0  (never read)
# either remove _step/_step_uuid or add the attribute as in example 1 - one of the two
```

### Notes
- The `EIBDimmer` subclass differs only in `type` string and icon; if it ever misbehaves, log a state dump of one EIB instance first – the spec gives no EIB-specific semantics to check against.
- `on` = "last known position" is a real difference from `ColorPickerV2` (where the analogous fallback had to be replaced by `setBrightness`); do not copy the Dimmer's `On` fallback over to the pickers.
- `EIBDimmer` is undocumented in the PDF; `EIB` hardware otherwise only appears as `LightControllerV2` subcontrols with UUID suffixes – check `docs/1700_Structure-File.txt` for them when doing the LightControllerV2 section.
- Worth keeping in mind for the `LightControllerV2` section: subcontrol dimmers + standalone dimmers appear on the same platform; the master subcontrols (`masterValue`/`masterColor` UUID suffixes) are deliberately skipped in setup (`light.py` "masterValue" filter) – documented there.

---

## AudioZoneV2 – Detail Analysis

Source: `LoxoneStructureFile.pdf` (section *AudioZoneV2*, pages 37–40), implementation: `custom_components/loxone/media_player.py` (`LoxoneAudioZoneV2`, lines ~109–194), setup via `get_all(loxconfig, "AudioZoneV2")`.

### Occurrences in the real structure (`config_entry-loxone.json` / `LoxApp3.json`)
- **No** `AudioZoneV2` instance present – spec-based analysis (Music Server zone not configured)

### Implemented
- Setup: entity as `MediaPlayerDeviceClass.SPEAKER` ✅
- States evaluated: **`volume`** (÷100 → `volume_level`) and **`playState`** (0 = stopped → `IDLE`, 1 = paused → `PAUSED`, 2 = playing → `PLAYING`, −1 unknown → `OFF`, unknown values → `IDLE` + debug log) ✅ – the mapping helper is defensively written (unknown values never crash the platform) ✅
- Commands: `play`, `pause`, `next`, `prev`, `volume/{0..100}`, `volUp`, `volDown` ✅ (all spec commands of the transport subset) ✅
- `audio_zone_stop_value()` = `pause`: the spec **has no `stop` command** – the mapped pause is the closest stop semantic; the workaround is explicitly documented in code ✅ (same bug class as the `stop_cover` heuristics, here done right)
- `supported_features`: optimistic constant (play/pause/next/prev/volume set+step/stop) ✅
- Defensive `_state_uuid` helper instead of direct `states[...]` indexing ✅

### Not implemented / only partially implemented

**States (not evaluated):**
- `serverState` (−5 rebooting, −2 not reachable, −1 unknown, 0 offline, 1 initializing, 2 online) / `clientState` (additionally −4 updating) – the natural source for `_attr_available` (currently always available)
- `power` (client power), `isLocked` (reset input status)
- `volumeStep`, `defaultVolume`, `maxVolume` (16.1), `alarmVolume`, `bellVolume`, `buzzerVolume`, `ttsVolume`
- `presenceFrom`/`presenceTo` (presence simulation window)
- `bluetooth` (on/off, since 15.0)

**Commands (not implemented):**
- `tts/{text}/{volume}` – Text-to-Speech announcement (volume optional) – the highest-practical-gap: an HA loves it as a service announcement
- `playZoneFav/{id}` – favourites in the zone
- `bluetooth/{1|0}` (since 15.0; returns an error if the parameter is logic-controlled), `resetbluetoothpairings`
- `presence/{on,off}`

**Details (not evaluated at all):**
- `server` (UUID of the Music Server), `playerid`, `clientType` (0 physical / 1 UPNP)
- `parameterConnections` – bitmask for logic-controlled parameters (Bluetooth, default/alarm/bell/buzzer/TTS volumes) → the corresponding commands return errors when the bit is set
- `validOutputs` – **FALSE = no audio output connected, player not working** → also availability
- `groupObjects`/`groupName`/`playerGroup` (15.0) – zone grouping, no HA `group` surface
- `volumeModes` bitmask (since 12.2) – **0 = Audioserver, 1 = external absolute value, 2 = external up/down pulses**: for mode 2, zones "the `volup`/`voldown` commands are to be sent instead of absolute values or volume step changes" → the current `async_set_volume_level` sends `volume/{abs}` unconditionally (**would be wrong for mode-2 zones**); the detail is not read at all
- `disableFeature` (Spotify/Airplay/BT/WLAN/equalizer), `speakerConfig` (stereo extension, master speakers, subwoofer..., BT supported bit), `presence` bitmask (15.3)

### Code examples (guidance for later sessions – do NOT copy into the repo code directory)

> All UUIDs below are generated example UUIDs, **not** taken from the real config (no real instance exists).

**Example instance (fictional, modelled on the spec):**
```json
{
  "name": "Example Audio Zone",
  "type": "AudioZoneV2",
  "uuidAction": "ab12c34d-e56f-47a8-09b0-c1d2e3f4a5b6",
  "details": {
    "server": "bc23d45e-f670-48b9-1ac1-d2e3f4a5b6c7",
    "playerid": 7,
    "clientType": 0,
    "validOutputs": true,
    "parameterConnections": 0,
    "volumeModes": 0,
    "disableFeature": 0,
    "speakerConfig": 14,
    "presence": 3
  },
  "states": {
    "serverState":     "cd34e56f-a781-49ca-a2d2-e3f4a5b6c7d8",
    "clientState":     "de45f670-b892-4adb-bce3-f4a5b6c7d8e9",
    "playState":       "ef56a781-c9a3-4bec-bdf4-a5b6c7d8e9f0",
    "power":           "f067b892-dab4-4cfd-ae05-b6c7d8e9f0a1",
    "volume":          "0178c9a3-ebc5-4d0e-af16-c7d8e9f0a1b2",
    "volumeStep":      "1289dab4-fcd6-4e1f-8027-d8e9f0a1b2c3",
    "defaultVolume":   "239aebc5-0de7-4f20-9138-e9f0a1b2c3d4",
    "maxVolume":       "34abfcd6-1ef8-4031-a249-f0a1b2c3d4e5",
    "bellVolume":      "45bcade7-2f09-4142-935a-01b2c3d4e5f6",
    "alarmVolume":     "46bcaedf-3019-4253-a46b-12c3d4e5f6a7",
    "buzzerVolume":    "57adbf10-4029-4364-957c-23d4e5f6a7b8",
    "ttsVolume":       "68bee021-513a-4475-a68d-34e5f6a7b8c9",
    "isLocked":        "79cf9132-624b-4586-f79e-45f6a7b8c9d0",
    "presenceFrom":    "8adfa243-735c-4697-b8af-56a7b8c9d0e1",
    "presenceTo":      "9bf1b354-846d-47a8-89b0-67b8c9d0e1f2",
    "bluetooth":       "af2fc465-957e-48b9-aac1-78c9d0e1f2a3"
  }
}
```

#### 1. Availability from `serverState`/`clientState`/`validOutputs`

```python
SERVER_STATES_AVAILABLE = {2}          # online
CLIENT_STATES_AVAILABLE = {2}

@property
def available(self) -> bool:
    outputs_ok = self.details.get("validOutputs", True) is not False
    server = self._state_by_uuid("serverState")
    client = self._state_by_uuid("clientState")
    if server is None and client is None:
        return True                    # no data yet - keep today's behaviour
    reachable = False
    if server is not None:
        reachable |= server in SERVER_STATES_AVAILABLE
    if client is not None:
        reachable |= client in CLIENT_STATES_AVAILABLE
    return outputs_ok and reachable
```
> Until the first event the entity must not become unavailable (today's behaviour); log the state names only on change.

#### 2. `tts` + `playZoneFav` + presence/bluetooth as entity services

**(a) registration (media_player platform):**

```python
platform.async_register_entity_service(
    "say",    # -> media_player.say
    {vol.Required("message"): cv.string,
     vol.Optional("volume"): vol.All(vol.Coerce(int), vol.Range(min=0, max=100))},
    "async_audio_zone_say",
)
platform.async_register_entity_service(
    "play_zone_fav",    # -> media_player.play_zone_fav
    {vol.Required("id"): vol.Coerce(int)},
    "async_audio_zone_play_zone_fav",
)
platform.async_register_entity_service(
    "set_presence",    # -> media_player.set_presence
    {vol.Required("enabled"): cv.boolean},
    "async_audio_zone_set_presence",
)
platform.async_register_entity_service(
    "reset_bluetooth_pairings",    # -> media_player.reset_bluetooth_pairings
    {},
    "async_audio_zone_reset_bluetooth_pairings",
)
```

**(b) methods (incl. the `parameterConnections` guard):**

```python
TTS_PARAM_BIT = 0x40   # parameterConnections Bit 7 = TTS (see the bit list in the spec)

async def async_audio_zone_say(self, message, volume=None) -> None:
    """Loxone 'tts/{text}/{volume}' - Text-to-Speech announcement."""
    if int(self.details.get("parameterConnections", 0)) & TTS_PARAM_BIT:
        _LOGGER.debug("AudioZoneV2 %s: TTS volume locked by logic", self.name)
    # '/' separates command, text and volume - replace slashes in the message
    value = f"tts/{message.replace('/', ' ')}"
    if volume is not None:
        value = f"{value}/{int(volume)}"
    self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value=value))

async def async_audio_zone_play_zone_fav(self, fav_id) -> None:
    self.hass.bus.async_fire(
        SENDDOMAIN, dict(uuid=self.uuidAction, value=f"playZoneFav/{int(fav_id)}"))

async def async_audio_zone_set_presence(self, enabled) -> None:
    self.hass.bus.async_fire(
        SENDDOMAIN, dict(uuid=self.uuidAction,
                         value=f"presence/{'on' if enabled else 'off'}"))

async def async_audio_zone_reset_bluetooth_pairings(self) -> None:
    self.hass.bus.async_fire(
        SENDDOMAIN, dict(uuid=self.uuidAction, value="resetbluetoothpairings"))
```

**(c) `volumeModes` guard on the volume path (the real correctness gap):**

```python
VOLUME_MODE_AUDIOSERVER = 0            # absolute volume/{v} allowed
VOLUME_MODE_EXT_ABSOLUTE_VALUE = 1     # absolute allowed (external value)
VOLUME_MODE_EXT_UP_DOWN = 2            # ONLY volUp/volDown!

async def async_set_volume_level(self, volume: float) -> None:
    mode = int(self.details.get("volumeModes", VOLUME_MODE_AUDIOSERVER))
    if mode == VOLUME_MODE_EXT_UP_DOWN:
        current = int((self._volume or 0) * 100)   # extrapolate from volume_level
        target = int(volume * 100)
        step = int(self._state_by_uuid("volumeStep") or 10)
        cmd_fn = "volUp" if target > current else "volDown"
        for _ in range(min(abs(target - current) // step, 100)):   # hard cap against runaway
            self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value=cmd_fn))
        return
    self.hass.bus.async_fire(
        SENDDOMAIN, dict(uuid=self.uuidAction, value=f"volume/{int(volume * 100)}"))
```
> Verify empirically on the first real zone what a mode-2 zone does when it nevertheless receives `volume/{abs}` (silently ignored vs. error).

#### 3. Attributes (server/client states, volumes, presence simulation)

```python
SERVER_CLIENT_STATES = {-5: "rebooting", -4: "updating", -2: "not reachable",
                        -1: "unknown", 0: "offline", 1: "initializing", 2: "online"}
# extra_state_attributes:
"server_state": SERVER_CLIENT_STATES.get(self._state_by_uuid("serverState")),
"client_state": SERVER_CLIENT_STATES.get(self._state_by_uuid("clientState")),
"power": bool(self._state_by_uuid("power")),
"volume_step": self._state_by_uuid("volumeStep"),
"default_volume": self._state_by_uuid("defaultVolume"),
"max_volume": self._state_by_uuid("maxVolume"),
"alarm_volume": self._state_by_uuid("alarmVolume"),
"bell_volume": self._state_by_uuid("bellVolume"),
"buzzer_volume": self._state_by_uuid("buzzerVolume"),
"tts_volume": self._state_by_uuid("ttsVolume"),
"bluetooth": bool(self._state_by_uuid("bluetooth")),
"is_locked": bool(self._state_by_uuid("isLocked")),
"presence_from": self._state_by_uuid("presenceFrom"),   # simulated timer, unit as with Daytimer - see spec "Presence simulation"
"presence_to": self._state_by_uuid("presenceTo"),
"playerid": self.details.get("playerid"),               # ID within the music server
"client_type": {0: "physically connected", 1: "UPNP"}.get(self.details.get("clientType")),
"speaker_config": self._speaker_config_names(),         # bit names spec. speakerConfig
"member_of_group": self.details.get("groupName"),       # only when in a group
"music_server": self.details.get("server"),
```

### Notes
- The spec says "See section on Loxone Music Server" – **such a section does not exist in the PDF** (17.0); the Music Server control type itself is apparently only documented for `LoxoneMusicServer` config items (not analysed – not implemented in the integration either).
- HA `group` support (media player groups) could be built cleanly via `groupObjects`/`playerGroup` – but without a real, grouped zone to test against, this falls under the "verify empirically" rule.
- `pause` vs the spec's capital `Pause` in the command list: the code sends lowercase `pause` and works - the spec capitalisation is a PDF artefact, do not "fix" the code.
- The `stop → pause` workaround (see implemented) fits the Zone semantics: without stop command nothing else remains; document as intended behaviour, do not change silently.
- Services must be registered with the 3-layer pattern (entity registration + services.yaml + translations). `media_player.say` does not exist in HA core – the name is free; keep the wording consistent with the Loxone config UI ("announcement").

---

## Intercom / IntercomV2 – Detail Analysis

Source: `LoxoneStructureFile.pdf` (sections *Intercom*, pages 81–83, and *IntercomV2*, pages 83–85), implementation: only the **Intercom** config type in `custom_components/loxone/switch.py` (`LoxoneIntercomSubControl`, lines ~266–295; setup loop lines ~64–76).

### Occurrences in the real structure (`config_entry-loxone.json` / `LoxApp3.json`)
- **No** `Intercom` and **no** `IntercomV2` instance present – spec-based analysis

### Spec facts

**Intercom (Door Controller, pages 81–83):**
- Details: `deviceType` (0 = Custom, 1 = Loxone Intercom, 2 = Intercom XL), `lastBellEventImages` (does the Miniserver store bell-event images?), `showBellImage`; `videoInfo`/`audioInfo` are **empty objects for legacy reasons** – their content moved into **securedDetails** in 8.1
- **SecuredDetails (sensitive!):** `videoInfo` with `alertImage`, `streamUrl` (path to mjpg stream or jpg; `remoteConnect`/`cloudDNS` placeholders must be replaced with the Miniserver IP resp. `https://{adoptedip}.{snr}.dyndns.loxonecloud.com:{port}`), `user`, `pass`; `audioInfo` with sip `host`/`user`/`pass`
- States: `bell` (0/1), `lastBellEvents` (pipe-separated `YYYYMMDDHHMMSS` timestamps– images via the web service `camimage/{uuidAction}/{timestamp}`), `version` (firmware text, Intercoms only), `lastBellTimestamp` (same format, since 12.2.9.14)
- Command: `answer` (deactivates the bell)
- **Sub-controls: "0-3 Outputs of type Pushbutton"** – since 8.0 they handle a `pulse` command (ignored in earlier versions)

**IntercomV2 (new config type `Intercom`, pages 83–85):**
- Details: `deviceType` (0 = Custom, 1 = Intercom), `serialNo`, `deviceUuid`, `deviceName`, `optionsFramerate`/`optionsResolution` (id/name pairs for the video webservices), `trustAddress`/`trustMember` (12.4 – connect to the intercom directly instead of the Miniserver)
- States: `bell`, `address` (resolved IP), `answers`, `muted`, `deviceState` (0 unknown/1 ok/2 rebooting/3 initializing), `videoSettingsIntern`/`videoSettingsExtern` (4-byte pairs: framerate/resolution)
- Commands: `answer`, `playTts/{idx}`, `mute/{0|1}`, `setAnswers/{a0}/{a1}/...` (no empty answer in the middle), `setallvideosettings/{fr int}/{res int}/{fr ext}/{res ext}`, `setvideosettings/{int 0|1}/{fr}/{res}`, `setframerate/{...}`, `setresolution/{...}`

### Implemented
- Setup: for every `Intercom` block, its **subControls** are turned into `LoxoneIntercomSubControl` switch entities (prefix `{Intercom name} - {sub name}`) ✅
- `turn_on` → `on` (optimistic, guarded with `if not self._attr_is_on`) ✅ (pulse semantics per spec since 8.0)
- Own device per subcontrol (`IntercomSubControl` device) ✅

### Not implemented / only partially implemented

**Everything on the parent block – the doorbell itself:**
- State `bell` (0/1 ringing) – **no binary_sensor/doorentry; the actual doorbell event is invisible**
- State `lastBellEvents`/`lastBellTimestamp` – missed-bell history, no exposure
- State `version` – no attribute
- Command `answer` – never sent; there is no way to tell the door to stop ringing
- Detail `deviceType` (Intercom vs. XL vs. Custom) – not evaluated
- **securedDetails** (streamUrl/user/pass/audio sip) – no camera/pipeline use at all; on purpose keep it out of `extra_state_attributes` (credentials!)
- Web service `camimage/{uuidAction}/{timestamp}` for the recorded images

**IntercomV2 – not implemented at all** (config type not in the `get_all` list of `switch.py`): `bell`/`muted`/`deviceState`/`answers` states, `playTts`, `mute`, `setAnswers`, all video-settings commands, trust member connection.

### Bug/robustness findings in the code

1. **Direct indexing in `extra_state_attributes`:** `self.states["active"]` crashes the whole subcontrol when the structure omits `active` (the same bug class as the fixed direct `states[...]` accesses elsewhere). The parent class (`LoxoneSwitch`) presumably guards nothing here.
2. **The subcontrol `turn_on` state machine is optimistic in code:** `self._attr_is_on = True` is set in code and never validated by an event. Since the suboutputs are pulse semantics anyway, `is_on` should return to `False` after the pulse – as written, it stays `"on"` if no event ever arrives.

### Code examples (guidance for later sessions – do NOT copy into the repo code directory)

> All UUIDs below are generated example UUIDs, **not** taken from the real config (no real instance exists).

**Example parent + subcontrol (fictional, modelled on the spec):**
```json
{
  "name": "Example Door Controller",
  "type": "Intercom",
  "uuidAction": "b12a3e4d-f567-48ab-c9d0-e1f2a3b4c5d6",
  "details": {"deviceType": 1, "lastBellEventImages": true, "showBellImage": false},
  "states": {
    "bell":               "c23b4f5e-a678-49bc-d0e1-f2a3b4c5d6e7",
    "lastBellEvents":     "d34c5a6f-b789-4acd-e1f2-a3b4c5d6e7f8",
    "lastBellTimestamp":  "e45d6b70-c89a-4bde-f2a3-b4c5d6e7f8a9",
    "version":            "f56e7c81-d9ab-4cef-a3b4-c5d6e7f8a9b0"
  }
}
```
```json
{
  "name": "Open Door",
  "type": "Intercom Output 0",
  "uuidAction": "a1b2c3d4-e5f6-4a7b-8c9d-0e1f2a3b4c5d",
  "states": {"active": "b2c3d4e5-f6a7-4b8c-9d0e-1f2a3b4c5d6e"}
}
```

#### 1. Doorbell binary sensor + `answer`

**(a) new binary_sensor entity for the bell (parent device):**

```python
class LoxoneIntercomBell(LoxoneEntity, BinarySensorEntity):
    """The parent Intercom block's bell state - the actual doorbell."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self._bell_uuid = self.states.get("bell")
        self._attr_device_class = BinarySensorDeviceClass.SOUND   # closest match for "ringing"
        self._attr_device_info = get_or_create_device(
            self.uuidAction, self.name, "Intercom", self.room)

    async def event_handler(self, event):
        if self._bell_uuid in event.data:
            self._attr_is_on = bool(int(event.data[self._bell_uuid]))
            self.async_schedule_update_ha_state()

    @property
    def extra_state_attributes(self):
        return {
            "last_bell_events": self.parent_state("lastBellEvents"),  # pipe-separated YYYYMMDDHHMMSS
            "last_bell_timestamp": self.parent_state("lastBellTimestamp"),
            "device_type": {0: "Custom", 1: "Intercom", 2: "Intercom XL"}.get(
                self.details.get("deviceType")),
            "firmware_version": self.parent_state("version"),
        }

    async def async_answer(self) -> None:
        """Loxone 'answer' - deactivate the bell (never auto!)."""
        self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="answer"))
```

**(b) setup hook in `binary_sensor.py` or `switch.py`:**

```python
for intercom in get_all(loxconfig, ["Intercom", "IntercomV2"]):
    intercom = add_room_and_cat_to_value_values(loxconfig, intercom)
    intercom.update({"async_add_devices": async_add_entities, "config_entry": config_entry})
    entities.append(LoxoneIntercomBell(**intercom))
```

#### 2. Subcontrol fixes (robustness + pulse)

```python
# 1) no crash on missing 'active':
"state_uuid": self.states.get("active"),

# 2) pulse semantics - optimistic is_on must be reset:
def turn_on(self, **kwargs):
    self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="pulse"))
    self.hass.bus.fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="on"))   # <= 8.0 fallback? verify Miniserver version first
    self.schedule_update_ha_state()
    # since 8.0 'pulse' is sufficient; 'on' would be redundant - keep one, verify against real 17.x
```
> Better: verify once which command the suboutput really accepts with a real Intercom (old Miniserver vs. >= 8.0), then choose exactly one command. For the HA-pulse only the result counts.

#### 3. `lastBellEvents` parsing + the `camimage` web service

```python
BELL_EVENTS_SEPERATOR = "|"

def _parse_bell_events(raw: str | None) -> list[str]:
    """'20151001074904|20151001075008' -> ['20151001074904', ...]."""
    if not raw:
        return []
    return [ts for ts in raw.split(BELL_EVENTS_SEPERATOR) if ts.strip()]

# image URL for the media pipeline (web service; Miniserver-auth happens via a shared session):
def bell_image_url(intercom_uuid: str, timestamp: str) -> str:
    return f"camimage/{intercom_uuid}/{timestamp}"

# Optional: sort newest at the front and expose via attribute:
"bell_events": list(reversed(_parse_bell_events(...))),
```

#### 4. IntercomV2 commands as services (only if a V2 exists! no instance - spec phase)

```python
platform.async_register_entity_service(
    "play_answer",          # -> switch.play_answer (or binary_sensor)
    {vol.Required("idx"): vol.Coerce(int)},
    "async_play_answer",
)
platform.async_register_entity_service(
    "set_mute",             # -> switch.set_mute
    {vol.Required("muted"): cv.boolean},
    "async_set_mute",
)
platform.async_register_entity_service(
    "set_answers",          # -> switch.set_answers
    {vol.Required("answers"): vol.All(cv.ensure_list, [cv.string], vol.Length(min=1))},
    "async_set_answers",
)

async def async_play_answer(self, idx) -> None:
    """'playTts/{idx}' - plays answer idx."""
    self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value=f"playTts/{int(idx)}"))

async def async_set_mute(self, muted) -> None:
    self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value=f"mute/{1 if muted else 0}"))

async def async_set_answers(self, answers) -> None:
    """'setAnswers/{a0}/{a1}/...' - no empty answer in between!"""
    cleaned = "/".join(a.strip() for a in answers if a and a.strip())
    self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value=f"setAnswers/{cleaned}"))
```

### Notes
- **The `answer` command and the `bell` state are the two essentials of an intercom** – currently both invisible. When the first real one comes: binary sensor first, then answer service.
- **securedDetails must not end up in attributes/logs** (streamUrl contains `user`/`pass` and audio sip credentials). Attribute exposure only for Parent states, never for securedDetails.
- The `camimage`/`streamUrl` webservices need the Miniserver session (with the dark `remoteConnect`/`cloudDNS` replacement rules). The rules are security-relevant - only `https` in remoteConnect case (spec).
- For the V1's `lastBellEvents` + the V2 `answers` we would have a "missed-bells"/"messages" presentation; content only in attributes, not as extra entities - keep the platform surface small.
- Services must be registered with the 3-layer pattern (entity registration + services.yaml + translations). Since no instance exists, only implement IntercomV2 when a test instance exists.

---

## LightControllerV2 – Detail Analysis

Source: `LoxoneStructureFile.pdf` (section *LightControllerV2*, pages 95–98), implementation: `custom_components/loxone/lights/lightcontroller.py` (`LoxoneLightControllerV2`), setup in `light.py` (subcontrol collection incl. the `masterValue`/`masterColor` skip filter), cross-reference: `light.py`/`switch.py` for subcontrol entities (see the Dimmer/ColorPickerV2/Switch sections).

### Occurrences in the real structure (`config_entry-loxone.json` / `LoxApp3.json`)
- **15** `LightControllerV2` instances – by far the largest block
- **54** light-circuit subcontrols (UUID suffix `/AI1..`-style) plus one `masterValue` per controller (details key `masterValue` → `{uuid}/masterValue`, subControls key `"{uuid}/masterValue"`) – the code's `"masterValue" in uuid` detection works with the real format ✅
- **9 of 15** have a `masterColor` (exactly the ones with color picker subcontrols)
- `favoriteMoods` state present on all 15; moods/values themselves live at runtime (not in the structure file) → the magic numbers `99`/`778` are **runtime conventions of this installation**, see bug 3

### Spec facts (pages 95–98)
- **Details:** `masterValue`, `masterColor` (UUID of the master rgb)
- **States:** `activeMoods` (JSON array of mood ids), `moodList` (JSON array of `{name, shortName, id, t5, static, used}` – `used` bitmask: 1 movement, 2 T5, 4 alarm clock, 8 P input), `favoriteMoods` (`[ID1,ID12,...]`), `additionalMoods`, `circuitNames` (11.3.1.26, JSON key/value for dynamic subcontrol names), `daylightConfig` (13.0: from/until minutes since midnight, mode 0 sunrise/sunset or 1 custom, type per circuit 4 direct/5 indirect), `presence` (bitmask: Bit0 DisP input, Bit1 App setting, Bit2 input connected – "allowed when both bits are active")
- **Commands:** mood playback `changeTo/{moodId}` (0 = off always), `addMood/{id}`, `removeMood/{id}`, `plus`/`minus` (next/previous mood); mood maintenance `moveFavoriteMood`, `moveAdditionalMood`, `moveMood`, `addToFavoriteMood`, `removeFromFavoriteMood`, `learn/{id}/{name}` (also creates/renames; ids < 8 linked to T5), `delete/{id}`, `setmoodid`, `setmoodname`, `setmoodshortname` (12.4.2.24); circuit maintenance `setcircuitnames/{json}`, `setName/{name}` (subcontrol, 11.3.1.26); lighting `setdaylightconfig/{json}`, `presence/{on,off}`
- **Subcontrols:** one per light circuit, types Dimmer (master brightness), ColorPickerV2 (master color), Switch

### Implemented
- **Moods as HA effects:** `effect_list` from `moodList` names, `effect` = the single active mood; `got_effect` sends `changeTo/{id}` and mixes further selections via `addMood/{id}` ("Mood A, Mood B" → changeTo + addMood) ✅
- `turn_off` → `changeTo/0` (spec: 0 is always off) ✅
- Master brightness: `async_turn_on` with `ATTR_BRIGHTNESS` → raw position to the **masterValue subcontrol UUID** with the min/max-mapped event readback (same mechanics as the Dimmer) ✅
- JSON states parsed with `parse_lox_json` (`activeMoods`, `moodList`, `additionalMoods`) – deliberately defensive, replaces the historic `eval` ✅
- Availability deferral until `is_on` or master min/max known ✅
- Attributes: `selected_scene`, `selected_scenes`, `device_type`, `subcontrols` (name/type map after the master skip) ✅

### Bug findings in the code

1. **Unchecked direct state indexing in `event_handler`** (`self.states["activeMoods"]`, `self.states["moodList"]`, `self.states["additionalMoods"]` in conditions and the `mood_list_uuid` property) – **fixed** (commit `64ad11d`, systematic `.get()` hardening across platforms).
2. **`turn_on` without kwargs and while already on: silent no-op** – **fixed** in `e43301f`: `changeTo/99` (runtime convention, not in the spec) removed. Plain turn-on from off → `changeTo/{first mood id}` from the mood list (fallback `plus`); while on, plain turn-on is a documented no-op (no mood/brightess stealing). Also removed the dead `_attr_state`-based check (the block has no simple value state per spec). **Update `1b30a52` (#539):** the `changeTo/{first mood id}` replacement left controllers dark in the field; plain turn-on from off sends `changeTo/99` again. 99 is Loxone's predefined "All on" mood (Lighting Controller documentation), not a runtime convention of one installation. The no-op while on stays.
3. **`[778]` hardcode in `is_on`:** **fixed** in `e43301f` and **refined** by the manual-mode finding (see 6).
4. **`_attr_state` maze:** `event_handler` writes the event value under `event.data[self.uuidAction]` into `_attr_state` – but the spec lists **no simple value state for the block**; per HA, `LightEntity.state` derives from `is_on`. **Partially fixed** in `e43301f`: the dead event-value write is replaced by a `_LOGGER.debug("unexpected own-uuid event...")` guard (example 1) – whether such an event ever occurs on a real Miniserver is now observable in debug logs (verify empirically).
6. **Manual mode (verified in the live log):** moving the master slider in HA or in the app clears `activeMoods` to `[]` while the circuits stay lit ("Stimmung Manuell"). The first `is_on` logic read `[]` as off, which switched the entity off while the lights were on. Observed values: `[778]` = static mood "Aus" (off), a real mood id = on, `[]` = manual mode (on, follows the master value), `activeMoodsNum` `-1` = no mood active. Fixed in `e43301f` via `_update_is_on()`: any mood other than `0`/`778` → on; `[]` → on iff master > 0; `[778]` → off. Tests: `tests/test_light_commands.py`.
   **Follow-ups:** `466ea0e` moved the off ids into `OFF_MOOD_IDS = (0, 778)` (only `0` is spec-defined, `778` is installation-observed) and makes plain turn-on skip off moods. `b16204a` (#536, in 0.10.3): a controller **without a master dimmer** has no master value, so a push button that put it into the manual mood showed it as off. `_manual_mode_is_on()` now tracks the circuit subcontrols (Switch `active`, Dimmer `position`), falls back to the master position, and to *on* otherwise.
   Also verified in the same log: HA → Miniserver direction works (`jdev/sps/io/{uuid}/masterValue/57` → Code 200).
5. Dead/small pieces: `self._uuid_dict` unused; `device_class` property returns the type string (not a valid LightDeviceClass); the string comparison `!= "unknown"` instead of the imported `STATE_UNKNOWN`. – **open** (cosmetic/benign).

### Not implemented / only partially implemented

**States:**
- `favoriteMoods` – parsed from nowhere (state UUID exists on all 15!) – no favorite sorting in the effect list
- `additionalMoods` – parsed in `_additional_moodlist`, **never used**
- `circuitNames` – no dynamic subcontrol renaming (setup uses the static names)
- `daylightConfig` – no exposure
- `presence` – **implemented cross-reference:** `LoxoneLightPresenceSwitch` in `switch.py` sends `uuidAction + "/presence"` with `on/off` and reads the state via bitmask `& 2` (= Bit1 "App setting"). Double-check whether the Bit semantics truly match ("allowed when both bits active" vs. read of only Bit1 → possible mismatch, verify empirically)

**Commands (mood maintenance zone):** `removeMood`, `moveFavoriteMood`, `moveAdditionalMood`, `moveMood`, `addToFavoriteMood`, `removeFromFavoriteMood`, `learn`, `delete`, `setmoodid`, `setmoodname`, `setmoodshortname`, `setcircuitnames`, `setName`, `setdaylightconfig` – only `changeTo`, `addMood`, `plus` (as fallback) are active today.

### Code examples (guidance for later sessions – do NOT copy into the repo code directory)

> All UUIDs below are generated example UUIDs, **not** taken from the real config.

**Example instance (fictional, modelled on the real 15):**
```json
{
  "name": "Example Lighting Controller",
  "type": "LightControllerV2",
  "uuidAction": "c6d7e8f9-0a1b-4c2d-9e3f-5a6b7c8d9e0f",
  "details": {
    "masterValue": "c6d7e8f9-0a1b-4c2d-9e3f-5a6b7c8d9e0f/masterValue",
    "masterColor": "c6d7e8f9-0a1b-4c2d-9e3f-5a6b7c8d9e0f/masterColor"
  },
  "states": {
    "activeMoods":     "d7e8f9a0-1b2c-4d3e-af40-6b7c8d9e0f1a",
    "moodList":        "e8f9a0b1-2c3d-4e4f-b051-7c8d9e0f1a2b",
    "favoriteMoods":   "f9a0b1c2-3d4e-4f5a-8162-8d9e0f1a2b3c",
    "additionalMoods": "0ab1c2d3-4e5f-406b-a973-9e0f1a2b3c4d",
    "circuitNames":    "1bc2d3e4-5f60-417c-ba84-af0f1a2b3c4d5e",
    "daylightConfig":  "2cd3e4f5-6071-428d-ab95-b01a2b3c4d5e6f",
    "presence":        "3de4f5a6-7182-439e-bca6-c12b3c4d5e6f70"
  },
  "subControls": {
    "1da2b3c4-5e6f-4a7b-8c9d-0e1f2a3b4c5/AI1": {"name": "Kitchen", "type": "Dimmer"},
    "1da2b3c4-5e6f-4a7b-8c9d-0e1f2a3b4c5/AI2": {"name": "Lounge", "type": "ColorPickerV2"},
    "1da2b3c4-5e6f-4a7b-8c9d-0e1f2a3b4c5/masterValue": {"name": "masterValue", "type": "Dimmer"},
    "1da2b3c4-5e6f-4a7b-8c9d-0e1f2a3b4c5/masterColor": {"name": "masterColor", "type": "ColorPickerV2"}
  }
}
```

#### 1. Bug-friendly event handler + correct turn-off-side behaviour (Bugs 1–4)

```python
async def event_handler(self, event):
    request_update = False
    states = self.states or {}

    for state_key, attr in (("activeMoods", None), ("moodList", None),
                            ("additionalMoods", None)):
        uuid = states.get(state_key)
        if not uuid or uuid not in event.data:
            continue
        parsed = self._parse_json_state(state_key, event.data)
        ...
    # no more self.states[key] direct indexing; additionally a debug guard,
    # whether an event with its own uuid really occurs (Bug 4):
    if self.uuidAction in event.data:
        _LOGGER.debug("LightControllerV2: unexpected own-uuid event %r",
                      event.data[self.uuidAction])
```

```python
# is_on without magic number: take the off-id from the mood list if it can be
# safely identified; otherwise as a temporary consideration 'all off = no active mood'
@property
def is_on(self) -> bool | None:
    if not self._active_moods:
        return False            # undefined-off-mood case
    return True                 # superseded: see bug finding 6 and _update_is_on() in lightcontroller.py
```

#### 2. `favoriteMoods` sorted effect list + attributes for the remaining states

```python
@property
def effect_list(self) -> list[str]:
    # Favorites first (spec order), then the additional ones
    order = self._favorite_moods + [mid for mid in self._additional_moodlist
                                    if mid not in self._favorite_moods]
    return [self.get_moodname_by_id(mid) for mid in order
            if self.get_moodname_by_id(mid) is not None] or [m.get("name") for m in self._moodlist]

# extra_state_attributes:
"favorite_moods": [self.get_moodname_by_id(m) for m in self._favorite_moods],
"additional_moods": [self.get_moodname_by_id(m) for m in self._additional_moodlist],
"daylight_config": self._parse_json_state("daylightConfig", ...) if known,   # 13.0
"circuit_names": ...,  # JSON key/value 11.3.1.26
"mood_usages": [m.get("used") for m in self._moodlist],  # bitmask: 1 movement, 2 T5, 4 alarm clock, 8 P input
```

#### 3. Mood maintenance as entity services (the maintenance command set)

```python
MOOD_ACTIONS = {
    "light_add_mood":        lambda m, i="": f"addMood/{m}",
    "light_remove_mood":     lambda m, i="": f"removeMood/{m}",
}
# Registration on the light platform:
platform.async_register_entity_service(
    "light_learn_mood",       # -> light.light_learn_mood (learn = create/override/rename)
    {vol.Optional("mood_id"): vol.Coerce(int),
     vol.Required("name"): cv.string},
    "async_light_learn_mood",
)
platform.async_register_entity_service(
    "light_delete_mood",      # -> light.light_delete_mood
    {vol.Required("mood_id"): vol.Coerce(int)},
    "async_light_delete_mood",
)
platform.async_register_entity_service(
    "light_set_circuit_name", # -> light.light_set_circuit_name (11.3.1.26)
    {vol.Required("circuit_id"): cv.string,
     vol.Required("name"): cv.string},
    "async_light_set_circuit_name",
)

async def async_light_learn_mood(self, mood_id, name) -> None:
    """'learn/{id}/{name}' - moodIds < 8 are bound to the T5 input!"""
    self.hass.bus.async_fire(
        SENDDOMAIN, dict(uuid=self.uuidAction, value=f"learn/{int(mood_id)}/{name}"))

async def async_light_delete_mood(self, mood_id) -> None:
    self.hass.bus.async_fire(
        SENDDOMAIN, dict(uuid=self.uuidAction, value=f"delete/{int(mood_id)}"))

async def async_light_set_circuit_name(self, circuit_id, name) -> None:
    """More general: setcircuitnames takes multiple key/value pairs."""
    self.hass.bus.async_fire(
        SENDDOMAIN,
        dict(uuid=self.uuidAction,
             value=f"setcircuitnames/{json.dumps({circuit_id: name})}"))
```
> Restrict: with 15 real controllers, mood IDs < 8 are T5-bound uniformly (!) – `learn` with new ids only in the range without T5 logic; the `used` bitmask from moodList is available for the assessment.

#### 4. `setdaylightconfig` and presence as attribute mirror

```python
def _daylight_config(self):
    """daylightConfig: {from/until: minutes since midnight, mode: 0 sunrise/sunset|1 custom,
    type: {circuit: 4|5}} - only circuits that support daylight are included."""
    uuid = (self.states or {}).get("daylightConfig")
    return None if not uuid else self._attributes.get(uuid)

# presence: not a new service - see cross-reference in the notes (LoxoneLightPresenceSwitch);
# double-check Bit semantics (Bit0 DisP + Bit1 App - "both active" vs. reading of only Bit1).
```

### Notes
- Good news explicitly: **effect mapping (changeTo/addMood/plus/minus) matches the spec correctly**; the mood list of the real installation also comes correctly via state events (the JSON states arrive as with the moods in `event.data` keys).
- The **`masterValue`/`masterColor` keys** in details and subControls (format `{uuid}/masterValue`) match the code's detection – already verified against 15 real blocks.
- The magic number `99` is **not in the spec** and is removed. `778` is confirmed on this installation as the static "Aus" mood (`activeMoods` `[778]` when off); the empty list in manual mode is handled as described in bug finding 6.
- `plus`/`minus` cycle through the moods and have no direct HA turn equivalent – leave cycle switching to the `got_effect` fallback rather than inventing semantics for it.
- Mood ids < 8 = T5 binding was a limitation in the spec at learn; list the installed "T5 moods" in `mood_usages` at the light so that no one accidentally overwrites them.
- `setdaylightconfig` modulates the daylight lighting per circuit *and* time-of-day config; correct behaviour belongs strongly to the daylight strategy of type 4/5 in the ColorPickerV2 (see section above).
- The subcontrol entities are completely covered by the sections Dimmer / ColorPickerV2 / Switch – create no duplication here.
- The setup skip filter (`sub_control_uuid.find("masterValue") > -1 or .find("masterColor") > 1`) is brittle, but does its job with the real UUID format. When restructuring: use the `*masterValue`/`*masterColor` suffix in details instead.

---

## WindowMonitor – Detail Analysis

Source: `docs/1700_Structure-File.txt` (section *WindowMonitor* – "Window- and Door Monitor", page 141 f.), implementation: `custom_components/loxone/window_monitor.py`, wired into `binary_sensor.py` and `sensor.py`. Issue #524; commits `ba943f6`, `346e872`, `579b789`, `28ad74c`.

### Spec facts
- Detail `windows`: array of `{uuid, name, room, installPlace}`. The array index is the position of that contact in `windowStates`. `uuid` is the control to navigate to ("fallback when control cannot be serialized"); `installPlace` since V12.0.
- State `windowStates`: one text, comma-separated, one integer bitmask per contact: none = unknown/offline, `1` closed, `2` tilted, `4` open, `8` locked, `16` unlocked.
- States `numOpen`, `numClosed`, `numTilted`, `numOffline`, `numLocked`, `numUnlocked`: each contact is counted once, in its "worst" state (an unlocked, closed door counts as unlocked).
- **No commands** – the block is read-only.

### Implemented
- `parse_window_states` / `WindowStatesFeed`: one decode of the text state per monitor, fanned out to the contact entities ✅
- Per contact, deduplicated by uuid across room and central monitors:
  - `LoxoneWindowContactSensor` (binary sensor, device class window; tilted counts as open; attribute `position`) ✅
  - `LoxoneWindowPositionSensor` (enum sensor `closed` / `tilted` / `open` / `locked` / `unlocked`) ✅ – since `346e872` the lock bits live here instead of a separate lazily created lock binary sensor
- `LoxoneWindowMonitorCountSensor` for the `num*` states (measurement; only Open and Tilted enabled by default) ✅
- Entities sit in the contact's own room; offline contacts and contacts without a value are unavailable ✅
- Unique ids are suffixed (`-window`, `-state`) because a contact uuid can already be a control with its own entity; motorised `Window`/`Gate`/`Jalousie` contacts stay covers (`COVER_CONTROL_TYPES`) ✅
- Icons follow the effective device class: window tilted/locked icons, `mdi:door-closed-lock` for a contact switched to "Show as door" (`579b789`) ✅
- A contact that is also a control of its own shares that control's device without overwriting its model (`28ad74c`) ✅
- Setup errors are caught per platform ("Skipping WindowMonitor controls") ✅

### Not implemented / open
- `installPlace` is not used for naming or as an attribute.
- The count sensors do not state the "worst state" counting rule; `numClosed` undercounts closed-but-unlocked doors by design of the block.
- `8`/`16` can combine with `1`/`2`/`4` in one value; the enum reports a single state – keep the precedence in `window_state()` in line with the block's "worst state" rule when touching it.

### Tests
`tests/test_window_monitor.py` (decoding table, the door sequence 8 → 16 → 4 → 16 → 8, fixture-based `.name` check for every contact), fixtures `tests/fixtures/LoxAPP3.json`, snapshot `tests/snapshots/entity_names.json`.
