"""Regression coverage for the daily house consumption statistics cycle."""
from datetime import datetime
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch
from zoneinfo import ZoneInfo

from custom_components.daily_energy_flow_solar import hub, sensor


class HouseResetTest(IsolatedAsyncioTestCase):
    async def test_staggered_rollover_after_upgrade(self):
        zone = ZoneInfo("Europe/Berlin")
        yesterday = datetime(2026, 12, 2, tzinfo=zone)
        midnight = datetime(2026, 12, 3, tzinfo=zone)
        entry = SimpleNamespace(entry_id="test", options={}, data={
            hub.CONF_GRID_IMPORT_TODAY: "sensor.grid",
            hub.CONF_SOLAR_PRODUCTION_TODAY: "sensor.solar",
        }, title="Test")
        with patch.object(hub, "Store"):
            tracker = hub.DailyEnergyFlowHub(Mock(), entry)
        tracker._store.async_load = AsyncMock(return_value={"tracked_day": "2026-12-02"})
        tracker._store.async_save = AsyncMock()
        await tracker._async_restore_cost_data()
        entity = sensor.DailyEnergyFlowSensor(tracker, entry, sensor.ENERGY_SENSORS[-1])
        states = {
            "sensor.grid": SimpleNamespace(state="10", attributes={}, last_changed=yesterday),
            "sensor.solar": SimpleNamespace(state="4.22", attributes={}, last_changed=yesterday),
        }
        tracker.hass.states.get.side_effect = states.get
        with patch.object(hub.dt_util, "start_of_local_day", return_value=yesterday) as start, \
                patch.object(hub, "async_dispatcher_send"):
            await tracker._async_recalculate()
            self.assertEqual(entity.native_value, 14.22)
            self.assertIsNone(entity.last_reset)
            start.return_value = midnight
            states["sensor.grid"].state = "0.01"
            states["sensor.grid"].last_changed = midnight
            await tracker._async_recalculate()
            self.assertIsNone(entity.native_value)
            self.assertIsNone(entity.last_reset)
            states["sensor.solar"].state = "unavailable"
            await tracker._async_recalculate()
            self.assertIsNone(entity.native_value)
            states["sensor.solar"].state = "0"
            await tracker._async_recalculate()
            self.assertEqual(entity.native_value, 0.01)
            self.assertEqual(entity.last_reset, midnight)
            states["sensor.grid"].state = "0.32"
            await tracker._async_recalculate()
            self.assertEqual(entity.native_value, 0.32)
            self.assertEqual(entity.last_reset, midnight)
