import uuid

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class SourceRegistry(Base):
    tenant_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    __tablename__ = "source_registry"

    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING_REVIEW', 'VERIFIED', 'REJECTED')",
            name="ck_source_registry_status",
        ),
        CheckConstraint(
            "checksum IS NULL OR checksum ~ '^[0-9a-fA-F]{64}$'",
            name="ck_source_registry_checksum",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    publisher: Mapped[str] = mapped_column(
        String(180), nullable=False
    )

    title: Mapped[str] = mapped_column(
        String(300), nullable=False
    )

    url: Mapped[str] = mapped_column(
        Text, nullable=False
    )

    date_downloaded: Mapped[object] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    period: Mapped[str | None] = mapped_column(
        String(80), nullable=True
    )

    license: Mapped[str | None] = mapped_column(
        String(160), nullable=True
    )

    checksum: Mapped[str | None] = mapped_column(
        String(64), nullable=True
    )

    status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default="PENDING_REVIEW",
        server_default=text("'PENDING_REVIEW'"),
    )
