# Setup and configuration

Add the recorder exclusion before you use the integration, then choose a local or cloud connection.

Each configured host and port can be added only once. To add a different Miniserver, use its own connection address and port.

## Recorder configuration (important)

!!! warning "Add this before you use the integration"
    A Loxone system generates a few thousand events per day. Without this exclusion, Home Assistant records all of them and the database can grow very quickly. Add it to your `configuration.yaml`.

```yaml
recorder:
  exclude:
    event_types:
      - loxone_event
```

## Config for the gen2 miniserver
If you have the gen2 miniserver you should connect via local access. It is more reliable and faster than a cloud connection.

### Config for cloud connection
Please use this only in case local access is not possible.

Example:
- Miniserver IP address: https://dns.loxonecloud.com/123456789ABC
- Port: 443

Change 123456789ABC to your miniserver Serial Number.

For Loxone Remote Connect use `connect.loxonecloud.com/123456789ABC` as the Miniserver IP address. If Loxone refuses to give out the address, the form shows the reason. An integration that is already set up stops connecting and shows Loxone's message as a repair issue. Connect over the local network or a VPN instead, then reload the integration.

### HTTPS hints
The integration shows a repair issue when:

- the Miniserver supports HTTPS but the integration connects over plain HTTP (the issue names the host to use for TLS),
- the TLS certificate of the Miniserver has expired.

## Integration options

Open **Settings → Devices & Services → PyLoxone** and select the gear icon to change the options. They are grouped into **Connection**, **Lights and scenes**, **Room controller**, **Audio** and [**Sensor device classes**](sensor-device-classes.md). **Connection** is open at first; open the other groups to see their settings.

## LightControllerV2 Sub-Controls

Each `LightControllerV2` in Loxone groups individual lighting outputs (dimmers, color pickers, switches) as sub-controls. These are registered in the Home Assistant entity registry but **disabled by default** to keep the UI clean.

To access individual light outputs:

1. Open **Settings → Devices & Services → Entities**
2. Filter by your LightControllerV2 device
3. Enable the sub-control entities you want to use (dimmer, color picker, etc.)

The integration option **"Generate sub-controls for LightControllerV2"** controls the default enabled state for newly created sub-control entities. When enabled, new sub-controls start as enabled; when disabled (the default), they start as disabled but remain visible in the entity registry for manual activation.

## Audio players

The integration option **"Audio players (AudioZoneV2)"** decides who creates the media players of the `AudioZoneV2` controls:

