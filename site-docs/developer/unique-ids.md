# Unique IDs

Home Assistant identifies an entity by its unique ID. Entity ID, history and user settings hang on it. A changed unique ID creates a new entity, so the rules below keep IDs stable.

## Rules

1. **IDs from the structure file are used verbatim.** A sub-control with its own `uuidAction` keeps it, for example the Light Controller V2 circuits `…/AI10`. A state-based ID such as `…/presence` is taken as it is.
2. **Invented IDs join their parts with `-`.**
   - Main entity: `{uuidAction}`
   - Other entities of a control: `{uuidAction}-{key}`
   - Override switch of an IRoomControllerV2: `{uuidAction}-override`
   - Intercom entities: `{device.key}-{key}`, action buttons use `{uuid}-output`
   - YAML sensor: `{uuidAction}-{name}`
3. **Exception: `device.key`.** It is `{serial}_{hardware}` and keeps its `_`. Home Assistant uses it as the device identifier, so changing it would create a new device for every Intercom entity, with its settings lost. Only the join *after* `device.key` uses `-`.

## Changing an ID

Do not change an ID without a migration. The migration in `custom_components/loxone/unique_id_migration.py` renames the entry in the entity registry at startup. It keeps entity ID, history and settings. Once renamed, the old ID is no longer found, so the migration can run on every start. Add the new rename there and a test in `tests/test_unique_id_migration.py`.

A change of platform cannot be a rename, because Home Assistant does not change the domain of an entity ID. `move_ventilation_sensors` in the same module does it for the ventilation sensors, which older versions created on the fan platform: it creates the entry again in the right domain with the same object ID and the user's name, icon, area, labels and disabled state, then removes the old one. Entity history stays under the old entity ID.

Keep the IDs stable with tests: `tests/test_unique_id_migration.py` starts the integration with entries under the old IDs and checks that they are renamed, not duplicated. An intended ID change needs an updated test and a migration entry.
