from pydantic import BaseModel

from app.models.dataset import ColumnInfo, DatasetStatus, FileType


class DatasetResponse(BaseModel):
    id: str
    original_filename: str
    file_type: FileType
    file_size_bytes: int
    row_count: int
    column_count: int
    columns: list[ColumnInfo]
    status: DatasetStatus
    created_at: str


class DatasetListItem(BaseModel):
    id: str
    original_filename: str
    file_type: FileType
    row_count: int
    column_count: int
    status: DatasetStatus
    created_at: str