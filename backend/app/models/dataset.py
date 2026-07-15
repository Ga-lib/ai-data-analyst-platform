from datetime import datetime, timezone
from enum import Enum

from pydantic import BaseModel, Field


class FileType(str, Enum):
    CSV = "csv"
    XLSX = "xlsx"
    XLS = "xls"


class DatasetStatus(str, Enum):
    UPLOADED = "uploaded"
    ANALYZING = "analyzing"
    READY = "ready"
    FAILED = "failed"


class ColumnInfo(BaseModel):
    name: str
    detected_type: str  # numerical | categorical | datetime | text | boolean
    null_count: int
    unique_count: int


class Dataset(BaseModel):
    user_id: str
    original_filename: str
    storage_path: str
    file_type: FileType
    file_size_bytes: int
    row_count: int = 0
    column_count: int = 0
    columns: list[ColumnInfo] = []
    status: DatasetStatus = DatasetStatus.UPLOADED
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

    def to_firestore_dict(self) -> dict:
        data = self.model_dump()
        data["file_type"] = self.file_type.value
        data["status"] = self.status.value
        return data