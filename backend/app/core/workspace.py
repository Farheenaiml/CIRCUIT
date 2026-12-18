from contextlib import contextmanager
from contextvars import ContextVar
import re
from pathlib import Path
from typing import Iterator

from app.core.config import settings

DEMO_WORKSPACE = "demo"
_WORKSPACE_ID: ContextVar[str | None] = ContextVar("circuit_workspace_id", default=None)
_WORKSPACE_PATTERN = re.compile(r"^[a-f0-9]{32}$")


def current_workspace_id() -> str | None:
    return _WORKSPACE_ID.get()


@contextmanager
def use_workspace(workspace_id: str | None) -> Iterator[None]:
    if workspace_id is not None and workspace_id != DEMO_WORKSPACE and not _WORKSPACE_PATTERN.fullmatch(workspace_id):
        raise ValueError("Invalid workspace identifier.")
    token = _WORKSPACE_ID.set(workspace_id)
    try:
        yield
    finally:
        _WORKSPACE_ID.reset(token)


def workspace_storage_dir() -> Path:
    workspace_id = current_workspace_id()
    if workspace_id is None:
        return settings.storage_dir
    return settings.storage_dir / "workspaces" / workspace_id
