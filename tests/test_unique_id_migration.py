"""The one-time unique ID rename for the "-" separator (unique_id_migration.py)."""

from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_registry import RegistryEntryDisabler
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.loxone.const import DOMAIN
from custom_components.loxone.unique_id_migration import (
    migrate_config_entry, move_audio_zone_volumes, move_ventilation_sensors, rename_yaml_sensor)

UUID = "1a1cb29a-032c-c9c7-ffff403fb0c34b9e"
DEVICE_KEY = "SERIAL_63746c3a-0001_7375623a-0002"


def _entry(hass):
    entry = MockConfigEntry(domain=DOMAIN)
    entry.add_to_hass(hass)
    return entry


def test_override_switch_is_renamed_and_keeps_entity_id(hass):
    entry = _entry(hass)
    registry = er.async_get(hass)
    old = registry.async_get_or_create("switch", DOMAIN, f"{UUID}_override", config_entry=entry)

    migrate_config_entry(hass, entry, [])

    renamed = registry.async_get(old.entity_id)
    assert renamed.unique_id == f"{UUID}-override"
    assert renamed.entity_id == old.entity_id


def test_intercom_entities_are_renamed_and_device_key_is_kept(hass):
    entry = _entry(hass)
    registry = er.async_get(hass)
    ringing = registry.async_get_or_create("binary_sensor", DOMAIN, f"{DEVICE_KEY}_ringing", config_entry=entry)
    output = registry.async_get_or_create(
        "button", DOMAIN, f"{DEVICE_KEY}_{UUID}_output", config_entry=entry
    )

    migrate_config_entry(hass, entry, [DEVICE_KEY])

    assert registry.async_get(ringing.entity_id).unique_id == f"{DEVICE_KEY}-ringing"
    assert registry.async_get(output.entity_id).unique_id == f"{DEVICE_KEY}-{UUID}-output"


def test_unrelated_ids_are_untouched(hass):
    entry = _entry(hass)
    registry = er.async_get(hass)
    plain = registry.async_get_or_create("cover", DOMAIN, UUID, config_entry=entry)
    wallbox = registry.async_get_or_create("switch", DOMAIN, f"{UUID}-allow", config_entry=entry)

    migrate_config_entry(hass, entry, [DEVICE_KEY])

    assert registry.async_get(plain.entity_id).unique_id == UUID
    assert registry.async_get(wallbox.entity_id).unique_id == f"{UUID}-allow"


def test_existing_new_id_is_not_overwritten(hass):
    entry = _entry(hass)
    registry = er.async_get(hass)
    old = registry.async_get_or_create("switch", DOMAIN, f"{UUID}_override", config_entry=entry)
    registry.async_get_or_create("switch", DOMAIN, f"{UUID}-override", config_entry=entry)

    migrate_config_entry(hass, entry, [])

    assert registry.async_get(old.entity_id).unique_id == f"{UUID}_override"


def test_migration_is_idempotent(hass):
    entry = _entry(hass)
    registry = er.async_get(hass)
    old = registry.async_get_or_create("switch", DOMAIN, f"{UUID}_override", config_entry=entry)

    migrate_config_entry(hass, entry, [])
    migrate_config_entry(hass, entry, [])

    assert registry.async_get(old.entity_id).unique_id == f"{UUID}-override"


def test_yaml_sensor_is_renamed(hass):
    registry = er.async_get(hass)
    old = registry.async_get_or_create("sensor", DOMAIN, f"{UUID}RoomComfortTemperature")

    rename_yaml_sensor(hass, UUID, "RoomComfortTemperature")

    assert registry.async_get(old.entity_id).unique_id == f"{UUID}-RoomComfortTemperature"


async def test_startup_renames_entries_created_by_the_old_version(hass, mock_connection, mock_entry):
    """The real startup path: entries made with the old IDs are renamed, not duplicated."""
    mock_entry.add_to_hass(hass)
    registry = er.async_get(hass)
    # IDs as the old version wrote them, taken from the controls baseline.
    old = {
        "switch": "63746c3a-0126-9647-ffff-f6f6d20436f6000038_override",
        "binary_sensor": "TEST-SERIAL-0001_63746c3a-9c7d-96f2-ffff-e301696e743276000024_ringing",
        "button": "TEST-SERIAL-0001_63746c3a-9c7d-96f2-ffff-e301696e743276000024_7375623a-9c9d-9696-ffff-c74c6f6c6b3276000026_output",
    }
    new = {
        "switch": "63746c3a-0126-9647-ffff-f6f6d20436f6000038-override",
        "binary_sensor": "TEST-SERIAL-0001_63746c3a-9c7d-96f2-ffff-e301696e743276000024-ringing",
        "button": "TEST-SERIAL-0001_63746c3a-9c7d-96f2-ffff-e301696e743276000024-7375623a-9c9d-9696-ffff-c74c6f6c6b3276000026-output",
    }
    entity_ids = {
        domain: registry.async_get_or_create(domain, DOMAIN, uid, config_entry=mock_entry).entity_id
        for domain, uid in old.items()
    }

    assert await hass.config_entries.async_setup(mock_entry.entry_id)
    await hass.async_block_till_done()

    for domain in old:
        entry = registry.async_get(entity_ids[domain])
        assert entry is not None, domain
        assert entry.unique_id == new[domain], domain
        same_id = [e for e in registry.entities.values() if e.unique_id == new[domain]]
        assert len(same_id) == 1, (domain, same_id)
        # A "_2" suffix means Home Assistant de-duplicated the entity ID; a
        # name that itself ends in 2 (the "Cinema Light 2" of the fixture)
        # is not a duplicate.
        assert not any(
            e.entity_id.endswith("_2") and not (e.original_name or "").endswith("2")
            for e in registry.entities.values()
            if e.config_entry_id == mock_entry.entry_id
        )


