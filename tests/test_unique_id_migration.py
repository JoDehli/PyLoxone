"""The one-time unique ID rename for the "-" separator (unique_id_migration.py)."""

from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.loxone.const import DOMAIN
from custom_components.loxone.unique_id_migration import migrate_config_entry, rename_yaml_sensor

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
