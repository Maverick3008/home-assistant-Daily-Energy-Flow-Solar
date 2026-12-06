"""Exercise the actual Home Assistant config and options flow managers."""
from unittest.mock import AsyncMock, patch
from pathlib import Path
import shutil

from homeassistant import loader

import pytest
from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

DOMAIN = "daily_energy_flow_solar"
pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

@pytest.fixture
async def source_data(hass):
    source = Path(__file__).resolve().parents[1] / 'custom_components' / DOMAIN
    target = Path(hass.config.path('custom_components', DOMAIN))
    await hass.async_add_executor_job(lambda: shutil.copytree(source, target, dirs_exist_ok=True))
    hass.data.pop(loader.DATA_CUSTOM_COMPONENTS, None)
    data = {"name": "Solar", "price_source": "input_number.price",
            "price_unit": "EUR/kWh", "decimal_places": 2,
            "grid_power_inverted": False, "battery_power_inverted": False}
    for key in ("grid_import_today", "grid_export_today", "solar_production_today",
                "battery_charge_today", "battery_discharge_today",
                "solar_production_power", "grid_power", "battery_power"):
        entity = f"sensor.{key}"
        data[key] = entity
        hass.states.async_set(entity, "1", {"unit_of_measurement": "W" if key.endswith("_power") else "kWh"})
    hass.states.async_set("input_number.price", "0.30")
    return data

@pytest.mark.asyncio
async def test_real_user_flow(hass, source_data):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    assert result["type"] == FlowResultType.FORM
    with patch("custom_components.daily_energy_flow_solar.async_setup_entry", new=AsyncMock(return_value=True)):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], source_data)
        await hass.async_block_till_done()
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["data"] == source_data

@pytest.mark.asyncio
async def test_real_duplicate(hass, source_data):
    MockConfigEntry(domain=DOMAIN, unique_id=f"{DOMAIN}_solar", data=source_data).add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], source_data)
    assert result["type"] == FlowResultType.ABORT
    assert result["reason"] == "already_configured"

@pytest.mark.asyncio
async def test_real_invalid_then_correct(hass, source_data):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    hass.states.async_set("input_number.price", "unavailable")
    result = await hass.config_entries.flow.async_configure(result["flow_id"], source_data)
    assert result["type"] == FlowResultType.FORM
    assert result["errors"]["price_source"] == "invalid_price_source"
    hass.states.async_set("input_number.price", "-0.05")
    with patch("custom_components.daily_energy_flow_solar.async_setup_entry", new=AsyncMock(return_value=True)):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], source_data)
        await hass.async_block_till_done()
    assert result["type"] == FlowResultType.CREATE_ENTRY

@pytest.mark.asyncio
async def test_real_options(hass, source_data):
    entry = MockConfigEntry(domain=DOMAIN, data=source_data, unique_id=f"{DOMAIN}_solar")
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] == FlowResultType.FORM
    options = {k: v for k, v in source_data.items() if k != "name"}
    options["decimal_places"] = 4
    result = await hass.config_entries.options.async_configure(result["flow_id"], options)
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert entry.options["name"] == "Solar"
    assert entry.options["decimal_places"] == 4


@pytest.mark.asyncio
async def test_real_options_invalid_then_correct(hass, source_data):
    entry = MockConfigEntry(domain=DOMAIN, data=source_data, unique_id=f"{DOMAIN}_solar")
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    options = {k: v for k, v in source_data.items() if k != "name"}
    hass.states.async_set("input_number.price", "unavailable")
    result = await hass.config_entries.options.async_configure(result["flow_id"], options)
    assert result["type"] == FlowResultType.FORM
    assert result["errors"]["price_source"] == "invalid_price_source"
    hass.states.async_set("input_number.price", "0.30")
    result = await hass.config_entries.options.async_configure(result["flow_id"], options)
    assert result["type"] == FlowResultType.CREATE_ENTRY


@pytest.mark.parametrize("field", ["grid_import_today", "grid_power"])
@pytest.mark.parametrize("value", ["unknown", "nan", "inf"])
@pytest.mark.asyncio
async def test_invalid_numeric_source(hass, source_data, field, value):
    entity = source_data[field]
    hass.states.async_set(entity, value, {"unit_of_measurement": "W" if field.endswith("_power") else "kWh"})
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], source_data)
    assert result["errors"][field] == "invalid_source_value"

@pytest.mark.asyncio
async def test_duplicate_different_name(hass, source_data):
    MockConfigEntry(domain=DOMAIN, unique_id=f"{DOMAIN}_other", data={**source_data, "name": "Other"}).add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], source_data)
    assert result["type"] == FlowResultType.ABORT
    assert result["reason"] == "already_configured"

@pytest.mark.asyncio
async def test_duplicate_options(hass, source_data):
    MockConfigEntry(domain=DOMAIN, unique_id=f"{DOMAIN}_other", data={**source_data, "name": "Other"}).add_to_hass(hass)
    entry = MockConfigEntry(domain=DOMAIN, unique_id=f"{DOMAIN}_solar", data={**source_data, "grid_power": "sensor.other"})
    entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(result["flow_id"], {k:v for k,v in source_data.items() if k != "name"})
    assert result["errors"]["base"] == "duplicate_sources"

@pytest.mark.asyncio
async def test_distinct_sources(hass, source_data):
    MockConfigEntry(domain=DOMAIN, unique_id=f"{DOMAIN}_other", data={**source_data, "grid_power": "sensor.other"}).add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": config_entries.SOURCE_USER})
    with patch("custom_components.daily_energy_flow_solar.async_setup_entry", new=AsyncMock(return_value=True)):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], source_data)
        await hass.async_block_till_done()
    assert result["type"] == FlowResultType.CREATE_ENTRY
