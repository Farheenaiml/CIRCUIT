"""Deterministic SYNTHETIC seed data for CIRCUIT Phase 1. Fixed seed; no values change between runs."""
import hashlib
import json
import math
import random
from datetime import datetime, timedelta, timezone

SEED = 42
SEED_VERSION = "seed-v1.1"
T0 = datetime(2026, 1, 12, 0, 0, tzinfo=timezone.utc)
CASE_ID = "INV-2026-0142"
TRIP_H = 60.0


def h(hours: float) -> datetime:
    return T0 + timedelta(hours=hours)


def prov(source: str, notes: str | None = None) -> dict:
    return {"source": source, "generator": f"circuit.seed.{SEED_VERSION}", "seed": SEED,
            "generated_at": T0.isoformat(), "notes": notes or "SYNTHETIC demonstration record"}


def _ch(key, name, unit, lo, hi):
    return {"key": key, "name": name, "unit": unit, "normal_min": lo, "normal_max": hi}


ASSETS = [
    dict(id="AST-C201", tag="C-201", name="Centrifugal Gas Compressor C-201", asset_type="Centrifugal compressor",
         site="Northgate Gas Processing", area="Compression Train A", manufacturer="[Manufacturer]", model="CX-4800 (demo)",
         serial_number="SN-DEMO-C201", commissioned="2017-05", rated_power_kw=4800, status="critical", criticality="A",
         image_key="compressor", description="Two-stage centrifugal compressor on the export gas line. Tripped on high discharge temperature during the seeded incident.",
         specs={"Stages": "2", "Rated speed": "11,200 rpm", "Suction pressure": "2.1 bar(g)", "Discharge pressure": "8.2 bar(g)",
                "Driver": "4.8 MW induction motor", "Bearings": "Tilting-pad journal, DE / NDE", "Lube system": "ISO VG 46 forced feed"},
         sensors=[_ch("discharge_temp", "Discharge temperature", "°C", 86, 98), _ch("vibration_nde", "NDE bearing vibration", "mm/s", 0.8, 4.5),
                  _ch("discharge_pressure", "Discharge pressure", "bar", 7.9, 8.5), _ch("oil_pressure", "Lube oil pressure", "bar", 2.8, 3.4),
                  _ch("motor_current", "Motor current", "A", 170, 192)]),
    dict(id="AST-T104", tag="T-104", name="Steam Turbine Train 04 – HP Stage", asset_type="Steam turbine",
         site="Northgate Gas Processing", area="Utilities", manufacturer="[Manufacturer]", model="ST-12 (demo)",
         serial_number="SN-DEMO-T104", commissioned="2012-09", rated_power_kw=12000, status="attention", criticality="A",
         image_key="hall", description="Back-pressure steam turbine driving the main generator. Showing slow vibration drift in the seeded series.",
         specs={"Rated output": "12 MW", "Inlet steam": "42 bar / 400 °C", "Speed": "6,500 rpm", "Governor": "Electro-hydraulic"},
         sensors=[_ch("vibration_hp", "HP bearing vibration", "mm/s", 1.0, 4.0), _ch("steam_temp", "Inlet steam temperature", "°C", 390, 410)]),
    dict(id="AST-P330", tag="P-330", name="Boiler Feed Pump P-330", asset_type="Centrifugal pump",
         site="Northgate Gas Processing", area="Utilities", manufacturer="[Manufacturer]", model="BFP-6 (demo)",
         serial_number="SN-DEMO-P330", commissioned="2015-03", rated_power_kw=900, status="operational", criticality="B",
         image_key="pump", description="Multistage boiler feed pump, duty unit.",
         specs={"Stages": "6", "Flow": "180 m³/h", "Head": "620 m", "Seal": "Cartridge mechanical seal"},
         sensors=[_ch("flow", "Discharge flow", "m³/h", 165, 190), _ch("bearing_temp", "Bearing temperature", "°C", 45, 70)]),
    dict(id="AST-C202", tag="C-202", name="Reciprocating Compressor C-202", asset_type="Reciprocating compressor",
         site="Northgate Gas Processing", area="Compression Train B", manufacturer="[Manufacturer]", model="RX-2 (demo)",
         serial_number="SN-DEMO-C202", commissioned="2019-11", rated_power_kw=1600, status="operational", criticality="B",
         image_key="skid", description="Skid-mounted reciprocating compressor for fuel gas boosting.",
         specs={"Cylinders": "2", "Speed": "990 rpm", "Discharge pressure": "24 bar(g)"},
         sensors=[_ch("rod_load", "Rod load", "%", 40, 85), _ch("discharge_temp", "Discharge temperature", "°C", 95, 125)]),
    dict(id="AST-H510", tag="H-510", name="Process Gas Header H-510", asset_type="Piping manifold",
         site="Northgate Gas Processing", area="Pipe Rack 3", manufacturer="[Fabricator]", model="Header (demo)",
         serial_number="SN-DEMO-H510", commissioned="2016-01", rated_power_kw=0, status="operational", criticality="C",
         image_key="piping", description="Distribution header feeding Trains A and B.",
         specs={"Line size": "16 in", "Design pressure": "12 bar(g)", "Material": "Carbon steel"},
         sensors=[_ch("header_pressure", "Header pressure", "bar", 7.6, 8.6), _ch("gas_temp", "Gas temperature", "°C", 28, 40)]),
    dict(id="AST-P118", tag="P-118", name="Cooling Water Pump P-118", asset_type="Centrifugal pump",
         site="Northgate Gas Processing", area="Cooling Tower", manufacturer="[Manufacturer]", model="CW-3 (demo)",
         serial_number="SN-DEMO-P118", commissioned="2014-07", rated_power_kw=450, status="offline", criticality="C",
         image_key="pipes", description="Standby cooling water pump, out of service for planned overhaul.",
         specs={"Flow": "900 m³/h", "Head": "32 m", "Driver": "450 kW motor"},
         sensors=[_ch("flow", "Discharge flow", "m³/h", 820, 940), _ch("motor_current", "Motor current", "A", 60, 78)]),
]