- **Built in (PyLoxone)** (default): PyLoxone creates them, as in earlier versions.
- **PyLoxone Audio**: PyLoxone creates no `AudioZoneV2` players and leaves them to the separate integration [PyLoxone Audio](https://github.com/davehocking/PyLoxone-Audio) (`loxone_audio`). Everything else stays in PyLoxone.

Only change this option if PyLoxone Audio asks for it. PyLoxone does not install that integration and does not move the players to it. The previous players stay in the entity registry as unavailable; do not delete them, so that switching back brings them back with the same entity IDs.

While the option is set to PyLoxone Audio and that integration is not set up, is disabled or fails to load, PyLoxone shows a repair issue. With several Miniservers, one working PyLoxone Audio entry is enough: PyLoxone cannot tell which Miniserver it belongs to.

## Room controller: set temperature

These two integration options in the group **Room controller** control what happens when a temperature is set on an `IRoomControllerV2` while it runs in an automatic mode, for example from the thermostat card or by voice ("Alexa, set the kitchen to 22 degrees").

- **Set temperature as**
    - **Comfort temperature adjustment** (default): adjusts the comfort temperature until the scheduled comfort period ends. This is the behaviour of earlier versions.
    - **Manual override (fixed setpoint)**: starts the Loxone manual override timer at the requested temperature, as the Loxone app does. The controller stays in its automatic mode and returns to the schedule when the timer ends. A new temperature while an override runs replaces it.
- **Manual override length in hours**: how long the manual override lasts. Default 4, minimum 0.5. The Miniserver needs an end time, so an override without one is not possible.
- While an override runs, the climate entity shows its end in the attribute `override_until` (local time, taken from the Miniserver's override timer). It is empty when no timer runs.

Manual operating modes and heat/cool ranges are not affected by these options. Voice assistants cannot pass a duration with the temperature, so voice commands always use the configured length.

### Temporary temperature for a chosen time

The service `loxone.set_temporary_temperature` holds an `IRoomControllerV2` at a fixed temperature for a duration you choose, for automations and scripts. It starts the same Loxone manual override timer (`override/3/{until}/{temp}`), whatever the option above is set to. When the time is up, the Miniserver itself returns the room controller to the mode its schedule asks for, so this also works if Home Assistant restarts in between. A new call while an override runs replaces it; the **Schedule** preset ends it early. Without an override, or in a manual mode, this preset switches the room controller to automatic (heating and cooling), like *On schedule* in the Loxone app.

```yaml
action: loxone.set_temporary_temperature
target:
  entity_id: climate.kitchen
data:
  temperature: 23
  duration: "01:30:00"  # optional, default: the override length option above
```

The room controller must be in an automatic operating mode; in a manual mode or when it is off there is no schedule to return to, and the call fails. The duration must be between one minute and 24 hours.

### Heating and cooling schedule

The climate entity of an `IRoomControllerV2` has the schedule as the attribute `schedule`. It is not stored in the history. The attribute is missing if the Miniserver sends no schedule.

```yaml
schedule:
  active_mode: 3        # operating mode that applies now
  modes:                # operating modes, highest priority first
    - {id: 0, name: Holiday}
    - {id: 3, name: Monday}
  other_modes:          # those of the Miniserver this room does not use yet
    - {id: -5, name: Party}
  default: {temperature_mode: eco}   # outside the entries
  entries:              # from and to are minutes since midnight
    - {mode: 3, from: 360, to: 1320, temperature_mode: comfort}
    - {mode: 0, from: 480, to: 1380, temperature_mode: fixed, temperature: 22.5, heating: true, cooling: false}
```

`temperature_mode` is `eco`, `comfort`, `building_protection` or `fixed`. An entry with `need_activate: true` only applies once presence is detected.

The action `loxone.set_schedule` changes it. It replaces all entries of the operating modes you give and leaves the others as they are. An empty list of entries clears an operating mode. An operating mode the room does not use yet (`other_modes` in the attribute) is added to the room, before those it has. If storing the entries then fails, the mode stays in the room without entries; run the action again, or remove the mode with `loxone.set_schedule_modes`.

```yaml
action: loxone.set_schedule
target:
  entity_id: climate.kitchen
data:
  days:
    - mode: 3
      entries:
        - {from: 360, to: 1320, temperature_mode: comfort}
```

Entries of one operating mode must not overlap. An entry with the temperature mode that applies outside the entries anyway, usually eco, is left out, as the Miniserver does not store it. The action ends when the Miniserver reports the new schedule, and fails if the Miniserver refuses it or does not answer within 10 seconds. The Loxone user may need the right to change operating times.

`loxone.set_schedule_modes` sets which operating modes beside the weekdays the room has a schedule for, and their priority: the first one that is active in Loxone applies. A mode you leave out is removed with its entries. The weekdays always come last and are not given.

```yaml
action: loxone.set_schedule_modes
target:
  entity_id: climate.kitchen
data:
  modes: [-8, 0]
```

## Mood scenes

With the integration option **"Generate scenes"** turned on, the integration creates a scene for every mood of every `LightControllerV2`, named `<controller>-<mood>` (for example `Kitchen-Evening`). Activating the scene switches the controller to that mood. The scenes are created after a short delay, set by **"Delay for the scene generation if enabled"**, so that the light entities exist first.

The option is set per Miniserver: each integration entry creates scenes only for the light controllers of its own Miniserver. Controllers with the same name on different Miniservers get separate scenes with the same name, so rename them if you expose them to a voice assistant.

## Miniserver firmware update

The Miniserver's device has a **Firmware** update entity. It is **disabled by default**, because it contacts Loxone's update server. To turn it on:

1. Open **Settings → Devices & services → PyLoxone** and click your Miniserver device.
2. Open the disabled **Firmware** entity. If it is not listed, show disabled entities first.
3. Click the gear icon, switch **Enabled** on, and click **Update**.

After a few seconds the entity appears. Once enabled, it shows the installed firmware and the latest release Loxone has published.

If the available version is newer than the installed one, the update is listed under **Settings → System → Updates**, next to updates from other integrations.  Open it to see the installed and the latest version and a **Release notes** link to Loxone's changelog. There is no  "Update" button, because updates have to be installed with Loxone Config or the Loxone app.

The latest version is read from Loxone's public update check (`https://update.loxone.com/updatecheck.xml`) every 6 hours, and only while the entity is enabled. The check lists a release for each kind of Miniserver. Loxone does not document which entry belongs to which hardware, so the entity assumes they are for Gen 1, Gen 2 and Compact and uses the one for your Miniserver's type; if the type is not known, it uses the lowest of them. The request carries no serial number or any other information about your Miniserver. As long as the entity stays disabled, Home Assistant never contacts Loxone; disabling it again stops the check.

## Log Configuration
Use the following settings if you paste a log into a issue:

```yaml
logger:
  default: warning
  logs:
    homeassistant: warning
    homeassistant.helpers: warning
    custom_components.loxone: debug
    pyloxone_api.connection: debug
```

The Loxone communication lives in the [pyloxone-api](https://github.com/JoDehli/pyloxone-api) package, which is a separate package (logger name `pyloxone_api`, not `custom_components.loxone`). Use `pyloxone_api.connection: debug` to see the login steps (`authwithtoken`, `gettoken`, ...).

## Token storage

After a successful login the integration saves the Loxone token in its config entry (`.storage/core.config_entries` in your Home Assistant config folder). The token is bound to the host, port and user of the entry. It is used for later starts so that no password login is needed. A token for a different host, port or user is ignored.

- The password is only needed for the first login. Once the token is stored, the password is removed from the config entry. On update from an older version, the password is removed only if the stored token is one the integration can use (it has the binding written by this version). Tokens from older versions are ignored, so the password is kept until the first login succeeds.
- A user with two-step verification (TOTP) needs a one-time code for the first login: see [Two-step verification](#two-step-verification-totp).
- Without a token, the integration asks for the password again (reauth). This happens after the token was rejected, or after a host, port or user change.
- The token lifetime is set by the Miniserver; the integration does not store an expiry of its own. After a long downtime the token may have expired, and then the reauth prompt appears.
- The password is kept in the config entry only until the first successful login. The `password` line in `configuration.yaml` (YAML import) is not affected by this and is still plain text.
- A token reset keeps the host/port/user binding, the pinned public key and the client id. The integration stays the same client ("Home Assistant") in the Miniserver's token list.
- If the Miniserver later presents a different public key (for example after it was replaced or reset), the integration stops connecting and shows a repair issue under **Settings > System > Repairs**. Confirm it only if you know why the key changed: the integration then forgets the old key, reloads and pins the new one. Token, binding and client id stay.
- Treat the `.storage` folder as sensitive: the stored token logs in as your Loxone user.
- Downgrading is not supported: once an entry has been migrated to version 5 by this version, older releases (0.10.2 and before) refuse it with `migration_error`. Take a Home Assistant backup before you update if you may need to go back.
- Removing the integration tries to invalidate the token on the Miniserver. This only works while the connection is still open; otherwise the token expires on its own.

## Two-step verification (TOTP)

Loxone Config 17.3 can protect a Miniserver user with a one-time code from an authenticator app. The integration supports this for **TOTP** only (firmware 17.3.11.18 or later). E-mail codes and passkeys are not supported.

1. Add the integration as usual, with that user's name and password.
2. In the next step, enter the current 6-digit code from the authenticator app in **Two-step code**. Enter the code just before you submit it: it is only valid for about 30 seconds.
3. The integration logs in with the code and saves the token. The password and the code are not kept.

If Home Assistant needs a new code later, it shows **Re-authenticate Loxone**: enter the user and password, then the code.

After that first login the integration reconnects and renews the token without a code. The token lasts about 90 days and is renewed while Home Assistant runs. You only enter a code again if the token is lost or the Miniserver revokes it (for example if you delete the token in Loxone Config).

If the form says the code is wrong, check that the clocks of the Miniserver and the phone are right. After several wrong codes the Miniserver blocks the user for a while.
