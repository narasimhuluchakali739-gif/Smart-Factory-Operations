"""Run a complete in-process HTTP demo in deterministic MOCK mode."""

from __future__ import annotations

import os
import time

os.environ["MOCK_MODE"] = "true"

from fastapi.testclient import TestClient

from app.main import app


def main() -> None:
    with TestClient(app) as client:
        status = client.get("/status").json()
        if status["llm_mode"] != "MOCK":
            raise RuntimeError(f"Expected MOCK mode, got {status['llm_mode']}")
        client.post("/faults", json={"machine_id": "CONVEYOR-03", "fault_type": "overcurrent"}).raise_for_status()

        incident = None
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            incidents = client.get("/incidents").json()
            incident = next((item for item in incidents if item["machine_id"] == "CONVEYOR-03" and
                             item["state"] == "AWAITING_APPROVAL"), None)
            if incident:
                break
            time.sleep(0.1)
        if incident is None:
            raise RuntimeError("No approval request was created for the overcurrent fault")

        approval = client.post(f"/incidents/{incident['id']}/approve", json={"approver": "demo operator"})
        approval.raise_for_status()
        executed = approval.json()
        if executed["state"] != "EXECUTED":
            raise RuntimeError(f"Expected EXECUTED, got {executed['state']}")
        machine = next(item for item in client.get("/machines").json()
                       if item["machine_id"] == "CONVEYOR-03")
        twin = next(item for item in client.get("/twin").json()["machines"]
                    if item["machine_id"] == "CONVEYOR-03")
        if machine["speed_factor"] >= 1:
            raise RuntimeError("Approved action did not reduce simulated machine speed")
        print(f"MOCK demo passed: incident={executed['id']} state={executed['state']} "
              f"action={executed['action']} twin={twin['severity']} severity")


if __name__ == "__main__":
    main()
