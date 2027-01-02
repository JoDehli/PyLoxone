# PyLoxone

## ✨ New: PyLoxone Cards

**Dashboard cards that feel like Loxone.** Many special Loxone controls cannot be mapped one to one to Home Assistant. [PyLoxone Cards](https://github.com/kristoffer-tungland/pyloxone-cards) by [@kristoffer-tungland](https://github.com/kristoffer-tungland) offers them as cards, the way you know them from Loxone, without cluttering Home Assistant with extra entities.

<p>
  <img src="https://raw.githubusercontent.com/kristoffer-tungland/pyloxone-cards/main/docs/images/light-controller-full.png" alt="Light controller card" width="230" align="top">
  <img src="https://raw.githubusercontent.com/kristoffer-tungland/pyloxone-cards/main/docs/images/hvac-dark.png" alt="HVAC controller card" width="230" align="top">
  <img src="https://raw.githubusercontent.com/kristoffer-tungland/pyloxone-cards/main/docs/images/room-controller-view-dark.png" alt="Room controller card" width="480" align="top">
  <img src="https://raw.githubusercontent.com/kristoffer-tungland/pyloxone-cards/main/docs/images/blinds-dark.png" alt="Blinds card" width="480" align="top">
</p>

| Card | For the Loxone control |
|---|---|
| Room controller | `IRoomControllerV2`: operating and temperature mode, setpoint, temperatures, history |
| Light controller | `LightControllerV2`: moods, brightness and colour, light circuits, daylight, presence detection |
| Light overview | `CentralLightController`, or a light group: all on and off, a row per room |
| Blinds and gate | `Jalousie`, `Window` and `Gate` |
| HVAC controller | `ClimateControllerUS`: mode, outdoor temperature limits, heating and cooling demand of the rooms |
| Schedule | `Daytimer`: current entry, timer, weekly schedule |
| Energy flow | `EFM`: grid, solar, battery and consumers |

There are more cards, for example for presence, media players and the load manager.

<p>
  <a class="md-button md-button--primary" href="https://kristoffer-tungland.github.io/pyloxone-cards/">Try the live demo</a>
  <a class="md-button" href="https://github.com/kristoffer-tungland/pyloxone-cards#installation">Installation</a>
</p>

PyLoxone Cards is installed separately from the marketplace (HACS), type **Dashboard**. Some features need PyLoxone 0.18.0.

**Using [PyLoxone UI](https://github.com/JoDehli/PyLoxone-Ui)?** PyLoxone Cards replaces it. PyLoxone UI gets no new features and will be discontinued soon, so please switch to PyLoxone Cards. See the [discussion](https://github.com/JoDehli/PyLoxone/discussions/645).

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
