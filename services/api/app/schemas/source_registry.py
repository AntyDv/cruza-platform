from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class SourceCreate(BaseModel):
    publisher: str = Field(min_length=2, max_length=180)
    title: str = Field(min_length=3, max_length=300)
    url: HttpUrl
    period: str | None = Field(default=None, max_length=80)
    license: str | None = Field(default=None, max_length=160)
    checksum: str | None = Field(
        default=None,
        pattern=r"^[0-9a-fA-F]{64}$",
    )


class SourceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    publisher: str
    title: str
    url: str
    date_downloaded: datetime
    period: str | None
    license: str | None
    checksum: str | None
    status: str
