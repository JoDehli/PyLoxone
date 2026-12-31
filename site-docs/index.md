# PyLoxone

## ✨ New: PyLoxone UI

**Dashboard cards that feel like Loxone.** Many special Loxone controls cannot be mapped one to one to Home Assistant. [PyLoxone UI](https://github.com/JoDehli/PyLoxone-Ui) offers them as cards, the way you know them from Loxone, without cluttering Home Assistant with extra entities.

<p>
  <img src="https://raw.githubusercontent.com/JoDehli/PyLoxone-Ui/main/images/room-controller.png" alt="Room controller card" width="230" align="top">
  <img src="https://raw.githubusercontent.com/JoDehli/PyLoxone-Ui/main/images/light-controller.png" alt="Light controller card" width="230" align="top">
  <img src="https://raw.githubusercontent.com/JoDehli/PyLoxone-Ui/main/images/central-light.png" alt="Central light card" width="230" align="top">
  <img src="https://raw.githubusercontent.com/JoDehli/PyLoxone-Ui/main/images/blind.png" alt="Blind and window card" width="230" align="top">
</p>

| Card | For the Loxone control |
|---|---|
| Room controller | `IRoomControllerV2`: operating and temperature mode, setpoint, temperatures, history |
| Light controller | `LightControllerV2`: moods, brightness and colour, light circuits, daylight, presence detection |
| Central light | `CentralLightController`: all on and off, each light controller on or off |
| Blind, window and gate | `Jalousie`, `Window` and `Gate`: move, position, slats, shade, sun position automation, partial opening of a gate |
| HVAC controller | `ClimateControllerUS`: mode, outdoor temperature limits, heating and cooling demand of the rooms |
| Schedule | `Daytimer`: current entry, timer, weekly schedule |
| Energy flow | `EFM`: power now and energy per day, week, month and year, prices |

<p>
  <a class="md-button md-button--primary" href="https://github.com/JoDehli/PyLoxone-Ui">Get PyLoxone UI</a>
  <a class="md-button" href="https://github.com/JoDehli/PyLoxone-Ui#installation">Installation</a>
</p>

PyLoxone UI is installed separately from the marketplace (HACS), type **Dashboard**. The newest cards need PyLoxone 0.18.0, see the [requirements](https://github.com/JoDehli/PyLoxone-Ui#requirements).

**What comes next:** [Loxone Cards](https://kristoffer-tungland.github.io/loxone-cards/) by [@kristoffer-tungland](https://github.com/kristoffer-tungland) will replace PyLoxone UI over time. PyLoxone UI keeps working, and its features will move to Loxone Cards step by step. See the [discussion](https://github.com/JoDehli/PyLoxone/discussions/645).

## About PyLoxone

PyLoxone is a Home Assistant integration for the Loxone Miniserver. It reads the Miniserver's structure file and maps each Loxone control to a Home Assistant entity.

- [Supported devices](supported-devices.md): which Loxone controls become which Home Assistant entities
- [Known limitations](known-limitations.md)
- [Blueprints](blueprints.md): ready-made automations and scripts

## Installation

=== "HACS (recommended)"

    1. [Install HACS](https://hacs.xyz/docs/use/download/download/) if you have not already.
    2. In HACS, open the menu → **Custom repositories** and add
       `https://github.com/JoDehli/PyLoxone` with the type **Integration**.
    3. Search for **PyLoxone**, install it and restart Home Assistant.
    4. Go to **Settings → Devices & Services → Add Integration**, search for **PyLoxone** and fill in the connection details.

=== "Manual"

    1. Download the latest release and extract it.
    2. Copy the `custom_components/loxone` folder into the `custom_components` folder next to your `configuration.yaml`.
    3. Restart Home Assistant.
    4. Go to **Settings → Devices & Services → Add Integration**, search for **PyLoxone** and fill in the connection details.

!!! info "Requirements"
    Home Assistant 2025.2.4 or newer.

!!! note "More setup details"
    The [setup page](setup.md) covers the recorder configuration, the Gen 2 Miniserver and the cloud connection.
