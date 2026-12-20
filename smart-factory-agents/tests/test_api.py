from fastapi.testclient import TestClient

from app.main import app


def test_dashboard_api_lifespan_and_fault_validation():
    with TestClient(app) as client:
        page = client.get("/")
        assert page.status_code == 200
        assert "Smart Factory Operations" in page.text
        machines = client.get("/machines").json()
        assert {item["machine_id"] for item in machines} == {"CNC-01", "ROBOT-ARM-02", "CONVEYOR-03"}
        assert client.get("/status").json()["llm_mode"] == "MOCK"
        assert len(client.get("/twin").json()["machines"]) == 3
        assert client.post("/faults", json={"machine_id": "CNC-01", "fault_type": "overheating"}).status_code == 200
        assert client.post("/faults", json={"machine_id": "INVALID", "fault_type": "overheating"}).status_code == 404
        assert client.post("/faults", json={"machine_id": "CNC-01", "fault_type": "fire"}).status_code == 400
