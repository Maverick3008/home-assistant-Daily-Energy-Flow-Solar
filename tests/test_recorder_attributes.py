"""Recorder must skip only volatile power diagnostics."""

from types import SimpleNamespace

from custom_components.daily_energy_flow_solar.hub import DailyEnergyFlowHub
from custom_components.daily_energy_flow_solar.sensor import DailyEnergyFlowSensor


def test_power_diagnostics_are_live_only():
    """Only numeric watt details should be filtered, never formula or notes."""
    hub = SimpleNamespace(data={})
    house = DailyEnergyFlowHub.house_consumption_power_attributes(hub)
    pv = DailyEnergyFlowHub.pv_self_consumption_power_attributes(hub)
    skipped = DailyEnergyFlowSensor._unrecorded_attributes

    assert len(skipped) == 7
    assert skipped == {key for key in house | pv if key.endswith("_w")}
    assert house.keys() - skipped == {"formula", "battery_power_note", "battery_note"}
    assert pv.keys() - skipped == {"formula", "grid_power_note", "battery_note"}
