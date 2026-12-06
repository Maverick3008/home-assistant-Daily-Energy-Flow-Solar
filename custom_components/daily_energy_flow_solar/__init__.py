"""The Daily Energy Flow Solar integration."""
from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import PLATFORMS
from .hub import DailyEnergyFlowHub

_LOGGER = logging.getLogger(__name__)

DailyEnergyFlowConfigEntry = ConfigEntry[DailyEnergyFlowHub]


async def async_setup_entry(hass: HomeAssistant, entry: DailyEnergyFlowConfigEntry) -> bool:
    """Set up Daily Energy Flow Solar from a config entry."""
    hub = DailyEnergyFlowHub(hass, entry)
    entry.runtime_data = hub
    try:
        await hub.async_setup()
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    except BaseException:
        try:
            await hub.async_unload()
        except Exception:
            _LOGGER.exception("Failed to clean up Daily Energy Flow Solar setup")
        raise

    entry.async_on_unload(entry.add_update_listener(async_update_options))

    return True


async def async_update_options(hass: HomeAssistant, entry: DailyEnergyFlowConfigEntry) -> None:
    """Reload the config entry when options are updated."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: DailyEnergyFlowConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)

    if unload_ok:
        await entry.runtime_data.async_unload()

    return unload_ok
