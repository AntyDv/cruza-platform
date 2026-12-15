from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.access import staff
from app.core.database import get_db
from app.models.source_registry import SourceRegistry
from app.schemas.source_registry import SourceCreate, SourceRead

router = APIRouter(
    prefix="/sources",
    tags=["data-provenance"],
)


@router.get("", response_model=list[SourceRead])
async def list_sources(
    q: str | None = None,
    source_status: Literal["PENDING_REVIEW", "VERIFIED", "REJECTED"] | None = None,
    limit: int = Query(default=50, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    user=Depends(staff),
):
    stmt = select(SourceRegistry).where(SourceRegistry.tenant_id == user.tenant_id)

    if q and q.strip():
        search = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                SourceRegistry.publisher.ilike(search),
                SourceRegistry.title.ilike(search),
            )
        )

    if source_status:
        stmt = stmt.where(SourceRegistry.status == source_status)

    stmt = stmt.order_by(SourceRegistry.date_downloaded.desc()).limit(limit)

    result = await db.scalars(stmt)
    return list(result.all())


@router.post(
    "",
    response_model=SourceRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_source(
    payload: SourceCreate,
    db: AsyncSession = Depends(get_db),
    user=Depends(staff),
):
    source = SourceRegistry(
        tenant_id=user.tenant_id,
        publisher=payload.publisher.strip(),
        title=payload.title.strip(),
        url=str(payload.url),
        period=payload.period,
        license=payload.license,
        checksum=(payload.checksum.lower() if payload.checksum else None),
        status="PENDING_REVIEW",
    )

    db.add(source)

    try:
        await db.commit()
        await db.refresh(source)
        return source

    except SQLAlchemyError as exc:
        await db.rollback()
        raise HTTPException(
            500,
            "Could not register source",
        ) from exc
