# Loxone Structure File – Steuerungstypen & Integration in Home Assistant

Quellen:
- `LoxoneStructureFile.pdf` (LoxAPP3.json-Struktur)
- `custom_components/loxone/` (Implementierung)
- `docs/1700_Structure-File.txt` (Text des Structure File V17.0, Quelle der Spec-Zitate)
- `docs/CommunicatingWithMiniserver.txt` (V16.0; Commands, Secured Commands, Event-Tabellen)

> **Abgeglichen mit `master` bei `178bf82` (2026-11-11, Version 0.10.3).** Commit-Hashes in diesem Dokument liegen auf `master`, sofern kein Branch genannt ist. Die englische Fassung `IMPLEMENTED_CONTROL_TYPES_EN.md` enthält zusätzlich den ausführlichen Implementierungsplan (Phasen 0–4).

## Implementierte Control-Typen (Auszug)

| Loxone Control-Type (Structure File) | HA-Plattform / Datei | Status |
|---|---|---|
| `Alarm` | `alarm_control_panel.py` | implementiert |
| `AlarmChain` | – | nicht implementiert |
| `AlarmClock` | – | nicht implementiert |
| `AudioZoneV2` | `media_player.py` | teilweise (Transport-Teilmenge: play/pause/next/prev/volume/step + Stop→Pause-Workaround; Analyse + Codebeispiele fertig; **Lücken: `tts`, Favoriten, Presence/Bluetooth, Availability aus serverState, Zonen mit `volumeModes: 2` bekämen falsche absolute Volume-Commands**; keine echte Instanz) |
| `ClimateController`, `ClimateControllerUS` | `sensor.py` (request/demand) | teilweise (Demand-Relais implementiert; Analyse + Codebeispiele fertig; CC/US-Modus-Nummerierungs-Falle und Typ-Branch-Voraussetzung dokumentiert; keine echte Instanz) |
| `ColorPickerV2` (auch `ColorPicker`) | `light.py` als Subcontrol | teilweise (hsv/temp-Send + State-Parse; Analyse + Codebeispiele fertig; **Bugs 1–3 behoben** in `7cc7c77` / `5867889`: `TWMin`/`TWMax` aus den Details, kein `temp(...,None)`, kein lautloser No-op turn_on; **weiter offen:** Sequenzen + Favoriten fehlen komplett; V1 ColorPicker nicht unterstützt; keine TunableWhite-Instanz) |
| `Dimmer`, `EIBDimmer` | `light.py` | implementiert (Analyse fertig: im Wesentlichen Spez-abdeckend vollständig; nur kosmetische Lücken – toter `step`/`_position`, keine min/max/step-Attribute; Codebeispiele fertig) |
| `Gate` | `cover.py` | implementiert |
| `InfoOnlyAnalog` | `sensor.py` | implementiert (JSON nutzt manchmal Typ `analog` – siehe Fund im Detailabschnitt) |
| `InfoOnlyDigital` | `binary_sensor.py` | implementiert (JSON nutzt manchmal Typ `digital` – siehe Fund im Detailabschnitt; meldet seit `127f42a` `unknown` bis zum ersten Event) |
| `InfoOnlyText` / `TextState` | – / `text.py` (TextInput) | TextState nicht implementiert (Analyse + Codebeispiele fertig – siehe Abschnitt „TextState" unten); InfoOnlyText offen | |
| `IRoomController` | `climate.py` | teilweise (spez-konform nach Branch-Commits `e61e12e`, `e1aa4b7` – Diffs im Dok-Abschnitt verifiziert; offen: Timer-Commands, `stop`/`error`/`manualMode`, undokumentierte Valve/Prepare-States zu verifizieren) |
| `IRoomControllerV2` | `climate.py`, `switch.py`, `sensor.py` | teilweise (Analyse + Codebeispiele fertig; `setOperationMode`-Typo **behoben** in `cf51951`; `current_humidity` + `co2`/`co2_target` **fertig** in `d7f5906`; `setComfortModeTemp` sendet seit `178bf82` (#545) den **Offset**; `setecoplus*`-Commands sind **undokumentiert, werden vom Miniserver aber angenommen** (Live-Prüfung 2026-11-13) und bleiben; Gebäudeschutz-Vergleich und doppelte `_demand`-Zuweisung behoben auf Branch `fix/climate-building-protect-demand`) |
| `Intercom`, `IntercomV2` | `switch.py` (Intercom) | teilweise (V1-Subcontrols nur als Switches; Analyse + Codebeispiele fertig; **die eigentliche Türklingel (State `bell`) und `answer` sind unsichtbar**, securedDetails ungenutzt; IntercomV2 nicht implementiert; keine echte Instanz) |
| `Jalousie` | `cover.py` | implementiert |
| `LightController` | – | nicht implementiert |
| `LightControllerV2` | `light.py`, `switch.py` | teilweise (Moods-as-Effects, Master-Helligkeit, on/off aus Moods + Master-Wert; **behoben** in `e43301f`: `changeTo/99` entfernt, manueller Modus in `is_on`, `states[...]`-Härtung; `466ea0e`: `OFF_MOOD_IDS`; `b16204a` (#536): manuelle Stimmung ohne Master-Dimmer folgt den Kreis-Subcontrols; `favoriteMoods`/`additionalMoods` ungenutzt; Mood-Pflege-Commands fehlen) |
| `LightsceneRGB` | `light.py` (`lights/lightscene_rgb.py`) | teilweise, **nur PR #570 (noch nicht auf `master`)**: On/Off, Szenen als Effekte („All on“ = `on`); Farbe nur als Attribut (`hsv(...)` wird vom Miniserver nicht als Befehl akzeptiert); Skala der `red`/`green`/`blue`-States nicht in der Spec – offen zu verifizieren |
| `Meter` | `sensor.py` | implementiert (Sub-Sensoren; **behoben** in `6441290`: `totalFormatNeg`, abgesichert durch `tests/test_meter_sensors.py`) |
| `PresenceDetector` | `binary_sensor.py` | implementiert |
| `Pushbutton` | `button.py` | implementiert |
| `Radio` | `select.py` | implementiert (`d614882`: `jLocked` als JSON dekodiert, gesperrter Baustein weist Auswahl ab, Bausteine ohne Ausgänge übersprungen; `next`/`prev` offen) |
| `Slider` | `number.py` | implementiert |
| `SmokeAlarm` | `binary_sensor.py` | implementiert (`6f90986`: Alarmzustand aus `level`, nicht `areAlarmSignalsOff`; Commands offen) |
| `Switch` | `switch.py` | implementiert |
| `TimedSwitch` | `switch.py` | implementiert |
| `TextInput` | `sensor.py`, `text.py` | implementiert |
| `ValueSelector` | `number.py` | implementiert |
| `Ventilation` | `fan.py` | teilweise (Presence-/Luftfeuchte-/Luftqualität-Sub-Sensoren + speed/presets; Analyse + Codebeispiele fertig; **Bug: `setMode/2..6` ist undokumentiert**, hartcodierte Preset-Ids; keine echte Instanz) |
| `AcControl` | `climate.py` (AcControl) | teilweise (Analyse + Codebeispiele fertig; Bugs gefunden: direkte State-Zugriffe, `minTemp`/`maxTemp` ignoriert, abwegiges `setMode` beim Abschalten; keine echte Instanz) |
| `Window` | `cover.py` | implementiert |
| `WindowMonitor` | `window_monitor.py` → `binary_sensor.py`, `sensor.py` | implementiert (#524: `ba943f6`, `346e872`, `579b789`, `28ad74c` – siehe Abschnitt „WindowMonitor" am Ende) |

## Offene Punkte – To-do-Übersicht (Stand: noch nicht implementiert)

> Diese Übersicht ist der Einstiegspunkt für spätere Sessions: Sie listet, welche Typen noch Lücken haben. Die Detailanalyse-Abschnitte unten enthalten den Structure-File- ↔ Code-Vergleich je Typ. Codebeispiele für die fehlenden Commands kommen nach und nach dazu (immer ein Beispiel).

### A) Typen mit fehlenden **Commands** (Codebeispiele geplant)

| Typ | Fehlende Commands | Mit Code geplant |
|---|---|---|
| **Jalousie** | `up`/`UpOff`, `down`/`DownOff`, `manualPosBlind/{pos}/{lamelle}`, `setAdjustingEndPos/{0/1}`, `endPosAdjustment/{bitmask}` | Analyse + Codebeispiele fertig – siehe Abschnitt „Jalousie" unten |
| **Gate** | `forceOpen`, `forceClose`, `PartiallyOpen`, `getState` (+ `stop`) | Analyse + Codebeispiele fertig – siehe Abschnitt „Gate" unten |
| **Window** | `open/on`, `open/off`, `close/on`, `close/off`, `slightlyOpen`, `stop` | Analyse + Codebeispiele fertig – siehe Abschnitt „Window" unten |
| **Pushbutton** | `on`, `off` (nur `pulse` implementiert) | geplant – Codebeispiele im Abschnitt „Pushbutton" unten |
| **TimedSwitch** | `on` (dauerhaft aktiv) – `turn_on` sendet nur `pulse` | geplant – Codebeispiele im Abschnitt „TimedSwitch" unten |
| **Radio** | `next`, `prev` | Analyse + Codebeispiele fertig – siehe Abschnitt „Radio" unten |
| **PresenceDetector** | `{value}`, `time/{value}`, `presence/{value}`, `deactivate/{value}` | Analyse + Codebeispiele fertig – siehe Abschnitt „PresenceDetector" unten |
| **SmokeAlarm** | `mute`, `confirm`, `servicemode/{number}`, `startDrill` | Analyse + Codebeispiele fertig – siehe Abschnitt „SmokeAlarm" unten |

### B) Typen mit nur fehlenden **States/Details** (keine offenen Commands)

| Typ | Fehlende States/Details | Mit Code geplant |
|---|---|---|
| **Switch** | `lockedOn`, `jLocked` | geplant – Codebeispiele im Abschnitt „Switch" unten |
| **Slider & ValueSelector** | `error`, `jLocked` (Slider) · `increaseOnly`, `jLocked` (ValueSelector) | geplant – gemeinsame Analyse + Codebeispiele im Abschnitt „Slider & ValueSelector" unten |
| **TextInput** | `jLocked`, Limits | teilweise: Event-Handler liest jetzt den `text`-State (Commit `6911e14`); `jLocked` und Limits geplant – siehe Abschnitt „TextInput" unten (kein echtes Beispiel in der Config) |
| **InfoOnlyAnalog** | `error` (+ Typname `analog` vs. `InfoOnlyAnalog`) | geplant – Codebeispiele im Abschnitt „InfoOnlyAnalog" unten |
| **InfoOnlyDigital** | `text`/`image`/`color` (+ Typname `digital` vs. `InfoOnlyDigital`) | geplant – Codebeispiele im Abschnitt „InfoOnlyDigital" unten |
| **Meter** | `totalDay`/`totalWeek`/…, `displayType`, `powerName`, `storageMax`, Command `reset` | geplant – Codebeispiele im Abschnitt „Meter" unten (**behoben** in `6441290`: `totalNeg` nutzt `totalFormatNeg`, Fallback `totalFormat`) |
| **Radio** | `jLocked` | fertig – mit `helpers.parse_control_lock` dekodiert und in `select.py` durchgesetzt (`d614882`; Attribut `locked`); `next`/`prev`: Analyse + Codebeispiele fertig – siehe Abschnitt „Radio" unten |

### C) Implementierte Typen **ohne** Detailanalyse (noch gar nicht untersucht)

**Abschnitt C ist fertiggestellt** – jede verbleibende Gruppe wurde nach der Analyse in einen eigenen Abschnitt verschoben (in dieser Reihenfolge: `Alarm`, `IRoomController`, `IRoomControllerV2`, `AcControl`, `ClimateController`/`US`, `Ventilation`, `ColorPickerV2`, `AudioZoneV2`, `Dimmer`, `Intercom`, `LightControllerV2`). | Geplant: als nächster Schritt die **Implementierungsphase** – die Codebeispiele in Repo-Code umsetzen (Quick Wins zuerst: Meter `totalFormatNeg`, `stop_cover`-Heuristiken, `setOperationMode`-Typo, direkte `states[...]`-Zugriffe).

Bereits auf diesem Branch behobene Fehler für Typen dieser Gruppe (aus der Commit-Historie, noch nicht im Detail durchgesehen):

| Typ | Commit | Änderung |
|---|---|---|
| `IRoomController` | `e61e12e` | nutzt die Legacy-IRoomController-Modes und -Commands aus der Spec |
| `IRoomControllerV2` | `e1aa4b7` → `178bf82` | `e1aa4b7` sendete mit `setComfortModeTemp` die absolute Temperatur; das war falsch (der Miniserver liest das Argument als `comfortTemperatureOffset`) und ist in `178bf82` (#545) korrigiert |
| `IRoomControllerV2` | `d7f5906` | `current_humidity` aus `humidityActual`, Attribute `co2`/`co2_target` (#534) |
| `IRoomControllerV2` | `cf51951` | `setOperatingMode` statt des Typos `setOperationMode` |
| `Meter` | `6441290` | `totalNeg` mit `totalFormatNeg` formatiert |
| `Gate` / `Window` | `a802e1b` | echter `stop`-Command statt Endlagen-Heuristik |
| alle Plattformen | `64ad11d`, `700e27a` | optionale States lassen Setup und Event-Handler nicht mehr abstürzen (`.get()`) |
| `Radio` | `d614882` | `jLocked`-JSON dekodiert, Sperre durchgesetzt, Bausteine ohne Ausgänge übersprungen |
| `SmokeAlarm` | `6f90986` | Alarmzustand aus `level` |
| `InfoOnlyDigital` u. a. | `127f42a` | `unknown` bis zum ersten Event, kein `state`-Override |
| `LightControllerV2` | `e43301f`, `466ea0e`, `b16204a` | Zustand aus Moods + Master-Wert; `OFF_MOOD_IDS`; manuelle Stimmung folgt den Kreisen (#536) |
| `ColorPickerV2` | `7cc7c77`, `5867889` | vollständige Commands, `TWMin`/`TWMax`, Helligkeit bei einfachem turn-on |
| `WindowMonitor` | `ba943f6`, `346e872`, `579b789`, `28ad74c` | neu: Kontakte und Zähler (#524) |
| `ClimateController` / `AcControl` | `c406497`, `e9f0c71` | kein TypeError beim Economy-Bereich, solange States fehlen; AC-Controls melden °F, wenn in °F formatiert |
| `IRoomControllerV2` (Sensor) | `c0b1a33` | Override-Gründe gemäß Spec beschriftet |
| `Alarm` | `d13ef23` | akzeptiert wieder Text-Codes für gesicherte Alarme (Analyse + Codebeispiele fertig – siehe Abschnitt „Alarm" unten) |

> Die Tabelle stützt sich nur auf die Commit-Messages und bedarf noch einer Durchsicht der Diffs.

**Noch nicht auf `master`:**
- Gesicherte Controls über Cover (`isSecured`): nur auf dem lokalen Branch `feat/secured-controls-password` (`389114a`, nicht gemergt, 44 Commits hinter `master`). Auf `master` existiert `visu_password.py` nicht, nur `alarm_control_panel.py` nutzt `SECUREDSENDDOMAIN`; das gesicherte Gate sendet weiterhin einfache Commands. Spec-Seite: „Secured Commands" in `CommunicatingWithMiniserver` (`getvisusalt/{user}` → `{hashAlg}`-Hash von `{visuPw}:{salt}` → HMAC mit `{key}` → `jdev/sps/ios/{hash}/{uuid}/{command}`; Code 500 = falsches Passwort; `jdev/sps/checkuservisupwd/{hash}` prüft ein Passwort, ohne etwas auszulösen – bisher ungenutzt).
- Die IRoomControllerV2-Fixes vom 2026-11-13 (siehe dort, Bug-Funde 2–4) liegen auf dem Branch `fix/climate-building-protect-demand`.
- Unverändert offen: Typname `digital` vs. `InfoOnlyDigital` (`get_all` vergleicht exakt).

---

## Viele Structure-File-Typen sind (derzeit) nicht als HA-Entitäten implementiert

Z. B. (aus dem Inhaltsverzeichnis des Structure Files):
`AalEmergency`, `AalSmartAlarm`, `AlarmChain`, `AlarmClock`, `Application`, `AudioZone`, `CarCharger`,
`Central Objects`, `Daytimer`, `EnergyManager`, `EnergyManager2`, `EnergyFlowMonitor`, `Fronius`,
`Heatmixer`, `Hourcounter`, `Irrigation`, `LoadManager`, `MailBox`, `MsShortcut`, `PoolController`,
`PVProductionForecast`, `PulseAt`, `Remote`, `Sauna`, `Sequential`, `SolarPumpController`,
`SpotPriceOptimizer`, `StatusMonitor`, `SteakThermo`, `SystemScheme`, `TimedSwitch` (implementiert),
`Tracker`, `UpDownLeftRight digital/analog`, `Webpage`, `PowerUnit`, `Wallbox2`,
`WallboxManager`, `NFC Code Touch`, `MailBox`, etc.

> Hinweis: Die obige Liste basiert auf dem Inhaltsverzeichnis des Structure-File-PDFs und den `get_all(...)`-Aufrufen im Code.

## Jalousie – Detailanalyse (Structure File vs. Implementierung)

Quellstruktur: `LoxoneStructureFile.pdf` (Abschnitt *Jalousie*, Seiten 86–89),  
Implementierung: `custom_components/loxone/cover.py` (`LoxoneJalousie`), echte States aus `config_entry-loxone.json`.

### Implementiert
**HA-Cover-Funktionen:**
- `open_cover` → Command `FullUp` ✅
- `close_cover` → Command `FullDown` ✅
- `stop_cover` → Command `stop` ✅
- `set_cover_position` → Command `manualPosition/{mapped}` ✅
- `open_cover_tilt` / `close_cover_tilt` / `set_cover_tilt_position` → `manualLamelle/{mapped}` ✅
- `enable_sun_automation` → `auto` ✅
- `disable_sun_automation` → `NoAuto` ✅
- `quick_shade` → `shade` ✅

**States / Attribute aus dem Structure File:**
- `up` → Bewegung nach oben (`_is_opening`) ✅
- `down` → Bewegung nach unten (`_is_closing`) ✅
- `position` → umgerechnete Position (`_position`, Loxone 0=oben/1=unten ↔ HA 0=geschlossen/100=offen via `map_range`) ✅
- `shadePosition` → umgerechnete Lamellenposition (`_tilt_position`) ✅
- `autoActive` / `infoText` → genutzt für Automatik-State und Text, mit Fallback auf `autoState` / `autoInfoText` (Commit `7cfea6e`) ✅
- `isAutomatic` / `animation` aus den Details werden genutzt ✅
- `targetPosition` wird für automatische Beschattungen gelesen (`states.get("targetPosition")`) ✅

**HA-Properties:**
- `current_cover_position`, `current_cover_tilt_position`, `is_closed`, `is_opening`, `is_closing`, `target_position`, `device_class`, `extra_state_attributes` ✅
- `supported_features`: Positionierung, Tilt nur für Gerätetyp *Blind* (`device_class == BLIND`) ✅

### Nicht implementiert / nur teilweise implementiert
**Details (nicht ausgewertet):**
- `type` – Untertyp: `348` = AutoJalousie, `502` = Dach-Beschattung (in der echten Config an automatischen Raffstores vorhanden; interessant für Geräte-Info / Icons)
- `availableModes`, `hasEndposition`, `mode`, `learningStep` – als „ConfigMode, nicht dokumentiert" dokumentiert – nicht implementiert lassen

**States (nicht ausgewertet):**
- `safetyActive` – Sicherheitsabschaltung aktiv (nur automatische Raffstores)
- `autoAllowed` – Automatik erlaubt (nur automatische Raffstores)
- `locked` – Ausgang QI im Loxone Config; **setzt `safetyActive` außer Kraft** (sogar die Fahrt zur Sicherheitsposition ist dann verboten)
- `jLocked` – Objekt-Sperre, nicht in der PDF-State-Liste, in der echten Config vorhanden (`details.jLockable: true`)
- `deviceState` – 0 = kein Gerät, 1 = offline, 2 = online (ab 11.3)
- `targetPositionLamelle` – Lamellen-Zielposition (0 = horizontal, 1 = vertikal)
- `adjustingEndPos` – Bitmask, solange die Endpositionsanpassung aktiv ist (siehe Command `endPosAdjustment`)

**Nicht implementierte Commands:**
- `up` / `UpOff` –	Start/Stop der Aufwärtsbewegung (Joystick-Verhalten, keine Zielposition)
- `down` / `DownOff` – Start/Stop der Abwärtsbewegung
- `manualPosBlind/{targetPosition}/{targetLamellePosition}` – Position **und** Lamellen in einem Command
- `setAdjustingEndPos/{0/1}` – Modus Endpositionsanpassung (Experten-Berechtigung!)
- `endPosAdjustment/{outputBitmask}` – Ausgänge im Anpassungsmodus ansteuern

**Command-Semantik zu beachten (Spec-Seite 88 f.):**
- `setAdjustingEndPos/1` muss **alle 5000 ms neu gesendet werden**, sonst schaltet sich der Modus nach 15 s Stille von selbst ab
- Im Anpassungsmodus muss `endPosAdjustment/{bitmask}` **alle 200 ms neu gesendet werden**; ohne Wiederholung schalten die Ausgänge nach 600 ms ab (Sicherheitsvorkehrung)
- Bitmask: `0x00` beide aus, `0x01` unten an, `0x02` oben an, `0x03` beide an

**Defensive Probleme im Code:**
- **Behoben** in `700e27a` (`.get()`-Zugriffe). Ursprünglicher Fund: `event_handler` (Zeile 411 ff.) nutzt **direkte Zugriffe** `self.states["position"]`, `self.states["up"]`, ... in der Bedingung → `KeyError`-Risiko bei Instanzen mit reduziertem State-Satz (die echte einfache Instanz `Buero Tuere` hat nur `up/down/position/shadePosition` – dort ok, aber z. B. ohne `up` ist ein Crash möglich)

**Weitere Fakten aus der echten Config (10 Instanzen):**
- Einfache Raffstores: `details.jLockable: false`, *keine* Automatik-States, `animation: 1` (Rollläden)
- Automatische Raffstores: `jLockable: true`, alle Automatik-States inkl. `autoInfoText`/`autoState` **und** `autoActive`/`infoText`, `type: 348`, `controlHistory`/`hasHistory`
- Die Fallback-Kette aus Commit `7cfea6e` (`autoActive`→`autoState`, `infoText`→`autoInfoText`) passt daher zum echten Aufbau.

### Codebeispiele (Anleitung für spätere Sessions – NICHT ins Repo-Code-Verzeichnis übernehmen)

> Alle UUIDs unten sind generierte Beispiel-UUIDs, **keine** aus der echten Config.

**Beispielinstanz (fiktiv, automatisches Raffstore, nach der echten Config nachgebildet):**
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

#### 1. Init der Sperr-/Sicherheits-Flags in `__init__`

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

#### 2. `event_handler`: defensiver State-Zugriff + neue States

Baue das große `if` zu geschützten Einzellookups um, damit ein fehlender State nie einen Fehler wirft:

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

#### 3. Manuelle Commands bei Sperre blockieren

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

Analog in `close_cover`, `set_cover_position`, den Tilt-Funktionen, `enable_sun_automation` (die Automatik hat die Sperre vermutlich ohnehin veranlasst – `autoAllowed` false bedeutet, dass ein `auto`-Command keinen Sinn macht).

#### 4. Manuelle Bewegungs-Commands als Entity-Services

`up`/`down` (Dauerfahrt bis `UpOff`/`DownOff`) sind das Gegenstück zum Jog-Modus des Window – nützlich für „hochfahren bis auf Weiteres" ohne Zielposition:

**(a) `cover.py` – Registrierung (wie bei anderen Plattformen):**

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

**(b) Methoden in der Klasse `LoxoneJalousie`:**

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

**(c) `custom_components/loxone/services.yaml` – Einträge:**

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

**(d) Übersetzungen `{de,en}.json` unter `"services"`:**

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

Mit den analogen englischen Einträgen.

#### 5. Expertenmodus: Endpositionsanpassung

**Sicherheitswarnung:** `setAdjustingEndPos` erfordert die **Expertenmodus-Berechtigung** auf dem Miniserver, und beide Commands sind auf Keep-alive-Wiederholung angewiesen (Intervalle 5 s / 200 ms). Vorgeschlagene Implementierung: eine abbrechbare Background-Task für die 200-ms-Wiederholungen.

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

Beide werden als Services exponiert (`blind_set_adjusting_end_pos`, `blind_end_pos_adjustment`) im selben Drei-Bausteine-Muster wie in Beispiel 4 – services.yaml + Übersetzungen analog. **Bewusst nirgends an ein UI angebunden.**

> Bekannte Lücke in diesem Entwurf: Die `adjustingEndPos`-Events liefern den echten Modus-State; der Keep-alive sollte eher von diesem State getrieben werden (z. B. ein Guard im Stil von `async_track_state_change`) als von der initialen Anfrage. Verifizieren empirisch, welche Events wann eintreffen.

#### 6. Die neuen States als Attribute exponieren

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

Optionale Icon-/Status-Hinweise:

```python
@property
def icon(self):
    if self._locked:
        return "mdi:lock-alert"          # fully blocked by QI
    if self._safety_active:
        return "mdi:shield-alert"        # safety shutdown (e.g. wind)
    return self._attr_icon
```

### Fazit
Das Jalousie ist in der Cover-Plattform **funktional implementiert** (open, close, stop, Position, Lamellen, Automatik, shade), aber es fehlen **viele State-Details** (`safetyActive`, `locked`, `autoAllowed`, `deviceState`, `targetPositionLamelle`, `adjustingEndPos`), die **manuellen Bewegungs-Commands** (`up`/`down` mit Off, `manualPosBlind`) und die **Endpositionsanpassung im Expertenmodus** (`setAdjustingEndPos`, `endPosAdjustment` mit 5 s / 200 ms Keep-alive-Semantik).


## Gate – Detailanalyse (Structure File vs. Implementierung)

Quellstruktur: `LoxoneStructureFile.pdf` (Abschnitt *Gate*, Seite 67 f.),  
Implementierung: `custom_components/loxone/cover.py` (`LoxoneGate`, Zeile ~102).

### Implementiert
**HA-Cover-Funktionen:**
- `open_cover` → Command `open` ✅
- `close_cover` → Command `close` ✅
- `stop_cover` → sendet `stop` ✅ (**behoben** in `a802e1b`; vorher `open`/`close`-Heuristik)

**States / Attribute:**
- `position` → `_position` ✅ (Spec: 0 = geschlossen, 1 = offen; × 100 im Code)
- `active` → Bewegungsrichtung (`_is_opening` für 1, `_is_closing` für -1) ✅

**Details/Properties:**
- `animation` → `device_class`: 0 = `GARAGE`, 1–3 = `GATE`, 4–5 = `DOOR` ✅

### Nicht implementiert / nur teilweise implementiert
**States (nicht ausgewertet) – alle in der echten Instanz vorhanden:**
- `preventOpen` – 1 = Tor darf nicht geöffnet werden (z. B. Sicherheit: Person/Objekt darunter)
- `preventClose` – 1 = Tor darf nicht geschlossen werden
- `jLocked` – Objekt-Sperre (`details.jLockable: true` in der echten Config; nicht in der PDF-State-Liste)

**Commands (nicht implementiert):**
- ~~`stop`~~ – **behoben** in `a802e1b`: `stop_cover` sendet es jetzt immer. Ursprünglicher Fund: `stop` **existiert in der Spec ohne Versionshinweis**, aber der Code sendet es nie und fährt das Tor stattdessen in die gegenüberliegende Endposition (Heuristik). Gleiches falsch-Verhaltensmuster wie beim alten Window-`stop_cover` (dort via `targetPosition` behoben; das Gate hat keinen solchen State, aber `stop` ist in der Spec als stets verfügbar markiert)
- `forceOpen` – stoppt ein fahrendes Tor und öffnet dann (ab **V12.1**)
- `forceClose` – stoppt ein fahrendes Tor und schließt dann (ab **V12.1**)
- `PartiallyOpen` – fährt das Tor in die konfigurierte Teilöffnungsposition (ab **14.2**)
- `getState` – fragt den aktuellen State `[direction, position]` ab (ab **16.2**); relevant für einen initialen Pull nach Reconnect (die Integration ist rein event-getrieben – Positionen vor dem ersten Event sind unbekannt)

**Defensive Probleme im Code:**
- ~~`__init__` nutzt **direkte Zugriffe** `kwargs["states"]["position"]` / `["active"]`~~ **behoben** in `700e27a` (`.get()`)
- ~~`event_handler` ebenso: `self.states["position"]` direkter Zugriff in der Bedingung~~ **behoben** in `700e27a`
- `open_cover`/`close_cover` werden **nicht blockiert**, solange `preventOpen`/`preventClose`/`jLocked` aktiv ist (der Miniserver ignoriert solche Commands; aus UX-Sicht wäre Fail-fast besser)
- Extra-Details in der echten Config (`controlHistory`, `hasHistory`) nicht in der Spec, nicht implementiert (wie bei Jalousie/Window)

### Vorkommen in der echten Struktur (`config_entry-loxone.json`)
- 1 Instanz: `Tor fuer Test`, `details: {jLockable: true, controlHistory: true, hasHistory: 20, animation: 0}` (Garagentor), `isSecured: true`
- States: `jLocked`, `position`, `active`, `preventOpen`, `preventClose`

### Codebeispiele (Anleitung für spätere Sessions – NICHT ins Repo-Code-Verzeichnis übernehmen)

> Alle UUIDs unten sind generierte Beispiel-UUIDs, **keine** aus der echten Config.

**Beispielinstanz (fiktiv, nach der echten nachgebildet):**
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

#### 1. Init der Sperr-/Prevent-Flags in `__init__` (+ defensive State-UUIDs)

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

#### 2. `event_handler`: defensiver Zugriff + Prevent/jLocked-States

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

#### 3. Guards + explizites `stop`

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

#### 4. `forceOpen` / `forceClose` / `PartiallyOpen` / `getState` als Entity-Services

Die Force-Commands **umgehen** die Prevent-Flags bewusst (sie sind der manuelle Override). `PartiallyOpen` (ab 14.2) ist eine Cover-Aktion ohne HA-Gegenstück. Dasselbe Drei-Bausteine-Muster wie sonst.

**(a) `cover.py` – Registrierung:**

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

**(b) Methoden in der Klasse `LoxoneGate`:**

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

**(c) `custom_components/loxone/services.yaml` – Einträge:**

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

**(d) Übersetzungen `{de,en}.json` unter `"services"`:**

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

Mit den analogen englischen Einträgen.

#### 5. Die neuen States als Attribute exponieren

```python
# in extra_state_attributes:
"j_locked": self._j_locked,
"prevent_open": self._prevent_open,
"prevent_close": self._prevent_close,
```

Optionaler Icon-/Status-Hinweis für ein gesperrtes Tor (die Prevent-Flags bedeuten üblicherweise eine Sicherheitsbedingung):

```python
@property
def icon(self):
    if self._prevent_open or self._prevent_close:
        return "mdi:alert-octagon"     # movement prevented by safety input
    return self._attr_icon
```

#### 6. (Optional) `getState` nach einem Reconnect aufrufen

Die Integration ist rein event-getrieben; nach einem WS-Reconnect bleibt die Torposition unbekannt, bis das erste Event eintrifft. Ein Hook im Verbindungs-Wiederhergestellt-Pfad kann den State einmal pro Entity anfordern (nur ab 16.2):

``` python
# sketch - invoke from the miniserver where a new WS connection is established:
for gate in gate_entities:
    gate.hass.bus.async_fire(
        SENDDOMAIN, dict(uuid=gate.uuidAction, value="getState")
    )
```

Ohne das Event-Reply gibt es nichts zu parsen — `getState` ergibt nur Sinn, wenn die jeweiligen State-Events (`position`, `active`) als Antwort eintreffen (empirisch verifizieren).

### Hinweise
- Die Prevent-Semantik ist asymmetrisch: `preventOpen` blockt `open`, `preventClose` blockt `close` — jedes Flag gilt nur für seine eigene Richtung. `forceOpen`/`forceClose` sind die expliziten „Override"-Commands.
- Versions-Gates: `forceOpen`/`forceClose` 12.1, `PartiallyOpen` 14.2, `getState` 16.2 — der Miniserver ignoriert unbekannte Commands auf älteren Versionen stillschweigend (nichts dokumentiert); die Voraussetzungen in den Service-Beschreibungen dokumentieren (oben gemacht).
- `stop` hat **keinen** Versionshinweis in der Spec — davon ausgehen, dass es stets verfügbar ist (verifizieren, im Zweifel über den `getState`-artigen Trick: Version des Miniservers in der Config vergleichen).
- Das `animation`-Detail ist auf der Loxone-Seite rein visuell (garage/gate/folding/curve), mapped aber sauber auf die HA-Geräteklassen — dieses Mapping beibehalten.


## Window – Detailanalyse (Structure File vs. Implementierung)

Quellstruktur: `LoxoneStructureFile.pdf` (Abschnitt *Window*, Seiten 140 f.),  
Implementierung: `custom_components/loxone/cover.py` (`LoxoneWindow`, Zeile ~225).

### Implementiert
**HA-Cover-Funktionen:**
- `open_cover` → Command `fullopen` ✅
- `close_cover` → Command `fullclose` ✅
- `stop_cover` → sendet das explizite `stop`, wenn ein `targetPosition`-State existiert (MS ≥ 11.3) ✅ (**behoben** in `a802e1b`; die `fullopen`/`fullclose`-Heuristik bleibt nur als Fallback vor 11.3)
- `set_cover_position` → `moveToPosition/{position}` ✅

**States / Attribute:**
- `position` → `_position` (×100, 0 geschlossen / 100 offen) ✅
- `direction` → `_direction`, steuert `is_opening` (1) / `is_closing` (-1) ✅
- `targetPosition` → `_target_position` (als Extra-Attribut, ab MS 11.3) ✅

**Properties:**
- `current_cover_position`, `target_position`, `is_closed`, `is_opening`, `is_closing`, `device_class` (`WINDOW`) ✅

### Nicht implementiert / nur teilweise implementiert
**States:**
- `lockedReason` – Name des mit „WP" verbundenen Eingangs; die Blockade wird per Logik ausgelöst → **echte Instanz hat ihn**
- `jLocked` – Objekt-Sperre, nicht in der PDF-State-Liste, aber in der echten Config vorhanden (`details.jLockable: true`)

**Details:**
- `type` – Fenstertyp zur Visualisierung, 0…5 (Tilt Top / Tilt Bottom / Tilt Left / Tilt Right / Sliding Left / Sliding Right, ab V15.3). Hinweis: Das PDF listet ihn unter **States**, in der echten Config ist er aber ein **Detail** (`details.type: 0`) – defensiv als Detail behandeln.
- `controlHistory` / `hasHistory` – in der echten Config (Hist.-Aufzeichnung), nicht in der Spec, nicht implementiert

**Commands:**
- `open/on`, `open/off` – Start/Stop des Öffnens im **Jog-Modus**
- `close/on`, `close/off` – Start/Stop des Schließens im **Jog-Modus**
- `slightlyOpen/` – zur Teilöffnungsposition fahren (Spec zeigt einen trailing Slash; exaktes Argument unklar → empirisch verifizieren, zuerst `slightlyOpen` ohne Wert versuchen)
- ~~`stop`~~ – Bewegung stoppen (**expliziter Command, ab MS 11.3**) – **implementiert** in `a802e1b`. Davor simulierte `stop_cover` das nur, indem abhängig von der Richtung `fullopen`/`fullclose` gesendet wird – das fährt das Fenster statt es zwischendrin anzuhalten in die Endposition. Das ist immer dann falsch, wenn das Fenster zu `moveToPosition/{x}` mit x zwischen 0 und 100 gefahren ist: der heuristische Command würde bis fullopen/fullclose weiterfahren.

**Defensive Probleme im Code:**
- ~~`event_handler` nutzt **direkte Zugriffe** `self.states["position"]` etc. in der Bedingung~~ **behoben** in `700e27a`
- `event_handler` multipliziert `position`/`targetPosition` mit 100, **sobald das Event eintrifft**, bevor der Wert validiert wird – ein nicht-numerischer Wert würde einen Crash verursachen
- Kein Guard gegen `lockedReason`/`jLocked` beim Senden von Bewegungs-Commands

### Vorkommen in der echten Struktur (`config_entry-loxone.json`)
- 1 Instanz: `Fenster fuer TEST`
- `details: {jLockable: true, controlHistory: true, hasHistory: 20, type: 0}`
- States: `jLocked`, `position`, `direction`, `lockedReason`, `targetPosition`
- `targetPosition` ist vorhanden (MS ≥ 11.3) und wird vom Code wirklich genutzt

### Codebeispiele (Anleitung für spätere Sessions – NICHT ins Repo-Code-Verzeichnis übernehmen)

> Alle UUIDs unten sind generierte Beispiel-UUIDs, **keine** aus der echten Config.

**Beispielinstanz (fiktiv, nach der echten nachgebildet):**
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

#### 1. Init der Lock-/Debug-Flags in `__init__`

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

#### 2. `event_handler`: defensiver Zugriff + Lock-States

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

#### 3. Lock-Guard + expliziter `stop`-Command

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

> Hinweis: Die echte Instanz hat `states.targetPosition` → `stop` ist auf diesem Miniserver verfügbar, der Heuristik-Pfad ist also nur ein Fallback für alte Installationen. Ob der Miniserver `targetPosition` bei **jedem** Window-Update aktualisiert (auch bei Instanzen, die keine Zielpositionen nutzen), ist nicht dokumentiert – verifizieren, dass der State wirklich ankommt; falls nicht, einen Detail-/Config-Fallback erwägen.

#### 4. Jog-Modus-Commands + `slightlyOpen` als Entity-Services

Der Jog-Modus (`open/on` + `open/off`) hält das Fenster nur in Bewegung, solange „on" gehalten wird – ButtonEntity/Cover-UI bildet das nicht ab, daher als **Services** exponieren. `slightlyOpen` ist eine normale Cover-Aktion.

**(a) `cover.py` – Registrierung in `async_setup_entry()` (wie bei anderen Plattformen):**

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

**(b) Methoden in der Klasse `LoxoneWindow`:**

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

**(c) `custom_components/loxone/services.yaml` – Einträge:**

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

**(d) `custom_components/loxone/translations/de.json` unter `"services"`:**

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

Mit den analogen englischen Einträgen in `translations/en.json` (und `cs.json`, falls gepflegt).

#### 5. Lock-/Fenstertyp-State exponieren

```python
# in extra_state_attributes:
"locked_reason": self._locked_reason,
"j_locked": self._j_locked,
"window_type": self._window_type,   # 0..5, see details.type
```

Und optional einen lesbaren Namen im Attribut-Satz aus Beispiel 1:

```python
WINDOW_TYPE_NAMES = {
    0: "Tilt Top", 1: "Tilt Bottom", 2: "Tilt Left",
    3: "Tilt Right", 4: "Sliding Left", 5: "Sliding Right",
}
# attribute:
"window_type_name": WINDOW_TYPE_NAMES.get(self._window_type),
```

### Hinweise
- Das Window hat **keine prozentuale Tilt-Steuerung** (anders als Jalousie) – `slightlyOpen` ist der einzige Feinpositions-Command neben `moveToPosition`.
- `lockedReason` ist der *Name des mit „WP" verbundenen Eingangs* – es ist ein Text, kein Bit; „leer/abwesend" als entsperrt behandeln. Bei aktivem lockedReason werden **alle** Bewegungs-Commands vom Miniserver ignoriert.
- Das `details.type` (Fenstergeometrie) ist nur ein Visualisierungshinweis – nützlich als Attribut oder für eine Custom-Card (z. B. welche Ecke sich öffnet); es hat keinen Einfluss auf die Commands.
- `controlHistory`/`hasHistory` deuten auf eine Historien-Aufzeichnung auf der Miniserver-Seite hin; die Integration kann die Historie über das dokumentierte WebSocket-Interface nicht abfragen (nicht in der Spec) – nicht implementiert lassen.
- Bug-Kontext für `stop_cover`: Die alte Heuristik fährt das Fenster in eine Endposition. Wenn Nutzer sich auf „stop" verlassen, den expliziten `stop`-Command bevorzugen (Beispiel 3) – aber verifizieren, dass `targetPosition` bei Events wirklich aktualisiert wird, sonst greift der Fallback bei älteren MS nie.

---

## Switch – Detailanalyse

Quelle: `LoxoneStructureFile.pdf` (Abschnitt *Switch*), Implementierung: `custom_components/loxone/switch.py` (`LoxoneSwitch`).

### Implementiert
- `turn_on` → Kommando `On`
- `turn_off` → Kommando `Off`
- State `active` → `_attr_is_on` ✅
- Extra-Attribute `uuid`, `state_uuid`, `room`, `category`, `device_type`, `platform` ✅

### Nicht implementiert / nur teilweise implementiert
- State `lockedOn` (Logik verriegelt den Schalter, kann nicht deaktiviert werden) wird nicht ausgewertet
- State `jLocked` (Objekt-/Rollladenverriegelung, nur mit `details.jLockable: true`) wird nicht ausgewertet
- Keine Unterscheidung zwischen virtuellem Eingang und Pushbutton-Block (beide werden als `Switch` behandelt)
- `turn_off` wird nicht blockiert, obwohl `lockedOn` eine Deaktivierung durch die Logik ausschließt

### Vorkommen in der echten Struktur (`config_entry-loxone.json`)
- Top-Level-Switches mit `details.jLockable: true` haben **alle drei** States: `active`, `jLocked`, `lockedOn`
- Subcontrols von `LightControllerV2` (Typ `Switch`) haben **nur** `active` → der Code muss defensively mit `states.get(...)` arbeiten
- `lockedOn` ist optional (nicht auf jeder Instanz vorhanden)

### Codebeispiele (Anleitung für spätere Sessions – NICHT ins Repo-Code-Verzeichnis übernehmen)

> Alle folgenden UUIDs sind generierte Beispiel-UUIDs, **nicht** aus der echten Config übernommen.

**Beispiel-Instanz (fiktiv):**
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

#### 1. `lockedOn` und `jLocked` in `event_handler` auswerten

Analog zum bestehenden Muster in `select.py` (`LoxoneSelect.event_handler`, ab Zeile 162):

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

#### 2. Initialisierung in `__init__`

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

#### 3. States als Attribute exponieren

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

#### 4. `turn_off` bei `lockedOn` blockieren

Laut Structure File bedeutet `lockedOn`: *"active when switch cant be deactivated because of a constant on by logic"* – ein `off`-Kommando hätte keine Wirkung:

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

#### 5. (Optional) Gesperrte Entität als nicht schaltbar in HA kennzeichnen

```python
@property
def assumed_state(self) -> bool:
    """Make the lock visible in the UI (the switch then does not react to commands)."""
    return self._j_locked
```

Oder härter - nur lesend:

```python
@property
def available(self) -> bool:
    # Entity stays visible, but is treated as "not controllable" when locked
    return self._attr_available and self._connection_available()
```

> Hinweis: Laut Structure File treten `jLocked`-Events nur auf Instanzen mit `details.jLockable: true` auf. Subcontrols von `LightControllerV2` haben weder `jLocked` noch `lockedOn` - daher immer mit `self.states.get(...)` und `in event.data` prüfen (siehe Beispiel 1).

---

## TimedSwitch – Detailanalyse

Quelle: `LoxoneStructureFile.pdf` (Abschnitt *TimedSwitch*), Implementierung: `switch.py` (`LoxoneTimedSwitch`).

### Implementiert
- `turn_on` → `pulse` (Schalterverhalten auslösen) ✅
- `turn_off` → `off` ✅
- State `deactivationDelay` → `_delay_remain` (Restzeit) ✅
- State `deactivationDelayTotal` → `_delay_time_total` ✅
- Attribute `delay` / `delay_time_total` werden exponiert ✅
- Auswertung von `deactivationDelay == 0.0` → `is_on = False`, sonst `True` (deckt auch `-1` = dauerhaft ein ab) ✅

### Nicht implementiert / nur teilweise implementiert
- Detail `isStairwayLs` (Treppenlicht- vs. Komfortschalter) wird nicht ausgewertet – **laut Structure File verhält sich `pulse` je nach Typ völlig unterschiedlich**
- Command `on` (dauerhaft aktiv, `deactivationDelay = -1`) wird nie gesendet
- State `jLocked` wird nicht ausgewertet (`turn_on`/`turn_off` nicht blockiert)
- **Möglicher Bug:** `turn_on` sendet immer `pulse`; mit `isStairwayLs = false` (Komfortschalter) **schaltet** `pulse` stattdessen einen aktiven Countdown **aus** → HA könnte "einschalten" als "ausschalten" interpretieren

### Vorkommen in der echten Struktur (`config_entry-loxone.json`)
- 1 Instanz: `Treppenlichtschalter`, `details.jLockable: true` + `isStairwayLs: true`
- States: `jLocked`, `deactivationDelay`, `deactivationDelayTotal` – **kein** `active` (der State kommt allein aus `deactivationDelay`)
- `deactivationDelay`-Semantik: `0` = aus, `-1` = dauerhaft ein, `> 0` = Countdown läuft

### Codebeispiele (Anleitung für spätere Sessions – NICHT ins Repo-Code-Verzeichnis übernehmen)

> Alle folgenden UUIDs sind generierte Beispiel-UUIDs, **nicht** aus der echten Config übernommen.

**Beispiel-Instanz (fiktiv, Komfortschalter):**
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

#### 1. `isStairwayLs` und `jLocked` in `__init__` initialisieren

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

#### 2. `jLocked` in `event_handler` auswerten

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

#### 3. Zum Typ passende Commands senden (`on`/`off` statt pauschal `pulse`)

Laut Structure File:
- **`on`** → dauerhaft aktiv (`deactivationDelay` wird `-1`)
- **`off`** → aus (`deactivationDelay` wird `0`)
- **`pulse`** → Treppenlicht: Countdown starten/neu starten (bei dauerhaft ein ohne Wirkung); Komfort: **schaltet einen aktiven Zustand aus**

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

#### 4. `pulse` als Service ergänzen (Tasterverhalten in HA nutzbar)

Für Automatisierungen, die das echte Tasterverhalten brauchen (z. B. "wie ein physischer Taster").  
**Wichtig:** Jeder neue Service braucht **drei** Bausteine – genau wie `enable_sun_automation`/`quick_shade` im Repo:

1. Registrierung in `switch.py` (`async_register_entity_service`)
2. Eintrag in `custom_components/loxone/services.yaml` (description + `target`)
3. Übersetzungen in `custom_components/loxone/translations/{de,en,cs}.json` unter `"services"` (name + description) – sonst erscheint der Service ohne Beschreibung/Übersetzung in der UI

**(a) `switch.py` – Registrierung in `async_setup_entry()` (nach `async_add_entities(entities)`):**

```python
from homeassistant.helpers import entity_platform

platform = entity_platform.async_get_current_platform()  # like in cover.py
platform.async_register_entity_service(
    "timed_switch_pulse",   # -> service switch.timed_switch_pulse
    {},
    "async_timed_switch_pulse",
)
```

**(b) `custom_components/loxone/services.yaml` – Eintrag ergänzen:**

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

**(c) `custom_components/loxone/translations/de.json` – unter `"services"` ergänzen:**

```json
"timed_switch_pulse": {
  "name": "TimedSwitch Puls senden",
  "description": "Sendet das Loxone-Kommando 'pulse' an einen TimedSwitch (Tasterverhalten)."
}
```

**(d) `custom_components/loxone/translations/en.json` – analog:**

```json
"timed_switch_pulse": {
  "name": "Send TimedSwitch pulse",
  "description": "Sends the Loxone 'pulse' command to a timed switch (physical button behaviour)."
}
```

> In `cs.json` (Tschechisch) dasselbe ergänzen, falls gepflegt. In allen Dateien sitzt die JSON-Struktur unterhalb des bestehenden `"services"`-Blocks (neben `reload`, `refresh_token`, `enable_sun_automation`, …).

**(e) Methode in der Klasse `LoxoneTimedSwitch`:**

```python
async def async_timed_switch_pulse(self) -> None:
    """Physical button behaviour: pulse according to Structure File semantics."""
    if self._j_locked:
        return
    self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=self.uuidAction, value="pulse"))
    self.async_schedule_update_ha_state()
```

#### 5. Attribute um Sperre/Typ erweitern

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

> Hinweis: `delay = -1` bedeutet "dauerhaft ein" und sollte in der UI/Automatisierung nicht als Countdown dargestellt werden (z. B. als Attribut `permanently_on: true` interpretieren).

---

## Pushbutton – Detailanalyse

Quelle: `LoxoneStructureFile.pdf` (Abschnitt *Pushbutton*), Implementierung: `custom_components/loxone/button.py` (`LoxoneButton`).

### Implementiert
- `press` → Kommando `pulse` ✅
- State `active` (1.0 = gedrückt) → `_attr_state` und Zeitstempel als State ✅
- Extra-Attribute `state_uuid`, `new_state`, `state_value` ✅

### Nicht implementiert / nur teilweise implementiert
- Commands `on` / `off` (Taste halten/loslassen) – es wird nur `pulse` verwendet
- State `jLocked` (Objektverriegelung) wird nicht ausgewertet
- State `lockedOn` (Logik verriegelt den Taster) wird nicht ausgewertet
- Detail `type` (511 = Szene, 71 = virtueller Taster, fehlt = Pushbutton-Block) wird nicht ausgewertet
- `press` wird nicht blockiert, obwohl `jLocked` eine Bedienung ausschließt

### Vorkommen in der echten Struktur (`config_entry-loxone.json`)
- **Alle 7** Pushbutton-Instanzen haben `details.jLockable: true` und die States `active` + `jLocked`
- **Eine** Instanz hat zusätzlich `lockedOn` (z. B. durch Logik dauerhaft eingeschaltet)
- Keine Instanz nutzt `details.type` → alle sind klassische Pushbutton-Blöcke
- **HA-Einschränkung:** `ButtonEntity` kennt nur das momentane `press()` – für Halten (`on`/`off`) braucht es eigene Services oder eine Begleit-Switch-Entität

### Codebeispiele (Anleitung für spätere Sessions – NICHT ins Repo-Code-Verzeichnis übernehmen)

> Alle folgenden UUIDs sind generierte Beispiel-UUIDs, **nicht** aus der echten Config übernommen.

**Beispiel-Instanz (fiktiv):**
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

#### 1. `jLocked` und `lockedOn` in `event_handler` auswerten

Gleiches Muster wie bei Switch (dort `select.py`/`switch.py`), nur dass `button.py` bereits mit `"active" in self.states` arbeitet:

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

#### 2. Initialisierung in `__init__` (+ Auswertung von `details.type`)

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

#### 3. `press` bei Sperre blockieren + Attribute exponieren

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

#### 4. Commands `on` / `off` (Halten) als eigene Services

`ButtonEntity` hat nativ nur `press()`. Die Loxone-Commands `on` (Taste gedrückt halten) und `off` (loslassen) werden als plattform-spezifische Services registriert.  
**Wichtig:** Jeder neue Service braucht **drei** Bausteine (siehe `enable_sun_automation` im Repo): (a) Registrierung in `button.py`, (b) `services.yaml`, (c) `translations/{de,en,cs}.json`.

**(a) `button.py` – Registrierung in `async_setup_entry()` (nach `async_add_entities(entities)`):**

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

**(b) `custom_components/loxone/services.yaml` – Einträge ergänzen:**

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

**(c) `custom_components/loxone/translations/de.json` – unter `"services"` ergänzen:**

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

**(d) `custom_components/loxone/translations/en.json` – analog:**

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

> In `cs.json` (Tschechisch) dasselbe ergänzen, falls gepflegt. Alle Einträge kommen unterhalb des bestehenden `"services"`-Blocks in `translations/*.json`.

**(e) Methoden in der Klasse `LoxoneButton`:**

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

**Alternative (ohne eigene Services):** eine Begleit-Switch-Entität für dieselbe `uuidAction` anlegen (`LoxoneSwitch`-Unterklasse mit `value="on"`/`value="off"`); die HA-Switch-UI kann Halten nativ darstellen.

#### 5. (Optional) `lockedOn`/Sperre als Icon-Status sichtbar machen

```python
@property
def icon(self):
    if self._j_locked:
        return "mdi:lock"          # locked button
    return self._attr_icon
```

> Hinweis: `pulse` ist das korrekte Kurzdruck-Kommando und bleibt das `press()`-Verhalten. `on`/`off` nur ergänzen, wenn Halten gebraucht wird – `on` ohne darauf folgendes `off` lässt den Eingang dauerhaft aktiv.

---

## Radio – Detailanalyse

Quelle: `LoxoneStructureFile.pdf` (Abschnitt *Radio*, S. 111 f.), Implementierung: `custom_components/loxone/select.py` (`LoxoneSelect`).

### Implementiert
- Setup: `get_all(loxconfig, ["Radio"])` → `LoxoneSelect` ✅
- `async_select_option` → sendet die Ausgangs-ID (`{number}`) bzw. `reset` für den "Alles aus"-Eintrag ✅
- State `activeOutput` → aktuelle Option (`_num_to_option`-Lookup) ✅
- Details `outputs` und `allOff` → Optionsliste mit Deduplizierung (`_dedupe_label`, Duplikate bekommen ein numerisches Suffix) ✅
- State `jLocked` → Attribut `locked` ✅ (auf **allen** echten Instanzen vorhanden, da `details.jLockable: true`). Seit `d614882` wird der Wert mit `helpers.parse_control_lock` dekodiert – laut Spec („Locking and Unlocking Controls", seit 11.3.2.11) ist er ein JSON-Text `{"locked": 0|1|2, "reason": …}` (0 nicht gesperrt, 1 durch Visu, 2 durch Logik; leerer String = nicht gesperrt). Das frühere `bool(text)` las jeden nicht-leeren Wert als gesperrt.
- Gesperrter Baustein: `async_select_option` wirft `HomeAssistantError`, statt einen Command zu senden, den der Miniserver ignoriert ✅ (`d614882`)
- Radio-Controls ohne `outputs` werden mit Log übersprungen (HA lehnt ein Select ohne Optionen ab); ein Setup-Fehler bricht die Plattform nicht mehr ab ✅ (`d614882`)

### Nicht implementiert / nur teilweise implementiert
**Commands:**
- `next` – den nächsten Ausgang wählen; **beachtet den `Sk0`-Blockparameter** (verfügbar seit MS 13.3.1.10)
- `prev` – den vorherigen Ausgang wählen; ebenfalls `Sk0`-aware

**Sperren-Behandlung:**
- ~~`async_select_option` wird bei Sperre nicht blockiert~~ **fertig** in `d614882`. Weiter offen: der Sperr-`reason` wird geparst, aber nicht als Attribut ausgegeben; `lockcontrol`/`unlockcontrol` (nur Admins) werden nicht angeboten. `parse_control_lock` ist der Helper, der für `jLocked` bei Switch, Slider, ValueSelector, TextInput, Gate, Window, Jalousie und IRCv2 wiederverwendet werden sollte.

**Nicht durchgesetzte Spec-Grenzen / Edge Cases:**
- `0 cannot be selected directly, only via 'reset'` – korrekt über `_all_off_num` abgehandelt, aber nur, weil `allOff` in den Details war; ein Radio **ohne** `allOff`-Detail hat gar keine "Aus"-Option (laut Spec: leerer String = "keine Option")
- **Behoben** in `64ad11d`. Ursprünglicher Fund: `event_handler` nutzt **Direktzugriff** `self.states["activeOutput"]` → `KeyError`, wenn der State fehlt (defensives `states.get(...)` ratsam; alle echten Instanzen haben ihn)
- Eine `activeOutput`-ID, die nicht in `_num_to_option` ist (sollte nicht passieren, aber z. B. neue Ausgangsbenennung) setzt stillschweigend `current_option = None`

### Hinweis zu `Sk0` (Zyklus/Stopp-Parameter)
`next`/`prev` respektieren den `Sk0`-Parameter des Radio-Blocks in Loxone Config (Wrap-around vs. Stopp-Verhalten). **`Sk0` ist nicht Teil des Structure-File-JSON** (`details` tragen nur `jLockable`, `allOff`, `outputs`) – die Integration kann nicht wissen, wie sich der Block verhält, und darf kein eigenes Wrap-around simulieren. **Immer das literale Kommando `next`/`prev` senden** und den Miniserver entscheiden lassen; "die nächste Option" nicht clientseitig berechnen.

### Vorkommen in der echten Struktur (`config_entry-loxone.json`)
- 3 Instanzen (alle `Radiotasten`/`Radiotasten 16 Eingänge` genannt, room/cat identisch)
- Alle mit `details.jLockable: true`, `allOff: "Alles aus"`, `outputs` als Dicts mit String-Keys (`"1"`…`"4"`), States `jLocked` + `activeOutput`
- Ausgangszahlen 3–4 (auch der "16 Eingänge"-Block nennt nur 3 Ausgänge – lückenhafte IDs sind laut Spec normal)

### Codebeispiele (Anleitung für spätere Sessions – NICHT ins Repo-Code-Verzeichnis übernehmen)

> Alle folgenden UUIDs sind generierte Beispiel-UUIDs, **nicht** aus der echten Config übernommen.

**Beispiel-Instanz (fiktiv):**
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

#### 1. Lock-Flag in `__init__` initialisieren (existiert bereits) – beibehalten

```python
def __init__(self, **kwargs):
    super().__init__(**kwargs)
    self._icon = None
    self._locked = None          # state jLocked (present on all jLockable instances)
    # ... existing option-map code ...
```

#### 2. `next`/`prev` als eigene Entity-Services senden

Wie bei den anderen Command-Erweiterungen gilt das Drei-Bausteine-Muster (Registrierung + `services.yaml` + Übersetzungen). Eine Select-Entität hat keine natürliche "next/prev"-UI-Aktion, daher passen diese am besten als Entity-Services.

**(a) `select.py` – Registrierung in `async_setup_entry()` (nach `async_add_entities(entities)`):**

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

**(b) Methoden in der Klasse `LoxoneSelect`:**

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

**(c) `custom_components/loxone/services.yaml` – Einträge:**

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

**(d) `custom_components/loxone/translations/de.json` unter `"services"`:**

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

Mit den analogen englischen Einträgen in `translations/en.json` (und `cs.json`, falls gepflegt).

#### 3. `async_select_option` bei Sperre blockieren (defensiv)

Der State meldet bei Sperre weiterhin Updates, aber der Miniserver ignoriert das Kommando – daher besser fail-fast:

```python
async def async_select_option(self, option: str) -> None:
    """Change the selected option."""
    if self._locked:
        _LOGGER.debug("Radio %s is locked, ignoring select '%s'", self.name, option)
        return
    # ... existing code unchanged ...
```

#### 4. `activeOutput` defensiv in `event_handler` lesen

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

#### 5. (Optional) Einheitliche Optionsreihenfolge für `next`

`next` **nicht** in HA nachbauen, indem man `self._options` durchschreitet – siehe `Sk0`-Hinweis oben. Soll eine UI wirklich lokal "durch die Liste schalten", dann über IDs: die aktuelle Ausgangsnummer aus `_option_to_num[self._attr_current_option]` lesen und den Nachbarn via `async_select_option(...)` wählen. Aber das Loxone-`next`-Kommando ist vorzuziehen, weil nur es `Sk0` respektiert.

### Hinweise
- `next`/`prev` gibt es erst seit **13.3.1.10** – der Miniserver ignoriert das Kommando auf älteren Versionen stillschweigend (kein Error-Event dokumentiert). Mehr als die Versionsanforderung in der Service-Beschreibung zu dokumentieren, kann die Integration nicht tun.
- Options-Labels mit Doppelnamen bekommen von `_dedupe_label` ein ` (2)`-Suffix – das reine `outputs`-Mapping bleibt in `_num_to_option`/`_option_to_num` erhalten; künftige Features, die die echte ID brauchen, sollten diese Maps nutzen, nie das Label.
- Der Alles-aus-Eintrag ist unter der Nummer `0` registriert; laut Spec wird `0` nie direkt gesendet (nur `reset`) – genau das macht `async_select_option`. Nicht ändern.

---

## Slider & ValueSelector – Detailanalyse (gemeinsame Klasse `LoxoneNumber`)

Quelle: `LoxoneStructureFile.pdf` (Abschnitte *Slider* und *ValueSelector*), Implementierung: `custom_components/loxone/number.py` – **eine** Klasse `LoxoneNumber` bedient beide Typen.

> **Wichtig für spätere Sessions:** Slider und ValueSelector werden von derselben Klasse `LoxoneNumber` behandelt (`get_all(loxconfig, ["Slider", "ValueSelector"])`). Die Unterschiede laufen über `self.type`-Zweige in `__init__` (ab Zeile 63) und `event_handler` (ab Zeile 114). **Alle Codebeispiele in diesem Abschnitt beziehen sich auf dieselbe Klasse** – bei der Implementierung nicht doppelt einbauen (z. B. die `jLocked`-Behandlung nur einmal ergänzen, da beide Typen davon profitieren).

### Implementiert
- `async_set_native_value` → sendet den Wert (`{number}`/`{value}`) ✅
- `min`/`max`/`step`/`format` → nativer Bereich, Step, Einheit ✅
  - Slider: statisch aus `details`
  - ValueSelector: Platzhalter in `__init__`, dynamisch aus **States** via `event_handler`
- State `value` → `native_value` ✅

### Unterschiede ValueSelector ↔ Slider
| Merkmal | ValueSelector | Slider |
|---|---|---|
| `min`/`max`/`step` | als **States** (dynamisch, kann sich ändern) | in `details` (statisch) |
| Command | `{value}` | `{number}` (gleiche Syntax) |
| `increaseOnly` (nur "+") | Detail vorhanden | – |
| `error`-State | – | ja (ungültiger Wert) |
| Covered Config Items | Push-button +/− / + | Virtual Input (slider) |
| HA-Klasse | gleiche `LoxoneNumber` | gleiche `LoxoneNumber` |

### Nicht implementiert / nur teilweise implementiert
**Slider:**
- State `error` (ungültiger Wert) wird nicht ausgewertet
- `jLocked` wird nicht ausgewertet (`async_set_native_value` nicht blockiert)

**ValueSelector:**
- Detail `increaseOnly` (Taster hat nur einen "+"/-Eingang) wird nicht ausgewertet
- `jLocked` wird nicht ausgewertet (`async_set_native_value` nicht blockiert)

**Gemeinsam:**
- Kein `increaseOnly`-Guard in `async_set_native_value` (ValueSelector)
- Keine Bereichsprüfung vor dem Senden (HA prüft auf der UI-Seite, Services können Werte außerhalb des Bereichs senden)

### Vorkommen in der echten Struktur (`config_entry-loxone.json`)
**Slider** (1 Instanz):
- `Setzen Test`: `details.jLockable: false` → **kein** `jLocked`-State vorhanden
- States: `value` + `error` (der `error`-State existiert tatsächlich und wird ignoriert)
- Bereich `min: -100.0`, `max: 100.0`, `step: 10.0`, Format `%.1f` (negativer Bereich!)

**ValueSelector** (1 Instanz):
- `2 Auswahltasten`: `details.jLockable: true` → der `jLocked`-State **ist** vorhanden
- `increaseOnly: false` (beide Tasten +/−), `format: %.0f`
- States: `jLocked`, `min`, `max`, `step`, `value`

**Konsequenz für den Code:** `jLocked` fehlt bei Slidern oft, ist bei ValueSelectoren aber meist vorhanden → **immer** mit `states.get(...)` arbeiten, nie mit `states["jLocked"]`.

### Codebeispiele (Anleitung für spätere Sessions – NICHT ins Repo-Code-Verzeichnis übernehmen)

> Alle folgenden UUIDs sind generierte Beispiel-UUIDs, **nicht** aus der echten Config übernommen.

**Beispiel-Instanz Slider (fiktiv, mit jLockable):**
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

**Beispiel-Instanz ValueSelector (fiktiv, increaseOnly):**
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

#### 1. Initialisierung in `__init__` (gemeinsame Flags)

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

#### 2. `error` und `jLocked` in `event_handler` auswerten (einmal, für beide)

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

#### 3. `async_set_native_value` mit Sperre, `increaseOnly`-Guard und Bereichsprüfung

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

#### 4. States als Attribute exponieren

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

#### 5. (Optional) Error-Status sichtbar machen

Laut Spec signalisiert der `error`-State einen *ungültigen Wert* – nützlich als Icon-Warnung:

```python
@property
def icon(self):
    if self._error:
        return "mdi:alert-circle"   # invalid value reported
    return self._attr_icon
```

### Hinweise
- Slider können negative Bereiche haben (`min: -100.0`) – niemals `0..100` annehmen; der `increaseOnly`-Guard prüft `self._state != STATE_UNKNOWN` (der Initialwert ist kein echter Wert).
- Beim ValueSelector können `min`/`max`/`step` **laufend** via Events ankommen (anders als beim Slider) – HA-Automatisierungen sollten die Properties `native_min_value`/`native_max_value` nutzen und nicht 0..100 annehmen.
- Der `error`-State wird vom Miniserver gesetzt, wenn ein Wert nicht akzeptiert wurde (z. B. außerhalb von `min`/`max`) – er wird zurückgesetzt, sobald ein neues `value`-Event ankommt (siehe Beispiel 2).

### Empfehlung für spätere Sessions: optionale Klassen-Aufteilung

**Status quo:** Eine Klasse `LoxoneNumber` mit zwei `self.type`-Zweigen (`__init__`, `event_handler`).

**Sinnvoll?** Ja, sobald die `increaseOnly`- und `error`-Logik implementiert ist – dann wachsen die Unterschiede, und der gemeinsame Code wird unübersichtlich. Das Muster existiert im Repo bereits: `cover.py` (`LoxoneGate`/`LoxoneWindow`/`LoxoneJalousie`) und `switch.py` (`LoxoneSwitch`/`LoxoneTimedSwitch`).

**Vorschlag (gemeinsame Basis + schlanke Subklassen statt eines Copy-Paste-Splits):**

```
LoxoneNumberBase(LoxoneEntity, NumberEntity)   # everything shared (~80 %)
├── LoxoneSlider        # details-based min/max/step, error, jLocked
└── LoxoneValueSelector # states-based min/max/step, increaseOnly, error, jLocked
```

**Setup-Änderung minimal** (`async_setup_entry`):

```python
for number_entity in get_all(loxconfig, ["Slider", "ValueSelector"]):
    number_entity = add_room_and_cat_to_value_values(loxconfig, number_entity)
    cls = LoxoneValueSelector if number_entity["type"] == "ValueSelector" else LoxoneSlider
    entities.append(cls(**number_entity))
```

**Wichtig bei der Aufteilung (Stolperfallen):**
1. `unique_id` kommt von `LoxoneEntity` und ist immer `uuidAction` (`__init__.py` Zeile 907) – **unverändert lassen**, sonst gehen HA-Registry-Einträge verloren (Entitäten werden neu angelegt).
2. Den `device_info`-Identifier über `get_or_create_device(self.unique_id, ...)` beibehalten – nicht ändern.
3. Vor dem Split prüfen: erst `increaseOnly`/`error` implementieren, dann splitten – nicht umgekehrt (sonst doppelte Logik).

**Empfehlung:** Zuerst die Feature-Ergänzungen (diese Beispiele) in der bestehenden `LoxoneNumber` implementieren und testen; den Split erst machen, wenn danach noch mehr typspezifische Logik hinzukommt (z. B. dimmer-artige Rampen für Slider).

---

## InfoOnlyAnalog – Detailanalyse

Quelle: `LoxoneStructureFile.pdf` (Abschnitt *InfoOnlyAnalog* – "Virtual state"), Implementierung: `custom_components/loxone/sensor.py` (Setup-Loop Zeile 223 + Klasse `LoxoneSensor`).

### Implementiert
- Setup: `get_all(loxconfig, "InfoOnlyAnalog")` → `type: "analog"` → `LoxoneSensor` ✅
- State `value` → `native_value` (event handler hört auf `uuidAction`) ✅
- Detail `format` → Einheit (`native_unit_of_measurement`) + Anzeige-Präzision (`suggested_display_precision`) ✅
- Raum/Kategorie/Device-Zuordnung via `add_room_and_cat_to_value_values` + `get_or_create_device` ✅
- By Design read-only: die Spec kennt **keine** Commands ✅

### Wichtiger Befund: JSON-Typname weicht vom PDF-Abschnitt ab
- In `config_entry-loxone.json` (Miniserver **17.1.7**) gibt es **kein einziges** Control vom Typ `InfoOnlyAnalog`
- Stattdessen **10** Controls vom Typ **`analog`**, deren Struktur exakt der InfoOnlyAnalog-Spec entspricht (`details.format`, `states.value`)
- `get_all` vergleicht Typnamen **exakt** (`helpers.py` Zeile 125–135) → der Setup-Loop findet auf diesem Miniserver **nichts**
- Dieselbe Beobachtung bei einem anderen Typ: das Presence-Control heißt im JSON `presence`, in der Spec aber `PresenceDetector` (die States matchen exakt) – das JSON nutzt also teilweise abweichende Kurzformen gegenüber den PDF-Abschnittsnamen
- **Vor der Implementierung zu verifizieren:** Tauchen virtuelle States derzeit überhaupt als HA-Entitäten auf? Falls nein → Typliste erweitern (Beispiel 1)

### Nicht implementiert / nur teilweise implementiert
- `error`-State wird nicht ausgewertet (nicht in der Spec gelistet, aber in der echten Config auf **allen 10** `analog`-Controls vorhanden – daher der Punkt auf der To-do-Liste)
- `details.jLockable` / State `jLocked` werden nicht ausgewertet (bei Read-only und ohne Command nur als Attribut interessant)
- Der `format`-Zugriff ist nicht defensiv: `LoxoneSensor.__init__` (Zeile 448) nutzt `self.details["format"]` → `KeyError`, wenn das Detail fehlt
- `InfoOnlyText` (Spec-Abschnitt: `details.format` + State `text`) wird von keinem Setup-Loop abgedeckt – nur der separate Typ `TextState` (siehe Tabelle oben)

### Vorkommen in der echten Struktur (`config_entry-loxone.json`)
- **Kein** `InfoOnlyAnalog`-Eintrag, **10** `analog`-Einträge (z. B. `Aktuell` – Raum Außenbereich, Kat Klima)
- Struktur durchgängig: `details: {jLockable: false, format}`, `states: {value, error}`
- **Für alle 10:** `uuidAction` **ist identisch mit** `states.value` – virtuelle States broadcasten auf der Action-UUID. Der Code, der auf `uuidAction` hört, funktioniert daher weiterhin **korrekt** (kein Bug, sondern eine Loxone-Konvention)
- Typische Formate: `%.1f °C`
- **Wichtig für den Code:** `jLocked` fehlt (weil `jLockable: false`) → nie `states["jLocked"]`, immer `states.get(...)`

### Codebeispiele (Anleitung für spätere Sessions – NICHT ins Repo-Code-Verzeichnis übernehmen)

> Alle folgenden UUIDs sind generierte Beispiel-UUIDs, **nicht** aus der echten Config übernommen.

**Beispiel-Instanz (fiktiv, nachgebaut an `Aktuell`):**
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

#### 1. Setup-Loop: die JSON-Typnamen abdecken (Doppel-Matching)

`get_all` akzeptiert Listen (Prüfung `type in name`), daher ist kein separater Helfer nötig – plus ein Guard, dass ein virtueller State wirklich vorhanden ist:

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

> Vorher prüfen, ob die `analog`-Controls auf dem jeweiligen Miniserver wirklich virtuelle States sind (Entitätsliste gegen `controls` abgleichen). Auf MS 17.1 spricht alles dafür.

#### 2. `event_handler` defensiv: `uuidAction` ODER `states["value"]`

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

#### 3. Den `error`-State auswerten (echte Config!) + Icon-Warnung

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

Und als Attribut:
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

#### 4. `format` defensiv lesen (KeyError-Schutz)

```python
fmt = self.details.get("format", "") if isinstance(self.details, dict) else ""
self._attr_native_unit_of_measurement = clean_unit(fmt)
precision = self._parse_digits_after_decimal(fmt)
if precision:
    self._attr_suggested_display_precision = precision
```

#### 5. (Optional) `device_type` ↔ Gruppen-Zuordnung konsistent machen

Beim Lesen aufgefallen (vor der Implementierung prüfen, muss nicht Teil des Features sein):

```python
# sensor.py (LoxoneSensor) currently returns:
self.type = "Sensor analog"                       # line 477
"device_type": self.type + "_sensor"              # -> "Sensor analog_sensor"

# but __init__.py (line 567) checks for:
if device_type in ["analog_sensor", "Meter"]:      # -> no match
```

Lösung – **eine** Variante wählen:
```python
# Variant A: normalize the attribute (sensor.py, line 512)
"device_type": "analog_sensor"

# Variant B: extend the group check (__init__.py, line 567)
if device_type in ["analog_sensor", "Sensor analog_sensor", "Meter"]:
```
> Variante A ändert den `device_type`-Wert → bestehende HA-Templates/Automatisierungen, die darauf zugreifen, anpassen.

### Hinweise
- Virtuelle States sind strikt read-only – hier bewusst **kein** Command-Beispiel (Spec: keine Commands).
- `uuidAction == State-UUID` ist der Fall in der echten Config; der scheinbar "falsche" `uuidAction`-Zugriff im Code ist also korrekt – nur defensiv erweitern (Beispiel 2).
- Erst verifizieren, dass `analog` == virtueller State, **dann** das Matching erweitern (Beispiel 1) – sonst landen echte I/O-Punkte womöglich als Sensoren in HA.

---
## InfoOnlyDigital – Detailanalyse (Structure File vs. Implementierung)

Quelle: `LoxoneStructureFile.pdf` (Abschnitt *InfoOnlyDigital* – "Virtual state"), Implementierung: `custom_components/loxone/binary_sensor.py` (Setup-Schleife Zeile 68 + Klasse `LoxoneDigitalSensor`).

### Implementiert
- Setup: `get_all(loxconfig, "InfoOnlyDigital")` → `type: "digital"` → `LoxoneDigitalSensor` ✅
- State `active` → `is_on` (Wert `1.0` → on, sonst off; `None`/`unknown` bis zum ersten Event seit `127f42a`, das auch die `state`-Property-Overrides entfernt hat – `BinarySensorEntity.state` ist final) ✅
- `_state_uuid`-Zuweisung: wenn `active` in `states` → `uuidAction` (passt zur echten Config) ✅
- `device_class`-Map: `digital` ist **nicht** enthalten (nur `presence`/`smoke`) → `device_class = None` – funktional für virtuelle States in Ordnung ✅
- Read-only by Design: die Spec kennt **keine** Commands ✅

### Wichtiger Befund: Der JSON-Typname weicht vom PDF-Abschnitt ab
- In `config_entry-loxone.json` (MS **17.1.7**) gibt es **keine** Control des Typs `InfoOnlyDigital`
- Stattdessen **4** Controls vom Typ **`digital`**, deren `details` exakt der InfoOnlyDigital-Spec entsprechen (`text.{on,off}`, `color.{on,off}`, State `active`)
- `get_all` vergleicht exakt → die Setup-Schleife findet derzeit **nichts** (gleiche Situation wie bei InfoOnlyAnalog, siehe Abschnitt oben)
- Auch hier: `uuidAction` ist **identisch mit** `states.active` → der `uuidAction`-Zugriff im Code funktioniert

### Nicht implementiert / nur teilweise implementiert
- `details.text` (`on`/`off`-Texte) nicht ausgewertet – könnte als State-Label/Attribut dienen
- `details.color` (`on`/`off`-Textfarben, z. B. `#8DFF70`) nicht ausgewertet – nützlich für Frontend-Cards/Templates
- `details.image` (`on`/`off`-Bild-UUIDs, `onColor`/`offColor` seit **13.1**) nicht ausgewertet
- `details.jLockable`/`jLocked` nicht ausgewertet
- `if/if/elif`-Kette in `LoxoneDigitalSensor.__init__` (Zeile 117–122): die `elif "active"` hängt am `presence`-`if`, nicht am `smoke`-`if` – derzeit harmlos (die Spec kennt keinen `active`-State für SmokeAlarm), aber fragil

### Vorkommen in der echten Struktur (`config_entry-loxone.json` / `LoxApp3.json`)
- **Kein** `InfoOnlyDigital`-Eintrag, **4** `digital`-Einträge: `DigiEingangTest`, `Internetverbindung`, `Triggier Licht`, `Onlinestatus Loxone Extension`
- Struktur durchgängig: `details: {jLockable: false, text: {off, on}, color: {off, on}}`, `states: {active}`
- **Kein** `image`-Detail vorhanden (nur `text`+`color`) → den Code für `image` defensiv mit `.get()` bauen
- **Für alle 4:** `uuidAction` **ist identisch mit** `states.active`
- Beispiel-Texte/Farben (Struktur, keine UUIDs): `text.on: "Ein"`, `text.off: "Aus"`, `color.on: "#8DFF70"`, `color.off: "#FF0054"`

### Codebeispiele (Anleitung für spätere Sessions – NICHT ins Repo-Code-Verzeichnis übernehmen)

> Alle untenstehenden UUIDs sind generierte Beispiel-UUIDs, **nicht** aus der echten Config übernommen.

**Beispielinstanz (fiktiv, nach dem Vorbild von `DigiEingangTest`):**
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

#### 1. Setup-Schleife: die JSON-Typnamen abdecken (doppeltes Matching)

```python
for sensor in get_all(loxconfig, ["InfoOnlyDigital", "digital"]):
    # Guard: the spec-defined state must exist (no foreign I/O point)
    if "active" not in sensor.get("states", {}):
        continue
    sensor = add_room_and_cat_to_value_values(loxconfig, sensor)
    sensor.update({"type": "digital"})
    entities.append(LoxoneDigitalSensor(**sensor))
```

#### 2. `_state_uuid` defensiv zuweisen (+ die Kette sauberer machen)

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

> Im bestehenden Code hängt die Kette am `presence`-`if` (nicht `smoke`). Mit einer sauberen `if/elif/else`-Reihenfolge kann ein künftiger `active`-State auf SmokeAlarm die smoke-spezifische UUID nicht mehr überschreiben.

#### 3. `text` on/off als Attribute (State-Labels fürs Frontend)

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
> Der HA-State selbst bleibt `on`/`off` (Vorgabe für binary sensor); die Texte sind nur Anzeigehilfen in Cards/Templates.

#### 4. `color` und `image` als Attribute (inkl. `onColor`/`offColor` seit 13.1)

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

> `image`-Werte sind **Loxone-Bild-UUIDs**, keine HA-Icons → als Rohdaten bereitstellen und in Custom-Cards verwenden. Der Image-Endpoint des Miniservers ist in der Spec **nicht** dokumentiert – vor einem Icon-Mapping empirisch prüfen, nicht raten.

#### 5. (Optional) Icon je State, falls kein `image`-Detail existiert

```python
@property
def icon(self):
    if self._image_on or self._image_off:
        return None            # custom images present -> use the attribute
    return "mdi:toggle-switch"  # placeholder icon for the virtual state
```

### Hinweise
- Kein Write/Command-Beispiel (Spec: keine Commands) – `jLocked` hat hier keine Wirkung, nur als Attribut denkbar.
- Das `device_type`-Attribut ist `"digital"`, aber der Gruppencheck in `__init__.py` (Zeile 569) erwartet `"digital_sensor"` → **die Gruppe "Loxone Digital Sensors" bleibt derzeit leer** (bitte vor der Implementierung im laufenden System verifizieren); analoger Fall zu InfoOnlyAnalog-Beispiel 5.
- `LOXONE_DEVICE_CLASS_MAP` kennt nur `presence`/`smoke` – für virtuelle States `device_class = None` lassen (keine passende HA-Klasse).
- Vor dem Erweitern des Matchings (Beispiel 1) verifizieren, dass `digital` wirklich nur virtuelle States abdeckt.

---

## Meter – Detailanalyse (Structure File vs. Implementierung)

Quelle: `LoxoneStructureFile.pdf` (Abschnitt *Meter*), Implementierung: `sensor.py` (`LoxoneMeterSensor` + Setup-Schleife ab Zeile 232).

### Implementiert
- Erstellt Sub-Sensoren für `actual`, `total`, `totalNeg`, `storage` (je nach Vorhandensein im `states`-Block) ✅
- Formatiert `actualFormat`, `totalFormat`, `storageFormat` → Einheit je Sub-Sensor ✅
- Gemeinsame `DeviceInfo` je Meter (`create_device_info_from_sensor`) ✅
- `model` aus `details.type` (z. B. `legacy` → "Legacy Meter") ✅

### Nicht implementiert / nur teilweise implementiert
**States (nicht abgedeckt):**
- `totalDay`, `totalWeek`, `totalMonth`, `totalYear` (Zählerstände heute/Woche/Monat/Jahr)
- `totalNegDay`, `totalNegWeek`, `totalNegMonth`, `totalNegYear` (nur für bidirektionale Typen)

**Commands:**
- `reset` (setzt alle Werte auf 0) – **nicht implementiert**

**Details:**
- `totalFormatNeg` (Format für `totalNeg`) – **nicht ausgewertet** (siehe Bug unten)
- `displayType` (Darstellung: Tank/Batterie/…), `powerName`, `storageMax` (entspricht 100 % Füllstand) nicht ausgewertet
- `statisticV2`-Unterstützung (ab MS 13.01) nicht geprüft

### Bug-Funde im Code
Die Setup-Schleife (ab Zeile 237) weist `totalNeg` das Format **`totalFormat`** zu:
```python
("totalNeg", "Total Neg", "totalFormat"),   # this is how it is in the code
```
Laut Structure File gehört dort `totalFormatNeg` hin (eigenes Detail, nur für bidirektionale Typen). Bei einem bidirektionalen Meter mit anderem Vorzeichen-Format wird also das **falsche** Format verwendet.

### Vorkommen in der echten Struktur (`config_entry-loxone.json` / `LoxApp3.json`)
- 1 Instanz: `Verbrauchszähler`, `details.type: "legacy"` (altes Meter-Objekt)
- Formate: `actualFormat: %.3fkW`, `totalFormat: %.1fkWh`
- States: **nur** `actual` + `total` (kein `totalNeg`/`storage`/Zeiträume) → es entstehen genau 2 Sub-Sensoren

### Codebeispiele (Anleitung für spätere Sessions – NICHT ins Repo-Code-Verzeichnis übernehmen)

> Alle untenstehenden UUIDs sind generierte Beispiel-UUIDs, **nicht** aus der echten Config übernommen.

**Beispielinstanz (fiktiv, bidirektional mit allen States):**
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

#### 1. Bug beheben: `totalNeg` mit `totalFormatNeg`

In der Setup-Schleife (ab Zeile 237) den Format-Key korrigieren – `totalNeg` soll `totalFormatNeg` verwenden, mit Fallback auf `totalFormat` (falls `totalFormatNeg` fehlt, z. B. unidirektional):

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

#### 2. Zeitraum-States ergänzen (totalDay/Week/Month/Year)

Die Schleife deckt nur `actual`/`total`/`totalNeg`/`storage` ab. Die Zeiträume-Zähler kommen als zusätzliche Sub-Sensoren hinzu – das Format ist jeweils `totalFormat`:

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

#### 3. Command `reset` als Entity-Service

`reset` setzt alle Werte auf 0 – als plattform-spezifischer Service (Spec: "Resets all values to 0"). Drei Bausteine sind nötig (Registrierung + `services.yaml` + `translations`):

**(a) `sensor.py` – Registrierung in `async_setup_entry()` nach `async_add_entities(entities)`:**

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

**(c) `custom_components/loxone/translations/de.json` unterhalb von `"services"`:**

```json
"meter_reset": {
  "name": "Zähler zurücksetzen",
  "description": "Setzt alle Werte eines Loxone Meters zurück (Loxone-Command 'reset')."
}
```

**(d) `custom_components/loxone/translations/en.json` analog:**

```json
"meter_reset": {
  "name": "Reset meter",
  "description": "Resets all values of a Loxone meter (Loxone command 'reset')."
}
```

**(e) Methode in `LoxoneMeterSensor`** (macht nur am übergeordneten Meter Sinn – die Sub-Sensoren teilen sich `uuidAction` nicht mit dem Parent):

```python
async def async_meter_reset(self) -> None:
    """Loxone command 'reset': sets all counter values to 0."""
    # IMPORTANT: for a sub-sensor, self.uuidAction is the state UUID,
    # not the action UUID of the meter! Reset must point to the PARENT.
    parent_uuid = getattr(self, "_parent_id", None) or self.uuidAction
    self.hass.bus.async_fire(SENDDOMAIN, dict(uuid=parent_uuid, value="reset"))
    self.async_schedule_update_ha_state()
```

> **Stolperfalle:** In der Setup-Schleife wird `"uuidAction": sensor["states"][state_key]` gesetzt – der Sub-Sensor bekommt also die **State**-UUID als `uuidAction`. Ein `reset` muss aber an die **Action**-UUID des übergeordneten Meter gehen. Deshalb auch `"parent_id": sensor["uuidAction"]` im Sub-Sensor-Konstruktor mitführen (siehe Beispiele 1/2 – `parent_id` ist dort bereits enthalten) und in `LoxoneMeterSensor.__init__` als `self._parent_id` ablegen.

#### 4. `storageMax` als Attribut (Füllstand in Prozent)

Bei `type: storage` entspricht `storageMax` 100 % Füllstand – als Attribut am `Level`-Sub-Sensor:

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

### Hinweise
- **Kein Write/Zähler-Reset ohne die Parent-UUID** – siehe die Stolperfalle in Beispiel 3.
- `displayType` (0 = regular) ist nur ein UI-Hinweis der App – ohne Wirkung für HA, außer man möchte ein Custom-Icon wählen.
- `statisticV2` (ab MS 13.01): vor der Implementierung von Langzeitstatistiken prüfen, ob `loxconfig` das Feld `statisticV2` oder `statistic` liefert.
- Der `model`-Name in `DeviceInfo` nutzt nur `details.type` – bei Typen ohne `details` bleibt er "Meter".

---

## TextInput – Detailanalyse (Structure File vs. Implementierung)

Quelle: `LoxoneStructureFile.pdf` (Abschnitt *TextInput*), Implementierung: **zwei** Plattformen:
- `custom_components/loxone/text.py` (`LoxoneText`, `TextEntity`) – die editierbare Variante
- `custom_components/loxone/sensor.py` (`LoxoneTextSensor`, `SensorEntity`) – Read-only-Variante (parallel!)

### Implementiert
- State `text` → Sensorwert (`LoxoneTextSensor`) oder `native_value` (`LoxoneText`) ✅
- Command `{text}` → Wert setzen (`async_set_value` in beiden Klassen) ✅
- `LoxoneText` hat `device_info`, `icon`, `assumed_state` ✅

### Unterschiede zwischen den beiden Implementierungen
| Feature | `LoxoneTextSensor` (sensor.py) | `LoxoneText` (text.py) |
|---|---|---|
| HA-Plattform | `sensor` (Read-only-UI) | `text` (editierbar) |
| `event_handler` prüft | `states["text"]` | `uuidAction` (!) |
| `async_set_value` | ja | ja |
| `extra_state_attributes` | `device_type` | `state_uuid`, `device_type` |

> **Auffällig:** `LoxoneText.event_handler` prüft `self.uuidAction`, nicht `states["text"]` – das funktioniert nur, weil der Miniserver TextInput-Events manchmal auf der Action-UUID sendet. Inkonsistent zu `LoxoneTextSensor`.

### Nicht implementiert / nur teilweise implementiert
- **Limits:** `TextEntity` unterstützt `native_min`/`native_max` (Textlänge) – nicht gesetzt
- `jLocked` nicht ausgewertet (`async_set_value` nicht blockiert) – **Achtung:** `jLocked` ist in der TextInput-Spec **nicht** dokumentiert, kommt aber mit `details.jLockable: true` vor (siehe das Switch-Muster)
- `format`/Längenlimit wird nicht aus der Config gelesen
- Doppelte Entität (sensor + text) für denselben Block – potenzielle Redundanz

### Vorkommen in der echten Struktur (`config_entry-loxone.json` / `LoxApp3.json`)
- **Keine** TextInput-Instanz vorhanden (weder `text.py` noch `sensor.py` wird befüllt)
- Für Limits/`jLocked` gibt es daher **kein reales Beispiel** – die untenstehenden Beispiele sind rein aus Spec + Code abgeleitet
- `TextState` (eigener Typ, z. B. `Lamellen Pos`) ist **nicht** TextInput und wird von `text.py` nicht abgedeckt – nur `get_all(loxconfig, ["TextInput"])`

### Codebeispiele (Anleitung für spätere Sessions – NICHT ins Repo-Code-Verzeichnis übernehmen)

> Alle untenstehenden UUIDs sind generierte Beispiel-UUIDs, **nicht** aus der echten Config übernommen (da keine reale Instanz existiert).

**Beispielinstanz (fiktiv):**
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

#### 1. Initialisierung in `__init__` (beide Klassen)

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

#### 2. `jLocked` in `event_handler` ergänzen (defensiv)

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

#### 3. `async_set_value` bei Lock blockieren + Längenprüfung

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

#### 4. Attribute exponieren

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

#### 5. (Optional) `event_handler` von `LoxoneText` konsistent machen

`LoxoneText` prüft derzeit `uuidAction` statt `states["text"]` – für Konsistenz mit `LoxoneTextSensor`:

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

> Hinweis: Da `TextInput` in der Spec **keine** Limits definiert (`minLength`/`maxLength` sind **nicht** im Structure-File-PDF), sollten `_attr_native_min`/`native_max` nur gesetzt werden, wenn der Miniserver diese Felder tatsächlich liefert – andernfalls gilt der HA-Default (unbegrenzt). Der `jLocked`-Guard ist defensiv: fehlt der State, passiert nichts (via `states.get()`).

---

## PresenceDetector – Detailanalyse (Structure File vs. Implementierung)

Quelle: `LoxoneStructureFile.pdf` (Abschnitt *PresenceDetector*, Seite 113), Implementierung: `custom_components/loxone/binary_sensor.py` (`LoxoneDigitalSensor`, Setup-Schleife ab Zeile 73, `type="presence"`).

### Implementiert
- Setup: `get_all(loxconfig, "PresenceDetector")` → `type: "presence"` → `LoxoneDigitalSensor` ✅
- State `active` → `is_on` (1.0 → on, sonst off) ✅
- `device_class`-Map: `presence` → `BinarySensorDeviceClass.PRESENCE` ✅
- State-UUID-Zuweisung: der Zweig `elif "active" in self.states` (Zeile 121) wählt `states["active"]`... **Achtung:** die Kette ist `if smoke / if presence / elif active` – bei presence greift das zweite `if`, daher ist `_state_uuid = states["active"]` bei diesem Typ korrekt ✅

### Nicht implementiert / nur teilweise implementiert
**States (nicht ausgewertet):**
- `activeSince` – Zeitstempel (Sekunden seit 2009), zu dem Präsenz erkannt wurde
- `time` – aktuelle Nachlaufzeit (TH, Restzeit, die der Melder noch an bleibt)
- `locked` – Melder ist gesperrt (deaktiviert)
- `infoText` – Grund, warum der Melder gesperrt ist (z. B. von `deactivate`)
- `jLocked` – Objekt-Sperre (vorhanden bei jLockable-Instanzen; nicht in der PDF-State-Liste, aber in der echten Config)
- `lockedUntil` / `activeUntil` – **nicht in der Spec**, aber in der echten Config vorhanden: Ende eines gesperrten (`deactivate/{value}`) bzw. erzwungen-aktiven (`presence/{value}`) Zeitraums
- `events` – **nicht in der Spec**, in der echten Config vorhanden (Event-Feed des Trackers)

**Commands (nicht implementiert):**
- `{value}` – Wert für den virtuellen Eingang (zwischen min und max; min/max liefert die Spec nicht)
- `time/{value}` – die Nachlaufzeit setzen
- `presence/{value}` – Präsenz für die angegebene Dauer erzwingen
- `deactivate/{value}` – Präsenz für die angegebene Dauer ausschalten

**Details (nicht ausgewertet):**
- `parameterConnections` – Bitmaske der durch Logik gesteuerten Parameter; **Bit0 = "time" ist gesperrt** (ein gesendetes `time/{value}` würde dann ignoriert)

**Subcontrols:**
- `trackerSubcontrol` (Typ `Tracker`, State `entries`, Detail `maxEntries`) nicht exponiert – könnte später die zuletzt erkannten Präsenz-Events als Attribute zeigen

**Einschränkung von binary sensor:** `BinarySensorEntity` ist read-only. Die vier Commands brauchen **Custom-Entity-Services** (wie `enable_sun_automation`/`quick_shade` in `cover.py`) oder eine zusätzliche Control-Entität.

### Vorkommen in der echten Struktur (`config_entry-loxone.json` / `LoxApp3.json`)
- 1 Instanz: `Präsenz`
- `details: {jLockable: true, parameterConnections: 0}` → der `jLocked`-State **ist** vorhanden
- Vorhandene States: `jLocked`, `active`, `locked`, `time`, `activeSince`, `infoText`, `events`, `lockedUntil`, `activeUntil`
- Subcontrol `…/sensors`: Typ `Tracker`, `details.maxEntries: 50`, `states.entries`
- **Hinweis zum Typnamen:** auf diesem Miniserver ist der Typ `PresenceDetector` (genau wie im PDF). Nicht die für andere Typen erwähnte kürzere `presence`-Variante annehmen – weiter `PresenceDetector` matchen und vor dem Erweitern die echte Config prüfen.

### Codebeispiele (Anleitung für spätere Sessions – NICHT ins Repo-Code-Verzeichnis übernehmen)

> Alle untenstehenden UUIDs sind generierte Beispiel-UUIDs, **nicht** aus der echten Config übernommen.

**Beispielinstanz (fiktiv):**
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

#### 1. Loxone-Zeitstempel: Sekunden seit 2009

`activeSince`, `lockedUntil` und `activeUntil` sind **Sekunden seit 2009-01-01 00:00** (Loxone-Epoche), nicht Unix-Epoche. Für die Anzeige umrechnen:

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

#### 2. Initialisierung in `__init__`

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

#### 3. States in `event_handler` auswerten

Die presence-spezifischen States nur auswerten, wenn `self.type == "presence"` – die Klasse teilt sich SmokeAlarm, und States, die die jeweils andere Seite nicht hat, dürfen nicht crashen:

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

#### 4. Commands als Custom-Entity-Services

`BinarySensorEntity` ist read-only, daher werden die Loxone-Commands als **plattform-spezifische Services** exponiert – dasselbe Drei-Bausteine-Muster wie bei `enable_sun_automation`/`quick_shade`:

**(a) `binary_sensor.py` – Registrierung in `async_setup_entry()` (nach `async_add_entities(entities)`):**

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

**(b) Methoden in `LoxoneDigitalSensor` (presence-Zweig):**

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

> **Commands gegen `jLocked`/`locked` absichern:** wenn `states.locked` true ist, ist der Melder deaktiviert und `presence/…` hat keine Wirkung; wenn `locked`/`jLocked` true ist, wird `time/…` ignoriert (mit `parameterConnections` Bit0 gehört "time" ohnehin der Logik). Vorgeschlagene Regel: alle drei Services blockieren, solange `self._locked or self._j_locked`.

**(c) `custom_components/loxone/services.yaml` – Einträge:**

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

**(d) `custom_components/loxone/translations/de.json` unterhalb von `"services"`:**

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

Mit den analogen englischen Einträgen in `translations/en.json` (und `cs.json`, falls gepflegt).

#### 5. Die neuen States als Attribute exponieren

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

**Optional:** das Ende einer erzwungenen/gesperrten Dauer im UI mitverfolgen – solange `activeUntil` in der Zukunft liegt, kann der Sensor `on` melden, obwohl `active` bereits `0` ist:

```python
@property
def is_on(self) -> bool | None:
    if self.type != "presence":
        return self._state == self._on_state
    if self._state == self._on_state:
        return True
    return False   # (optional extension: also True while activeUntil is in the future)
```

> Vor der Implementierung empirisch prüfen, ob der Miniserver einen erzwungenen Präsenz-Zeitraum (`presence/{value}`) umsetzt, indem er `active` durchgehend auf 1 hält oder nur `activeUntil` füllt – die Spec beschreibt das Zusammenspiel von `active` und `activeUntil` nicht.

#### 6. (Optional) Tracker-Subcontrol als Attribute

Das Subcontrol `…/sensors` (Typ `Tracker`, State `entries`, Detail `maxEntries: 50`) enthält die zuletzt erkannten Präsenz-Events. Eine minimale Read-only-Variante – den `entries`-State in `event_handler` auflösen und als Attributliste exponieren:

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

> Hinweis: `subControls` ist in dieser Integration nicht Teil von `self.states` – die Entry-UUID des Subcontrols muss in der Setup-Schleife extrahiert werden (z. B. `sensor.get("subControls", {}).get("…/sensors", {}).get("states", {}).get("entries")` und über einen Hilfs-Key an der Entität abgelegt werden. Das exakte Event-Format von `entries` deckt die Spec nicht ab – vor der Implementierung empirisch prüfen.

### Hinweise
- Die Kette in `LoxoneDigitalSensor.__init__` (ab Zeile 117) ist fragil: die `elif "active"` hängt am `presence`-`if`, nicht am `smoke`-`if`. Derzeit harmlos (SmokeAlarm hat keinen `active`-State), aber wenn sich States ändern, könnte `states["active"]` auf einer SmokeAlarm-Instanz einen `KeyError` werfen. Gleicher Befund wie im Abschnitt InfoOnlyDigital.
- SmokeAlarm teilt sich diese Klasse – bei der Implementierung der presence-States immer mit `if self.type == "presence"` und `self.states.get(...)` absichern.
- `parameterConnections` (Detail) markiert logik-gesteuerte Parameter; laut Spec ist bisher nur Bit0 ("time") definiert. Wenn Bit0 gesetzt ist, sollte auch ein `time/{value}`-Command in der UI blockiert/unterdrückt werden – die reale Instanz hat derzeit `parameterConnections: 0` (nichts gesperrt).

---

## SmokeAlarm – Detailanalyse (Structure File vs. Implementierung)

Quelle: `LoxoneStructureFile.pdf` (Abschnitt *SmokeAlarm*, S. 120 f.), Implementierung: `custom_components/loxone/binary_sensor.py` (`LoxoneDigitalSensor`, Setup-Schleife ab Zeile 78, `type="smoke"`).

### Implementiert
- Setup: `get_all(loxconfig, "SmokeAlarm")` → `type: "smoke"` → `LoxoneDigitalSensor` ✅
- State `level` → `_state_uuid` → `is_on` (jede Stufe > 0 = Alarm, inkl. Pre Alarm; fehlender State fällt auf `uuidAction` zurück) ✅
- `device_class`-Map: `smoke` → `BinarySensorDeviceClass.SMOKE` ✅
- `areAlarmSignalsOff` wird bewusst **nicht** als Alarmzustand gelesen: er zeigt nur, ob die Alarmsignale (Sirene/Sounder) stummgeschaltet oder quittiert sind – ein anderes Signal als der Alarmpegel (PS-04).

### Nicht implementiert / nur teilweise implementiert
**States (nicht ausgewertet):**
- `nextLevel` – ID des nächsten Alarm-Levels: `1` = Silent, `2` = Acoustic, `3` = Optical, `4` = Internal, `5` = External, `6` = Remote
- `nextLevelDelay` / `nextLevelDelayTotal` – verbleibende/gesamte Sekunden, bis der nächste Level eskaliert (Parameter D1–D6 in Loxone Config; `nextLevelDelay` zählt jede Sekunde hoch)
- `acousticAlarm` – `1` nur, wenn am "Qh"-Ausgang etwas verbunden ist **und** der Main Alarm aktiv ist
- `testAlarm` – `0`/`1` Übungsalarm aktiv
- `alarmCause` – Bitmaske der Ursachen: `0x01` Rauch, `0x02` Wasser, `0x04` Temperatur, `0x08` Lichtbogen (kombinierbar)
- `startTime` – Zeitstempel des Alarmbeginns (vermutlich Loxone-Epoche, Sekunden seit 2009 – vgl. PresenceDetector)
- `timeServiceMode` – verbleibende Sekunden im Servicemodus; `99999` = unendlich
- `sensors` – **DEPRECATED** (wird von einem Subcontrol abgedeckt), pipe-getrennte Sensorliste; nicht implementieren

**Commands (nicht implementiert):**
- `mute` – die Sirene stummschalten
- `confirm` – den Alarm quittieren (schaltet auch die Alarmsignale ab → `areAlarmSignalsOff`)
- `servicemode/{number}` – `0` = aus, `1` = unendlich (`timeServiceMode` → 99999), `>1` = Dauer in Sekunden
- `startDrill` – einen Testalarm starten (ab MS 10.3)

**Details (nicht ausgewertet):**
- `hasAcousticAlarm` – ob überhaupt ein akustischer Alarm (Qh) konfiguriert ist
- `availableAlarms` – Bitmaske der überwachten Alarmtypen: `0x01` Rauch, `0x02` Wasser, `0x04` Temperatur, `0x08` Lichtbogen (ab MS 9.3)

**Anmerkung zum Subcontrol:** laut PDF wird der alte `sensors`-State von einem Subcontrol abgedeckt – sein exaktes Layout ist in der Spec nicht beschrieben.

### Vorkommen in der echten Struktur (`config_entry-loxone.json` / `LoxApp3.json`)
- **Keine** SmokeAlarm-Instanz vorhanden – die Codebeispiele unten sind **rein aus Spec + Code** abgeleitet, eine Verifikation an einer realen Instanz ist nicht möglich (anders als bei PresenceDetector).
- Konsequenz: im Code nie Werte aus einer echten Config annehmen; defensiv bleiben (`states.get(...)`, `details.get(...)`), weil alle oben genannten States in der Praxis optional sind.
- Die `_state_uuid`-Zuweisung liest `self.states.get("level") oder self.uuidAction` – ein fehlender State kann das Setup nicht mehr zum Absturz bringen (bei Außenstehendem: `.get()`-Muster gilt für alle SmokeAlarm-States, da keine reale Instanz zur Verifikation existiert).

### Codebeispiele (Anleitung für spätere Sessions – NICHT ins Repo-Code-Verzeichnis übernehmen)

> Alle untenstehenden UUIDs sind generierte Beispiel-UUIDs, **nicht** aus der echten Config übernommen (es existiert keine reale Instanz).

**Beispielinstanz (fiktiv, nach dem Vorbild der Spec):**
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

#### 1. smoke-Attribute in `__init__` initialisieren (die State-UUID liest seit `6f90986` bereits `level`)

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

#### 2. States in `event_handler` auswerten (auf `smoke` beschränkt)

Dasselbe Muster wie bei den presence-States oben – die Klasse wird geteilt, also liegt alles hinter `if self.type == "smoke"`:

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

#### 3. Alarm-Level-/Ursachen-Labels (für Attribute und UI-Text)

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

#### 4. Commands als Custom-Entity-Services

Dasselbe Drei-Bausteine-Muster wie bei PresenceDetector (Registrierung + `services.yaml` + Translations).

**(a) `binary_sensor.py` – Registrierung in `async_setup_entry()` (nach `async_add_entities(entities)`):**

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

**(b) Methoden in `LoxoneDigitalSensor` (smoke-Zweig):**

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

**(c) `custom_components/loxone/services.yaml` – Einträge:**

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

**(d) `custom_components/loxone/translations/de.json` unterhalb von `"services"`:**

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

Mit den analogen englischen Einträgen in `translations/en.json` (und `cs.json`, falls gepflegt).

**(e) Sicherheitsbetrachtung für `startDrill` / `servicemode`:** beide betreffen ein *sicherheitsrelevantes* Gerät. Empfehlung, sie einzuschränken:
- Die Services nur exponieren (keine direkte UI-Anbindung), und
- `servicemode` in Automatisierungen wie einen State behandeln: solange `timeServiceMode` > 0, ist der Alarm **eingeschränkt** – das als Attribut (oder zusätzlichen `binary_sensor` mit ` troubleshooting`-Device-Class) exponieren, damit Integrationen warnen können.

#### 5. Die neuen States als Attribute exponieren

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

#### 6. (Optional) Warnung bei Eskalation

Der Kernwert der neuen States ist der **Eskalations-Countdown**, während niemand anwesend ist:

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

> Ein Alarm jenseits von Level 1 (`level == 2` oder `nextLevelDelay > 0`) ist ein sinnvoller Trigger für HA-Benachrichtigungen, schon bevor `areAlarmSignalsOff` kippt – als Folgetemplate vorgeschlagen, nicht als Änderung an der Entität.

### Hinweise
- `sensors` (State) ist in der Spec explizit **DEPRECATED** – ignorieren; der Nachfolger ist das Subcontrol (nicht weiter spezifiziert).
- `acousticAlarm` kann nur `1` sein, wenn der "Qh"-Ausgang in Loxone Config verdrahtet ist **und** der Main Alarm aktiv ist. `hasAcousticAlarm` in details verrät, ob Qh überhaupt konfiguriert ist – damit eine irreführende `acoustic_alarm: false`-Anzeige unterdrücken.
- `availableAlarms` und `alarmCause` nutzen **dieselbe** Bitmaske (0x01 Rauch, 0x02 Wasser, 0x04 Temperatur, 0x08 Lichtbogen) – eine gemeinsame Mapping-Tabelle genügt.
- Es existiert keine reale Instanz in `config_entry-loxone.json` – vor der Implementierung **an einem echten Alarm verifizieren** (oder an einem Test-Miniserver): insbesondere das exakte Event-Format von `nextLevelDelay` (Sekunden-Ticks könnten 60+ Events pro Minute erzeugen) und ob `startTime` wirklich Sekunden seit 2009 sind.
- Dieselbe fragile Kette `if smoke / if presence / elif active` wie im PresenceDetector-Abschnitt beschrieben – beim Anfassen dieses Bereichs aufräumen.

---

## Alarm – Detailanalyse (Structure File vs. Implementierung)

Quelle: `LoxoneStructureFile.pdf` (Abschnitt *Alarm*, S. 26–28), Implementierung: `custom_components/loxone/alarm_control_panel.py` (`LoxoneAlarm`).

### Implementiert
- Setup: `get_all(loxconfig, "Alarm")` → `LoxoneAlarm` ✅
- `async_alarm_disarm` → Command `off` (secured: `SECUREDSENDDOMAIN` mit dem *Text*-Code – Commit `d13ef23` hat die Text-Code-Akzeptanz wiederhergestellt) ✅
- `async_alarm_arm_home` → `delayedon/0` (verzögert scharf schalten **ohne** Bewegung) ✅
- `async_alarm_arm_away` → `delayedon/1` (verzögert scharf schalten **mit** Bewegung) ✅
- Ausgewertete States: `armed`, `level`, `disabledMove`, `armedAt`, `nextLevelAt`, `armedDelay`, `armedDelayTotal` ✅
- `alarm_state`-Mapping: `level >= 1` → `TRIGGERED`; `armedDelay or armedAt` → `ARMING`; `armed + disabledMove` → `ARMED_HOME`; `armed` → `ARMED_AWAY`; sonst `DISARMED` ✅
- Der `_state_uuid(...)`-Helper macht jede State-Suche bereits defensiv ✅
- Secured-Behandlung: `code_arm_required` + `CodeFormat.TEXT` für `isSecured: true`, sonst ohne Code ✅

### Nicht implementiert / nur teilweise implementiert
**States (nicht ausgewertet):**
- `nextLevel` / `nextLevelDelayTotal` – Eskalations-Info: welcher Level als nächstes eskaliert und die Gesamtverzögerung (Parameter D1–D6)
- `nextLevelDelay` – **DEPRECATED seit 13.0** (`nextLevelAt` verwenden) – nicht implementieren
- `startTime` – Zeitstempel, wann der Alarm ausgelöst hat (wird nur für die Event-Historie-Anzeige genutzt)
- `jLocked` – Objekt-Sperre (`details.jLockable: true`, in der echten Config vorhanden)
- `sensors` – **DEPRECATED** (wird vom `Tracker`-Subcontrol abgedeckt) – nicht implementieren
- `events` – nicht in der Spec, in der echten Config vorhanden (Event/Tracker-Feed)

**Commands (nicht implementiert):**
- `on` – sofort scharf schalten (ohne Verzögerung)
- `on/{0|1}` – sofort scharf, 0 = ohne Bewegung, 1 = mit Bewegung (ab 7.4.4.14)
- `delayedon` (ohne `/number`) – scharf schalten mit dem konfigurierten Verzögerungsparameter "Da" – vermutlich bewusst nicht genutzt; der Code hardcodet `/0` und `/1`
- `quit` – den Alarm quittieren (das Gegenstück zu "off" im *ausgelösten* Zustand: stoppt Sirene/Alarm-Aktionen, ohne zu entscharfen)
- `dismv/{0|1}` – Bewegungserkennung **im scharfen Zustand** vorübergehend deaktivieren/aktivieren

**Details (nicht ausgewertet):**
- `presenceConnected` – ob ein Präsenzmelder an "DisMv" angeschlossen ist (relevant für das `dismv`-Feature: ohne Präsenz ergibt "mit Bewegung scharf schalten" keinen Sinn)
- `alert` – laut Spec "Not used" – überspringen

### Semantischer Befund, der dokumentiert werden sollte (empirisch prüfen)
`armedAt` ist ein **Unix-Zeitstempel, wann die Anlage scharf geschaltet wurde** (initial `0`) und bleibt im scharfen Zustand gesetzt, anders als `armedDelay` (deprecated, zählt herunter). Die aktuelle `alarm_state`-Kette prüft `ARMING` **vor** den scharfen States:

```python
if self._level >= 1.0:                  return TRIGGERED
if self._armed_delay or self._armed_at: return ARMING
if self._state and self._disabled_move: return ARMED_HOME
...
```

Bleibt `armedAt` **nach** Ablauf der Scharfschalt-Verzögerung auf einem Wert ungleich 0 stehen (was der Spec-Wortlaut nahelegt – es ist der Scharfschalt-*Zeitstempel*, kein Countdown), würde jeder scharfe Zustand für immer als `ARMING` maskiert. Zwei mögliche Fixes, je nachdem, was der Miniserver tatsächlich sendet:

```python
# Variant A - armedAt is only > 0 while arming (verify!):
# no change needed; just document the interplay.

# Variant B - armedAt persists: ARMING only while the countdown is in the future
import time
if self._armed_delay or (self._armed_at and self._armed_at > time.time()):
    return AlarmControlPanelState.ARMING
```

> Vor Änderungen an der Property am realen System verifizieren (mit Verzögerung scharf schalten und die `armedAt`/`armedDelay`-Events beobachten).

### Vorkommen in der echten Struktur (`config_entry-loxone.json` / `LoxApp3.json`)
- 1 Instanz: `Alarmanlage`, `isSecured: true`
- `details: {jLockable: true, alert: true, presenceConnected: true}`
- States: `jLocked`, `armed`, `nextLevel`, `nextLevelDelay`, `nextLevelDelayTotal`, `level`, `startTime`, `armedAt`, `nextLevelAt`, `armedDelay`, `armedDelayTotal`, `sensors`, `disabledMove`, `events`
- Subcontrol `…/sensors`: Typ `Tracker`, `maxEntries: 40` (Nachfolger des deprecated `sensors`-State)

### Codebeispiele (Anleitung für spätere Sessions – NICHT ins Repo-Code-Verzeichnis übernehmen)

> Alle untenstehenden UUIDs sind generierte Beispiel-UUIDs, **nicht** aus der echten Config übernommen.

**Beispielinstanz (fiktiv, nach dem Vorbild der echten Config):**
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

#### 1. `jLocked` + `nextLevel`/`startTime` in `event_handler` auswerten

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

mit den analogen `__init__`-Defaults:

```python
self._j_locked = False
self._next_level = None
self._start_time = None
```

#### 2. Commands `quit` und `dismv` als Panel-Methoden

Das HA-Alarmpanel hat keine UI-Aktion für "laufenden Alarm quittieren, ohne zu entscharfen" und keine für "Bewegung im scharfen Zustand deaktivieren" – beide als **Entity-Services** exponieren (Drei-Bausteine-Muster):

**(a) `alarm_control_panel.py` – Registrierung nach `async_add_entities(entities, True)`:**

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

**(b) Methoden in der Klasse `LoxoneAlarm`:**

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

**(d) Translations `{de,en}.json` unter `"services"`:**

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

Mit den analogen englischen Einträgen.

#### 3. Sofort-Scharfschalten `on/{0|1}` als Arm-Varianten

`scharf mit Bewegung` mappt auf `ARMED_AWAY`, `ohne Bewegung` auf `ARMED_HOME` (konsistent mit dem bestehenden `disabledMove` → `ARMED_HOME`-Reading im Code). Die Sofort-Varianten umgehen die konfigurierte "Da"-Verzögerung:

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

> Der `_send`-Helper ist zugleich ein Refactoring-Vorschlag: `async_alarm_disarm`/`arm_home`/`arm_away` wiederholen alle den secured/unsecured-Dispatch-Block. Mit dem Helper schrumpfen sie zu Einzeilern.
> `on/0`/`on/1` in gleicher Art wie in Beispiel 2 als Services registrieren (`alarm_arm_home_now`, `alarm_arm_away_now`).

#### 4. Attribute für Eskalation und Sperre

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

> Die `ALARM_LEVELS`/`NEXT_LEVELS`-Namensgebung (1 = Silent, 2 = Acoustic, 3 = Optical, 4 = Internal, 5 = External, 6 = Remote) ist identisch zu den SmokeAlarm-Spec-Tabellen – das Mapping einmal in `const.py` definieren und in beiden Plattformen importieren.

#### 5. (Optional) "secured"-UX: das Tracker-Subcontrol exponieren

Wie im PresenceDetector-Abschnitt: das Subcontrol `…/sensors` (Typ `Tracker`, `maxEntries: 40`) enthält die Scharf/Alarm-Event-Historie (welcher Sensor wann ausgelöst hat). Nicht implementiert; das `entries`-Event-Format muss zuerst empirisch verifiziert werden.

### Hinweise
- `quit` vs. `off`: `off` entschärft (jederzeit möglich), `quit` stoppt nur einen *laufenden* Alarm, während die Anlage scharf bleibt. Verwechselt man sie in Automatisierungen, entschärft das Panel stillschweigend – die UI-Formulierung in den Services sollte diesen Unterschied explizit machen.
- `dismv` ergibt nur im scharfen Zustand Sinn (Spec: "movement disabled"); `presenceConnected` verrät, ob das Feature für diesen Block überhaupt existiert. Das Detail einmal in `__init__` lesen und andernfalls die Service-Semantik gar nicht erst dokumentieren.
- `nextLevelDelay`/`nextLevelDelayTotal` (armed|Eskalation-Countdown-Versionen D1–D6): das deprecated Paar sollte nicht implementiert werden; `nextLevelAt`/`nextLevelDelayTotal` nur bei realer Anwendung nutzen.
- `sensors` (State) ist DEPRECATED (Subcontrol-Nachfolger) – ignorieren, wie bei SmokeAlarm.
- `nextLevelAt` ist ein **Unix-Zeitstempel** (die Spec sagt es explizit, anders als bei den meisten Loxone-Zeitstempeln, die Sekunden-seit-2009 sind). Die beiden Umrechnungen nicht in einen Helper mischen.

---

## TextState – Detailanalyse (Structure File vs. Implementierung)

Quelle: `LoxoneStructureFile.pdf` (Abschnitt *TextState*, Seite 132), Implementierung: **keine** – heute deckt keine Setup-Loop `TextState` ab.

### Implementiert
- Nichts. Der Typ wird in keiner Platform aufgegriffen (`get_all`-Loops decken `Alarm`, `InfoOnlyDigital`, `InfoOnlyAnalog`, `PresenceDetector`, `SmokeAlarm`, `Meter`, `TextInput`, `Radio`, `Slider`/`ValueSelector`, … ab).

### Spec-Fakten
- **Keine Commands** – TextState ist strikt read-only (ein reiner Statusanzeige-Block).
- **Keine Details** in der Spezifikation dokumentiert.
- States:
  - `textAndIcon` – ein TextEvent mit Text **und Icon** (Format nicht dokumentiert – empirisch verifizieren; könnte plain text oder ein Objekt sein)
  - `iconAndColor` – Text-State mit JSON `{"icon": "Icons/xxxx-xxx-xx.svg", "color": "#45864A"}` (seit **13.1**)

### Beziehung zu Nachbar-Typen
- `TextInput` (Seite 132) ist die *schreibbare* Variante: State `text`, Command `{text}` – abgedeckt durch `text.py`/`sensor.py`.
- `InfoOnlyText` (S. 133 f.) ist die Virtual-State-Variante mit `details.format` etc. – ebenfalls nicht abgedeckt (offener Punkt).
- `TextState` ist der *reine Status*-Block; in der echten Struktur wird er z. B. für die Lamellen-Position einer automatischen Jalousie verwendet (`Lamellen Pos`).

### Vorkommen in der echten Struktur (`config_entry-loxone.json`)
- 1 Instanz: `Lamellen Pos`
- States: `textAndIcon` (== `uuidAction`, gleiche Virtual-State-Konvention wie InfoOnlyAnalog/-Digital), `iconAndColor`
- Kein `details`-Block

### Codebeispiele (Anleitung für spätere Sessions – NICHT ins Repo-Code-Verzeichnis übernehmen)

> Alle folgenden UUIDs sind generierte Beispiel-UUIDs, **nicht** aus der echten Konfiguration übernommen.

**Beispiel-Instanz (fiktiv):**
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

#### 1. Setup-Loop in `sensor.py` (Read-only-Platform-Wahl)

TextState ist rein informativ → ein **Sensor** passt; der bestehende `LoxoneTextSensor` erwartet `states["text"]`, also subclassen:

sensor.py, neue Setup-Loop:
```python
for sensor in get_all(loxconfig, "TextState"):
    sensor = add_room_and_cat_to_value_values(loxconfig, sensor)
    entities.append(LoxoneTextStateSensor(**sensor))
```

#### 2. Neue Klasse `LoxoneTextStateSensor`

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

**(Optional) Entitäts-Icon aus den Metadaten:**

```python
@property
def icon(self):
    # Loxone ships its own SVG icon paths - they are not HA icons.
    # Only fall back to device_class; expose the raw path as attribute instead.
    return super().icon
```

#### 3. Die Rohdaten als Attribute ausgeben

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

> `icon_path` bitte **nicht** direkt auf ein HA-Icon mappen: Der Pfad („Icons/….svg“) zeigt auf die Ikonen-Datenbank des Miniservers, die über die dokumentierte WebSocket-Schnittstelle nicht ausgeliefert wird. Wer als Custom-Card das exakte Loxone-Icon will, bräuchte vorher einen HTTP-Fetch (extern verifizieren, nicht raten).

### Hinweise
- `textAndIcon` ist hinsichtlich seiner Form undokumentiert – vor der Wahl von `_extract_text` **an einem echten Event verifizieren** (Payload des WS-Frames); die reale Nutzung (`Lamellen Pos`) meldet meist Texte wie „0 %“ oder Lamellen-Positionen, plain text ist also eine gute erste Annahme.
- Da `uuidAction == textAndIcon`, käme eine Implementierung mit reinem Lauschen auf `uuidAction` aus – aber der defensive Doppel-Check bleibt billig und zukunftssicher (siehe das Virtual-State-Pattern in InfoOnlyAnalog/InfoOnlyDigital).
- Keine Commands: bewusst **kein** Service-Beispiel; NICHT an `text.py` (`LoxoneText`) hängen – diese Entität ist editierbar und würde eine Set-Value-Aktion anbieten, die der Miniserver für TextState ignoriert.

---

## IRoomControllerV2 – Detailanalyse (Structure File vs. Implementierung)

Quelle: `LoxoneStructureFile.pdf` (Abschnitt *Intelligent Room Controller v2*, Seiten 72–78), Implementierung: `custom_components/loxone/climate.py` (`LoxoneRoomControllerV2`, Zeile ~373); sensor.py liefert die Override-Reason-Labels (Commit `c0b1a33`). Die Branch-Commits `e61e12e`/`e1aa4b7` haben die **Legacy**-Klasse `IRoomController` (V1) angefasst – siehe deren eigenen Abschnitt, sobald dieser analysiert ist.

### Implementiert
- Setup: `get_all(loxconfig, "IRoomControllerV2")` → `LoxoneRoomControllerV2` ✅
- `event_handler` ist generisch: jede ankommende State-UUID wird gespeichert (`_state_attr_values`), `operatingMode`/`activeMode` werden in Enums geparst ✅
- `hvac_mode` inkl. AUTO aus den operating modes, `target_temperature(_low/_high)` je nach active mode (Comfort/Eco/Building protection), `hvac_action` (heating/cooling über den Demand aus dem ClimateController-Event, PREHEATING via `prepareState`, OFF via `openWindow`) ✅
- Presets aus `details.timerModes` plus einem „Schedule“-Pseudo-Modus → `override/{modeId}` ✅
- `set_preset_mode` „Schedule“ → `stopOverride`, wenn Override aktiv ✅
- `set_operating_mode` → `setOperatingMode/{n}` (+ bei Override zuerst `stopOverride`) ✅
- `set_temperature`: manual → `setManualTemperature`; dual heat/cool innerhalb comfort/eco → `setComfortTemperature[Cool]`/`setAbsentMin/MaxTemperature`; einzelnes Ziel → `setComfortModeTemp/{offset}` ✅ – **das Argument ist der neue `comfortTemperatureOffset`, keine absolute Temperatur** (`178bf82`, #544/#545; `e1aa4b7` hatte den absoluten Wert gesendet, wodurch 24,5 °C bei 24 °C Komforttemperatur zu 48,5 °C wurden). `_comfort_offset_for()` sendet `aktueller Offset + gewünscht − tempTarget`; am Miniserver geprüft (Komfort 17 °C: `/1.5` → 18,5 °C, `/0` → 17 °C). Der Spec-Wortlaut („How to calculate the temp: comfortTemperatur + comfortTemperatureOffset ± step(0.5)") liest sich wie ein absoluter Wert und führt hier in die Irre – der Live-Prüfung vertrauen.
- `current_humidity` aus `humidityActual`, Attribute `co2` / `co2_target` (ppm) ✅ (`d7f5906`, #534; null, ungültige und unplausible Werte werden verworfen, damit Räume ohne Sensor nicht 0 % / 0 ppm zeigen)
- `temperature_unit` aus `details.format` (°C/°F) ✅
- Heat/Cool-Verfügbarkeit aus `details.possibleCapabilities` Bits 1/2 (Range-Feature) und dem State `capabilities` (`hvac_modes`) ✅
- `singleComfortTemperature`-Detail gelesen (fixt das Range-Feature) ✅
- ActiveMode `FIXED` (14) / `FIXED_DYNAMIC` (≥112: raw − 112, dynamischer Teil /2560) abgedeckt inkl. der Spezial-Kodierung `override/...` ✅

### Bug-Funde im Code

1. ~~**`setOperationMode/0`-Typo**~~ **behoben** in `cf51951` – jetzt `setOperatingMode/0` laut Spec, per Test abgesichert. Ursprünglicher Fund (Zeile ~755, `stopOverride`-Fallback in `set_preset_mode`): Der Spec-Command heißt **`setOperatingMode/{opMode}`** – `setOperationMode` existiert nicht; der Miniserver ignoriert es, und das „Schedule“-Preset tut still nichts, statt in Auto-Modus 0 zu schalten.

2. **Undokumentierte Commands `setecoplusmintemperature`/`setecoplusmaxtemperature` – bleiben, sie funktionieren.** Live-Prüfung am 2026-11-13 (Raumregler V2, Werte unverändert zurückgesendet): beide Commands liefern **Code 200**, ein erfundener Command liefert Code 500. Der Miniserver kennt sie also, obwohl das Structure File (V17.0) sie nicht aufführt; die frühere Schlussfolgerung „der Miniserver wird sie ignorieren" war **falsch**. Noch nicht geprüft: dass ein *geänderter* Wert `frostProtectTemperature`/`heatProtectTemperature` tatsächlich verschiebt. Der Code behält beide Commands in `_send_building_protect_temperature()` mit einem ausdrücklichen Kommentar „undokumentiert, funktioniert aber" (Branch `fix/climate-building-protect-demand`). Ursprünglicher Fund, überholt (Zeilen ~553/~578, BUILDING_PROTECT-Zweige von `set_temperature`): stehen gar nicht in der Commandliste der Spec (die korrekten Eco-Commands `setAbsentMin/MaxTemperature` werden in den benachbarten ECONOMY-Zweigen bereits verwendet). Der Miniserver wird sie ignorieren. Hinweis: Es gibt **keinen Spec-Command**, um `frostProtectTemperature`/`heatProtectTemperature` des V2-Controllers zu ändern (der V1-Mechanismus „settemp“ wurde nicht übernommen) → vorgeschlagener Fix: **im BUILDING_PROTECT-Zweig nichts senden, eine Warnung loggen** (Beispiel 4).

3. ~~**Copy-Paste-Vergleich im BUILDING_PROTECT-Zweig**~~ **behoben** auf Branch `fix/climate-building-protect-demand` (Tests in `tests/test_climate_commands.py`): der neue Wert wird mit `frostProtectTemperature` / `heatProtectTemperature` verglichen. Es war schlimmer als notiert: wurde nur `target_temp_low` gesetzt, war `comfort_cool` nie zugewiesen und der Zweig warf `UnboundLocalError`. Ursprünglicher Fund (Zeile ~575): `if new_temp != comfort_cool:` vergleicht mit der Comfort-Temperatur, obwohl der Zweig um Building protection geht – zusammen mit Bug 2 feuert der Zweig konzeptionell nie.

4. ~~**Doppelte/fragile Demand-Zuweisung**~~ **behoben** auf Branch `fix/climate-building-protect-demand` (Tests in `tests/test_climate_commands.py`): die zweite Zuweisung ist entfernt, ein Demand-Event ohne `value` ergibt 0. Ursprünglicher Fund (Zeilen ~438–439): `self._demand = event.data.get("value", 0)` unmittelbar gefolgt von `self._demand = event.data["value"]` – die zweite Zeile wirft `KeyError`, wenn `value` fehlt; das Duplikat löschen.

### Nicht implementiert / nur teilweise implementiert

**States (gespeichert, aber nie exponiert):**
- ~~`humidityActual`, `co2`, `co2Target`~~ **fertig** in `d7f5906`
- `overrideEntries` – Array der aktiven Overrides (start/end als **Sekunden seit 2009**, reason 0–20, level, severity, source, isTimer); `overrideReason` wird auf einen Bool reduziert (`is_overridden`) – die *beschrifteten Reasons* gibt es nur im Sensor-Platform-Pfad (Commit `c0b1a33`)
- `comfortTemperatureOffset` – temporäre Comfort-Übernahme; wird seit `178bf82` intern für `setComfortModeTemp` gelesen, aber weiterhin nicht als Attribut ausgegeben (nützlich: zeigt, dass eine „temporäre Änderung“ aktiv ist; setzt sich zurück, wenn das nächste geplante Komfort-Fenster endet)
- `excessEnergyTempOffset` (seit 11.02), `temperatureBoundaryInfo` (0/1/2), `actualOutdoorTemp`/`averageOutdoorTemp` (−1000 = keine Daten!)
- `shadingHeatTemp`/`shadingCoolTemp`/`shadingOut` – das komplette Shading-Feature
- `jLocked` – Objektsperre (`details.jLockable: true` in der echten Konfiguration)
- `currHeatTempIx`/`currCoolTempIx`, `error`, `useOutdoor`, `airDeviceState` – Extras der echten Konfiguration, teils **nicht in der Spec** (`useOutdoor`, `airDeviceState`)

**Commands (nicht implementiert):**
- ~~`override/{modeId}/[{until}]/[{temp}]`~~ **fertig** in `f98c720` (PR #585): mit der Integrationsoption `irc_setpoint_mode = manual_override` sendet ein Temperaturbefehl `override/3/{until}/{temp}`; `until` sind **Sekunden seit 2009**, berechnet aus UTC; die Dauer kommt aus der Option `irc_override_hours` (Standard 4). Die nackte Form `override/{modeId}` wird weiterhin für Presets verwendet.
- `setComfortTolerance/{tolerance}` (0.5–3.0, seit 15.1) – der State `comfortTolerance` existiert in der echten Konfiguration
- `setshadingtemperaturecool/{temp}` / `setshadingtemperatureheat/{temp}` (seit 12.1) – die Command-Seite des Shadings
- `setCoolingBoundary/{temp}` / `setHeatingBoundary/{temp}` – die Grenze „nur heizen/kühlen erlaubt“
- `activatePresenceSchedule` (seit 12.0)
- `setFan/{mode}` / `setAirDir/{mode}` (seit 16.2.x.x) – Fan/Luftstrom an die AC-Einheit (die States `fan`/`ventMode` existieren in der echten Konfiguration)
- `increasetemperature/{amount}` / `decreasetemperature/{amount}` (Default 0.5) – würde sich natürlich auf einen Entity-Service mappen

**Details (nicht ausgewertet):**
- `connectedInputs` (Bitmap) – welche Temperatureinstellungen **durch Logik gesperrt** sind (Bit1–14); sollte den entsprechenden Setter unterdrücken
- `sources`, `linkedAcControls`, `linkedFancoils` (16.3) – informativ; `linkedFancoils.fanspeedSteps` würde `setFan` begrenzen

### Vorkommen in der echten Struktur (`config_entry-loxone.json`)
- 1 Instanz: `Intelligente Raumregelung`, `jLockable: true`
- `details`: `format %.1f°`, `timerModes` [Eco(0), Comfort(1), Building protection(2)], `connectedInputs: 0`, `possibleCapabilities: 3` (heat+cool), `singleComfortTemperature: false`, `sources: []`, `linkedAcControls: []`
- States: alle Spec-States vorhanden inkl. `co2`, `humidityActual`, `fan`, `ventMode`, `co2Target`, `openWindow` – dazu **Extras, die nicht in der Spec stehen**: `useOutdoor`, `airDeviceState`
- Subcontrol `IRCV2Daytimer` „Heating and Cooling“ (`analog: true`) – dokumentiert auf Seiten 58 f., nicht als Entität exponiert

### Codebeispiele (Anleitung für spätere Sessions – NICHT ins Repo-Code-Verzeichnis übernehmen)

> Alle folgenden UUIDs sind generierte Beispiel-UUIDs, **nicht** aus der echten Konfiguration übernommen.

**Beispiel-Instanz (fiktiv, an der echten Konfiguration orientiert):**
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

#### 1. Quick Win: `current_humidity` + CO₂-Attribut — **implementiert in `d7f5906`** (mit Bereichsprüfung über `_positive_value`)

```python
@property
def current_humidity(self) -> float | None:
    """Indoor humidity (state humidityActual, since Miniserver 15.1)."""
    return self.get_state_value("humidityActual")

# in extra_state_attributes (or only when a value exists):
"co2": self.get_state_value("co2"),                 # ppm, since 15.1
"co2_target": self.get_state_value("co2Target"),
```

#### 2. Die `setOperationMode`-Typo fixen

```python
# set_preset_mode, branch "Schedule" without override:
elif mode_id == "stop":
    # was: "setOperationMode/0"  <- typo, command does not exist in the spec
    self.hass.bus.fire(
        SENDDOMAIN, dict(uuid=self.uuidAction, value="setOperatingMode/0")
    )
```

#### 3. Den BUILDING_PROTECT-Zweig fixen (es existiert kein gültiges Command) — **überholt, nicht anwenden**

> Die Live-Prüfung am 2026-11-13 hat gezeigt, dass der Miniserver `setecoplusmintemperature`/`setecoplusmaxtemperature` annimmt (Code 200). Die Commands bleiben; siehe Bug-Fund 2. Das Beispiel unten steht nur noch als Historie da.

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

#### 4. `jLocked` + `connectedInputs`: gesperrte Setter unterdrücken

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

#### 5. Override mit Dauer/Temperatur (volle Spec-Form)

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

Ein passender Service (`room_override`) nach dem dreiteiligen Muster (`services.yaml` + Übersetzungen). Der Override-Eintrag ist in `overrideEntries` sichtbar (siehe Attribute unten).

#### 6. `increasetemperature`/`decreasetemperature` als Services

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

#### 7. Attribute: Overrides, Outdoor-Daten, Shading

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

`jLocked` im `event_handler` wie in allen anderen Platforms (`states.get("jLocked")` → bool).

### Hinweise
- **Timestamp-Konvertierungen von außerhalb des IRC-Abschnitts:** `overrideEntries.start`/`end` und das Override-Argument `until` sind **Sekunden seit 2009**; nicht mit den `nextLevelAt`-artigen Unix-Timestamps aus dem Alarm-Abschnitt vermischen.
- `-1000` in `actualOutdoorTemp`/`averageOutdoorTemp` bedeutet „keine Daten“ – Templates/Automationen gegen diesen Wert absichern.
- Die Temperaturgrenzen sind hartkodiert (`min_temp` 5 / `max_temp` 40 in `__init__`); die Spec liefert keine Instanzgrenzen – aber `frostProtectTemperature`/`heatProtectTemperature` (Building protection) und ± Tolerance wären vernünftige Grenzen für die *Comfort-Presets*, falls man sie später verengen will.
- Daytimer-Subcontrol (Seiten 58 f.): heute weder gelesen noch geschrieben – die Bearbeitung von Zeitplänen ist ein eigenes, größeres Thema.
- Der `@TODO-combined mode can also be set here`-Kommentar in der `activeMode`-Tabelle der Spec ist offenbar durch die in `ActiveState.from_raw` implementierte FIXED/FIXED_DYNAMIC-Kodierung (`14` statisch; `≥112`: temp + 112 + deviation·2560) aufgelöst – einen Kommentar, der auf die fehlende Dokumentation („combined mode“) verweist, behalten bzw. neben `ActiveState.from_raw` ergänzen.

---

## AcControl – Detailanalyse (Structure File vs. Implementierung)

Quelle: `LoxoneStructureFile.pdf` (Abschnitt *ACControl*, Seiten 150–153), Implementierung: `custom_components/loxone/climate.py` (`LoxoneAcControl`, Zeile ~765).

### Implementiert
- Setup: `get_all(loxconfig, "AcControl")` → `LoxoneAcControl` ✅
- Generischer `event_handler`: jede State-UUID wird gespeichert ✅
- Properties aus States: `temperature` → `current_temperature`, `targetTemperature` → `target_temperature` ✅
- `hvac_mode` aus `status` + `mode` (2=HEAT, 3=COOL, 4=DRY, 5=FAN_ONLY, sonst AUTO, aus bei falsy `status`) ✅
- `set_hvac_mode` → `on`/`off` + `setMode/{n}` ✅
- `set_temperature` → `setTarget/{temp}` ✅
- Fan/Swing aus den JSON-Arrays `fanspeeds`/`airflows` → `setFan/{id}` / `setAirDir/{id}` ✅
- `temperature_unit` aus `details.format` (fixt Commit `e9f0c71`; war ein Truthiness-Bug bei „°F“) ✅

### Bug-Funde im Code

1. **`get_state_value` nutzt Direktzugriff** `self._stateAttribUuids[name]` (Zeile ~802): Jede Abfrage eines States, den das Structure File nicht hat (z. B. `fanspeeds` bei einer alten AC), wirft `KeyError`. Die Symptome zeigen sich überall, wo die Property angefasst wird (`hvac_mode` liest `status`/`mode` bei jedem Render). Fix-Muster:

```python
def get_state_value(self, name):
    uuid = self._stateAttribUuids.get(name)
    if uuid is None:
        return None
    return self._stateAttribValues.get(uuid)
```
   (Die V2-Klasse speichert States bereits defensiv per UUID – dieses Muster hierher porten.)

2. **`minTemp`/`maxTemp` werden ignoriert** (Spec seit 15.3): Die Entität nutzt die HA-Standard-Temperaturgrenzen. AC-Geräte haben oft deutlich schmalere Dead-Bands als 7..35 (Default), sodass die UI unmögliche Werte zulässt.

3. **`set_hvac_mode(OFF)` sendet `off` *und* `setMode/1`** – das Mode-Write ist für ein ausgeschaltetes Gerät sinnlos und resettet bei manchen ACs den Operating Mode, den das Gerät beim nächsten Einschalten nutzt (laut Spec gibt es dafür Defaults im `defaultFan`-Stil). Für OFF sollte nur das Power-Command gesendet werden.

### Nicht implementiert / nur teilweise implementiert

**Details (nicht ausgewertet):**
- `modes` / `airflow` / `fanspeed` (JSON-Arrays) – welche Modi der Block tatsächlich nutzt; `hvac_modes`/`fan_modes`/`swing_modes` könnten darauf verengt werden statt auf die fixen Listen
- `connectedInputs` (Bit1–13) – **welche Eingänge verdrahtet/gesperrt sind** (toggle, On, Off, ϑt, ϑc, Mode, Fan, ADir, door/window, Pause Timer, Load Shedding, Reset, Silent Mode): ein verdrahteter Tür-/Fensterkontakt oder Pause-Timer macht das entsprechende manuelle Override mehr/weniger sinnvoll; mindestens relevant für `hvac_modes`
- `connectedParameters.externalControlled` / `externalControlled` / `UuidExternal` / `UuidClimate` (seit 15.1) – wenn ein IRC die AC steuert, sind manuelle Änderungen nur als *IRC-Overrides* sinnvoll; die Entität könnte diesen Zustand exponieren oder `set_temperature` verbergen
- `type` (konfigurierter AC-Typ) – nur Attribute

**States (nicht ausgewertet):**
- `pauseUntil` (UTC-**Unix**-Sekunden; −1 = Sleep-Eingang dauerhaft an), `pauseReason` (Bitmaske – siehe Mapping-Tabelle unten), `pauseTime` – das Pause-Subsystem
- `silentMode`, `override` (JSON-Status des Override-Timers, inkl. `until` als **Unix**-Timestamp), `settings` (JSON-Spiegel von `GetSettings`)
- `defaultFan` (seit 15.1) – Fanspeed, der im ausgeschalteten Zustand genutzt wird
- `operatingmodes` (JSON-Array der konfigurierten Mode-Namen) – könnte die HA-HVAC-Modi beschriften
- `minTemp`/`maxTemp` (siehe Bug 2)
- Hinweis: `pauseUntil`/`override.until` sind **Unix-Sekunden** – anders als die Sekunden-seit-2009 anderswo (vgl. Alarm `nextLevelAt`); die Konvertierungen getrennt halten.

**Commands (nicht implementiert):**
- `toggle`
- `setoverride/{duration}/{mode}/{fanspeed}/{airflow}/{targettemp}` / `setoverride/0` (seit 15.1; 0-Argumente bewahren die aktuelle Einstellung je Position)
- `startpause/{duration}` / `cancelpause`
- `setdefaultairflow/{ID}`, `setdefaultfanspeed/{ID}`, `setdefaulttargettemp/{temp}`, `setsilentmode/{ID}`, `SetAutomaticModeFanSpeed/{ID}` (Settings-Writes, seit 15.1)
- `GetSettings` (JSON-Query)
- `setmodename`/`setairflowname`/`setfanspeedname/{ID}/{name}` – app-lokales Umbenennen; Empfehlung: **nicht** implementieren (Namensgebung gehört zu Loxone Config)

### Vorkommen in der echten Struktur (`config_entry-loxone.json`)
- **Keine** `AcControl`-Instanz vorhanden – die Codebeispiele sind rein spec-basiert (wie Alarm/SmokeAlarm/TextInput)
- Realer Konfig-Querverweis aus den Nachbarblöcken: das echte IRC hat `linkedAcControls: []` (leer), es ist also heute keine hinter der V2 versteckt

### Codebeispiele (Anleitung für spätere Sessions – NICHT ins Repo-Code-Verzeichnis übernehmen)

> Alle folgenden UUIDs sind generierte Beispiel-UUIDs, **nicht** aus der echten Konfiguration übernommen (es existiert keine echte Instanz).

**Beispiel-Instanz (fiktiv, an der Spec orientiert, 15.3-Features inkludiert):**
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

#### 1. Defensives `get_state_value` + Temperaturgrenzen (Bugs 1–2)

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

#### 2. `set_hvac_mode`: kein versehentliches Mode-Write beim Ausschalten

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

#### 3. Die Mode-/Fan-/Swing-Listen über `details.modes`/`airflow`/`fanspeed` verengen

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

#### 4. Pause-Subsystem: `pauseReason`-Mapping + Attribute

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

> **Pause vs. OFF:** `status` bleibt der „gewünschte“ Wert, solange pausiert wird (`pauseReason` wird nur gesetzt, wenn der gewünschte Zustand aktiv ist) – ist eine Pause aktiv, ist `hvac_mode` mit der Anzeige `OFF` also die *Ursache*, nicht der gewünschte Zustand. UX-Vorschlag: die Daten in Attributen halten und (optional, an echter Hardware verifizieren) ein `hvac_action: OFF` exponieren.

#### 5. Pause-Commands als Entity-Services

**(a) `climate.py` – Registrierung nach den Setup-Loops:**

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

**(b) Methoden:**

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

**(c) services.yaml-Übersetzungen analog zu den vorherigen Abschnitten; die Semantik 0 = „aktuellen Wert behalten“ in der Feld-Hilfe beschreiben.** Hinweis: Der Override-JSON-State kann das laufende Override mitverfolgen (inkl. `until` = **Unix**-Timestamp).

#### 6. Setter über `connectedInputs` / `externalControlled` unterdrücken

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

und für IRC-Steuerung:
```python
# externallyControlled (detail / connectedParameters Bit 2, since 15.1):
if self.details.get("externalControlled"):
    # The connected IRC dictates the mode; manual changes act as override.
    # At minimum expose it as an attribute:
    "externally_controlled": True,
    "controlling_irc": self.details.get("UuidExternal"),
```

### Hinweise
- Diese Klasse ist der *zweite* von drei Climate-Blöcken; `ClimateController` (Seitenbereich ~150, der „outdoor unit“-Block) und `IRoomController` V1 bleiben in Abschnitt C unanalysiert.
- Die `hvac_modes`-Verengung (Beispiel 3) passt auch heute schon zu den fixen Listen – der größere Gewinn liegt im `connectedInputs`-bewussten Verhalten (Beispiel 6).
- `target_temperature_step` ist hartkodiert 0.5 – die Spec liefert keine pro-Block-Schritte; so lassen.
- Wie bei Alarm: an einer echten AC (oder einem Test-Miniserver) verifizieren, ob `minTemp`/`maxTemp` auf deinem 17.x wirklich befüllt werden (beide wurden in 15.3 als States eingeführt, nicht als Details).

---

## ClimateController – Detailanalyse (Structure File vs. Implementierung)

Quelle: `LoxoneStructureFile.pdf` (Abschnitte *ClimateController*, Seiten 45–47, und *ClimateControllerUS*, Seiten 48–51), Implementierung: `custom_components/loxone/sensor.py` (`LoxoneClimateController`, Zeile ~606) – **als Sensor**, der den Demand an die IRCv2-Climate-Entitäten weiterreicht (die Commits `c406497`/`e9f0c71` fixten die benachbarten Climate-Klassen; `c0b1a33` beschriftete die *IRCv2*-Override-Reasons).

### Implementiert
- Setup: `get_all(loxconfig, "ClimateController")` **und** `"ClimateControllerUS"` → je ein `LoxoneClimateController`-Sensor ✅
- State `controls` (JSON-Array) geparst; pro Eintrag wird das `CLIMATE_EVENT` an die verknüpfte IRCv2 mit dessen `demand` gefeuert (`1` heating / `-1` cooling / `0` none) – das ist der Datenpfad, den `hvac_action` der V2 nutzt ✅
- Zusammenfassender `native_value`: „Heating (n)“ / „Cooling (n)“ / „Idle“ aus gezählten Demands ✅
- Attribute: `heat_demand`, `cool_demand` ✅
- Tolerantes JSON-Handling (`try/except`, direkte numerische States werden per UUID gespeichert) ✅

### Gesamtbild / Architektur-Befund
Die Implementierung nutzt **nur** den State `controls`. Alles andere – Service-Modus, Ventilation, Wartung, Outdoor-Daten, US-spezifische Statusse – ist unsichtbar. Das ist ein legitimer erster Schritt (das Demand-Relay ist das, was `hvac_action` von IRCv2 zum Laufen bringt), aber der Block kann mit seinen eigenen Commands weit mehr.

**Typ-Unterscheidungs-Warnung:** Beide Config-Typen werden zu `type: "climate_controller"` verschmolzen. Die beiden Varianten unterscheiden sich erheblich – `_stateAttribUuids`/Details-Keys müssen **nach dem ursprünglichen `ctrl_type` verzweigt** werden, bevor Features ergänzt werden (siehe die US-Hinweise unten). Außerdem auf die Mode-Nummerierungs-Falle achten: **`autoMode` (CC): `-1`=Off, `0`=Heat+Cool, `1`=Heating, `2`=Cooling**, aber **US `setMode`: `0`=Off, `1`=Heat+Cool, `2`=Heating, `3`=Cooling** – dieselben Worte, um eins verschoben; die beiden Mappings niemals zusammenlegen.

### Nicht implementiert / nur teilweise implementiert

**States (für ClimateController, nicht ausgewertet):**
- `currentMode` (0–6, inkl. Heat/Cool Boost 3/4, Service-Modus 5, External Heater 6)
- `autoMode` (−1..2), `currentAutomatic` (0/1), `serviceMode` (0–4)
- `overwriteReason` (0 = Automatic, 1 = Boost, 2 = External Heater, 3 = Stop, 4 = Custom Info) + `infoText` (Name des Controls am aktiven Overwrite-Eingang)
- `standbyReason` (0–3: keine Anforderung / unterhalb der Schwelle / durch Außentemperatur verhindert)
- `temperatureBoundaryInfo` (0–2), `heatingTempBoundary`/`coolingTempBoundary`
- `actualOutdoorTemp`/`averageOutdoorTemp` (−1000 = keine Daten – vgl. IRCv2)
- `excessEnergy` (Bit0 = EH aktiv, Bit1 = EC aktiv)
- `ventilation` (Ausgangszustand), `nextMaintenance` (**Unix**-Timestamp)

**Commands (CC, nicht implementiert):** `resetMaintenance`, `setServiceMode/{active}`, `ventilation/{active}`, `autoMode/{mode}`, `setHeatingBoundary/{temp}`, `setCoolingBoundary/{temp}`

**Details (CC, nicht ausgewertet):**
- `capabilities` (Einzelwert 0–3: none/heating/cooling/both)
- `connectedParameters` **Bitmaske der logikgesperrten Parameter** – Bit0 = Mode (`autoMode/`), Bit13/14 = heating/cooling boundary → die passenden Commands sollten unterdrückt werden
- `connectedInputs` (Bit0 Außentemperatur … Bit8 manuelles Heizen) – welche Eingänge verdrahtet sind

**ClimateControllerUS – eigene Oberfläche (nicht implementiert):**
- Details: `capabilities` als Bitmaske mit Zusatzstufen, `type` (furnace/heapump), `ctype`, `connectedOutputs` (Heat Stage 1/2, Compressor, Emergency …), anders nummerierte `connectedInputs`/`connectedParameters`
- Commands: `ventilation/{active}`, `startVentilationTimer/{secondsSince2009Until}` (0 = stop, −1 = immer an), `setMode/{0–3}`, `startmodetimer/{mode}/{until}/{modeend}` (until: Sekunden seit 2009, 0 = stop, −1 = endlos), `useEmergency/{0|1}`, `startEmergencyTimer/{secondsSince2009Until}`, `setMinimumTempCooling/{temp}`, `setMaximumTempHeating/{temp}`, `setServiceMode/{active}`
- States: `mode`, `controls`, `currentStatus` (14-Bit-Bitmaske der aktiven Stufen/Schaltdelays), `fan`/`fanTimerUntil`, `modeTimerUntil`, `emergencyTimerUntil`, `emergencyOverride`, `humidity`, `actualOutdoorTemp`, `minimumTempCooling`/`maximumTempHeating`, `protectionTemp` (nur ctype 510)

### Vorkommen in der echten Struktur (`config_entry-loxone.json`)
- **Keine** `ClimateController`/`ClimateControllerUS`-Instanz vorhanden – spec-basiert, wie AcControl (das entsprechende IRCv2 existiert, ist aber *nicht* mit einem zentralen Block verbunden: Demand-Events kommen nur herein, wenn ein Controller ihn hinzufügt)

### Codebeispiele (Anleitung für spätere Sessions – NICHT ins Repo-Code-Verzeichnis übernehmen)

> Alle folgenden UUIDs sind generierte Beispiel-UUIDs, **nicht** aus der echten Konfiguration übernommen.

**Beispiel-Instanz (fiktiv, klassischer ClimateController):**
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

#### 1. Den Original-Typ speichern (Architektur-Voraussetzung)

```python
# in the setup loop:
ctrl_kwargs = {**ctrl, "type": "climate_controller", "hass": hass,
               "lox_type": ctrl_type}   # NEW: keep 'ClimateController' or '...US'

# in __init__:
self._lox_type = kwargs.get("lox_type", "ClimateController")
```

#### 2. Labels + Attribute (gemeinsame Helper)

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

#### 3. Commands als Entity-Services (CC)

**(a) `sensor.py` – Registrierung nach den Setup-Loops:**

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

**(b) Methoden inkl. des `connectedParameters`-Guards:**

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

#### 4. US-Variante: Verzweigung nach `_lox_type` + die Nummerierungs-Falle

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

#### 5. (Optional) ein `maintenance`-Begleiter statt der `attributes`

Statt eines rohen Unix-Timestamp-Attributs würde ein kleiner Binär-Begleiter im `LoxoneKeepAliveSensor`-Stil („next maintenance“) mit `SensorDeviceClass.TIMESTAMP` zum bestehenden sensor.py-Muster passen:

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

(Nur Skizze – in der echten Klasse an den Event-Pfad von `LoxoneClimateController` anhaken oder ein separater Loop-Eintrag wie die IRCV2-Sub-Sensoren bei sensor.py Zeile 278 ff.)

### Hinweise
- Das Demand-Relay selbst ist unverändert eine Beibehaltung wert (einfach, funktioniert); die Services/Labels sind additiv.
- Die CC- und US-Varianten teilen das *Wort* „setServiceMode“, aber die US-Variante hat zusätzlich Timer-/Emergency-Commands; nicht unter einen Service vereinheitlichen, ohne die Typ-Verzweigung (Beispiel 4).
- `nextMaintenance` (Unix), `start*Timer/{secondsSince2009}` (Loxone-Epoche) – drei verschiedene Zeitdomänen über diesen Dokumentabschnitt; die Helper getrennt halten.
- Wenn ein echtes ClimateController in der Struktur auftaucht: zuerst ein `controls`-Event dumpen, um das Demand-Relay zu validieren, bevor erweitert wird – das aktuelle Parsing verlässt sich auf numerische `demand`-Felder und stille JSON-Toleranz.

---

## IRoomController (V1) – Detailanalyse (Structure File vs. Implementierung)

Quelle: `LoxoneStructureFile.pdf` (Abschnitt *Intelligent Room Controller*, Seiten 79–80), Implementierung: `custom_components/loxone/climate.py` (`LoxoneRoomController`, Zeile ~183). **Die Branch-Commits `e61e12e` + `e1aa4b7` (gegen die Diffs verifiziert) haben diese Klasse wieder mit der Spec ausgerichtet** – die Befunde unten sind die *verbleibenden* Lücken.

### Implementiert (inkl. der beiden Branch-Fixes)
- Setup: `get_all(loxconfig, "IRoomController")` → Legacy-Entität im `LoxoneRoomControllerV1`-Stil ✅
- **`e61e12e`** (verifiziert): spec-konformes Mode-Handling – state/`mode`-Command 0 = automatic, 1/2 = „currently heating/cooling“ (nicht wählbar), 3/4 = automatic heating/cooling, 5/6 = manual; **`service/1` („heating and cooling off“) wird als `OFF` angezeigt**, da der V1-Controller keinen Off-Modus hat ✅
- `set_hvac_mode` → `mode/{0|3|4}` (+ beim Verlassen von Service-Off zuerst `service/0`) ✅
- `hvac_modes` respektiert `details.restrictedToMode` (1 = cooling only, 2 = heating only) ✅
- **`e1aa4b7`** (benachbarte V2-Klasse): sendete mit `setComfortModeTemp` die absolute Temperatur – **abgelöst durch `178bf82`**, der Command erwartet den Komfort-*Offset* (siehe Abschnitt IRoomControllerV2)
- `set_temperature` → `settemp/{temperatureId}/{value}` mit dem **Cooling-Index** (`currCoolTempIx`) in den Cooling-Modi 2/4/6, sonst dem Heating-Index ✅
- `event_handler` bedient **Listen-wertige States** (`temperatures` ist ein Array von UUIDs) über das `_all_uuids`-Flattening ✅
- `temperature_unit` aus `details.format` ✅ (siehe Soft Finding unten: `format` ist für V1 nicht dokumentiert)

### Nicht implementiert / nur teilweise implementiert

**States (nicht ausgewertet):**
- `error` – könnte Ziel-/Ist-Abweichung, Heat-Protection-Overshoot oder Empty-House-Undershoot sein
- `manualMode` (0–4: off / comfort overriding / economy overriding / timer via app / movement-presence) – es würde nur der Raw-Wert angezeigt
- `stop` (seit 9.0) – **solange gesetzt, bleiben alle Controller-Ausgänge aus** → gehört in `hvac_action: OFF`
- `override`/`overrideTotal` – als Roh-Attribute exponiert (schon jetzt), aber ohne Timer-Semantik
- `openWindow` – als Attribut exponiert, beeinflusst `hvac_mode`/action aber **nicht**

**Commands (nicht implementiert):**
- `starttimer` – „startet den Timer mit einer Temperatur-ID und verbleibenden Sekunden“ (das V1-Pendant zum V2-`override`-Mechanismus)
- `stoptimer`
- Wählbare manuelle Modi `mode/5`/`mode/6` (manuelles Heizen/Kühlen) – derzeit sind nur AUTO/HEAT/COOL angeboten (auf 0/3/4 gemappt)

**Details (nicht ausgewertet):**
- `temperatures` – Liste der Temperatur-Modi mit `id` (0 = Economy … 7 = Manual) und `isAbsolute` – die semantische Schicht über `settemp`
- `heatPeriodStart`/`heatPeriodEnd`, `coolPeriodStart`/`coolPeriodEnd` – Heiz-/Kühlperioden (undefiniert, wenn die globale Periode genutzt wird)

### Soft Finding: States/Details, die der Code nutzt, die in der Spec nicht dokumentiert sind
`hvac_action` liest **`valveHeat`**, **`valveCool`** und **`isPreparing`** – keiner davon taucht in der State-Liste der V1-Spec auf. Drei Möglichkeiten (an einer echten V1-Struktur/einem `event dump` verifizieren):
1. sie existieren im echten JSON, aber die PDF-Liste ist unvollständig (dann sollten wir sie hier dokumentieren);
2. die korrekten Felder sind andere (z. B. die V2-artigen `prepareState`);
3. die echte V1-Struktur enthält sie – Änderungen ab 9.0 wurden stillschweigend in V1 eingearbeitet.
Solange sie fehlen, degradiert `hvac_action` auf `IDLE` (Defensivverhalten: OK), aber action = idle ist *falsch*, falls ein V1 die Ventile anders meldet.
> Auch beachten: `details.format` (für `temperature_unit` genutzt) ist ebenfalls nicht in der V1-Detail-Liste – an einer echten V1-Struktur mit Format-Detail nachfragen.

### Vorkommen in der echten Struktur (`config_entry-loxone.json`)
- **Keine** `IRoomController`-Instanz (V1) vorhanden – spec-basierte Analyse; Unittests existieren (`e61e12e`/`e1aa4b7` haben `tests/test_climate_commands.py` hinzugefügt)

### Codebeispiele (Anleitung für spätere Sessions – NICHT ins Repo-Code-Verzeichnis übernehmen)

> Alle folgenden UUIDs sind generierte Beispiel-UUIDs, **nicht** aus der echten Konfiguration übernommen (es existiert keine echte Instanz).

**Beispiel-Instanz (fiktiv, an der Spec + den Erwartungen des Codes orientiert):**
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

#### 1. `stop` und `error` in den State-Properties (defensiv)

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

#### 2. Timer-Commands als Entity-Services (der V1-Override-Mechanismus)

**(a) Registrierung (gleiches Muster wie die anderen Climate-Services):**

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

**(b) Methoden:**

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

**(c) services.yaml + Übersetzungen analog zu den vorherigen Abschnitten** (*Felder*: `temperature_id` mit der Label-Tabelle aus details.temperatures in der Beschreibung; `seconds`).

#### 3. Die Temperatur-Modus-Konfiguration exponieren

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

#### 4. (Optional) manuelle Modi 5/6 anbieten

`mode/5`/`mode/6` setzen manuelles Heizen/Kühlen; in der UI sind sie heute nicht erreichbar. Zwei ehrliche Optionen:
- sie weglassen (konsistent mit dem `configured`-Kommentar) – **empfohlen**: dem manuellen Modus geht normalerweise ein explizites `settemp` voraus, und es gibt kein starkes V1-Äquivalent des V2-Aktivzustands „MANUAL“;
- oder sie über die `hvac_modes`-Liste exponieren, wenn das nach einem echten Systemtest gefahrlos erscheint.

### Hinweise
- Die **V1/V2-Pairing**-Tabelle Mode/Mode-Command ist bewusst NICHT mit der V2-Klasse geteilt (`IRC_MODE_TO_HVAC` vs. `OperatingMode`); beide behalten – eine geteilte Tabelle würde exakt den Bug wieder einführen, den `e61e12e` fixte.
- Der Listen-wertige `temperatures`-State zusammen mit der `details.temperatures`-ID-Tabelle bedeutet: aktueller aktiver Temperatur-Modus = `details.temperatures[currHeatTempIx]` etc.; der Code macht mit `settemp` bereits das Richtige.
- Der V1-Abschnitt im PDF ist spärlich; mehrere referenzierte Verhaltensweisen (Ventil-States, `isPreparing`, Heizperiode, Timer-Antwortformat) müssen an einem echten V1 verifiziert werden, bevor man ihnen trauen kann.
- Das Name-Mangling in `__init__` (`{room} Climate`) ist eigenständig für die V1 – bei der V2 bleibt der schlichte Name. Wenn man einheitliche Namensgebung will: das V1-Detail anpassen, nicht umgekehrt.

---

## Ventilation – Detailanalyse (Structure File vs. Implementierung)

Quelle: `LoxoneStructureFile.pdf` (Abschnitt *Ventilation*, Seiten 136–140), Implementierung: `custom_components/loxone/fan.py` (`LoxoneVentilation` + Sub-Sensoren in `async_setup_entry`).

### Implementiert
- Setup: `get_all(loxconfig, "Ventilation")` → Fan-Entität + **Begleitende Sub-Sensoren**: presence (binary), indoor humidity, indoor air quality, outdoor temperature – jeweils bewacht durch das passende `hasPresence`/`hasIndoorHumidity`/`hasAirQuality`-Detail und den State-Eintrag ✅
- Presets Low/Medium/High/Auto/Away (ids 2–6) → der Setter sendet `setMode/{id}` (**undokumentiert – siehe Bug 1**) ✅
- `set_percentage` → `setTimer/{3600}/{pct}/{currentModeId}/-1` (Geschwindigkeit über einen Ein-Stunden-Manual-Timer, Manual-Profil-Index −1) ✅
- `async_turn_off` → „Auto“-Preset + 0 % ✅
- `fan_speed_percentage` klemmt/normalisiert NaN/unknown ✅; der `_state_uuid`-Helper ist bereits defensiv ✅
- 0–100-Geschwindigkeitskontrakt (`_attr_speed_count = 100`) ✅

### Bug-Funde im Code

1. **`setMode/{id}` ist kein dokumentierter Command.** Die Commandliste der Ventilation in der Spec enthält nur `setTimer/{interval}/{speed}/{modeId}/{timerProfileIdx}`, `setTimer/0`, `setAbsenceMin/Max`, `setPresenceMin/Max`, `ackFilterChange`. Der aktuelle Preset-Setter sendet `setMode/2..6` – entweder toleriert der Miniserver einen undokumentierten Alias (verifizieren!) oder die Einstellungen erreichen das Gerät nie. Der **spec-korrekte Profilwechsel** ist ein `setTimer` mit dem Interval des Profils und der Mode-ID (und einer Speed, sofern das Profil deren Änderung erlaubt). Beachte auch die semantische Doppelrolle: Das *4.* `setTimer`-Argument ist ein **Timer-Profil-Index** (−1 = manual), das *3.* die `details.modes`-ID – der aktuelle Code übergibt die *Mode*-ID, wo das Profil hingehört, wenn eine Speed gesetzt wird.

2. **Preset-IDs sind hartkodiert** (2–6), statt aus `details.modes` ([{name, id}]) und `details.timerProfiles` gelesen zu werden. Laut Spec können die Mode-IDs pro Block differieren („Heat exchanger“ ID 2, „Exhaust“ ID 1 …) – das fixe Mapping funktioniert nur für eine bestimmte Gerätegeneration.

3. Kosmetisch: `VENTELATION_INT_TO_STR` (Typo) – in `VENTILATION_INT_TO_STR` umbenennen, wenn die Datei ohnehin angefasst wird.

### Nicht implementiert / nur teilweise implementiert

**States (nicht ausgewertet):**
- `ventReason` (0 = Basic ventilation, 1 = Increased ventilation, 2/3 = reserviert, 4 = Stop (Blockeingang „St“), 5 = Fenster geöffnet („Iw“), 6 = Turbo („Tb“), 7 = Manual (per Timer überstimmt), 8 = Exhaust („Ex“), 9 = Fall-asleep-Modus („Sl“), 10 = Frostschutz (Außentemperatur < TF; verfügbar seit Miniserver 10.2))
- `temperatureSupport` (−1 cooling / 0 none / 1 heating), `activeTimerProfile` (−1 manual, −2 none, −3 jemand ändert gerade Einstellungen), `stoppedBy` (Name der verknüpften Logik, solange Stop „St“ aktiv ist)
- `overwriteUntil` – **Unix-Timestamp**, 0 = kein Timer
- `controlInfo` – TextEvent, interpretierbar als JSON `{level: 0 ok / 1 error / 2 warning / 3 info, title, desc, link, action: {name, cmd}}` – die eigene Warn-/Problem-Anzeige des Geräts inkl. eines vorgeschlagenen Commands (z. B. `cancelAlarm`)
- `presenceMin`/`presenceMax`/`absenceMin`/`absenceMax` (%-Grenzen; die Spec führt sie als *States*, die Commands unten ändern sie), `frostTemp`, `humidityMax`, `airQualityMax`, `temperatureIndoor`, `temperatureTarget`
- Hinweis: Sub-Sensor-Details — die Spec dokumentiert das Detail als `hasIndorHumidity` *(sic! Spec-Typo)*; der Code liest `hasIndoorHumidity`. Zudem steht `hasAirQuality` **gar nicht** in der Detail-Liste der Spec – beide sind in Ordnung, solange das echte JSON die Schreibweise des Codes nutzt; einmal an einer echten Struktur verifizieren.

**Commands (nicht implementiert):**
- `setTimer/0` – stoppt einen laufenden Timer, zurück zu automatic (das aktuelle Turn-off fälscht das stattdessen mit „Auto“ + 0 %)
- `setTimer/{interval}/{speed}/{modeId}/{timerProfileIdx}` mit `timerProfileIdx >= 0` – das Profil-Timer-Feature (Profile stammen aus `details.timerProfiles`: name, useCase, interval, speed {value, enabled}, modes[], defaultMode)
- `setAbsenceMin/{value}` / `setAbsenceMax/{value}` / `setPresenceMin/{value}` / `setPresenceMax/{value}`
- `ackFilterChange` – bestätigt die Filterwechsel-Meldung
- Ausführung von `controlInfo.action.cmd` (generisch: das Gerät sagt der App, welcher Command die aktuelle Meldung auflöst)

**Details (jenseits der Sub-Sensor-Guards nicht ausgewertet):**
- `timerProfiles` (Namen/Anwendungsfälle/Intervalle – siehe oben), `type` (0 = Generic, 1 = Leaf)

### Vorkommen in der echten Struktur (`config_entry-loxone.json`)
- **Keine** `Ventilation`-Instanz vorhanden – spec-basierte Analyse

### Codebeispiele (Anleitung für spätere Sessions – NICHT ins Repo-Code-Verzeichnis übernehmen)

> Alle folgenden UUIDs sind generierte Beispiel-UUIDs, **nicht** aus der echten Konfiguration übernommen (es existiert keine echte Instanz).

**Beispiel-Instanz (fiktiv, an der Spec orientiert):**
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

#### 1. Spec-korrekte Commands: Profil-Timer und Stop

```python
def ventilation_profile_timer_command(interval: int, percentage: int,
                                      mode_id: int, profile_idx: int) -> str:
    """'setTimer/{interval}/{speed}/{modeId}/{timerProfileIdx}' (-1 = manual)."""
    return f"setTimer/{int(interval)}/{int(percentage)}/{int(mode_id)}/{int(profile_idx)}"

STOP_TIMER_COMMAND = "setTimer/0"   # stops the timer, back to automatic
```

Vorgeschlagener Ersatz in `async_turn_off`: einmal `STOP_TIMER_COMMAND` feuern (Spec-Verhalten) statt „Auto“-Preset + `set_percentage(0)`.

> **Erst verifizieren**, ob der Miniserver `setMode/{2..6}` wirklich akzeptiert (Bug 1) – wenn ja, als Alias-Pfad für ältere Geräte behalten; wenn nein, den Preset-Setter vollständig auf den Profil-Timer-Command umstellen.

#### 2. Presets aus `details.modes` / `timerProfiles` (Bug 2)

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

#### 3. Status/Attribute: `ventReason`, Timer-Profil, `controlInfo`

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

plus die bereits per UUID gespeicherten Min/Max-Grenzen:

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

#### 4. Presence-/Absence-Grenzen + Filter-Bestätigung als Services

**(a) Registrierung:**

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

**(b) Methoden:**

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

#### 5. Ausführung der `controlInfo`-Action (der eigene Vorschlag des Geräts)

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

> Der `cmd`-String kommt vom Miniserver – vor dem Feuern whitelisten (z. B. `cancelAlarm`, `ackFilterChange`): alles andere wäre das Senden eines beliebigen Commands an die Action-UUID.

### Hinweise
- Sowohl die Argumente der Timer-Familie als auch der State `overwriteUntil` sind **Unix-Timestamps/-Werte**, während die `start*Timer`-Commands der ClimateController-Familie Sekunden-seit-2009 nutzen – drei Zeitkonventionen in einer Integration; die Helper pro Abschnitt halten.
- Das aktuelle `set_percentage`-Design (Ein-Stunden-Manual-Timer via setTimer) bleibt für eine Speed-Änderung die sinnvollste HA-Abbildung; der Command aus den Beispielen 1/2 ersetzt nur den *Mode-Change*-Pfad.
- Das `controlInfo`/TextEvent-JSON-Parsing ist dasselbe Muster wie im TextState-Abschnitt (`iconAndColor`) – einen kleinen `_parse_loxone_json_state`-Helper teilen, wenn beide gemeinsam angefasst werden.

---

## ColorPickerV2 – Detailanalyse

Quelle: `LoxoneStructureFile.pdf` (Abschnitt *ColorPickerV2*, Seiten 54–55 – **existiert nur als Subcontrol von LightControllerV2**; plus Seite 56 für den klassischen *ColorPicker*), Implementierung: `custom_components/loxone/lights/colorpickers.py` (`LumiTech`, `RGBColorPicker`, `TunableWhiteLight`), Setup in `custom_components/loxone/light.py` (Zeilen ~132–152, Verzweigung nach `details.pickerType`).

### Vorkommen in der echten Struktur (`config_entry-loxone.json` / `LoxApp3.json`)
- **18** `ColorPickerV2`-Subcontrols: 11 × `pickerType: Rgb`, 7 × `pickerType: Lumitech`, **0 × TunableWhite** – die Klasse `TunableWhiteLight` wird in dieser Installation **nie eingesetzt**, als spec-basiert behandeln
- Alle 18 haben `TWMin: 2700` / `TWMax: 6500` und einen `sequence`-State
- `sequenceColorIdx` erscheint in der echten Struktur **überhaupt nicht** (wahrscheinlich nur vorhanden, wenn sinnvoll) – empirisch verifizieren
- Kein `LightController` (V1) / klassischer `ColorPicker` vorhanden → die V1-Variante ist vollständig spec-basiert (siehe unten)

### Implementiert
- Setup: Subcontrols von `LightControllerV2` werden in `color_pickers` gesammelt, dann Entitätsklasse je nach `details.pickerType` → `LumiTech` / `RGBColorPicker` / `TunableWhiteLight`, Fehler-Logs für unbekannte Typen ✅
- Device-Gruppierung: Als Subcontrol hängt die Entität am Eltern-Device von `LightControllerV2` (`lightcontroller_id`-Lock); standalone → eigenes Device vom Typ `ColorPickerV2` ✅ (aber siehe Bug 5 zur `LumiTech`-Benennung)
- Sendeseite: `hsv(h,s,v)` und `temp(brightness,kelvin)` mit Helligkeitsumrechnung 0–255 ↔ 0–100 (`hass_to_lox`), Farbtemperatur als Kelvin ✅
- Empfangsseite: Event-Parsing des `color`-States inkl. `color_mode`-Umschaltung (HS ↔ COLOR_TEMP), `_parse_color` als sicherer Ersatz des früheren `eval` (via `parse_lox_color`) ✅
- Off: `setBrightness/0` ✅ (Spec: V2-Command) ✅

### Bug-Funde im Code

1. ~~**`TWMin`/`TWMax` werden ignoriert; das Minimum ist hart auf `2000` kodiert**~~ **behoben** in `7cc7c77` (Bereich gehärtet in `5867889`): `_color_temp_range()` liest `details.TWMin`/`TWMax`, Spec-Defaults 2700/6500. Tests: `tests/test_colorpicker_commands.py`. Ursprünglicher Fund: unterhalb des Spec-Defaults von 2700 und unterhalb dessen, was die echte Struktur sagt. Folge: HA klemmt einen Kelvin-Wert ab 2000, den die Lampe eventuell nie akzeptiert. Fix: `details.TWMin`/`details.TWMax` (verfügbar seit 15.0) pro Instanz lesen, mit den Spec-Defaults 2700/6500 als Fallback.

2. ~~**`TunableWhiteLight`-Fallback-Pfade sind kaputt:**~~ **behoben** in `7cc7c77` / `5867889`: brightness-only und Kelvin-turn_on senden immer ein vollständiges `temp(...)` (noch kein Kelvin → Bereichsminimum); einfaches turn_on sendet `setBrightness/100` statt `On`. Ursprünglicher Fund: `async_turn_on` ohne besondere kwargs sendet `"On"` – **`on` ist kein dokumentierter V2-Command** (das ist V1, Seite 56); in V2 wäre es `setBrightness/…` oder `temp(...)`. Schlimmer: `turn_on` mit *nur* `ATTR_BRIGHTNESS` sendet beim ersten Druck `temp({brightness}, None)`, da `_attr_color_temp_kelvin` noch `None` ist → der Miniserver erhält `temp(50.2,None)`. Fix: Die letzte Farbtemperatur (oder den Spec-Default 4483 K) merken/speichern und nur vollständige Strings senden.

3. ~~**`RGBColorPicker` sendet bei brightness-only turn_on mit unbekanntem `color_mode` still *nichts*:**~~ **behoben** in `7cc7c77`: unbekannter Farbmodus → `setBrightness/{value}`. Ursprünglicher Fund: der Zweig `elif ATTR_BRIGHTNESS in kwargs:` sendet nur `hsv(...)` (HS) oder `temp(...)` (COLOR_TEMP) – mit `ColorMode.UNKNOWN` (noch kein State gesehen) greift weder das innere if noch elif, und es gibt kein else → der Miniserver erhält nichts, während HA trotzdem eine Helligkeitsänderung zeigt. Fix: Auf `setBrightness/{value}` zurückfallen (Beispiel 4).

4. **Der `sequence`-State wird erfasst, aber nie verwendet** (`_sequence_uuid` in `RGBColorPicker.__init__`, wird in `event_handler` nie gelesen) – Sequenzen (siehe unten) fehlen komplett, inkl. der States `sequence`/`sequenceColorIdx` und der drei Sequence-Commands.

5. Kosmetisch/inkonsistent: `LumiTech` (standalone) nutzt den Device-Typ `"LumiTech"`, `RGBColorPicker`/`TunableWhiteLight` `"ColorPickerV2"` – einheitlich verbessern; das tote Attribut `__color_mode_reported = True` wird nie wieder verwendet.

### Nicht implementiert / nur teilweise implementiert

**Sequence-Unterstützung (V2, Seiten 54–55) – komplett fehlend:**
- State `sequence`: JSON `{colors: ["hsv(...)", ...], interval: 60..3600 (s per colour change), type: 0 rgb | 2 daylight (since 13.0), mode: 4 direct | 5 indirect (only daylight, since 13.0)}`
- State `sequenceColorIdx`: −1 = inaktiv, sonst Index in die aktuellen Sequence-Farben
- Commands:
  - `setSequence/{duration_seconds}/{color_1..color_n}/{startIdx}` (max. 6 Farben, durch `/` getrennt; `startIdx` −1 = Startposition unverändert lassen)
  - `setFavSequence/{sequenceIdx}/{duration_seconds}/{colors}` (`sequenceIdx` = Index des Sequence-Arrays in **GlobalStates** – nicht das Subcontrol!)
  - `setBrightness/{value}` – *Brightness des Sequencers* (aktuell nur für "off" verwendet)
  - `daylight({brightness})` (seit 13.0), `daylighttype({4|5})` (seit 15.1; direct/indirect)

**Favoriten:**
- Command `setFav/{favColorIdx}/{color}` – Anlegen/Update, leere Farbe = Löschen. Bisher keinerlei HA-Fläche; die V1-Favoriten (State `favorites`, `setfav/{1-4}`, Indizes 1–4!) haben nichts mit den V2-Indizes (Array-Index) gemeinsam – sollten je beide behandelt werden, getrennt behandeln.

**Klassischer ColorPicker (V1, Seite 56) – in `light.py` überhaupt nicht unterstützt:** Subcontrol-Typ `ColorPicker` landet im "Not supported type found"-Zweig. States: `color` (`hsv`/`lumitech(...)`), `favorites`; Commands: `on`, `off`, `hsv(...)`, `lumitech(brightness,kelvin)`, `setfav/{1..4}/{color}`. Es existiert keine Instanz, daher lohnt eine Implementierung nur mit Testmöglichkeiten.

### Codebeispiele (Anleitung für spätere Sessions – NICHT ins Repo-Code-Verzeichnis übernehmen)

> Alle UUIDs unten sind generierte Beispiel-UUIDs, **nicht** der echten Konfiguration entnommen.

**Beispielhafte Subcontrol-Einträge (fiktiv, angelehnt an die echten 18):**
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

#### 1. `TWMin`/`TWMax` aus den Details (Bug 1)

```python
# shared base (all three classes):
def _init_color_temp_range(self, kwargs):
    details = kwargs.get("details", {}) or {}
    self._attr_min_color_temp_kelvin = int(details.get("TWMin", 2700))  # spec default
    self._attr_max_color_temp_kelvin = int(details.get("TWMax", 6500))  # spec default
```

> Die echte Struktur nutzt überall 2700/6500 – aber pro *Instanz*, nicht hart kodiert, falls eine Lampe anders meldet.

#### 2. Sequence-Unterstützung auf `RGBColorPicker`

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

##### Sequence-/Command-Services (Entity-Services auf der Light-Plattform)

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

> Hinweis aus der Spec: Farben werden innerhalb des Commands **durch `/` getrennt** (das `,` erscheint nur innerhalb der `hsv(...)`-Werte), und es sind höchstens **6 Farben** erlaubt – z. B. `setSequence/300/hsv(0,100,100)/hsv(120,100,100)/-1`.

#### 3. `setFav` als Service (V2)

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

#### 4. Fallback-Fixes (Bugs 2 & 3)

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

### Hinweise
- Echte **Lumitech**-Farben kommen im State ebenfalls als `temp(...)` an (laut Spec: `temp(100,4483)` = Brightness/Kelvin, während V1 `lumitech(...)` nutzt) – der aktuelle `temp()`-Command ist damit für `Rgb` und `Lumitech` beide korrekt; nur die V1-String-Benennung unterscheidet sich.
- `daylight`/`daylighttype` und die Daylight-Sequence (Typ 2) sind relevant für Leuchten im Lumitech/Leaf-Stil; das JSON-im-State-Parsing passt zur `controlInfo`-Notiz im Abschnitt Ventilation.
- Der Eltern-Abschnitt `LightControllerV2` ist noch offen (Abschnitt C) – das Subcontrol-Interface (Benennung `{controller}-{picker}`, Devices, `min`/`max`-Master-Commands) gehört in jenen Abschnitt, nicht hierhin.
- Die gebundenen Services unter der `light.`-Plattform müssen in `services.yaml` + Übersetzungen unter "services" ergänzt werden (3-Layer-Pattern wie etabliert).

---

## Dimmer – Detailanalyse

Quelle: `LoxoneStructureFile.pdf` (Abschnitt *Dimmer*, Seite 59), Implementierung: `custom_components/loxone/lights/dimmer.py` (`LoxoneDimmer`, `EIBDimmer`), Setup in `custom_components/loxone/light.py` (Subcontrols von `LightControllerV2` **plus** eigenständige Blöcke via `get_all(loxconfig, ["Dimmer", "EIBDimmer"])`).

### Vorkommen in der echten Struktur (`config_entry-loxone.json` / `LoxApp3.json`)
- **27** Einträge: 26 × `type: Dimmer` + 1 × `type: EIBDimmer` (Mischung aus `LightControllerV2`-Subcontrols und eigenständigen Blöcken – beide Wege teilen sich dieselben Entitätsklassen)

### Spec-Fakten (kompakt – der ganze Abschnitt ist eine Seite)
- **States:** `position` (aktuelle Dimmer-Position), `min`/`max` – Anmerkung: das sind **live States**, keine statischen Details ("current min/max value"), `step`
- **Commands:** `on` (letzte bekannte Position), `off` (Position 0), `{pos}` – rohe Positionsnummer als Command-Wert; der Miniserver klemmt selbst auf min/max
- **Details:** für `Dimmer` nichts dokumentiert. **`EIBDimmer` ist im Structure-File-PDF überhaupt nicht dokumentiert** – es verhält sich implizit wie `Dimmer` (gleiche States/Commands); als "einmal gegen eine EIB-Struktur verifizieren" behandeln

### Implementiert
- Setup: sowohl der eigenständige als auch der Subcontrol-Pfad, `EIBDimmer`-Subklasse mit anderem Device-Typ + Icon ✅
- `turn_on` mit Brightness → `{pos}` via `round(hass_to_lox(brightness))` (0–255 → 0–100) ✅ = der Raw-Position-Command der Spec
- `turn_on` ohne kwargs → `on` (letzte bekannte Position, Spec) ✅; `turn_off` → `off` ✅
- Event handler: `position` wird **durch die live `min`/`max`** gemappt (`lox2hass_mapped`), einfache Umrechnung, solange min/max noch unbekannt ✅ – behandelt die dynamische State-Semantik korrekt
- Zögerliche Verfügbarkeit: Die Entität bleibt `_attr_available = False`, bis min/max bekannt oder ein on/off beobachtet ist ✅
- Device-Gruppierung identisch zum ColorPickerV2-Pattern (Subcontrol → Eltern-Device von `LightControllerV2`) ✅

### Lücken / kleinere Funde

1. **`step` wird erfasst, ist aber tot:** `self._step`/`self._step_uuid` bekommen Werte, und nichts nutzt sie. HA-Lights haben keinen Step-Contract; höchstens als `extra_state_attributes`-Eintrag sinnvoll.
2. **Keine min/max/step-Sichtbarkeit:** die (dynamischen!) `min`/`max`-Werte werden nur intern genutzt – als Attribute ausgegeben, lässt sich das Dimm-Verhalten erklären ("Position 10 ist der wahre Minimalwert").
- Überbleibsel: `self._position = 0.0` wird einmal in `__init__` gesetzt und nie wieder benutzt.

### Nicht implementiert
- Im Wesentlichen fehlt für `Dimmer` nichts Spec-Relevantes über die Punkte oben hinaus; dies ist die am **besten abgedeckte** Light-Subcontrol.

### Codebeispiele (Anleitung für spätere Sessions – NICHT ins Repo-Code-Verzeichnis übernehmen)

> Alle UUIDs unten sind generierte Beispiel-UUIDs, **nicht** der echten Konfiguration entnommen.

**Beispielhafte Subcontrol-Einträge (fiktiv, angelehnt an die echten 27):**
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

#### 1. Attribute für den live Bereich

```python
# extra_state_attributes (already initialised in __init__, extend):
"min": self._min,      # live state - changes dynamically, unlike details
"max": self._max,
"step": self._step,
# optional dedupe: drop them while STATE_UNKNOWN to keep the state card clean
```

#### 2. Aufräumen

```python
# remove: self._position = 0.0  (never read)
# either remove _step/_step_uuid or add the attribute as in example 1 - one of the two
```

### Hinweise
- Die `EIBDimmer`-Subklasse unterscheidet sich nur im `type`-String und Icon; falls sie sich je falsch verhält, zuerst einen State-Dump einer EIB-Instanz loggen – die Spec liefert keine EIB-spezifische Semantik zum Abgleichen.
- `on` = "letzte bekannte Position" ist ein echter Unterschied zu `ColorPickerV2` (wo das analoge Fallback durch `setBrightness` ersetzt werden musste); das `On`-Fallback des Dimmers nicht auf die Picker kopieren.
- `EIBDimmer` ist im PDF undokumentiert; `EIB`-Hardware taucht sonst nur als `LightControllerV2`-Subcontrols mit UUID-Suffixen auf – bei diesen in `docs/1700_Structure-File.txt` nachsehen, wenn der LightControllerV2-Abschnitt bearbeitet wird.
- Für den `LightControllerV2`-Abschnitt im Kopf behalten: Subcontrol-Dimmer + eigenständige Dimmer erscheinen auf derselben Plattform; die Master-Subcontrols (`masterValue`/`masterColor`-UUID-Suffixe) werden im Setup bewusst übersprungen (`light.py` "masterValue"-Filter) – dort dokumentiert.

---

## AudioZoneV2 – Detailanalyse

Quelle: `LoxoneStructureFile.pdf` (Abschnitt *AudioZoneV2*, Seiten 37–40), Implementierung: `custom_components/loxone/media_player.py` (`LoxoneAudioZoneV2`, Zeilen ~109–194), Setup via `get_all(loxconfig, "AudioZoneV2")`.

### Vorkommen in der echten Struktur (`config_entry-loxone.json` / `LoxApp3.json`)
- **Keine** `AudioZoneV2`-Instanz vorhanden – spec-basierte Analyse (Music-Server-Zone nicht konfiguriert)

### Implementiert
- Setup: Entität als `MediaPlayerDeviceClass.SPEAKER` ✅
- States ausgewertet: **`volume`** (÷100 → `volume_level`) und **`playState`** (0 = stopped → `IDLE`, 1 = paused → `PAUSED`, 2 = playing → `PLAYING`, −1 unbekannt → `OFF`, unbekannte Werte → `IDLE` + Debug-Log) ✅ – der Mapping-Helper ist defensiv geschrieben (unbekannte Werte bringen die Plattform nie zum Absturz) ✅
- Commands: `play`, `pause`, `next`, `prev`, `volume/{0..100}`, `volUp`, `volDown` ✅ (alle Spec-Commands des Transport-Subsets) ✅
- `audio_zone_stop_value()` = `pause`: die Spec **hat keinen `stop`-Command** – das gemappte Pause ist die nächstliegende Stop-Semantik; der Workaround ist im Code explizit dokumentiert ✅ (gleiche Bug-Klasse wie die `stop_cover`-Heuristiken, hier richtig gemacht)
- `supported_features`: optimistische Konstante (play/pause/next/prev/volume set+step/stop) ✅
- Defensiver `_state_uuid`-Helper statt direktem `states[...]`-Zugriff ✅

### Nicht implementiert / nur teilweise implementiert

**States (nicht ausgewertet):**
- `serverState` (−5 rebooting, −2 nicht erreichbar, −1 unbekannt, 0 offline, 1 initializing, 2 online) / `clientState` (zusätzlich −4 updating) – die natürliche Quelle für `_attr_available` (aktuell immer verfügbar)
- `power` (Client-Power), `isLocked` (Status des Reset-Eingangs)
- `volumeStep`, `defaultVolume`, `maxVolume` (16.1), `alarmVolume`, `bellVolume`, `buzzerVolume`, `ttsVolume`
- `presenceFrom`/`presenceTo` (Zeitfenster der Präsenzsimulation)
- `bluetooth` (on/off, seit 15.0)

**Commands (nicht implementiert):**
- `tts/{text}/{volume}` – Text-to-Speech-Durchsage (Volume optional) – die praktisch wertvollste Lücke: in HA liebt man das als Service-Durchsage
- `playZoneFav/{id}` – Favoriten in der Zone
- `bluetooth/{1|0}` (seit 15.0; liefert einen Fehler, wenn der Parameter logik-gesteuert ist), `resetbluetoothpairings`
- `presence/{on,off}`

**Details (gar nicht ausgewertet):**
- `server` (UUID des Music Server), `playerid`, `clientType` (0 physisch / 1 UPNP)
- `parameterConnections` – Bitmaske für logik-gesteuerte Parameter (Bluetooth, Default-/Alarm-/Bell-/Buzzer-/TTS-Volumes) → die zugehörigen Commands liefern Fehler, wenn das Bit gesetzt ist
- `validOutputs` – **FALSE = kein Audio-Ausgang verbunden, Player funktioniert nicht** → auch für die Verfügbarkeit relevant
- `groupObjects`/`groupName`/`playerGroup` (15.0) – Zonen-Gruppierung, keine HA-`group`-Fläche
- `volumeModes`-Bitmaske (seit 12.2) – **0 = Audioserver, 1 = externer absoluter Wert, 2 = externe Up/Down-Pulse**: gilt für Modus 2, dass Zonen "die `volup`/`voldown`-Commands zu senden sind statt absoluter Werte oder Volume-Step-Änderungen" → das aktuelle `async_set_volume_level` sendet bedingungslos `volume/{abs}` (**wäre für Modus-2-Zonen falsch**); das Detail wird überhaupt nicht gelesen
- `disableFeature` (Spotify/Airplay/BT/WLAN/Equalizer), `speakerConfig` (Stereo-Erweiterung, Master-Speaker, Subwoofer ..., Bit für BT-unterstützt), `presence`-Bitmaske (15.3)

### Codebeispiele (Anleitung für spätere Sessions – NICHT ins Repo-Code-Verzeichnis übernehmen)

> Alle UUIDs unten sind generierte Beispiel-UUIDs, **nicht** der echten Konfiguration entnommen (es existiert keine echte Instanz).

**Beispielinstanz (fiktiv, an der Spec orientiert):**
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

#### 1. Verfügbarkeit aus `serverState`/`clientState`/`validOutputs`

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

> Bis zum ersten Event darf die Entität nicht unavailable werden (heutiges Verhalten); die State-Namen nur bei Änderung loggen.

#### 2. `tts` + `playZoneFav` + presence/bluetooth als Entity-Services

**(a) Registrierung (media_player-Plattform):**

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

**(b) Methoden (inkl. dem `parameterConnections`-Guard):**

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

**(c) `volumeModes`-Guard auf dem Volume-Pfad (die echte Korrektheitslücke):**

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

> An der ersten echten Zone empirisch verifizieren, was eine Modus-2-Zone macht, wenn sie trotzdem `volume/{abs}` erhält (still ignoriert vs. Fehler).

#### 3. Attribute (Server-/Client-States, Volumes, Präsenzsimulation)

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

### Hinweise
- Die Spec sagt "See section on Loxone Music Server" – **einen solchen Abschnitt gibt es im PDF (17.0) nicht**; der Control-Typ Music Server selbst ist offenbar nur für `LoxoneMusicServer`-Config-Items dokumentiert (nicht analysiert – in der Integration ebenfalls nicht implementiert).
- HA-`group`-Unterstützung (Media-Player-Gruppen) ließe sich sauber über `groupObjects`/`playerGroup` aufbauen – aber ohne echte, gruppierte Zone zum Testen fällt das unter die "empirisch verifizieren"-Regel.
- `pause` gegen das großgeschriebene `Pause` der Spec in der Command-Liste: der Code sendet kleingeschriebenes `pause` und es funktioniert – die Groß-/Kleinschreibung der Spec ist ein PDF-Artefakt, den Code nicht "fixen".
- Der `stop → pause`-Workaround (siehe Implementiert) passt zur Zonen-Semantik: ohne Stop-Command bleibt nichts anderes übrig; als beabsichtigtes Verhalten dokumentieren, nicht still ändern.
- Services müssen mit dem 3-Layer-Pattern registriert werden (Entity-Registrierung + services.yaml + Übersetzungen). `media_player.say` existiert im HA-Core nicht – der Name ist frei; die Formulierung konsistent zur Loxone-Config-UI halten ("announcement").

---

## Intercom / IntercomV2 – Detailanalyse

Quelle: `LoxoneStructureFile.pdf` (Abschnitte *Intercom*, Seiten 81–83, und *IntercomV2*, Seiten 83–85), Implementierung: nur der **Intercom**-Config-Typ in `custom_components/loxone/switch.py` (`LoxoneIntercomSubControl`, Zeilen ~266–295; Setup-Loop Zeilen ~64–76).

### Vorkommen in der echten Struktur (`config_entry-loxone.json` / `LoxApp3.json`)
- **Keine** `Intercom`- und **keine** `IntercomV2`-Instanz vorhanden – spec-basierte Analyse

### Spec-Fakten

**Intercom (Door Controller, Seiten 81–83):**
- Details: `deviceType` (0 = Custom, 1 = Loxone Intercom, 2 = Intercom XL), `lastBellEventImages` (speichert der Miniserver Klingel-Event-Bilder?), `showBellImage`; `videoInfo`/`audioInfo` sind **aus Legacy-Gründen leere Objekte** – ihr Inhalt ist in 8.1 nach **securedDetails** gewandert
- **SecuredDetails (sensibel!):** `videoInfo` mit `alertImage`, `streamUrl` (Pfad zum mjpg-Stream oder jpg; `remoteConnect`/`cloudDNS`-Platzhalter sind zu ersetzen durch die Miniserver-IP bzw. `https://{adoptedip}.{snr}.dyndns.loxonecloud.com:{port}`), `user`, `pass`; `audioInfo` mit sip `host`/`user`/`pass`
- States: `bell` (0/1), `lastBellEvents` (durch Pipe getrennte `YYYYMMDDHHMMSS`-Stempel – Bilder über den Web-Service `camimage/{uuidAction}/{timestamp}`), `version` (Firmware-Text, nur Intercoms), `lastBellTimestamp` (gleiches Format, seit 12.2.9.14)
- Command: `answer` (deaktiviert die Klingel)
- **Sub-controls: "0-3 Outputs of type Pushbutton"** – seit 8.0 verarbeiten sie einen `pulse`-Command (in früheren Versionen ignoriert)

**IntercomV2 (neuer Config-Typ `Intercom`, Seiten 83–85):**
- Details: `deviceType` (0 = Custom, 1 = Intercom), `serialNo`, `deviceUuid`, `deviceName`, `optionsFramerate`/`optionsResolution` (id/name-Paare für die Video-Webservices), `trustAddress`/`trustMember` (12.4 – direkte Verbindung zur Intercom statt zum Miniserver)
- States: `bell`, `address` (aufgelöste IP), `answers`, `muted`, `deviceState` (0 unknown/1 ok/2 rebooting/3 initializing), `videoSettingsIntern`/`videoSettingsExtern` (4-Byte-Paare: framerate/resolution)
- Commands: `answer`, `playTts/{idx}`, `mute/{0|1}`, `setAnswers/{a0}/{a1}/...` (keine leere Antwort in der Mitte), `setallvideosettings/{fr int}/{res int}/{fr ext}/{res ext}`, `setvideosettings/{int 0|1}/{fr}/{res}`, `setframerate/{...}`, `setresolution/{...}`

### Implementiert
- Setup: für jeden `Intercom`-Block werden dessen **subControls** in `LoxoneIntercomSubControl`-Switch-Entitäten umgewandelt (Präfix `{Intercom name} - {sub name}`) ✅
- `turn_on` → `on` (optimistisch, abgesichert mit `if not self._attr_is_on`) ✅ (Pulse-Semantik laut Spec seit 8.0)
- Eigenes Device je Subcontrol (`IntercomSubControl`-Device) ✅

### Nicht implementiert / nur teilweise implementiert

**Alles am Eltern-Block – die Klingel selbst:**
- State `bell` (0/1 läutet) – **kein binary_sensor/doorentry; das eigentliche Klingel-Event ist unsichtbar**
- State `lastBellEvents`/`lastBellTimestamp` – Verlauf verpasster Klingel-Events, keine Exposition
- State `version` – kein Attribut
- Command `answer` – wird nie gesendet; es gibt keine Möglichkeit, der Klingel zu sagen, dass sie aufhören soll zu läuten
- Detail `deviceType` (Intercom vs. XL vs. Custom) – nicht ausgewertet
- **securedDetails** (streamUrl/user/pass/audio sip) – überhaupt keine Camera-/Pipeline-Nutzung; bewusst aus `extra_state_attributes` heraushalten (Credentials!)
- Web-Service `camimage/{uuidAction}/{timestamp}` für die aufgenommenen Bilder

**IntercomV2 – überhaupt nicht implementiert** (Config-Typ nicht in der `get_all`-Liste von `switch.py`): States `bell`/`muted`/`deviceState`/`answers`, `playTts`, `mute`, `setAnswers`, alle Video-Settings-Commands, Trust-Member-Verbindung.

### Bug-/Robustheits-Funde im Code

1. **Direktes Indexieren in `extra_state_attributes`:** `self.states["active"]` lässt das gesamte Subcontrol abstürzen, wenn die Struktur `active` weglässt (gleiche Bug-Klasse wie die bereits behobenen direkten `states[...]`-Zugriffe anderswo). Die Elternklasse (`LoxoneSwitch`) sichert hier vermutlich nichts ab.
2. **Die `turn_on`-State-Machine des Subcontrols ist im Code optimistisch:** `self._attr_is_on = True` wird im Code gesetzt und nie durch ein Event validiert. Da die Suboutputs ohnehin Pulse-Semantik haben, sollte `is_on` nach dem Pulse wieder auf `False` zurückfallen – im jetzigen Stand bleibt es `"on"`, wenn nie ein Event ankommt.

### Codebeispiele (Anleitung für spätere Sessions – NICHT ins Repo-Code-Verzeichnis übernehmen)

> Alle UUIDs unten sind generierte Beispiel-UUIDs, **nicht** der echten Konfiguration entnommen (es existiert keine echte Instanz).

**Beispiel Eltern-Block + Subcontrol (fiktiv, an der Spec orientiert):**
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

#### 1. Klingel-Binary-Sensor + `answer`

**(a) neue binary_sensor-Entität für die Klingel (Eltern-Device):**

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

**(b) Setup-Hook in `binary_sensor.py` oder `switch.py`:**

```python
for intercom in get_all(loxconfig, ["Intercom", "IntercomV2"]):
    intercom = add_room_and_cat_to_value_values(loxconfig, intercom)
    intercom.update({"async_add_devices": async_add_entities, "config_entry": config_entry})
    entities.append(LoxoneIntercomBell(**intercom))
```

#### 2. Subcontrol-Fixes (Robustheit + Pulse)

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

> Besser: an einer echten Intercom einmal verifizieren, welchen Command der Suboutput wirklich akzeptiert (alter Miniserver vs. >= 8.0), dann genau einen Command wählen. Für den HA-Pulse zählt nur das Ergebnis.

#### 3. `lastBellEvents`-Parsing + der `camimage`-Web-Service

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

#### 4. IntercomV2-Commands als Services (nur wenn ein V2 existiert! Keine Instanz – Spec-Phase)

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

### Hinweise
- **Der `answer`-Command und der `bell`-State sind die beiden Essenzialien einer Intercom** – aktuell beide unsichtbar. Kommt die erste echte: zuerst Binary-Sensor, dann Answer-Service.
- **securedDetails dürfen nicht in Attributen/Logs landen** (streamUrl enthält `user`/`pass` und Audio-SIP-Credentials). Attribut-Exposition nur für Parent-States, nie für securedDetails.
- Die `camimage`/`streamUrl`-Webservices brauchen die Miniserver-Session (mit den gehandhabten `remoteConnect`/`cloudDNS`-Ersetzungsregeln). Die Regeln sind sicherheitsrelevant – nur `https` im remoteConnect-Fall (Spec).
- Aus dem `lastBellEvents` von V1 + den V2 `answers` ergäbe sich eine "missed-bells"/"messages"-Präsentation; der Inhalt nur in Attributen, nicht als Extra-Entitäten – die Plattform-Fläche klein halten.
- Services müssen mit dem 3-Layer-Pattern registriert werden (Entity-Registrierung + services.yaml + Übersetzungen). Da keine Instanz existiert, IntercomV2 erst implementieren, wenn eine Testinstanz existiert.

---

## LightControllerV2 – Detailanalyse

Quelle: `LoxoneStructureFile.pdf` (Abschnitt *LightControllerV2*, Seiten 95–98), Implementierung: `custom_components/loxone/lights/lightcontroller.py` (`LoxoneLightControllerV2`), Setup in `light.py` (Subcontrol-Sammlung inkl. dem `masterValue`/`masterColor`-Skip-Filter), Querverweis: `light.py`/`switch.py` für Subcontrol-Entitäten (siehe die Abschnitte Dimmer/ColorPickerV2/Switch).

### Vorkommen in der echten Struktur (`config_entry-loxone.json` / `LoxApp3.json`)
- **15** `LightControllerV2`-Instanzen – mit Abstand der größte Block
- **54** Lichtkreis-Subcontrols (UUID-Suffixe im `/AI1..`-Stil) plus je Controller ein `masterValue` (Details-Key `masterValue` → `{uuid}/masterValue`, subControls-Key `"{uuid}/masterValue"`) – die `"masterValue" in uuid`-Erkennung des Codes funktioniert mit dem echten Format ✅
- **9 von 15** haben ein `masterColor` (genau diejenigen mit Color-Picker-Subcontrols)
- State `favoriteMoods` auf allen 15 vorhanden; die Moods/Werte selbst leben zur Laufzeit (nicht im Structure File) → die magischen Zahlen `99`/`778` sind **Laufzeit-Konventionen dieser Installation**, siehe Bug 3

### Spec-Fakten (Seiten 95–98)
- **Details:** `masterValue`, `masterColor` (UUID des Master-rgb)
- **States:** `activeMoods` (JSON-Array von Mood-IDs), `moodList` (JSON-Array von `{name, shortName, id, t5, static, used}` – `used`-Bitmaske: 1 Bewegung, 2 T5, 4 Wecker, 8 P-Eingang), `favoriteMoods` (`[ID1,ID12,...]`), `additionalMoods`, `circuitNames` (11.3.1.26, JSON key/value für dynamische Subcontrol-Namen), `daylightConfig` (13.0: from/until Minuten seit Mitternacht, Mode 0 sunrise/sunset oder 1 custom, Typ je Lichtkreis 4 direct/5 indirect), `presence` (Bitmaske: Bit0 DisP-Eingang, Bit1 App-Setting, Bit2 Eingang verbunden – "erlaubt, wenn beide Bits aktiv sind")
- **Commands:** Mood-Wiedergabe `changeTo/{moodId}` (0 = immer aus), `addMood/{id}`, `removeMood/{id}`, `plus`/`minus` (nächster/vorheriger Mood); Mood-Pflege `moveFavoriteMood`, `moveAdditionalMood`, `moveMood`, `addToFavoriteMood`, `removeFromFavoriteMood`, `learn/{id}/{name}` (erzeugt/renamet auch; IDs < 8 an T5 gebunden), `delete/{id}`, `setmoodid`, `setmoodname`, `setmoodshortname` (12.4.2.24); Lichtkreis-Pflege `setcircuitnames/{json}`, `setName/{name}` (Subcontrol, 11.3.1.26); Beleuchtung `setdaylightconfig/{json}`, `presence/{on,off}`
- **Subcontrols:** einer je Lichtkreis, Typen Dimmer (Master-Brightness), ColorPickerV2 (Master-Farbe), Switch

### Implementiert
- **Moods als HA-Effekte:** `effect_list` aus den `moodList`-Namen, `effect` = der einzelne aktive Mood; `got_effect` sendet `changeTo/{id}` und mischt weitere Auswahl via `addMood/{id}` ("Mood A, Mood B" → changeTo + addMood) ✅
- `turn_off` → `changeTo/0` (Spec: 0 ist immer aus) ✅
- Master-Brightness: `async_turn_on` mit `ATTR_BRIGHTNESS` → rohe Position an die **masterValue-Subcontrol-UUID** mit dem min/max-gemappten Event-Readback (gleiche Mechanik wie beim Dimmer) ✅
- JSON-States geparst mit `parse_lox_json` (`activeMoods`, `moodList`, `additionalMoods`) – bewusst defensiv, ersetzt das historische `eval` ✅
- Zögerliche Verfügbarkeit, bis `is_on` oder die Master-min/max bekannt sind ✅
- Attribute: `selected_scene`, `selected_scenes`, `device_type`, `subcontrols` (Name/Typ-Map nach dem Master-Skip) ✅

### Bug-Funde im Code

1. **Ungeprüftes direktes State-Indexieren in `event_handler`** (`self.states["activeMoods"]`, `self.states["moodList"]`, `self.states["additionalMoods"]` in Bedingungen und der `mood_list_uuid`-Property) – **behoben** in `64ad11d` (systematische `.get()`-Härtung). Ursprünglicher Fund: stürzt die gesamte Plattform ab, wenn ein Structure File einen State weglässt; dieselbe Bug-Klasse wurde bereits anderswo behoben (`_state_uuid` in media_player). Durch `.get()` ersetzen.

2. **`turn_on` ohne kwargs und bei bereits eingeschaltet: stummer No-op** – **behoben** in `e43301f`: `changeTo/99` entfernt. Einfaches turn-on aus dem Aus-Zustand → `changeTo/{erste Mood-ID}` aus der Mood-Liste (Fallback `plus`); seit `466ea0e` werden dabei Aus-Moods übersprungen. Bei bereits eingeschaltetem Licht ist turn-on ein dokumentierter No-op. Ursprünglicher Fund: `elif kwargs == {}:` tut nur etwas, wenn `self.state == STATE_OFF` (`changeTo/99`), sonst wird nichts gesendet. Im gleichen Atemzug: `changeTo/99` **steht nicht in der Spec** (die Spec kennt nur „Mood-ID 0 ist immer aus“) – 99 ist eine Laufzeit-ID dieser Installation. Richtig: Mood-ID 0 ist das explizite „aus“ auf der On-Seite; „on“ ohne weitere Eingabe wäre am besten `plus` (nächster Mood) oder ein „All on“-Mood – wie beabsichtigt die ID aus `moodList` per Name nehmen, nicht hart kodiert.

3. **`[778]`-Hardcode in `is_on`:** **behoben** in `e43301f` über `_update_is_on()`: ein Mood außerhalb der Aus-IDs → an; `[]` (manuelle Stimmung, z. B. nach Verschieben des Master-Sliders) → an, wenn der Master > 0 ist; Aus-ID → aus. `466ea0e` bündelt die Aus-IDs in `OFF_MOOD_IDS = (0, 778)` (nur `0` steht in der Spec, `778` ist auf dieser Installation beobachtet). `b16204a` (#536, in 0.10.3): ein Controller **ohne Master-Dimmer** hat keinen Master-Wert und wurde nach einem Taster in der manuellen Stimmung als aus gezeigt; `_manual_mode_is_on()` verfolgt jetzt die Kreis-Subcontrols (Switch `active`, Dimmer `position`), fällt auf die Master-Position zurück und sonst auf *an*. Tests: `tests/test_light_commands.py`. Ursprünglicher Fund: activeMoods == `[778]` → aus. 778 steht ebenfalls nicht in der Spec (Laufzeitwert des „Off“-ähnlichen Moods in der echten Konfiguration?) – sobald ein Controller mit einem anderen Wert ausschaltet (z. B. `[0]`), bleibt `is_on` `True` und der Master erscheint „an“. Vorschlag: `is_on = bool(self._active_moods)` mit einem Filter für die Off-ID, oder die Off-ID aus der Mood-Liste ableiten, falls sie dort identifizierbar ist.

4. **`_attr_state`-Labyrinth:** **teilweise behoben** in `e43301f` (der tote Event-Wert-Schreibzugriff ist durch einen `_LOGGER.debug`-Guard ersetzt). Ursprünglicher Fund: `event_handler` schreibt den Event-Wert unter `event.data[self.uuidAction]` in `_attr_state` – aber die Spec listet **keinen einfachen Werte-State für den Block**; laut HA leitet sich `LightEntity.state` aus `is_on` ab. Die Prüfung `self.state == STATE_OFF` funktioniert nur über diesen Umweg. Untersuchen: gibt es am Miniserver wirklich ein Event unter der eigenen UUID (wahrscheinlich nicht) → toter Code.

5. Tote/kleine Teile: `self._uuid_dict` unbenutzt; die `device_class`-Property gibt den Typ-String zurück (kein gültiger LightDeviceClass); der String-Vergleich `!= "unknown"` statt des importierten `STATE_UNKNOWN`.

### Nicht implementiert / nur teilweise implementiert

**States:**
- `favoriteMoods` – wird nirgends geparst (State-UUID existiert auf allen 15!) – keine Favoriten-Sortierung in der Effektliste
- `additionalMoods` – geparst in `_additional_moodlist`, **nie verwendet**
- `circuitNames` – keine dynamische Subcontrol-Umbenennung (Setup nutzt die statischen Namen)
- `daylightConfig` – keine Exposition
- `presence` – **implementiert, Querverweis:** `LoxoneLightPresenceSwitch` in `switch.py` sendet `uuidAction + "/presence"` mit `on/off` und liest den State via Bitmaske `& 2` (= Bit1 "App setting"). Nachprüfen, ob die Bit-Semantik wirklich passt ("erlaubt, wenn beide Bits aktiv" vs. Lesen nur von Bit1 → mögliche Diskrepanz, empirisch verifizieren)

**Commands (Mood-Pflege-Zone):** `removeMood`, `moveFavoriteMood`, `moveAdditionalMood`, `moveMood`, `addToFavoriteMood`, `removeFromFavoriteMood`, `learn`, `delete`, `setmoodid`, `setmoodname`, `setmoodshortname`, `setcircuitnames`, `setName`, `setdaylightconfig` – heute aktiv sind nur `changeTo`, `addMood`, `plus` (als Fallback).

### Codebeispiele (Anleitung für spätere Sessions – NICHT ins Repo-Code-Verzeichnis übernehmen)

> Alle UUIDs unten sind generierte Beispiel-UUIDs, **nicht** der echten Konfiguration entnommen.

**Beispielinstanz (fiktiv, angelehnt an die echten 15):**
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

#### 1. Bug-resistenter Event handler + korrektes Verhalten auf der Turn-off-Seite (Bugs 1–4)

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
    return True                 # verify against real [778]: does the Miniserver really send this when switching off?
```

#### 2. `favoriteMoods`-sortierte Effektliste + Attribute für die übrigen States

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

#### 3. Mood-Pflege als Entity-Services (das Pflege-Command-Set)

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

> Eingeschränkt: Bei 15 echten Controllern sind Mood-IDs < 8 durchweg (!) an T5 gebunden – `learn` mit neuen IDs nur im Bereich ohne T5-Logik; die `used`-Bitmaske aus moodList steht für die Einschätzung zur Verfügung.

#### 4. `setdaylightconfig` und presence als Attribut-Spiegel

```python
def _daylight_config(self):
    """daylightConfig: {from/until: minutes since midnight, mode: 0 sunrise/sunset|1 custom,
    type: {circuit: 4|5}} - only circuits that support daylight are included."""
    uuid = (self.states or {}).get("daylightConfig")
    return None if not uuid else self._attributes.get(uuid)

# presence: not a new service - see cross-reference in the notes (LoxoneLightPresenceSwitch);
# double-check Bit semantics (Bit0 DisP + Bit1 App - "both active" vs. reading of only Bit1).
```

### Hinweise
- Explizit eine gute Nachricht: **Das Effect-Mapping (changeTo/addMood/plus/minus) passt korrekt zur Spec**; die Mood-Liste der echten Installation kommt ebenfalls korrekt über State-Events (die JSON-States landen wie die Moods in den `event.data`-Keys).
- Die **`masterValue`/`masterColor`-Keys** in details und subControls (Format `{uuid}/masterValue`) passen zur Code-Erkennung – bereits gegen 15 echte Blöcke verifiziert.
- Die magischen Zahlen `99` und `778` sind **nicht in der Spec** – am ersten echten Controller prüfen: Tritt `activeMoods` == `[778]` beim Ausschalten wirklich auf, oder war das ein einmaliges Artefakt der Umgebung? Die Korrektur gezielt halten (Beispiel 1).
- `plus`/`minus` zyklisieren durch die Moods und haben kein direktes HA-Turn-Äquivalent – das Zyklus-Umschalten dem `got_effect`-Fallback überlassen, statt Semantik dafür zu erfinden.
- Mood-IDs < 8 = T5-Bindung war in der Spec eine Einschränkung bei learn; die installierten "T5-Moods" in `mood_usages` am Light auflisten, damit niemand sie versehentlich überschreibt.
- `setdaylightconfig` moduliert die Daylight-Beleuchtung je Lichtkreis *und* Tageszeit-Config; das korrekte Verhalten gehört stark zur Daylight-Strategie vom Typ 4/5 im ColorPickerV2 (siehe Abschnitt oben).
- Die Subcontrol-Entitäten sind durch die Abschnitte Dimmer / ColorPickerV2 / Switch vollständig abgedeckt – hier keine Duplizierung anlegen.
- Der Setup-Skip-Filter (`sub_control_uuid.find("masterValue") > -1 or .find("masterColor") > 1`) ist spröde, erledigt aber seinen Job mit dem echten UUID-Format. Bei Umstrukturierung: stattdessen das `*masterValue`/`*masterColor`-Suffix in den Details verwenden.

---

## WindowMonitor – Detailanalyse

Quelle: `docs/1700_Structure-File.txt` (Abschnitt *WindowMonitor* – „Window- and Door Monitor", Seite 141 f.), Implementierung: `custom_components/loxone/window_monitor.py`, eingebunden in `binary_sensor.py` und `sensor.py`. Issue #524; Commits `ba943f6`, `346e872`, `579b789`, `28ad74c`.

### Spec-Fakten
- Detail `windows`: Array aus `{uuid, name, room, installPlace}`. Der Array-Index ist die Position des Kontakts in `windowStates`. `uuid` ist das Control, zu dem navigiert werden kann („Fallback when control cannot be serialized"); `installPlace` seit V12.0.
- State `windowStates`: ein Text, kommagetrennt, je Kontakt eine Ganzzahl-Bitmaske: kein Wert = unbekannt/offline, `1` geschlossen, `2` gekippt, `4` offen, `8` verriegelt, `16` entriegelt.
- States `numOpen`, `numClosed`, `numTilted`, `numOffline`, `numLocked`, `numUnlocked`: jeder Kontakt wird einmal gezählt, im „schlechtesten" Zustand (eine entriegelte, geschlossene Tür zählt als entriegelt).
- **Keine Commands** – der Baustein ist nur lesbar.

### Implementiert
- `parse_window_states` / `WindowStatesFeed`: der Text-State wird je Monitor einmal dekodiert und an die Kontakt-Entitäten verteilt ✅
- Je Kontakt, über Raum- und Zentral-Monitore hinweg per uuid dedupliziert:
  - `LoxoneWindowContactSensor` (Binary Sensor, Device-Class window; gekippt zählt als offen; Attribut `position`) ✅
  - `LoxoneWindowPositionSensor` (Enum-Sensor `closed` / `tilted` / `open` / `locked` / `unlocked`) ✅ – seit `346e872` liegen die Verriegelungs-Bits hier statt in einem separaten, nachträglich angelegten Lock-Binary-Sensor
- `LoxoneWindowMonitorCountSensor` für die `num*`-States (Messwert; nur Open und Tilted standardmäßig aktiv) ✅
- Entitäten liegen im Raum des Kontakts; Offline-Kontakte und Kontakte ohne Wert sind nicht verfügbar ✅
- Unique-IDs tragen ein Suffix (`-window`, `-state`), weil eine Kontakt-uuid bereits ein Control mit eigener Entität sein kann; motorisierte `Window`/`Gate`/`Jalousie`-Kontakte bleiben Cover (`COVER_CONTROL_TYPES`) ✅
- Icons folgen der effektiven Device-Class: Fenster-Icons für gekippt/verriegelt, `mdi:door-closed-lock` für einen auf „Als Tür anzeigen" umgestellten Kontakt (`579b789`) ✅
- Ein Kontakt, der zugleich ein eigenes Control ist, teilt dessen Device, ohne das Modell zu überschreiben (`28ad74c`) ✅
- Setup-Fehler werden je Plattform abgefangen („Skipping WindowMonitor controls") ✅

### Nicht implementiert / offen
- `installPlace` wird weder für die Benennung noch als Attribut genutzt.
- Die Zähl-Sensoren nennen die „schlechtester Zustand"-Regel nicht; `numClosed` zählt geschlossene, aber entriegelte Türen bausteinbedingt nicht mit.
- `8`/`16` können in einem Wert mit `1`/`2`/`4` kombiniert sein; das Enum meldet einen einzelnen Zustand – die Rangfolge in `window_state()` bei Änderungen an der „schlechtester Zustand"-Regel des Bausteins ausrichten.

### Tests
`tests/test_window_monitor.py` (Dekodiertabelle, die Tür-Sequenz 8 → 16 → 4 → 16 → 8, fixture-basierte `.name`-Prüfung für jeden Kontakt), Fixtures `tests/fixtures/LoxAPP3.json`, Snapshot `tests/snapshots/entity_names.json`.
