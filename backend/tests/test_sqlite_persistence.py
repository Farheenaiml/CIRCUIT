"""Focused tests for SQLite storage semantics; uses only temporary databases."""
import asyncio
import sqlite3
from contextlib import asynccontextmanager

from app.core.db import transaction
from app.core.sqlite import SQLiteDatabase


def _run(coro):
    return asyncio.run(coro)


def test_version_relations_transactions_and_mongo_style_queries(
    tmp_path, allow_loopback_test_client_sockets
):
    db = SQLiteDatabase(tmp_path / "circuit.sqlite3")

    async def exercise():
        await db.ensure_schema()
        async with db.transaction():
            await db["assets"].insert_one({"id": "ASSET-A", "name": "A"})
            await db["assets"].insert_one({"id": "ASSET-B", "name": "B"})
            await db["dataset_versions"].insert_one(
                {"id": "DS-A-v1", "dataset_id": "DS-A", "version": 1}
            )
            await db["sensor_datasets"].insert_one(
                {"id": "DS-A", "name": "Compressor A", "asset_id": "ASSET-A"}
            )
            await db["sensor_datasets"].insert_one(
                {"id": "DS-B", "name": "Compressor B", "asset_id": "ASSET-B"}
            )
            await db["investigation_cases"].insert_one(
                {"id": "CASE-A", "asset_id": "ASSET-A", "dataset_id": "DS-A"}
            )

        dataset = await db["sensor_datasets"].find_one({"id": "DS-A"})
        assert dataset["name"] == "Compressor A"
        assert await db["dataset_versions"].count_documents({"dataset_id": {"$in": ["DS-A"]}}) == 1
        assert await db["investigation_cases"].count_documents({"id": "CASE-A"}) == 1
        found = await db["sensor_datasets"].find(
            {"$or": [{"name": {"$regex": "compressor a", "$options": "i"}}]},
            {"id": 1, "name": 1},
        ).to_list(10)
        assert found == [{"id": "DS-A", "name": "Compressor A"}]
        connection = db._connect()
        try:
            foreign_keys = connection.execute("PRAGMA foreign_key_check").fetchall()
        finally:
            connection.close()
        assert foreign_keys == []

    _run(exercise())


def test_missing_parent_and_failed_transaction_do_not_persist(
    tmp_path, allow_loopback_test_client_sockets
):
    db = SQLiteDatabase(tmp_path / "isolated.sqlite3")

    async def exercise():
        await db.ensure_schema()
        try:
            await db["dataset_versions"].insert_one(
                {"id": "ORPHAN-v1", "dataset_id": "MISSING", "version": 1}
            )
        except sqlite3.IntegrityError:
            pass
        else:
            raise AssertionError("SQLite accepted a dataset version without its parent dataset")
        assert await db["dataset_versions"].count_documents({}) == 0

        try:
            async with db.transaction():
                await db["sensor_datasets"].insert_one({"id": "ROLLBACK", "name": "temporary"})
                raise RuntimeError("force rollback")
        except RuntimeError:
            pass
        else:
            raise AssertionError("Expected the transaction to roll back")
        assert await db["sensor_datasets"].count_documents({"id": "ROLLBACK"}) == 0

    _run(exercise())


def test_transaction_does_not_truth_test_the_database_object(allow_loopback_test_client_sockets):
    class Database:
        def __bool__(self):
            raise AssertionError("database objects must not be truth-tested")

        @asynccontextmanager
        async def transaction(self):
            yield

    async def exercise():
        async with transaction(Database()):
            pass

    _run(exercise())
