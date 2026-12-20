"""OpenUSD factory twin with a portable USDA text fallback."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from app.schemas import Incident, SensorReading

try:
    from pxr import Gf, Sdf, Usd, UsdGeom

    HAS_PXR = True
except ImportError:  # usd-core is optional at runtime, though declared in requirements.
    Gf = Sdf = Usd = UsdGeom = None
    HAS_PXR = False


class UsdTwin:
    MACHINE_LAYOUT = {"CNC-01": (-6.0, 0.0), "ROBOT-ARM-02": (0.0, 0.0), "CONVEYOR-03": (6.0, 0.0)}

    def __init__(self, path: str | Path, machine_ids: list[str]) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.machine_ids = machine_ids
        self.machine_states: dict[str, dict[str, Any]] = {
            machine_id: {"machine_id": machine_id, "status": "running", "temperature": 0.0,
                         "vibration": 0.0, "severity": "none", "last_action": "none", "incident_id": None}
            for machine_id in machine_ids
        }
        self.alerts: dict[str, dict[str, Any]] = {}
        self._stage: Any = None
        if HAS_PXR:
            self._create_stage()
        else:
            self._write_ascii()

    @property
    def backend(self) -> str:
        return "pxr" if HAS_PXR else "ASCII USDA fallback"

    def update_incident(self, incident: Incident, reading: SensorReading | None = None,
                        machine_status: str | None = None, last_action: str | None = None) -> None:
        state = self.machine_states[incident.machine_id]
        state.update({"severity": incident.severity, "incident_id": incident.id,
                      "last_action": last_action or incident.action})
        if machine_status:
            state["status"] = machine_status
        elif incident.state.value == "AWAITING_APPROVAL":
            state["status"] = "approval required"
        elif incident.state.value == "EXECUTED":
            state["status"] = "action executed"
        elif incident.state.value == "REJECTED":
            state["status"] = "recommendation rejected"
        if reading:
            state["temperature"] = reading.temperature
            state["vibration"] = reading.vibration
        self.alerts[incident.id] = {"incident_id": incident.id, "machine_id": incident.machine_id,
                                    "state": incident.state.value, "severity": incident.severity}
        if HAS_PXR:
            self._update_pxr_machine(state)
            self._update_pxr_alert(incident)
            self._stage.GetRootLayer().Save()
        else:
            self._write_ascii()

    def snapshot(self) -> list[dict[str, Any]]:
        return [dict(state) for state in self.machine_states.values()]

    def _create_stage(self) -> None:
        self._stage = Usd.Stage.CreateNew(str(self.path))
        self._stage.SetMetadata("defaultPrim", "Factory")
        UsdGeom.SetStageUpAxis(self._stage, UsdGeom.Tokens.y)
        root = UsdGeom.Xform.Define(self._stage, "/Factory")
        root.GetPrim().CreateAttribute("assetName", Sdf.ValueTypeNames.String).Set("Smart Factory")
        self._define_floor()
        for index, machine_id in enumerate(self.machine_ids):
            name = self._prim_name(machine_id)
            xform = UsdGeom.Xform.Define(self._stage, f"/Factory/{name}")
            prim = xform.GetPrim()
            x, z = self.MACHINE_LAYOUT.get(machine_id, (index * 5.0, 0.0))
            xform.AddTranslateOp().Set(Gf.Vec3d(x, 0, z))
            prim.CreateAttribute("machineId", Sdf.ValueTypeNames.String).Set(machine_id)
            prim.CreateAttribute("status", Sdf.ValueTypeNames.String).Set("running")
            prim.CreateAttribute("temperature", Sdf.ValueTypeNames.Double).Set(0.0)
            prim.CreateAttribute("vibration", Sdf.ValueTypeNames.Double).Set(0.0)
            prim.CreateAttribute("severity", Sdf.ValueTypeNames.String).Set("none")
            prim.CreateAttribute("last_action", Sdf.ValueTypeNames.String).Set("none")
            body = UsdGeom.Cube.Define(self._stage, f"/Factory/{name}/Body")
            body.GetSizeAttr().Set(2.0)
            body.AddTranslateOp().Set(Gf.Vec3d(0, 1.0, 0))
            spindle = UsdGeom.Cylinder.Define(self._stage, f"/Factory/{name}/Spindle")
            spindle.GetRadiusAttr().Set(0.55)
            spindle.GetHeightAttr().Set(0.9)
            spindle.AddTranslateOp().Set(Gf.Vec3d(0, 2.45, 0))
            self._set_display_color(body.GetPrim(), (0.12, 0.72, 0.42))
            self._set_display_color(spindle.GetPrim(), (0.22, 0.44, 0.57))
        UsdGeom.Xform.Define(self._stage, "/Factory/Alerts")
        self._stage.GetRootLayer().Save()

    def _define_floor(self) -> None:
        floor = UsdGeom.Cube.Define(self._stage, "/Factory/Floor")
        floor.GetSizeAttr().Set(1.0)
        floor.AddScaleOp().Set(Gf.Vec3f(18, 0.1, 7))
        floor.AddTranslateOp().Set(Gf.Vec3d(0, -0.12, 0))
        self._set_display_color(floor.GetPrim(), (0.12, 0.17, 0.20))

    @staticmethod
    def _set_display_color(prim: Any, color: tuple[float, float, float]) -> None:
        primvar = UsdGeom.Gprim(prim).CreateDisplayColorPrimvar(UsdGeom.Tokens.constant)
        primvar.Set([Gf.Vec3f(*color)])

    def _update_pxr_machine(self, state: dict[str, Any]) -> None:
        name = self._prim_name(state["machine_id"])
        prim = self._stage.GetPrimAtPath(f"/Factory/{name}")
        for attr, value in state.items():
            if attr in {"machine_id", "incident_id"}:
                continue
            target = prim.GetAttribute(attr)
            if target:
                target.Set(value)
        color = self._color_for_severity(state["severity"])
        for shape in ("Body", "Spindle"):
            child = self._stage.GetPrimAtPath(f"/Factory/{name}/{shape}")
            self._set_display_color(child, color if shape == "Body" else tuple(v * 0.8 for v in color))

    def _update_pxr_alert(self, incident: Incident) -> None:
        name = "Incident_" + re.sub(r"[^A-Za-z0-9_]", "_", incident.id)
        path = f"/Factory/Alerts/{name}"
        marker = UsdGeom.Sphere.Define(self._stage, path)
        marker.GetRadiusAttr().Set(0.42)
        machine_index = self.machine_ids.index(incident.machine_id)
        x, z = self.MACHINE_LAYOUT.get(incident.machine_id, (machine_index * 5.0, 0.0))
        marker.AddTranslateOp().Set(Gf.Vec3d(x + 1.6, 2.0, z))
        prim = marker.GetPrim()
        for attr, value in (("incident_id", incident.id), ("machine_id", incident.machine_id),
                            ("incident_state", incident.state.value), ("severity", incident.severity)):
            if not prim.GetAttribute(attr):
                prim.CreateAttribute(attr, Sdf.ValueTypeNames.String)
            prim.GetAttribute(attr).Set(value)
        self._set_display_color(prim, self._color_for_severity(incident.severity))

    def _write_ascii(self) -> None:
        lines = ["#usda 1.0", "(", '    defaultPrim = "Factory"', '    upAxis = "Y"', ")", "", 'def Xform "Factory" {',
                 '    custom string assetName = "Smart Factory"',
                 '    def Cube "Floor" {', '        double size = 1',
                 '        float3 xformOp:scale = (18, 0.1, 7)',
                 '        double3 xformOp:translate = (0, -0.12, 0)',
                 '        uniform token[] xformOpOrder = ["xformOp:scale", "xformOp:translate"]',
                 '        color3f[] primvars:displayColor = [(0.12, 0.17, 0.20)]', '    }']
        for index, machine_id in enumerate(self.machine_ids):
            state = self.machine_states[machine_id]
            name = self._prim_name(machine_id)
            x, z = self.MACHINE_LAYOUT.get(machine_id, (index * 5.0, 0.0))
            body_color = self._color_for_severity(state["severity"])
            lines.extend([f'    def Xform "{name}" {{', f'        custom string machineId = "{machine_id}"',
                          f'        custom string status = "{state["status"]}"',
                          f'        custom double temperature = {state["temperature"]:.4f}',
                          f'        custom double vibration = {state["vibration"]:.4f}',
                          f'        custom string severity = "{state["severity"]}"',
                          f'        custom string last_action = "{state["last_action"]}"',
                          f'        double3 xformOp:translate = ({x}, 0, {z})',
                          '        uniform token[] xformOpOrder = ["xformOp:translate"]',
                          '        def Cube "Body" {', '            double size = 2',
                          '            double3 xformOp:translate = (0, 1, 0)',
                          '            uniform token[] xformOpOrder = ["xformOp:translate"]',
                          f'            color3f[] primvars:displayColor = [({body_color[0]:.3f}, {body_color[1]:.3f}, {body_color[2]:.3f})]',
                          '        }', '        def Cylinder "Spindle" {', '            double radius = 0.55', '            double height = 0.9',
                          '            double3 xformOp:translate = (0, 2.45, 0)',
                          '            uniform token[] xformOpOrder = ["xformOp:translate"]',
                          '            color3f[] primvars:displayColor = [(0.22, 0.44, 0.57)]',
                          '        }', '    }'])
        lines.append('    def Xform "Alerts" {')
        for incident_id, alert in self.alerts.items():
            alert_name = "Incident_" + re.sub(r"[^A-Za-z0-9_]", "_", incident_id)
            color = self._color_for_severity(alert["severity"])
            lines.extend([f'        def Sphere "{alert_name}" {{', '            double radius = 0.42',
                          f'            custom string incident_id = "{incident_id}"',
                          f'            custom string machine_id = "{alert["machine_id"]}"',
                          f'            custom string incident_state = "{alert["state"]}"',
                          f'            custom string severity = "{alert["severity"]}"',
                          f'            color3f[] primvars:displayColor = [({color[0]:.3f}, {color[1]:.3f}, {color[2]:.3f})]',
                          '        }'])
        lines.extend(['    }', '}'])
        self.path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    @staticmethod
    def _color_for_severity(severity: str) -> tuple[float, float, float]:
        if severity in {"critical", "high"}:
            return (0.9, 0.12, 0.12)
        if severity in {"medium", "low"}:
            return (0.95, 0.62, 0.12)
        return (0.12, 0.72, 0.42)

    @staticmethod
    def _prim_name(machine_id: str) -> str:
        return re.sub(r"[^A-Za-z0-9_]", "_", machine_id)
