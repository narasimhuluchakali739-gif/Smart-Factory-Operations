import asyncio

from app.bus import AsyncMessageBus
from app.simulator.machine import MachineSimulator


def test_fault_injection_moves_sensor_out_of_normal_range():
    async def scenario():
        simulator = MachineSimulator(AsyncMessageBus(), seed=1)
        simulator.inject_fault("CNC-01", "overheating")
        hot = await simulator.step()
        assert next(reading for reading in hot if reading.machine_id == "CNC-01").temperature > 70

        simulator.inject_fault("ROBOT-ARM-02", "bearing_wear")
        worn = []
        for _ in range(8):
            worn = await simulator.step()
        assert next(reading for reading in worn if reading.machine_id == "ROBOT-ARM-02").vibration > 1.5

        simulator.inject_fault("CONVEYOR-03", "overcurrent")
        current = await simulator.step()
        assert next(reading for reading in current if reading.machine_id == "CONVEYOR-03").motor_current > 35

    asyncio.run(scenario())
