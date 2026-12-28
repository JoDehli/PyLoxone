# Sensors

How the integration decides the device class of a sensor and how to override it.

## Sensor Device Class Detection

Sensors (InfoOnlyAnalog, Meter) are automatically classified based on their unit and Loxone category/name. The following device classes are detected:

| Device class | Detected by |
|---|---|
| `temperature` | Unit: °C, °F, or a bare ° (then the unit set on the Miniserver, `msInfo.tempUnit`; °C when it is not known) |
| `humidity` | Unit: % **and** category or name contains "humidity", "vlhkost", "feucht", or "humidité" |
| `battery` | Unit: % **and** name contains "batt", "akku", or "battery" |
| `energy` | Unit: kWh, Wh, MWh |
| `power` | Unit: W, kW |
| `volume_flow_rate` | Unit: L/h, L/min |
| `water` | Unit: L |
| `illuminance` | Unit: lx, Lx, lux (always reported as `lx`, the only unit Home Assistant accepts for it) |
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
- The state class is set to `measurement`, or to `total_increasing` for device classes that don't allow `measurement` (like `energy` or `water`).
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
