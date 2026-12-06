"""Regression tests for integration lifecycle and unit conversions."""
from unittest.mock import AsyncMock, MagicMock

import pytest

from custom_components.daily_energy_flow_solar import (
    async_setup_entry,
    async_unload_entry,
)
from custom_components.daily_energy_flow_solar.hub import (
    normalize_energy,
    normalize_power,
    normalize_price,
)
from custom_components.daily_energy_flow_solar.const import PRICE_UNIT_CT_KWH


@pytest.mark.parametrize(("value", "unit", "expected"), [
    (1000, "Wh", 1), (2, "kWh", 2), (2, "MWh", 2000),
])
def test_energy(value, unit, expected):
    assert normalize_energy(value, unit) == pytest.approx(expected)


@pytest.mark.parametrize(("value", "unit", "expected"), [
    (100, "W", 100), (-2, "kW", -2000), (2, "MW", 2000000),
])
def test_power(value, unit, expected):
    assert normalize_power(value, unit) == pytest.approx(expected)


def test_price():
    assert normalize_price(30, PRICE_UNIT_CT_KWH) == pytest.approx(0.30)


@pytest.fixture
def lifecycle(monkeypatch):
    hass = MagicMock()
    hass.config_entries.async_forward_entry_setups = AsyncMock()
    hass.config_entries.async_unload_platforms = AsyncMock(return_value=True)
    entry = MagicMock()
    hub = MagicMock()
    hub.async_setup = AsyncMock()
    hub.async_unload = AsyncMock()
    monkeypatch.setattr(
        "custom_components.daily_energy_flow_solar.DailyEnergyFlowHub",
        MagicMock(return_value=hub),
    )
    return hass, entry, hub


@pytest.mark.asyncio
async def test_setup_and_unload(lifecycle):
    hass, entry, hub = lifecycle
    assert await async_setup_entry(hass, entry)
    assert entry.runtime_data is hub
    hub.async_setup.assert_awaited_once()
    assert await async_unload_entry(hass, entry)
    hub.async_unload.assert_awaited_once()


@pytest.mark.asyncio
async def test_failed_setup_cleans_up(lifecycle):
    hass, entry, hub = lifecycle
    hass.config_entries.async_forward_entry_setups.side_effect = RuntimeError("setup")
    with pytest.raises(RuntimeError, match="setup"):
        await async_setup_entry(hass, entry)
    hub.async_unload.assert_awaited_once()


@pytest.mark.asyncio
async def test_failed_unload_keeps_hub(lifecycle):
    hass, entry, hub = lifecycle
    await async_setup_entry(hass, entry)
    hass.config_entries.async_unload_platforms.return_value = False
    assert not await async_unload_entry(hass, entry)
    hub.async_unload.assert_not_awaited()
