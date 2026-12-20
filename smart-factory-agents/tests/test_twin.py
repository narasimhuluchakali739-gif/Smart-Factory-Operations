from app.schemas import Incident, IncidentState, SensorReading
from app.twin.usd_twin import HAS_PXR, Usd, UsdTwin


def test_twin_updates_machine_attributes_color_and_alert_marker(tmp_path):
    path = tmp_path / "factory.usda"
    twin = UsdTwin(path, ["CNC-01", "ROBOT-ARM-02", "CONVEYOR-03"])
    incident = Incident(id="incident-123", machine_id="CNC-01", state=IncidentState.AWAITING_APPROVAL,
                        severity="critical", action="stop_machine", rationale="high temperature", confidence=0.9)
    reading = SensorReading(machine_id="CNC-01", temperature=101.2, vibration=2.3,
                            motor_current=45, rpm=1700, pressure=6)
    twin.update_incident(incident, reading, "approval required", "none")
    state = twin.snapshot()[0]
    assert state["status"] == "approval required"
    assert state["temperature"] == 101.2
    assert state["severity"] == "critical"
    assert "incident-123" in twin.alerts
    assert path.exists()
    content = path.read_text(encoding="utf-8")
    assert 'custom string severity = "critical"' in content
    assert "Incident_incident_123" in content
    assert "(0.900, 0.120, 0.120)" in content
    if HAS_PXR:
        stage = Usd.Stage.Open(str(path))
        machine = stage.GetPrimAtPath("/Factory/CNC_01")
        assert machine.GetAttribute("temperature").Get() == 101.2
        assert machine.GetAttribute("severity").Get() == "critical"
        assert stage.GetPrimAtPath("/Factory/Alerts/Incident_incident_123")
