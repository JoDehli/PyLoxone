# Sensors

How the integration decides the device class of a sensor and how to override it.

## Sensor Device Class Detection

Sensors (InfoOnlyAnalog, Meter) are automatically classified based on their unit and Loxone category/name. The following device classes are detected:

| Device class | Detected by |
|---|---|
| `temperature` | Unit: °C, °F |
| `humidity` | Unit: % **and** category or name contains "humidity", "vlhkost", "feucht", or "humidité" |
| `battery` | Unit: % **and** name contains "batt", "akku", or "battery" |
| `energy` | Unit: kWh, Wh, MWh |
| `power` | Unit: W, kW |
| `volume_flow_rate` | Unit: L/h, L/min |
| `water` | Unit: L |
| `illuminance` | Unit: lx, Lx, lux (always shown as lx) |
| `carbon_dioxide` | Unit: ppm |
| `wind_speed` | Unit: km/h |

Sensors with `%` unit that don't match any keyword are left without a device class.

## Own keywords

If your sensors use names the built-in keywords don't know, add your own rules in the integration options: **Settings → Devices & Services → PyLoxone → Configure → Sensors: extra device class keywords**.

Write one rule per line or separate the rules with commas, each in the form `keyword=device_class`:

```text
luftfeuchte=humidity
druck=pressure
raumklima=humidity, ertrag=energy
```

- The keyword is matched case-insensitively against the sensor name and its Loxone category. It only needs to be part of the name, so `druck` also matches "Luftdruck Garten".
- The device class is a [Home Assistant sensor device class](https://www.home-assistant.io/integrations/sensor/#device-class), written in lowercase like `humidity`, `pressure` or `voltage`. `date`, `enum` and `timestamp` are not allowed.
- A rule only applies when Home Assistant accepts the sensor's unit for that device class. `feuchte=humidity` sets the class only on `%` sensors; a `°C` sensor named "Feuchte Fühler" keeps `temperature`.
- Your rules are checked before the built-in ones, so they also replace a built-in match (e.g. `akku=humidity` wins over the built-in battery keyword).
- The state class is set to `measurement`, or to `total_increasing` for device classes that don't allow `measurement` (like `energy` or `water`). `wind_direction` gets `measurement_angle`.
- Saving the options reloads the integration, which applies the new rules.

### Overriding the detected device class

If the automatic detection assigns the wrong device class for a single sensor (or you want to set one for an unclassified sensor), use Home Assistant's built-in [entity customization](https://www.home-assistant.io/docs/configuration/customizing-devices/) in `configuration.yaml`:

```yaml
homeassistant:
  customize:
    sensor.my_percentage_sensor:
      device_class: battery
  customize_glob:
    sensor.*humidity*:
      device_class: humidity
```

## Heating diagnostics

PyLoxone supports heating diagnostics on both `ClimateController` and
`ClimateControllerUS` when the Miniserver reports the corresponding native
states: `stage`, `currentStatus`, `demandHeat`, `demandCool`, and `threshold`.
Availability depends on the controller and firmware. Loxone's V17 structure
file lists these states under `ClimateControllerUS`.

The HVAC summary sensor exposes `stage` (0 off, 1 first stage, 2 second
stage) and `current_status` (the native status bitmask) as independent values.
`current_status_flags` decodes the status bitmask using the documented flag
names, such as `heating_stage_1` and `insufficient_heating_demand`. A zero
status yields an empty list. Unknown bits remain available in the raw
`current_status`. The `heat_demand` and `cool_demand` attributes count linked
rooms requesting heat or cooling.

The summary sensor also has these attributes, each only when the Miniserver
reports it:

| Attribute | Meaning |
|---|---|
| `operating_mode`, `mode` | `off`, `auto`, `heating` or `cooling`, and Loxone's number for it (0 to 3). A Heating and Cooling Controller reports -1 until a mode is set for the first time; `operating_mode` is then empty. |
| `heat_demand_percent`, `cool_demand_percent`, `threshold` | Demand of all linked rooms and switch-on threshold in percent, the same values as the diagnostic sensors below |
| `outdoor_temperature`, `outdoor_temperature_mode` | Outdoor temperature, and which one the controller uses: `not_used`, `average_past_48h`, `expected_average_48h` or `current` |
| `minimum_outdoor_temperature_cooling`, `maximum_outdoor_temperature_heating` | Limits of the **outdoor** temperature: no cooling below the first, no heating above the second |
| `protection_temperature` | Lowest value allowed for the cooling limit (HVAC Controller only) |
| `room_controllers` | Linked room controllers with `uuid`, `name` and `demand` (1 heating, -1 cooling, 0 none) |
| `service_mode`, `fan`, `emergency_heating` | Read-only |
| `mode_timer_until`, `fan_timer_until`, `emergency_heating_timer_until` | End of a running timer, or `unlimited` |
| `capabilities`, `connected_inputs`, `connected_parameters` | Loxone's bitmasks, unchanged |
| `controlled_by_logic` | Values set by logic in Loxone Config, which an action cannot change. |

Two actions change the controller:

```yaml
action: loxone.set_climate_controller_mode
target:
  entity_id: sensor.hvac_controller
data:
  mode: heating   # off, auto, heating or cooling
```

```yaml
action: loxone.set_outdoor_temperature_limits
target:
  entity_id: sensor.hvac_controller
data:   # one or both
  minimum_cooling: 15
  maximum_heating: 18
```

The **Heating demand**, **Cooling demand**, and **Switch-on threshold**
diagnostic sensors are read-only percentages and disabled
by default. Enable them from the HVAC device's entity list in Home Assistant.
The two demand sensors support Home Assistant long-term statistics. The
threshold is a setting and has regular state history when Recorder includes
the sensor.

The `IRoomControllerV2` climate entity exposes `prepare_state` (-1 cooling
down, 0 idle, 1 heating up). Diagnostic attributes appear when their native
values are available. See the [Loxone structure file specification](https://www.loxone.com/enen/wp-content/uploads/sites/3/2026/04/1700_Structure-File.pdf)
for the status flags and controller state definitions.
