from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import BadRequestError, ConflictError, NotFoundError
from app.core.messages import TermMsg
from app.models.term import Term
from app.repositories.term_repo import TermRepository
from app.schemas.response import Page
from app.schemas.term import TermCreate, TermRead, TermUpdate
from app.utils.text import normalize_text


def _as_utc(value: datetime) -> datetime:
    """Convert any datetime to timezone-aware UTC (treats naive SQLite datetimes as UTC)."""
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _normalize_title(raw: str) -> str:
    """Strip outer whitespace and collapse consecutive inner whitespace into a single space."""
    return " ".join(raw.split())


class TermService:
    """Business logic layer for Terms of Service management and acceptances."""

    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.term_repo = TermRepository(db)

    @staticmethod
    def _to_term_read(term: Term, *, acceptances_count: int) -> TermRead:
        return TermRead(
            id=term.id,
            title=term.title,
            content=term.content,
            effective_at=_as_utc(term.effective_at),
            is_active=bool(term.is_active),
            acceptances_count=acceptances_count,
            created_at=_as_utc(term.created_at),
            updated_at=_as_utc(term.updated_at),
            created_by=term.created_by,
            updated_by=term.updated_by,
        )

    async def get_active_term(self) -> TermRead:
        """Fetch the currently active public Terms of Service document."""
        term = await self.term_repo.get_active_term()
        if not term:
            raise NotFoundError(TermMsg.ACTIVE_TERM_NOT_FOUND)
        acceptances_count = await self.term_repo.count_acceptances(term.id)
        return self._to_term_read(term, acceptances_count=acceptances_count)

    async def list_terms(
        self,
        *,
        search: str | None = None,
        page: int = 1,
        size: int = 20,
    ) -> Page[TermRead]:
        """List terms with title search, pagination, and active flag."""
        rows, total = await self.term_repo.list_terms_paginated(
            search=search,
            page=page,
            size=size,
        )
        items = [
            self._to_term_read(term, acceptances_count=accept_count)
            for term, accept_count in rows
        ]
        return Page.create(items=items, total=total, page=page, size=size)

    async def get_term_detail(self, term_id: int) -> TermRead:
        """Fetch a single term with full content and acceptance count."""
        term = await self.term_repo.get_by_id(term_id)
        if not term:
            raise NotFoundError(TermMsg.TERM_NOT_FOUND)
        acceptances_count = await self.term_repo.count_acceptances(term.id)
        return self._to_term_read(term, acceptances_count=acceptances_count)

    async def create_term(self, payload: TermCreate, actor: str) -> TermRead:
        """Create a new term record enforcing the single-active invariant."""
        clean_title = _normalize_title(payload.title)
        if not clean_title:
            raise BadRequestError(TermMsg.TERM_TITLE_REQUIRED)

        clean_content = payload.content.strip()
        if not clean_content:
            raise BadRequestError(TermMsg.TERM_CONTENT_REQUIRED)

        await self.term_repo.acquire_write_lock()

        existing = await self.term_repo.get_by_title_ci(clean_title)
        if existing:
            raise ConflictError(TermMsg.TERM_TITLE_EXISTS)

        if payload.is_active:
            await self.term_repo.clear_active_terms(updated_by=actor)

        term = await self.term_repo.create_term(
            title=clean_title,
            title_no_uni=normalize_text(clean_title),
            content=clean_content,
            effective_at=_as_utc(payload.effective_at),
            is_active=payload.is_active,
            created_by=actor,
        )
        return self._to_term_read(term, acceptances_count=0)

    async def update_term(
        self, term_id: int, payload: TermUpdate, actor: str
    ) -> TermRead:
        """Update an existing term document enforcing single-active if activated."""
        await self.term_repo.acquire_write_lock()

        term = await self.term_repo.get_by_id(term_id)
        if not term:
            raise NotFoundError(TermMsg.TERM_NOT_FOUND)

        new_title: str | None = None
        new_title_no_uni: str | None = None
        if "title" in payload.model_fields_set and payload.title is not None:
            cleaned_title = _normalize_title(payload.title)
            if not cleaned_title:
                raise BadRequestError(TermMsg.TERM_TITLE_REQUIRED)
            if cleaned_title.lower() != _normalize_title(term.title).lower():
                conflict = await self.term_repo.get_by_title_ci(
                    cleaned_title, exclude_id=term.id
                )
                if conflict:
                    raise ConflictError(TermMsg.TERM_TITLE_EXISTS)
            new_title = cleaned_title
            new_title_no_uni = normalize_text(cleaned_title)

        new_content: str | None = None
        if "content" in payload.model_fields_set and payload.content is not None:
            cleaned_content = payload.content.strip()
            if not cleaned_content:
                raise BadRequestError(TermMsg.TERM_CONTENT_REQUIRED)
            new_content = cleaned_content

        new_effective_at: datetime | None = None
        if (
            "effective_at" in payload.model_fields_set
            and payload.effective_at is not None
        ):
            new_effective_at = _as_utc(payload.effective_at)

        new_is_active: bool | None = None
        if "is_active" in payload.model_fields_set and payload.is_active is not None:
            if not payload.is_active and term.is_active:
                raise BadRequestError(TermMsg.CANNOT_DEACTIVATE_ACTIVE_TERM)
            if payload.is_active and not term.is_active:
                await self.term_repo.clear_active_terms(
                    updated_by=actor,
                    exclude_id=term.id,
                )
            new_is_active = payload.is_active

        updated = await self.term_repo.update_term(
            term,
            title=new_title,
            title_no_uni=new_title_no_uni,
            content=new_content,
            effective_at=new_effective_at,
            is_active=new_is_active,
            updated_by=actor,
        )
        acceptances_count = await self.term_repo.count_acceptances(updated.id)
        return self._to_term_read(updated, acceptances_count=acceptances_count)

    async def activate_term(self, term_id: int, actor: str) -> TermRead:
        """Activate an inactive term and replace any previously active term."""
        await self.term_repo.acquire_write_lock()

        term = await self.term_repo.get_by_id(term_id)
        if not term:
            raise NotFoundError(TermMsg.TERM_NOT_FOUND)

        if term.is_active:
            raise BadRequestError(TermMsg.TERM_ALREADY_ACTIVE)

        await self.term_repo.clear_active_terms(
            updated_by=actor,
            exclude_id=term.id,
        )

        activated = await self.term_repo.update_term(
            term,
            is_active=True,
            updated_by=actor,
        )
        acceptances_count = await self.term_repo.count_acceptances(activated.id)
        return self._to_term_read(activated, acceptances_count=acceptances_count)

    async def delete_term(self, term_id: int, actor: str) -> None:
        """Soft delete an inactive term only when at least one active term exists."""
        await self.term_repo.acquire_write_lock()

        term = await self.term_repo.get_by_id(term_id)
        if not term:
            raise NotFoundError(TermMsg.TERM_NOT_FOUND)

        if term.is_active:
            raise BadRequestError(TermMsg.ACTIVE_TERM_PROTECTED)

        active_term = await self.term_repo.get_active_term()
        if not active_term:
            raise BadRequestError(TermMsg.ACTIVE_TERM_REQUIRED_FOR_DELETE)

        await self.term_repo.soft_delete_term(term, updated_by=actor)