def _c201_value(key: str, t: float, rng: random.Random) -> float:
    n = rng.gauss(0, 1)
    if t >= TRIP_H:
        dt = t - TRIP_H
        idle = {"discharge_temp": 35 + 69.5 * math.exp(-dt / 2.5), "vibration_nde": 0.15, "discharge_pressure": 1.0,
                "oil_pressure": 0.4 if dt > 0.5 else 2.0, "motor_current": 0.0}
        return round(idle[key] + abs(n) * 0.05, 3)
    ramp = lambda start, end: max(0.0, min(1.0, (t - start) / (end - start)))
    if key == "discharge_temp":
        return round(92 + 1.1 * n + 12.5 * ramp(46, 60) ** 1.6, 3)
    if key == "vibration_nde":
        spike = 1.4 if t > 52 and rng.random() < 0.08 else 0
        return round(2.4 + 0.15 * n + 4.6 * ramp(36, 60) ** 1.8 + spike, 3)
    if key == "discharge_pressure":
        return round(8.2 + 0.06 * n - 0.35 * ramp(50, 60), 3)
    if key == "oil_pressure":
        return round(3.1 + 0.04 * n - 0.48 * ramp(44, 60), 3)
    if key == "motor_current":
        return round(182 + 1.8 * n + 12 * ramp(48, 60) ** 1.5, 3)
    raise KeyError(key)


def _generic_value(asset_id: str, key: str, ch: dict, t: float, rng: random.Random) -> float:
    mid = (ch["normal_min"] + ch["normal_max"]) / 2
    span = ch["normal_max"] - ch["normal_min"]
    base = mid + span * 0.12 * math.sin(t / 7.0) + span * 0.05 * rng.gauss(0, 1)
    if asset_id == "AST-T104" and key == "vibration_hp":
        base += span * 0.35 * max(0.0, (t - 20) / 52)
    if asset_id == "AST-P118":
        base = 0.0 if t > 30 else base
    return round(base, 3)


def build_series() -> dict[str, dict]:
    """Returns {asset_id: {"timestamps": [...], "columns": {sensor_key: [values]}}}."""
    rng = random.Random(SEED)
    out = {}
    for asset in ASSETS:
        step = 1 / 6 if asset["id"] == "AST-C201" else 1 / 3
        n = int(72 / step) + 1
        times = [h(i * step) for i in range(n)]
        cols = {}
        for ch in asset["sensors"]:
            vals = []
            for i in range(n):
                t = i * step
                v = _c201_value(ch["key"], t, rng) if asset["id"] == "AST-C201" else _generic_value(asset["id"], ch["key"], ch, t, rng)
                vals.append(v)
            cols[ch["key"]] = vals
        out[asset["id"]] = {"timestamps": times, "columns": cols}
    return out


