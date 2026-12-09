"""Pydantic request/response models (spec section 8)."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class Document(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    filename: str
    file_type: str
    size_bytes: int
    status: str
    error: str | None
    warning: str | None
    progress: str | None
    chunk_count: int
    created_at: datetime
