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
| `illuminance` | Unit: lx, Lx, lux |
| `carbon_dioxide` | Unit: ppm |
| `wind_speed` | Unit: km/h |

Sensors with `%` unit that don't match any keyword are left without a device class.

### Overriding the detected device class

If the automatic detection assigns the wrong device class (or you want to set one for an unclassified sensor), use Home Assistant's built-in [entity customization](https://www.home-assistant.io/docs/configuration/customizing-devices/) in `configuration.yaml`:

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

Loxone documents the native states `stage`, `currentStatus`, `demandHeat`,
`demandCool`, and `threshold` for `ClimateControllerUS`. A plain
`ClimateController` may omit them. PyLoxone exposes these diagnostics when
the Miniserver reports the corresponding states.

The HVAC summary sensor exposes `stage` (0 off, 1 first stage, 2 second
stage) and `current_status` (the native status bitmask). The derived
`current_status_flags` list names the documented
active flags (e.g. `heating_stage_1`, `minimum_off_time_delay`,
`insufficient_heating_demand`). Zero is an empty list; unknown bits remain
in the numeric status and are not given speculative names. The existing `heat_demand` and `cool_demand` attributes
count linked rooms requesting heat or cooling.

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