MAINTENANCE = [
    dict(id="MR-4471", asset_id="AST-C201", performed_at=h(-480), work_order="WO-DEMO-4471", event_type="lubrication",
         description="Scheduled lube oil change. Reservoir refilled from substitute batch LB-7731 (ISO VG 32 noted on drum label) due to VG 46 stock-out.",
         technician="[Technician A]", parts=["Lube oil 400 L, batch LB-7731", "Oil filter element"]),
    dict(id="MR-4502", asset_id="AST-C201", performed_at=h(-216), work_order="WO-DEMO-4502", event_type="replacement",
         description="Suction inlet filter cartridges replaced at planned interval. Post-change differential pressure 0.12 bar.",
         technician="[Technician B]", parts=["Inlet filter cartridge x4"]),
    dict(id="MR-4518", asset_id="AST-C201", performed_at=h(20), work_order="WO-DEMO-4518", event_type="inspection",
         description="Routine vibration route. NDE overall 2.5 mm/s, no bearing defect frequencies flagged by technician.",
         technician="[Technician C]"),
    dict(id="MR-4533", asset_id="AST-C201", performed_at=h(66), work_order="WO-DEMO-4533", event_type="inspection",
         description="Post-trip inspection. NDE journal bearing pads show scoring and discoloration; oil sample dark with low viscosity reading.",
         technician="[Technician A]", parts=["Oil sample OS-DEMO-88"]),
    dict(id="MR-4390", asset_id="AST-T104", performed_at=h(-300), work_order="WO-DEMO-4390", event_type="preventive",
         description="Governor valve stroke test completed.", technician="[Technician D]"),
    dict(id="MR-4410", asset_id="AST-P118", performed_at=h(30), work_order="WO-DEMO-4410", event_type="corrective",
         description="Pump isolated for planned impeller overhaul.", technician="[Technician B]"),
]

ANOMALIES = [
    dict(id="AN-0142-00", asset_id="AST-C201", sensor_key="vibration_nde", start=h(0), end=h(30), label="normal", severity="low",
         description="Reference window: all channels inside normal bands."),
    dict(id="AN-0142-01", asset_id="AST-C201", sensor_key="vibration_nde", start=h(36), end=h(TRIP_H), label="abnormal", severity="high",
         description="NDE bearing vibration rises progressively from 2.4 to ~7 mm/s with intermittent spikes."),
    dict(id="AN-0142-02", asset_id="AST-C201", sensor_key="oil_pressure", start=h(44), end=h(TRIP_H), label="abnormal", severity="medium",
         description="Lube oil header pressure decays from 3.1 to ~2.6 bar."),
    dict(id="AN-0142-03", asset_id="AST-C201", sensor_key="discharge_temp", start=h(46), end=h(TRIP_H), label="abnormal", severity="high",
         description="Discharge temperature climbs to the 104 °C trip setpoint."),
    dict(id="AN-0142-04", asset_id="AST-C201", sensor_key="motor_current", start=h(48), end=h(TRIP_H), label="abnormal", severity="medium",
         description="Motor current rises ~7% above baseline at constant throughput."),
]

HYPOTHESES = [
    dict(id="HYP-0142-A", title="NDE journal bearing degradation", component="NDE bearing",
         mechanism="Progressive pad wear increased friction and rotor vibration, raising discharge temperature until trip.", prior_score=0.46),
    dict(id="HYP-0142-B", title="Lube oil viscosity below specification", component="Lubrication system",
         mechanism="Substitute VG 32 oil thinned at operating temperature, reducing film thickness and oil pressure.", prior_score=0.31),
    dict(id="HYP-0142-C", title="Suction inlet filter restriction", component="Inlet filter",
         mechanism="Clogged inlet raises compression ratio and discharge temperature.", prior_score=0.13),
    dict(id="HYP-0142-D", title="Discharge temperature sensor drift", component="TT-201 transmitter",
         mechanism="Transmitter drift produced a false high-temperature trip.", prior_score=0.10),
]

