from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_db
from app.schemas.auth import EvalTokenRequest, EvalTokenResponse
from app.security import enforce_rate_limit
from app.services.auth import create_eval_token

router = APIRouter(prefix="/eval", tags=["eval"])


@router.post("/token", response_model=EvalTokenResponse)
async def eval_token(
    request_body: EvalTokenRequest,
    request: Request,
    session: AsyncSession = Depends(get_db),
) -> EvalTokenResponse:
    enforce_rate_limit(request, "eval-token", limit=100)
    token = await create_eval_token(session, request_body)
    return EvalTokenResponse(token=token)


__all__ = ["router"]
