"""SQLite document persistence for explicitly selected local/demo operation."""
import json
import re
import sqlite3
from contextlib import asynccontextmanager, contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional


_ACTIVE_CONNECTION: ContextVar[sqlite3.Connection | None] = ContextVar("circuit_sqlite_connection", default=None)


class SQLiteCursor:
    def __init__(self, collection: "SQLiteCollection", query: Optional[dict], projection: Optional[dict]):
        self.collection = collection
        self.query = query or {}
        self.projection = projection
        self.sort_fields: list[tuple[str, int]] = []

    def sort(self, key_or_list, direction: Optional[int] = None):
        if isinstance(key_or_list, str):
            self.sort_fields = [(key_or_list, direction or 1)]
        else:
            self.sort_fields = [(str(key), int(order)) for key, order in key_or_list]
        return self

    async def to_list(self, length: Optional[int] = None) -> list[dict]:
        docs = self.collection.database._select(self.collection.name, self.query)
        for field, order in reversed(self.sort_fields):
            docs.sort(key=lambda doc: _sort_key(_get_path(doc, field)), reverse=order < 0)
        if length is not None:
            docs = docs[:length]
        return [_project(doc, self.projection) for doc in docs]


class SQLiteCollection:
    def __init__(self, database: "SQLiteDatabase", name: str):
        self.database = database
        self.name = name

    def find(self, query: Optional[dict] = None, projection: Optional[dict] = None) -> SQLiteCursor:
        return SQLiteCursor(self, query, projection)

    async def find_one(self, query: Optional[dict] = None, projection: Optional[dict] = None, sort=None):
        cursor = self.find(query, projection)
        if sort:
            cursor.sort(sort)
        docs = await cursor.to_list(1)
        return docs[0] if docs else None

    async def insert_one(self, document: dict):
        self.database._write(lambda conn: self.database._put(conn, self.name, document, replace=False))

    async def insert_many(self, documents: list[dict], ordered: bool = True):
        def insert(conn):
            for document in documents:
                self.database._put(conn, self.name, document, replace=False)

        self.database._write(insert)

    async def replace_one(self, query: dict, replacement: dict, upsert: bool = False):
        def replace(conn):
            existing = self.database._select(self.name, query, connection=conn)
            if existing:
                key = self.database._record_key(self.name, existing[0])
                self.database._put(conn, self.name, replacement, replace=True, forced_key=key)
                return _WriteResult(1, 1)
            if upsert:
                self.database._put(conn, self.name, replacement, replace=False)
            return _WriteResult(0, int(upsert))

        return self.database._write(replace)

    async def update_one(self, query: dict, update: dict):
        def update_doc(conn):
            docs = self.database._select(self.name, query, connection=conn)
            if not docs:
                return _WriteResult(0, 0)
            doc = docs[0]
            old = json.dumps(doc, sort_keys=True, separators=(",", ":"))
            if "$set" in update:
                for path, value in update["$set"].items():
                    _set_path(doc, path, value)
            else:
                raise ValueError("SQLite update_one supports only the MongoDB $set operator.")
            changed = old != json.dumps(doc, sort_keys=True, separators=(",", ":"))
            self.database._put(conn, self.name, doc, replace=True)
            return _WriteResult(1, int(changed))

        return self.database._write(update_doc)

    async def delete_one(self, query: dict):
        return self.database._delete(self.name, query, many=False)

    async def delete_many(self, query: dict):
        return self.database._delete(self.name, query, many=True)

    async def count_documents(self, query: Optional[dict] = None) -> int:
        return len(self.database._select(self.name, query or {}))


class _WriteResult:
    def __init__(self, matched_count: int, modified_count: int):
        self.matched_count = matched_count
        self.modified_count = modified_count
        self.upserted_id = None