# --- ventilation sensors moved from the fan platform ---------------------------

# State UUIDs of the ventilation in tests/fixtures/LoxAPP3_harness.json.
VENT_PRESENCE = "2d646464-7265-9c005-4cff-0526a55d76f4"
VENT_HUMIDITY = "36333734-01b1-9336-ffff-d303161632d3000177"
VENT_FAN = "63746c3a-01ac-9746-ffff-8656e2056656000172"


async def test_startup_moves_ventilation_sensors_out_of_the_fan_domain(hass, mock_connection, mock_entry):
    """Entries made on the fan platform keep object ID, name, area and disabled state."""
    mock_entry.add_to_hass(hass)
    registry = er.async_get(hass)
    area = ar.async_get(hass).async_create("Kitchen")
    presence = registry.async_get_or_create(
        "fan", DOMAIN, VENT_PRESENCE, config_entry=mock_entry, suggested_object_id="my_presence"
    )
    registry.async_update_entity(presence.entity_id, name="Kitchen presence", area_id=area.id)
    humidity = registry.async_get_or_create(
        "fan", DOMAIN, VENT_HUMIDITY, config_entry=mock_entry, suggested_object_id="my_humidity",
        disabled_by=RegistryEntryDisabler.USER,
    )
    fan = registry.async_get_or_create("fan", DOMAIN, VENT_FAN, config_entry=mock_entry, suggested_object_id="my_fan")

    assert await hass.config_entries.async_setup(mock_entry.entry_id)
    await hass.async_block_till_done()

    moved_presence = registry.async_get("binary_sensor.my_presence")
    assert moved_presence is not None and moved_presence.unique_id == VENT_PRESENCE
    assert moved_presence.name == "Kitchen presence"
    assert moved_presence.area_id == area.id
    moved_humidity = registry.async_get("sensor.my_humidity")
    assert moved_humidity is not None and moved_humidity.unique_id == VENT_HUMIDITY
    assert moved_humidity.disabled_by == RegistryEntryDisabler.USER
    assert registry.async_get(presence.entity_id) is None
    assert registry.async_get(humidity.entity_id) is None
    # The fan itself stays where it is.
    assert registry.async_get(fan.entity_id).unique_id == VENT_FAN
    assert not [e for e in registry.entities.values() if e.domain == "fan" and e.unique_id in (VENT_PRESENCE, VENT_HUMIDITY)]


async def test_ventilation_move_runs_twice_without_changes(hass, mock_connection, mock_entry, loxapp3):
    mock_entry.add_to_hass(hass)
    registry = er.async_get(hass)
    registry.async_get_or_create("fan", DOMAIN, VENT_PRESENCE, config_entry=mock_entry, suggested_object_id="my_presence")

    move_ventilation_sensors(hass, mock_entry, loxapp3)
    first = sorted(registry.entities)
    move_ventilation_sensors(hass, mock_entry, loxapp3)

    assert sorted(registry.entities) == first
    assert "binary_sensor.my_presence" in first


async def test_ventilation_move_skips_when_the_target_exists(hass, mock_connection, mock_entry, loxapp3):
    mock_entry.add_to_hass(hass)
    registry = er.async_get(hass)
    old = registry.async_get_or_create("fan", DOMAIN, VENT_PRESENCE, config_entry=mock_entry, suggested_object_id="my_presence")
    existing = registry.async_get_or_create(
        "binary_sensor", DOMAIN, VENT_PRESENCE, config_entry=mock_entry, suggested_object_id="other"
    )

    move_ventilation_sensors(hass, mock_entry, loxapp3)

    assert registry.async_get(old.entity_id) is not None
    assert registry.async_get(existing.entity_id) is not None


ZONE = "a2000000-0000-0000-ffff000000000002"
ZONE_STRUCTURE = {"controls": {ZONE: {"uuidAction": ZONE, "type": "AudioZoneV2", "name": "Kitchen"}}}


def test_audio_zone_volume_sensors_become_numbers(hass):
    entry = _entry(hass)
    registry = er.async_get(hass)
    old = registry.async_get_or_create("sensor", DOMAIN, f"{ZONE}-bell_volume", config_entry=entry,
                                       suggested_object_id="kitchen_bell_volume")
    registry.async_update_entity(old.entity_id, name="Doorbell", disabled_by=RegistryEntryDisabler.USER)
    # The current volume stays a sensor; other controls are not touched.
    current = registry.async_get_or_create("sensor", DOMAIN, f"{ZONE}-volume_level", config_entry=entry)
    other = registry.async_get_or_create("sensor", DOMAIN, f"{UUID}-bell_volume", config_entry=entry)

    move_audio_zone_volumes(hass, entry, ZONE_STRUCTURE)
    move_audio_zone_volumes(hass, entry, ZONE_STRUCTURE)

    assert registry.async_get(old.entity_id) is None
    moved = registry.async_get("number.kitchen_bell_volume")
    assert moved.unique_id == f"{ZONE}-bell_volume"
    assert moved.name == "Doorbell" and moved.disabled_by == RegistryEntryDisabler.USER
    assert registry.async_get(current.entity_id) is not None
    assert registry.async_get(other.entity_id) is not None