EVIDENCE = [
    ("EV-0142-001", "sensor_anomaly", "NDE vibration rising 24 h before trip", "Vibration on the NDE bearing climbs from 2.4 to ~7 mm/s between T+36 h and the trip.",
     ("sensor_series", "DS-C201-SEED", "vibration_nde[36h:60h]", None), 36, 60, ["HYP-0142-A"], "supports", 0.42),
    ("EV-0142-002", "inspection_finding", "Scored NDE bearing pads at teardown", "Post-trip inspection found scoring and discoloration on NDE journal pads.",
     ("inspection", "MR-4533", "WO-DEMO-4533", "NDE journal bearing pads show scoring and discoloration"), 66, 66, ["HYP-0142-A", "HYP-0142-B"], "supports", 0.38),
    ("EV-0142-003", "maintenance_record", "Substitute VG 32 oil batch used", "Oil change 20 days prior used batch LB-7731 labelled ISO VG 32 instead of specified VG 46.",
     ("maintenance_event", "MR-4471", "WO-DEMO-4471", "substitute batch LB-7731 (ISO VG 32 noted on drum label)"), -480, -480, ["HYP-0142-B"], "supports", 0.35),
    ("EV-0142-004", "sensor_anomaly", "Lube oil pressure decay", "Oil header pressure falls ~0.5 bar over 16 h preceding the trip.",
     ("sensor_series", "DS-C201-SEED", "oil_pressure[44h:60h]", None), 44, 60, ["HYP-0142-B", "HYP-0142-A"], "supports", 0.27),
    ("EV-0142-005", "inspection_finding", "Oil sample: low viscosity, dark", "Post-trip oil sample OS-DEMO-88 reads low viscosity with dark colour.",
     ("inspection", "MR-4533", "oil sample OS-DEMO-88", "oil sample dark with low viscosity reading"), 66, 66, ["HYP-0142-B"], "supports", 0.30),
    ("EV-0142-006", "maintenance_record", "Inlet filters recently replaced", "Inlet cartridges were replaced 9 days before trip with low post-change ΔP (0.12 bar).",
     ("maintenance_event", "MR-4502", "WO-DEMO-4502", "Post-change differential pressure 0.12 bar"), -216, -216, ["HYP-0142-C"], "contradicts", -0.33),
    ("EV-0142-007", "sensor_anomaly", "Discharge pressure did not rise", "A restricted inlet would raise compression ratio; discharge pressure instead fell slightly.",
     ("sensor_series", "DS-C201-SEED", "discharge_pressure[50h:60h]", None), 50, 60, ["HYP-0142-C"], "contradicts", -0.22),
    ("EV-0142-008", "sensor_anomaly", "Temperature rise corroborated by motor current", "Motor current rose ~7% alongside discharge temperature, indicating a real load change rather than a sensor fault.",
     ("sensor_series", "DS-C201-SEED", "motor_current[48h:60h]", None), 48, 60, ["HYP-0142-D"], "contradicts", -0.31),
    ("EV-0142-009", "alarm_event", "High discharge temperature trip", "TAHH-201 trip at 104 °C; unit shut down automatically.",
     ("alarm_log", "ALM-DEMO-201-77", "TAHH-201", "TAHH-201 HIGH-HIGH 104.0 degC TRIP"), TRIP_H, TRIP_H, ["HYP-0142-A", "HYP-0142-B", "HYP-0142-C", "HYP-0142-D"], "neutral", 0.0),
    ("EV-0142-010", "maintenance_record", "Vibration route reading normal at T+20 h", "Technician measured NDE 2.5 mm/s with no defect frequencies 40 h before the trip.",
     ("maintenance_event", "MR-4518", "WO-DEMO-4518", "NDE overall 2.5 mm/s"), 20, 20, ["HYP-0142-A"], "contradicts", -0.12),
    ("EV-0142-011", "operator_log", "Operator note: unusual bearing noise", "Night-shift operator logged a 'grinding tone' near the NDE end at T+52 h.",
     ("operator_log", "OPLOG-DEMO-0911", "shift B, entry 14", "grinding tone near NDE end, reported to supervisor"), 52, 52, ["HYP-0142-A"], "supports", 0.18),
    ("EV-0142-012", "spec_reference", "OEM lube specification: ISO VG 46", "Equipment datasheet specifies ISO VG 46 turbine oil for the bearing lube system.",
     ("document", "DOC-DEMO-C201-DS", "datasheet §7.2", "Lubricant: ISO VG 46 turbine oil"), None, None, ["HYP-0142-B"], "supports", 0.15),
]


def content_hash(payload: dict) -> str:
    return "sha256:" + hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()


