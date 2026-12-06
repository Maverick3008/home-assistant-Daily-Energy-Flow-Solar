"""Config flow regression tests using real flow classes and mocked HA state."""
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from homeassistant.data_entry_flow import AbortFlow

from custom_components.daily_energy_flow_solar.config_flow import (
    DailyEnergyFlowConfigFlow,
    DailyEnergyFlowOptionsFlow,
    _validate_units,
)


@pytest.fixture
def inputs():
    return {
        "name": "Solar",
        "grid_import_today": "sensor.import",
        "grid_export_today": "sensor.export",
        "solar_production_today": "sensor.solar",
        "battery_charge_today": "sensor.charge",
        "battery_discharge_today": "sensor.discharge",
        "solar_production_power": "sensor.solar_power",
        "grid_power": "sensor.grid_power",
        "battery_power": "sensor.battery_power",
        "grid_power_inverted": False,
        "battery_power_inverted": False,
        "price_source": "input_number.price",
        "price_unit": "EUR/kWh",
        "decimal_places": 2,
    }


@pytest.fixture
def hass(inputs):
    hass = MagicMock()
    states = {
        value: SimpleNamespace(state="1", attributes={"unit_of_measurement": "W" if key.endswith("_power") else "kWh"})
        for key, value in inputs.items()
        if isinstance(value, str) and value.startswith("sensor.")
    }
    states['input_number.price'] = SimpleNamespace(state='0.30', attributes={})
    hass.states.get.side_effect = states.get
    return hass


@pytest.fixture
def flow(hass):
    flow = DailyEnergyFlowConfigFlow()
    flow.hass = hass
    flow.async_set_unique_id = AsyncMock()
    flow._abort_if_unique_id_configured = MagicMock()
    flow.async_create_entry = MagicMock(return_value={"type": "create_entry"})
    flow.async_show_form = MagicMock(return_value={"type": "form"})
    return flow


@pytest.mark.asyncio
async def test_initial_form(flow):
    assert (await flow.async_step_user())["type"] == "form"
    assert flow.async_show_form.call_args.kwargs["errors"] == {}


@pytest.mark.asyncio
async def test_create_entry(flow, inputs):
    assert (await flow.async_step_user(inputs))["type"] == "create_entry"
    flow.async_set_unique_id.assert_awaited_once_with("daily_energy_flow_solar_solar")
    flow._abort_if_unique_id_configured.assert_called_once()
    flow.async_create_entry.assert_called_once_with(title="Solar", data=inputs)


@pytest.mark.parametrize(("field", "error"), [
    ("grid_import_today", "invalid_energy_unit"),
    ("grid_power", "invalid_power_unit"),
])
@pytest.mark.asyncio
async def test_invalid_sensor(flow, inputs, field, error):
    inputs[field] = "sensor.missing"
    assert (await flow.async_step_user(inputs))["type"] == "form"
    assert flow.async_show_form.call_args.kwargs["errors"][field] == error
    flow.async_create_entry.assert_not_called()


def test_missing_required_sensor(hass, inputs):
    del inputs["grid_import_today"]
    assert _validate_units(hass, inputs)["grid_import_today"] == "invalid_energy_unit"


@pytest.mark.asyncio
async def test_duplicate(flow, inputs):
    flow._abort_if_unique_id_configured.side_effect = AbortFlow("already_configured")
    with pytest.raises(AbortFlow):
        await flow.async_step_user(inputs)
    flow.async_create_entry.assert_not_called()


@pytest.mark.asyncio
async def test_options(hass, inputs):
    entry = MagicMock(data=inputs, options={})
    flow = DailyEnergyFlowOptionsFlow(entry)
    flow.hass = hass
    flow.async_show_form = MagicMock(return_value={"type": "form"})
    flow.async_create_entry = MagicMock(return_value={"type": "create_entry"})
    assert (await flow.async_step_init())["type"] == "form"
    schema = flow.async_show_form.call_args.kwargs["data_schema"]
    assert "name" not in {str(key) for key in schema.schema}
    updated = {**inputs, "decimal_places": 4, "name": "Changed"}
    assert (await flow.async_step_init(updated))["type"] == "create_entry"
    saved = flow.async_create_entry.call_args.kwargs["data"]
    assert saved["name"] == "Solar"
    assert saved["decimal_places"] == 4


@pytest.mark.parametrize("value", ["unknown", "unavailable", "nan", "inf"])
def test_invalid_price(hass, inputs, value):
    hass.states.get("input_number.price").state = value
    assert _validate_units(hass, inputs)["price_source"] == "invalid_price_source"


def test_invalid_price_unit(hass, inputs):
    inputs["price_unit"] = "USD/kWh"
    assert _validate_units(hass, inputs)["price_unit"] == "invalid_price_unit"


def test_negative_price(hass, inputs):
    hass.states.get("input_number.price").state = "-0.05"
    assert _validate_units(hass, inputs) == {}
