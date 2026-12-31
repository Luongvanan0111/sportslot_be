from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.core.deps import DbSession, require_permission
from app.core.messages import CommonMsg, TermMsg
from app.models.user import User
from app.schemas.response import ApiResponse, Page, ok
from app.schemas.term import TermCreate, TermRead, TermUpdate
from app.services.term_service import TermService

router = APIRouter(prefix="/api/v1/terms", tags=["Terms"])


@router.get(
    "/active",
    response_model=ApiResponse[TermRead],
    status_code=status.HTTP_200_OK,
    summary="Get the currently active terms of service",
)
async def get_active_term(db: DbSession) -> ApiResponse[TermRead]:
    service = TermService(db)
    term = await service.get_active_term()
    return ok(data=term, message=CommonMsg.SUCCESS)


@router.get(
    "",
    response_model=ApiResponse[Page[TermRead]],
    status_code=status.HTTP_200_OK,
    summary="List terms of service with search and pagination",
)
async def list_terms(
    db: DbSession,
    _current_user: Annotated[User, Depends(require_permission("term:list"))],
    q: Annotated[
        str | None,
        Query(description="Search terms by title"),
    ] = None,
    page: Annotated[
        int,
        Query(ge=1, description="Page number (1-indexed)"),
    ] = 1,
    size: Annotated[
        int,
        Query(ge=1, le=50, description="Number of items per page (max 50)"),
    ] = 20,
) -> ApiResponse[Page[TermRead]]:
    service = TermService(db)
    result = await service.list_terms(search=q, page=page, size=size)
    return ok(data=result, message=CommonMsg.SUCCESS)


@router.get(
    "/{term_id}",
    response_model=ApiResponse[TermRead],
    status_code=status.HTTP_200_OK,
    summary="Get full details of a terms of service document",
)
async def get_term_detail(
    term_id: int,
    db: DbSession,
    _current_user: Annotated[User, Depends(require_permission("term:list"))],
) -> ApiResponse[TermRead]:
    service = TermService(db)
    term = await service.get_term_detail(term_id)
    return ok(data=term, message=CommonMsg.SUCCESS)


@router.post(
    "",
    response_model=ApiResponse[TermRead],
    status_code=status.HTTP_201_CREATED,
    summary="Create a new terms of service document",
)
async def create_term(
    payload: TermCreate,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("term:create"))],
) -> ApiResponse[TermRead]:
    service = TermService(db)
    term = await service.create_term(payload, actor=current_user.username)
    return ok(
        data=term,
        message=TermMsg.TERM_CREATED,
        status_code=status.HTTP_201_CREATED,
    )


@router.put(
    "/{term_id}",
    response_model=ApiResponse[TermRead],
    status_code=status.HTTP_200_OK,
    summary="Update a terms of service document",
)
async def update_term(
    term_id: int,
    payload: TermUpdate,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("term:update"))],
) -> ApiResponse[TermRead]:
    service = TermService(db)
    term = await service.update_term(term_id, payload, actor=current_user.username)
    return ok(data=term, message=TermMsg.TERM_UPDATED)


@router.post(
    "/{term_id}/activate",
    response_model=ApiResponse[TermRead],
    status_code=status.HTTP_200_OK,
    summary="Activate an inactive terms of service document",
)
async def activate_term(
    term_id: int,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("term:update"))],
) -> ApiResponse[TermRead]:
    service = TermService(db)
    term = await service.activate_term(term_id, actor=current_user.username)
    return ok(data=term, message=TermMsg.TERM_ACTIVATED)


@router.delete(
    "/{term_id}",
    response_model=ApiResponse[None],
    status_code=status.HTTP_200_OK,
    summary="Soft delete an inactive terms of service document",
)
async def delete_term(
    term_id: int,
    db: DbSession,
    current_user: Annotated[User, Depends(require_permission("term:delete"))],
) -> ApiResponse[None]:
    service = TermService(db)
    await service.delete_term(term_id, actor=current_user.username)
    return ok(data=None, message=TermMsg.TERM_DELETED)
