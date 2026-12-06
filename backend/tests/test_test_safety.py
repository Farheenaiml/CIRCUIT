import os
import socket
from pathlib import Path

import pytest

from app.core.config import settings


def test_backend_tests_use_temporary_sqlite_without_external_database():
    assert settings.database_backend == "sqlite"
    assert settings.mongo_url is None
    assert os.environ["CIRCUIT_TEST_MODE"] == "1"
    assert Path(settings.sqlite_database_path).parent.name.startswith("circuit-pytest-")
    assert os.environ["REACT_APP_BACKEND_URL"] == ""


def test_backend_test_network_guard_blocks_local_and_remote_services():
    for address in (("127.0.0.1", 27017), ("203.0.113.1", 443)):
        with socket.socket() as sock, pytest.raises(RuntimeError, match="Network access is disabled"):
            sock.connect(address)
