from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.dependencies import get_current_user_id
from app.schemas.profile import ProfilePatchRequest, ProfileResponse
from app.services.profiles import get_profile, update_profile

router = APIRouter(tags=["profiles"])


@router.get("/profile", response_model=ProfileResponse)
async def read_profile(
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> ProfileResponse:
    return await get_profile(session, user_id)


@router.patch("/profile", response_model=ProfileResponse)
async def patch_profile(
    request_body: ProfilePatchRequest,
    user_id: UUID = Depends(get_current_user_id),
    session: AsyncSession = Depends(get_db),
) -> ProfileResponse:
    return await update_profile(session, user_id, request_body)


__all__ = ["router"]
