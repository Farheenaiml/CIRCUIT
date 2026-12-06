from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator

from app.contracts.common import BaseDocument, DataOrigin, Provenance

AssetStatus = Literal["operational", "attention", "critical", "offline"]


class SensorChannel(BaseModel):
    key: str
    name: str
    unit: str
    normal_min: float
    normal_max: float


class Asset(BaseDocument):
    id: str
    tag: str
    name: str
    asset_type: str
    site: str
    area: str
    manufacturer: str
    model: str
    serial_number: str
    commissioned: str
    rated_power_kw: float
    status: AssetStatus
    criticality: Literal["A", "B", "C"]
    image_key: str
    description: str
    specs: dict[str, str] = Field(default_factory=dict)
    sensors: list[SensorChannel] = Field(default_factory=list)
    open_case_ids: list[str] = Field(default_factory=list)
    synthetic: bool = True
    provenance: Provenance


class SensorSeries(BaseDocument):
    asset_id: str
    dataset_id: str
    sensor_key: str
    unit: str
    origin: DataOrigin
    timestamps: list[datetime]
    values: list[Optional[float]]


class MaintenanceEvent(BaseDocument):
    id: str
    asset_id: str
    performed_at: datetime
    work_order: str
    event_type: Literal["preventive", "corrective", "inspection", "lubrication", "replacement"]
    description: str
    technician: str
    parts: list[str] = Field(default_factory=list)
    case_id: Optional[str] = None
    dataset_version_id: Optional[str] = None
    synthetic: bool = True
    provenance: Provenance


class MaintenanceEventIn(BaseModel):
    id: Optional[str] = None
    performed_at: datetime
    work_order: str
    event_type: Literal["preventive", "corrective", "inspection", "lubrication", "replacement"]
    description: str = Field(min_length=1, max_length=10000)
    technician: str
    parts: list[str] = Field(default_factory=list)
    case_id: Optional[str] = None
    dataset_version_id: Optional[str] = None
    synthetic: bool = False
    provenance: Provenance

    @field_validator("performed_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("performed_at must include a timezone.")
        return value
