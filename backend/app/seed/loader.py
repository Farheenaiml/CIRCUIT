"""Idempotent loader for the SYNTHETIC seed. Re-seeds only when SEED_VERSION changes or on explicit reset."""
import io
import logging

import pandas as pd

from app.contracts.assets import Asset, MaintenanceEvent, SensorSeries
from app.contracts.evidence import AnomalyInterval, EvidenceItem
from app.contracts.investigation import Hypothesis, InvestigationCase
from app.core.db import Col, get_db
from app.seed import compressor_case as seed
from app.services.ingestion import register_dataset

logger = logging.getLogger("circuit.seed")
SEEDED_COLLECTIONS = [Col.ASSETS, Col.SERIES, Col.MAINTENANCE, Col.ANOMALIES, Col.EVIDENCE, Col.HYPOTHESES, Col.CASES]


async def load_seed(force: bool = False) -> dict:
    db = get_db()
    meta = await db[Col.META].find_one({"key": "seed"})
    if meta and meta.get("version") == seed.SEED_VERSION and not force:
        return {"status": "already_loaded", "version": seed.SEED_VERSION}

    # Build everything in memory first so generator errors never leave the DB half-cleared.
    cases = seed.build_cases()
    series = seed.build_series()
    evidence = seed.build_evidence()
    hypotheses = seed.build_hypotheses(evidence)
    # Clear the marker first: if loading fails midway, the next startup re-seeds automatically.
    await db[Col.META].delete_one({"key": "seed"})

    for col in SEEDED_COLLECTIONS:
        await db[col].delete_many({"synthetic": True} if col != Col.SERIES else {"origin": "synthetic_seed"})
    seed_ids = [f"DS-{a['tag'].replace('-', '')}-SEED" for a in seed.ASSETS]
    for col, field in ((Col.DATASETS, "id"), (Col.VERSIONS, "dataset_id")):
        await db[col].delete_many({field: {"$in": seed_ids}})

    open_by_asset: dict[str, list[str]] = {}
    for c in cases:
        if c["status"] != "closed":
            open_by_asset.setdefault(c["asset_id"], []).append(c["id"])

    for a in seed.ASSETS:
        asset = Asset(**a, open_case_ids=open_by_asset.get(a["id"], []), provenance=seed.prov("seed:asset_registry"))
        await db[Col.ASSETS].insert_one(asset.to_mongo())
        ds_id = f"DS-{a['tag'].replace('-', '')}-SEED"
        s = series[a["id"]]
        for key, values in s["columns"].items():
            unit = next(ch["unit"] for ch in a["sensors"] if ch["key"] == key)
            doc = SensorSeries(asset_id=a["id"], dataset_id=ds_id, sensor_key=key, unit=unit, origin="synthetic_seed",
                               timestamps=s["timestamps"], values=values)
            await db[Col.SERIES].insert_one(doc.to_mongo())
        frame = pd.DataFrame({"timestamp": [t.isoformat() for t in s["timestamps"]], **s["columns"]})
        buf = io.StringIO()
        frame.to_csv(buf, index=False)
        await register_dataset(buf.getvalue().encode(), f"{ds_id}.csv", f"{a['tag']} seeded telemetry (SYNTHETIC)", a["id"],
                               "synthetic_seed", dataset_id=ds_id, provenance=seed.prov("seed:telemetry_generator"))

    for m in seed.MAINTENANCE:
        await db[Col.MAINTENANCE].insert_one(MaintenanceEvent(**m, provenance=seed.prov("seed:cmms")).to_mongo())
    for an in seed.ANOMALIES:
        await db[Col.ANOMALIES].insert_one(AnomalyInterval(**an, case_id=seed.CASE_ID).to_mongo())
    for e in evidence:
        await db[Col.EVIDENCE].insert_one(EvidenceItem(**e).to_mongo())
    for hyp in hypotheses:
        await db[Col.HYPOTHESES].insert_one(Hypothesis(**hyp).to_mongo())
    for c in cases:
        await db[Col.CASES].insert_one(InvestigationCase(**c).to_mongo())

    await db[Col.META].replace_one({"key": "seed"}, {"key": "seed", "version": seed.SEED_VERSION, "seed": seed.SEED}, upsert=True)
    logger.info("Seed %s loaded", seed.SEED_VERSION)
    return {"status": "loaded", "version": seed.SEED_VERSION}
