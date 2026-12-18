import asyncio
import sqlite3
from dataclasses import replace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core import config as config_module
from app.core import db as db_module
from app.core import workspace as workspace_module
from app.core.db import Col, get_db
from app.core.errors import register_error_handlers
from app.core.workspace import current_workspace_id, use_workspace
from app.seed.loader import load_seed
from app.services import auth


@pytest.fixture
def auth_settings(monkeypatch):
    settings = replace(
        config_module.settings,
        auth_enabled=True,
        auth_jwt_secret="test-signing-secret-that-is-at-least-32-bytes",
    )
    monkeypatch.setattr(auth, "settings", settings)
    return settings


def test_password_hash_and_bearer_token(auth_settings):
    assert auth_settings.auth_enabled
    stored_hash = auth.hash_password("example password with enough length")
    assert auth.verify_password("example password with enough length", stored_hash)
    assert not auth.verify_password("wrong password", stored_hash)

    token = auth.issue_token("a" * 32, "owner@example.com", "account")
    assert auth.authorization_claims(f"Bearer {token}")
    assert auth.authorization_claims(f"bearer {token}")
    assert not auth.authorization_claims(f"Basic {token}")
    assert not auth.authorization_claims("Bearer invalid")


def test_token_from_another_signing_secret_is_rejected(auth_settings, monkeypatch):
    token = auth.issue_token("a" * 32, "owner@example.com", "account")
    monkeypatch.setattr(auth, "settings", replace(
        auth_settings,
        auth_jwt_secret="a-different-signing-secret-at-least-32-bytes",
    ))
    assert auth.decode_token(token) is None


def test_signup_and_login_issue_account_sessions(
    monkeypatch, auth_settings, allow_loopback_test_client_sockets
):
    assert auth_settings.auth_enabled
    class Users:
        documents = {}

        async def find_one(self, query):
            return next((doc for doc in self.documents.values() if all(
                doc.get(key) == value for key, value in query.items()
            )), None)

        async def insert_one(self, document):
            if document["id"] in self.documents:
                raise sqlite3.IntegrityError("duplicate account")
            self.documents[document["id"]] = document

    users = Users()

    class Database:
        def __getitem__(self, name):
            assert name == auth.Col.USERS
            return users

    async def provision(user_id):
        assert len(user_id) == 32
        return None

    monkeypatch.setattr(auth, "get_db", Database)
    monkeypatch.setattr(auth, "_provision_workspace", provision)
    application = FastAPI()
    application.include_router(auth.router, prefix="/api")
    register_error_handlers(application)

    with TestClient(application) as client:
        signup = client.post("/api/auth/signup", json={
            "email": "Person@Example.com",
            "password": "a sufficiently long password",
        })
        login = client.post("/api/auth/login", json={
            "email": "person@example.com",
            "password": "a sufficiently long password",
        })
        duplicate = client.post("/api/auth/signup", json={
            "email": "person@example.com",
            "password": "another sufficiently long password",
        })

    assert signup.status_code == 201
    assert signup.json()["mode"] == "account"
    assert login.status_code == 200
    assert login.json()["mode"] == "account"
    assert auth.decode_token(login.json()["access_token"])["sub"] == auth.decode_token(
        signup.json()["access_token"]
    )["sub"]
    assert duplicate.status_code == 409


def test_demo_is_read_only_and_workspaces_are_request_scoped(
    auth_settings, allow_loopback_test_client_sockets
):
    assert auth_settings.auth_enabled
    application = FastAPI()
    application.add_middleware(auth.AuthenticationMiddleware)

    @application.get("/workspace")
    async def read_workspace():
        return {"workspace": current_workspace_id()}

    @application.post("/workspace")
    async def write_workspace():
        return {"workspace": current_workspace_id()}

    application.include_router(auth.router, prefix="/api")
    register_error_handlers(application)

    account_a = auth.issue_token("a" * 32, "a@example.com", "account")
    account_b = auth.issue_token("b" * 32, "b@example.com", "account")
    with TestClient(application) as client:
        demo = client.post("/api/auth/demo").json()["access_token"]
        response_a = client.get("/workspace", headers={"Authorization": f"Bearer {account_a}"})
        response_b = client.get("/workspace", headers={"Authorization": f"Bearer {account_b}"})
        response_demo = client.get("/workspace", headers={"Authorization": f"Bearer {demo}"})
        denied_write = client.post("/workspace", headers={"Authorization": f"Bearer {demo}"})

    assert response_a.json()["workspace"] == "a" * 32
    assert response_b.json()["workspace"] == "b" * 32
    assert response_demo.json()["workspace"] == "demo"
    assert denied_write.status_code == 403
    assert denied_write.json()["error"]["code"] == "demo_read_only"


