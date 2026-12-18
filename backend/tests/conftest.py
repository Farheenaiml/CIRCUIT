import ipaddress
import os
import socket
import tempfile
from pathlib import Path

import pytest

_TEST_ROOT = tempfile.TemporaryDirectory(prefix="circuit-pytest-")
_TEST_STORAGE = Path(_TEST_ROOT.name)
_ORIGINAL_SOCKET_CONNECT = socket.socket.connect


def pytest_configure(config):
    database_backend = os.environ.get("DATABASE_BACKEND", "").strip().lower()
    if database_backend and database_backend != "sqlite":
        raise pytest.UsageError("Backend tests require DATABASE_BACKEND=sqlite; MongoDB mode is refused.")

    unsafe_env = ("MONGO_URL", "REACT_APP_BACKEND_URL")
    if any(os.environ.get(key, "").strip() for key in unsafe_env):
        raise pytest.UsageError(
            "Backend tests refuse configured MongoDB or remote API URLs. Unset MONGO_URL and "
            "REACT_APP_BACKEND_URL before running isolated tests."
        )

    os.environ.update({
        "CIRCUIT_TEST_MODE": "1",
        "DATABASE_BACKEND": "sqlite",
        "MONGO_URL": "",
        "DB_NAME": "",
        "REACT_APP_BACKEND_URL": "",
        "STORAGE_DIR": str(_TEST_STORAGE / "storage"),
        "SQLITE_DATABASE_PATH": str(_TEST_STORAGE / "circuit.sqlite3"),
        "AUTH_ENABLED": "false",
        "AUTH_JWT_SECRET": "",
    })


@pytest.fixture(autouse=True, scope="session")
def block_network_access():
    def blocked(*_args, **_kwargs):
        raise RuntimeError("Network access is disabled during backend tests.")

    guarded = [
        (socket.socket, "connect"),
        (socket.socket, "connect_ex"),
        (socket.socket, "sendto"),
        (socket, "create_connection"),
        (socket, "getaddrinfo"),
        (socket, "gethostbyname"),
    ]
    originals = [(owner, name, getattr(owner, name)) for owner, name in guarded]
    for owner, name, _ in originals:
        setattr(owner, name, blocked)
    try:
        yield
    finally:
        for owner, name, original in originals:
            setattr(owner, name, original)


@pytest.fixture
def allow_loopback_test_client_sockets(monkeypatch):
    def connect(sock, address):
        host = address[0] if isinstance(address, tuple) and address else None
        try:
            is_loopback = ipaddress.ip_address(host).is_loopback
        except (ValueError, TypeError):
            is_loopback = False
        if not is_loopback:
            raise RuntimeError("Network access is disabled during backend tests.")
        return _ORIGINAL_SOCKET_CONNECT(sock, address)

    monkeypatch.setattr(socket.socket, "connect", connect)
