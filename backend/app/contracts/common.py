from datetime import datetime
from typing import Any, Generic, Literal, Optional, TypeVar

from pydantic import BaseModel, ConfigDict, Field

DataOrigin = Literal["synthetic_seed", "uploaded", "computed"]
T = TypeVar("T")


class BaseDocument(BaseModel):
    """Base for persisted documents; Mongo's internal _id is never exposed."""

    model_config = ConfigDict(populate_by_name=True, extra="ignore")

    @classmethod
    def from_mongo(cls, doc: dict | None):
        if doc is None:
            return None
        data = dict(doc)
        data.pop("_id", None)
        return cls.model_validate(data)

    def to_mongo(self) -> dict:
        return self.model_dump(mode="json")


class Provenance(BaseModel):
    source: str
    generator: str
    seed: Optional[int] = None
    generated_at: datetime
    notes: Optional[str] = None


class ErrorBody(BaseModel):
    code: str
    message: str
    details: Any = None
    request_id: str


class ErrorResponse(BaseModel):
    error: ErrorBody


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int


class ModuleStatus(BaseModel):
    module: str
    title: str
    phase: int
    status: Literal["implemented", "partial", "planned"]
    description: str
    endpoints: list[str] = Field(default_factory=list)