def build_evidence() -> list[dict]:
    items = []
    for (eid, kind, title, summary, (stype, sid, loc, exc), s, e, hyps, pol, contrib) in EVIDENCE:
        source = {"source_type": stype, "source_id": sid, "locator": loc, "excerpt": exc}
        start = h(s).isoformat() if s is not None else None
        end = h(e).isoformat() if e is not None else None
        hashed = {"case_id": CASE_ID, "kind": kind, "title": title, "summary": summary, "source": source,
                  "observed_start": start, "observed_end": end}
        items.append(dict(evidence_id=eid, case_id=CASE_ID, kind=kind, title=title, summary=summary, source=source,
                          observed_start=start, observed_end=end, recorded_at=h(70).isoformat(), hypothesis_ids=hyps,
                          polarity=pol, contribution=contrib, contribution_basis="seeded_prior",
                          content_hash=content_hash(hashed), synthetic=True,
                          provenance=prov(f"seed:{stype}", "SYNTHETIC evidence; contribution is a hand-set seeded prior, not a model output")))
    return items


def build_hypotheses(evidence: list[dict]) -> list[dict]:
    out = []
    for hyp in HYPOTHESES:
        sup = [e["evidence_id"] for e in evidence if hyp["id"] in e["hypothesis_ids"] and e["polarity"] == "supports"]
        con = [e["evidence_id"] for e in evidence if hyp["id"] in e["hypothesis_ids"] and e["polarity"] == "contradicts"]
        out.append({**hyp, "case_id": CASE_ID, "status": "candidate", "score_basis": "seeded_prior",
                    "supporting_evidence_ids": sup, "contradicting_evidence_ids": con, "synthetic": True})
    return out


def build_cases() -> list[dict]:
    main = dict(
        id=CASE_ID, title="C-201 high discharge temperature trip", asset_id="AST-C201", status="open", severity="critical",
        opened_at=h(61), downtime_start=h(TRIP_H), downtime_end=h(72), downtime_hours=12.0,
        summary="Centrifugal compressor C-201 tripped on TAHH-201 (104 °C) after ~24 h of rising NDE vibration and falling oil pressure. Four candidate causes are open.",
        owner="[Reliability Engineer]", dataset_id="DS-C201-SEED", tags=["trip", "bearing", "lubrication", "SYNTHETIC"],
        timeline=[
            dict(at=h(-480), kind="maintenance", label="Lube oil change (batch LB-7731)", ref_id="MR-4471"),
            dict(at=h(-216), kind="maintenance", label="Inlet filters replaced", ref_id="MR-4502"),
            dict(at=h(20), kind="inspection", label="Vibration route: normal", ref_id="MR-4518"),
            dict(at=h(36), kind="anomaly", label="NDE vibration departs baseline", ref_id="AN-0142-01"),
            dict(at=h(44), kind="anomaly", label="Oil pressure decay begins", ref_id="AN-0142-02"),
            dict(at=h(46), kind="anomaly", label="Discharge temperature rising", ref_id="AN-0142-03"),
            dict(at=h(52), kind="operator", label="Operator reports grinding tone", ref_id="EV-0142-011"),
            dict(at=h(TRIP_H), kind="trip", label="TAHH-201 trip at 104 °C", ref_id="EV-0142-009"),
            dict(at=h(61), kind="case", label="Investigation opened", ref_id=CASE_ID),
            dict(at=h(66), kind="inspection", label="Post-trip bearing inspection", ref_id="MR-4533"),
        ],
        synthetic=True, provenance=prov("seed:case"))
    others = [
        dict(id="INV-2026-0139", title="T-104 HP bearing vibration drift", asset_id="AST-T104", status="in_review", severity="medium",
             opened_at=h(50), summary="Slow upward drift on HP bearing vibration. Case shell only; no hypotheses seeded yet.",
             owner="[Reliability Engineer]", dataset_id="DS-T104-SEED", tags=["drift", "SYNTHETIC"],
             timeline=[dict(at=h(20), kind="anomaly", label="Vibration drift begins"), dict(at=h(50), kind="case", label="Investigation opened", ref_id="INV-2026-0139")],
             synthetic=True, provenance=prov("seed:case")),
        dict(id="INV-2026-0127", title="P-330 mechanical seal leak", asset_id="AST-P330", status="closed", severity="low",
             opened_at=h(-600), downtime_start=h(-604), downtime_end=h(-596), downtime_hours=8.0,
             summary="Seal replaced and unit returned to service. Archived case shell; no evidence seeded.",
             owner="[Maintenance Planner]", tags=["seal", "SYNTHETIC"],
             timeline=[dict(at=h(-604), kind="alarm", label="Seal leak alarm"), dict(at=h(-596), kind="maintenance", label="Seal replaced")],
             synthetic=True, provenance=prov("seed:case")),
    ]
    return [main, *others]