class SQLiteDatabase:
    """Stores JSON-compatible records while retaining collection-style service calls."""

    def __init__(self, path: Path):
        self.path = Path(path)

    def __getitem__(self, collection: str) -> SQLiteCollection:
        return SQLiteCollection(self, collection)

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 30000")
        return connection

    async def ensure_schema(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(self.path, timeout=30, isolation_level=None) as conn:
            conn.execute("PRAGMA foreign_keys = ON")
            conn.execute("PRAGMA journal_mode = WAL")
            version = conn.execute("PRAGMA user_version").fetchone()[0]
            if version > 1:
                raise RuntimeError(f"SQLite schema version {version} is newer than this application supports.")
            conn.execute(
                """CREATE TABLE IF NOT EXISTS records (
                    collection TEXT NOT NULL,
                    record_key TEXT NOT NULL,
                    payload TEXT NOT NULL CHECK (json_valid(payload)),
                    PRIMARY KEY (collection, record_key)
                )"""
            )
            conn.execute(
                """CREATE TABLE IF NOT EXISTS record_relations (
                    child_collection TEXT NOT NULL,
                    child_key TEXT NOT NULL,
                    parent_collection TEXT NOT NULL,
                    parent_key TEXT NOT NULL,
                    PRIMARY KEY (child_collection, child_key, parent_collection, parent_key),
                    FOREIGN KEY (child_collection, child_key)
                        REFERENCES records(collection, record_key) ON DELETE CASCADE
                        DEFERRABLE INITIALLY DEFERRED,
                    FOREIGN KEY (parent_collection, parent_key)
                        REFERENCES records(collection, record_key) ON DELETE RESTRICT
                        DEFERRABLE INITIALLY DEFERRED
                )"""
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_records_collection ON records(collection)")
            conn.execute(
                "CREATE INDEX IF NOT EXISTS idx_record_relations_parent "
                "ON record_relations(parent_collection, parent_key)"
            )
            conn.execute("PRAGMA user_version = 1")

    async def command(self, name: str):
        if name != "ping":
            raise ValueError(f"Unsupported SQLite database command: {name}")
        with self._connection() as conn:
            conn.execute("SELECT 1").fetchone()
        return {"ok": 1}

    @asynccontextmanager
    async def transaction(self):
        active = _ACTIVE_CONNECTION.get()
        if active is not None:
            yield
            return
        connection = self._connect()
        connection.execute("BEGIN IMMEDIATE")
        token = _ACTIVE_CONNECTION.set(connection)
        try:
            yield
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            _ACTIVE_CONNECTION.reset(token)
            connection.close()

    @contextmanager
    def _connection(self):
        active = _ACTIVE_CONNECTION.get()
        if active is not None:
            yield active
        else:
            connection = self._connect()
            try:
                yield connection
            finally:
                connection.close()

    def _write(self, operation):
        active = _ACTIVE_CONNECTION.get()
        if active is not None:
            return operation(active)
        with self._connection() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                result = operation(conn)
                conn.commit()
                return result
            except Exception:
                conn.rollback()
                raise

    def _select(self, collection: str, query: dict, connection=None) -> list[dict]:
        with self._connection() if connection is None else _yield_connection(connection) as conn:
            rows = conn.execute("SELECT payload FROM records WHERE collection = ?", (collection,)).fetchall()
        docs = [json.loads(row["payload"]) for row in rows]
        return [doc for doc in docs if _matches(doc, query)]

    @staticmethod
    def _record_key(collection: str, document: dict) -> str:
        if collection == "sensor_series":
            values = (document.get("asset_id"), document.get("dataset_id"), document.get("sensor_key"))
            if all(value is not None for value in values):
                return "|".join(str(value) for value in values)
        fields = {"system_meta": ("key",), "detection_scores": ("run_id",)}.get(
            collection, ("id", "evidence_id")
        )
        for field in fields:
            value = document.get(field)
            if value is not None:
                return str(value)
        raise ValueError(f"Record in collection '{collection}' has no stable identifier.")

    def _relations(self, collection: str, document: dict) -> list[tuple[str, str]]:
        links: list[tuple[str, str]] = []
        if collection == "sensor_series" and document.get("asset_id"):
            links.append(("assets", str(document["asset_id"])))
        elif collection == "maintenance_events" and document.get("asset_id"):
            links.append(("assets", str(document["asset_id"])))
            if document.get("dataset_version_id"):
                links.append(("dataset_versions", str(document["dataset_version_id"])))
            if document.get("case_id"):
                links.append(("investigation_cases", str(document["case_id"])))
        elif collection == "dataset_versions" and document.get("dataset_id"):
            links.append(("sensor_datasets", str(document["dataset_id"])))
        elif collection in ("data_quality_reports", "transformation_logs") and document.get("dataset_version_id"):
            links.append(("dataset_versions", str(document["dataset_version_id"])))
        elif collection == "investigation_cases":
            if document.get("asset_id"):
                links.append(("assets", str(document["asset_id"])))
            if document.get("dataset_id"):
                links.append(("sensor_datasets", str(document["dataset_id"])))
        elif collection == "investigation_reports" and document.get("case_id"):
            links.append(("investigation_cases", str(document["case_id"])))
        elif collection in ("evidence_items", "hypotheses") and document.get("case_id"):
            links.append(("investigation_cases", str(document["case_id"])))
        elif collection == "detection_scores" and document.get("run_id"):
            links.append(("detection_runs", str(document["run_id"])))
        elif collection == "anomaly_intervals" and document.get("run_id"):
            links.append(("detection_runs", str(document["run_id"])))
        elif collection == "counterfactual_scenarios" and document.get("analysis_id"):
            links.append(("rca_analyses", str(document["analysis_id"])))
        elif collection == "agent_reviews" and document.get("analysis_id"):
            links.append(("rca_analyses", str(document["analysis_id"])))
        return links

    def _put(self, connection: sqlite3.Connection, collection: str, document: dict, replace: bool,
             forced_key: Optional[str] = None) -> None:
        payload = json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
        key = forced_key or self._record_key(collection, document)
        if replace:
            cursor = connection.execute(
                "UPDATE records SET payload = ? WHERE collection = ? AND record_key = ?",
                (payload, collection, key),
            )
            if not cursor.rowcount:
                connection.execute(
                    "INSERT INTO records(collection, record_key, payload) VALUES (?, ?, ?)",
                    (collection, key, payload),
                )
        else:
            connection.execute(
                "INSERT INTO records(collection, record_key, payload) VALUES (?, ?, ?)",
                (collection, key, payload),
            )
        connection.execute(
            "DELETE FROM record_relations WHERE child_collection = ? AND child_key = ?",
            (collection, key),
        )
        for parent_collection, parent_key in self._relations(collection, document):
            connection.execute(
                """INSERT INTO record_relations(child_collection, child_key, parent_collection, parent_key)
                   VALUES (?, ?, ?, ?)""",
                (collection, key, parent_collection, parent_key),
            )

    def _delete(self, collection: str, query: dict, many: bool):
        def remove(connection):
            docs = self._select(collection, query, connection=connection)
            if not many:
                docs = docs[:1]
            for doc in docs:
                connection.execute(
                    "DELETE FROM records WHERE collection = ? AND record_key = ?",
                    (collection, self._record_key(collection, doc)),
                )
            return _WriteResult(len(docs), len(docs))

        return self._write(remove)


@contextmanager
def _yield_connection(connection: sqlite3.Connection):
    yield connection


def _get_path(document: dict, path: str) -> Any:
    value: Any = document
    for part in path.split("."):
        if isinstance(value, dict):
            value = value.get(part)
        elif isinstance(value, list):
            value = [item.get(part) for item in value if isinstance(item, dict)]
        else:
            return None
    return value


def _matches_value(actual: Any, expected: Any) -> bool:
    if not isinstance(expected, dict) or not any(str(key).startswith("$") for key in expected):
        if isinstance(actual, list) and not isinstance(expected, list):
            return expected in actual
        return actual == expected

    for operator, value in expected.items():
        if operator == "$in":
            choices = value
            if isinstance(actual, list):
                if not any(item in choices for item in actual):
                    return False
            elif actual not in choices:
                return False
        elif operator == "$nin":
            choices = value
            if isinstance(actual, list) and any(item in choices for item in actual):
                return False
            if not isinstance(actual, list) and actual in choices:
                return False
        elif operator == "$regex":
            options = str(expected.get("$options", ""))
            flags = re.IGNORECASE if "i" in options else 0
            if actual is None or re.search(str(value), str(actual), flags) is None:
                return False
        elif operator == "$exists":
            if (actual is not None) != bool(value):
                return False
        elif operator == "$ne":
            if actual == value:
                return False
        elif operator == "$options":
            continue
        else:
            raise ValueError(f"Unsupported SQLite query operator: {operator}")
    return True


def _matches(document: dict, query: dict) -> bool:
    for field, expected in query.items():
        if field == "$or":
            if not any(_matches(document, clause) for clause in expected):
                return False
        elif field == "$and":
            if not all(_matches(document, clause) for clause in expected):
                return False
        elif field == "$nor":
            if any(_matches(document, clause) for clause in expected):
                return False
        elif not _matches_value(_get_path(document, field), expected):
            return False
    return True


def _project(document: dict, projection: Optional[dict]) -> dict:
    if not projection:
        return document
    included = {key for key, enabled in projection.items() if enabled and key != "_id"}
    excluded = {key for key, enabled in projection.items() if not enabled and key != "_id"}
    if included:
        result = {key: _get_path(document, key) for key in included if _get_path(document, key) is not None}
        return result
    if any(enabled for key, enabled in projection.items() if key != "_id"):
        return {}
    result = dict(document)
    for key in excluded:
        result.pop(key, None)
    return result


def _sort_key(value: Any):
    if value is None:
        return (0, "")
    if isinstance(value, str) and ("T" in value or value.endswith("Z")):
        try:
            timestamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if timestamp.tzinfo is None:
                timestamp = timestamp.replace(tzinfo=timezone.utc)
            return (1, timestamp.astimezone(timezone.utc).timestamp())
        except ValueError:
            pass
    if isinstance(value, (int, float)):
        return (1, value)
    if isinstance(value, str):
        return (1, value)
    return (1, json.dumps(value, sort_keys=True, separators=(",", ":")))


def _set_path(document: dict, path: str, value: Any) -> None:
    parts = path.split(".")
    target = document
    for part in parts[:-1]:
        child = target.get(part)
        if not isinstance(child, dict):
            child = {}
            target[part] = child
        target = child
    target[parts[-1]] = value