def test_signup_provisions_seeded_isolated_sqlite_workspaces(
    monkeypatch, tmp_path, allow_loopback_test_client_sockets
):
    settings = replace(
        config_module.settings,
        database_backend="sqlite",
        mongo_url=None,
        db_name="",
        sqlite_database_path=tmp_path / "circuit.sqlite3",
        storage_dir=tmp_path / "storage",
        auth_enabled=True,
        auth_jwt_secret="test-signing-secret-that-is-at-least-32-bytes",
    )
    db_module.close_db()
    monkeypatch.setattr(auth, "settings", settings)
    monkeypatch.setattr(db_module, "settings", settings)
    monkeypatch.setattr(workspace_module, "settings", settings)
    asyncio.run(db_module.ensure_indexes())

    async def seed_public_demo():
        with use_workspace("demo"):
            await db_module.ensure_indexes()
            await load_seed()

    asyncio.run(seed_public_demo())

    application = FastAPI()
    application.add_middleware(auth.AuthenticationMiddleware)

    @application.get("/workspace-data")
    async def workspace_data():
        db = get_db()
        return {
            "workspace": current_workspace_id(),
            "seeded_assets": await db[Col.ASSETS].count_documents({}),
            "private_record": await db["auth_isolation_probe"].find_one({"id": "private"}),
        }

    @application.post("/workspace-data")
    async def write_private_record():
        workspace_id = current_workspace_id()
        await get_db()["auth_isolation_probe"].insert_one({
            "id": "private",
            "owner": workspace_id,
        })
        return {"workspace": workspace_id}

    application.include_router(auth.router, prefix="/api")
    register_error_handlers(application)

    try:
        with TestClient(application) as client:
            first = client.post("/api/auth/signup", json={
                "email": "first@example.com",
                "password": "a sufficiently long password",
            }).json()
            second = client.post("/api/auth/signup", json={
                "email": "second@example.com",
                "password": "a sufficiently long password",
            }).json()
            first_headers = {"Authorization": f"Bearer {first['access_token']}"}
            second_headers = {"Authorization": f"Bearer {second['access_token']}"}

            first_seed = client.get("/workspace-data", headers=first_headers).json()
            second_seed = client.get("/workspace-data", headers=second_headers).json()
            write = client.post("/workspace-data", headers=first_headers).json()
            first_record = client.get("/workspace-data", headers=first_headers).json()
            second_record = client.get("/workspace-data", headers=second_headers).json()
            demo = client.post("/api/auth/demo").json()
            demo_headers = {"Authorization": f"Bearer {demo['access_token']}"}
            demo_data = client.get("/workspace-data", headers=demo_headers).json()
            demo_write = client.post("/workspace-data", headers=demo_headers)

        assert first["mode"] == second["mode"] == "account"
        assert first_seed["seeded_assets"] > 0
        assert second_seed["seeded_assets"] > 0
        assert first_seed["workspace"] != second_seed["workspace"]
        assert write["workspace"] == first_seed["workspace"]
        assert first_record["private_record"]["owner"] == first_seed["workspace"]
        assert second_record["private_record"] is None
        assert demo["mode"] == "demo"
        assert demo_data["workspace"] == "demo"
        assert demo_data["seeded_assets"] > 0
        assert demo_write.status_code == 403
    finally:
        db_module.close_db()


def test_workspace_database_names_are_separate(monkeypatch):
    settings = replace(db_module.settings, db_name="circuit")
    monkeypatch.setattr(db_module, "settings", settings)

    names = {
        db_module._workspace_database_name("a" * 32),
        db_module._workspace_database_name("b" * 32),
        db_module._workspace_database_name("demo"),
    }
    assert len(names) == 3


def test_workspace_sqlite_files_are_separate(monkeypatch, tmp_path):
    base_path = tmp_path / "circuit.sqlite3"
    monkeypatch.setattr(db_module, "settings", replace(
        db_module.settings,
        sqlite_database_path=base_path,
    ))
    monkeypatch.setattr(workspace_module, "settings", replace(
        workspace_module.settings,
        storage_dir=tmp_path / "uploads",
    ))

    account_path = db_module._workspace_sqlite_path("a" * 32)
    other_account_path = db_module._workspace_sqlite_path("b" * 32)
    demo_path = db_module._workspace_sqlite_path("demo")
    assert len({account_path, other_account_path, demo_path}) == 3
    with use_workspace("a" * 32):
        account_uploads = workspace_module.workspace_storage_dir()
    with use_workspace("b" * 32):
        other_account_uploads = workspace_module.workspace_storage_dir()
    assert account_uploads != other_account_uploads


def test_production_defaults_to_authentication_and_requires_secret(monkeypatch, tmp_path):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("AUTH_ENABLED", raising=False)
    monkeypatch.setenv("DATABASE_BACKEND", "sqlite")
    monkeypatch.setenv("STORAGE_DIR", str(tmp_path / "storage"))
    monkeypatch.delenv("AUTH_JWT_SECRET", raising=False)

    with pytest.raises(RuntimeError, match="AUTH_JWT_SECRET"):
        config_module.load_settings()
